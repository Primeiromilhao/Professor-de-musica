"""Professor que ouve (V1): compara uma gravação com as notas esperadas do trecho.

Mede, com tolerância humana (aluno intermédio):
  1. nota errada      (a nota tocada não é a da partitura)         — o mais grave
  2. nota desafinada  (nota certa, desvio > 35 cents)
  3. nota baixa/alta  (desvio 15–35 cents; ou tendência sistemática) — o menos grave
  + notas em falta / a mais, e regularidade rítmica.
Causas: só como HIPÓTESE, sempre com a medição que a suporta. Ainda NÃO avalia: cordas dobradas/acordes,
harmónicos, qualidade do golpe de arco, fraseado (indicado no relatório).
"""
from __future__ import annotations

import io
import json
import wave
from collections import defaultdict

import numpy as np

SR = 22050
FRAME = 1024
HOP = 256
FMIN, FMAX = 180.0, 3600.0          # Sol3 (196 Hz) com margem até ~Lá7
TOL_OK, TOL_OUT = 15.0, 35.0         # cents


def read_wav(data: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(data)) as w:
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        if n > sr * 600:
            raise ValueError("gravação demasiado longa (máximo 10 minutos)")
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError("WAV tem de ser PCM 16 bits")
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    if sr != SR:
        t = np.arange(0, len(x) / sr, 1.0 / SR)
        x = np.interp(t, np.arange(len(x)) / sr, x).astype(np.float32)
    return x


def pitch_track(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """YIN (diferença cumulativa normalizada). Devolve (midi por trama ou NaN, rms por trama)."""
    n = 1 + max(0, (len(x) - FRAME) // HOP)
    tau_min, tau_max = int(SR / FMAX), int(SR / FMIN)
    midi = np.full(n, np.nan, np.float32)
    rms = np.zeros(n, np.float32)
    for i in range(n):
        f = x[i * HOP:i * HOP + FRAME]
        if len(f) < FRAME:
            break
        rms[i] = float(np.sqrt(np.mean(f * f)))
        if rms[i] < 0.01:
            continue
        w = FRAME - tau_max
        d = np.array([np.sum((f[:w] - f[t:t + w]) ** 2) for t in range(tau_max + 1)], np.float64)
        cmnd = np.ones_like(d)
        cs = np.cumsum(d[1:])
        cmnd[1:] = d[1:] * np.arange(1, len(d)) / np.maximum(cs, 1e-12)
        cand = np.where(cmnd[tau_min:] < 0.15)[0]
        if not len(cand):
            continue
        t = cand[0] + tau_min
        while t + 1 < len(cmnd) and cmnd[t + 1] < cmnd[t]:
            t += 1
        if 0 < t < len(cmnd) - 1:          # interpolação parabólica
            a, b, c = cmnd[t - 1], cmnd[t], cmnd[t + 1]
            den = a - 2 * b + c
            t = t + 0.5 * (a - c) / den if den else t
        hz = SR / t
        if FMIN <= hz <= FMAX:
            midi[i] = 69 + 12 * np.log2(hz / 440.0)
    return midi, rms


def segment(midi: np.ndarray, rms: np.ndarray) -> list[dict]:
    """Notas tocadas: trechos com a mesma nota (arredondada) e som presente; ataques por subida de energia."""
    notes, cur = [], None
    min_frames = max(2, int(0.05 * SR / HOP))
    for i, m in enumerate(midi):
        # novo ataque = a energia caiu (re-articulação) e voltou a subir; a subida do próprio ataque não conta
        onset = (cur is not None and i > 2 and rms[i] > 0.02 and rms[i] > 1.8 * max(rms[i - 3:i].min(), 1e-4)
                 and rms[i - 3:i].min() < 0.5 * cur.get("peak", rms[i]))
        if np.isnan(m):
            if cur:
                notes.append(cur)
                cur = None
            continue
        if cur and (abs(m - cur["ref"]) > 0.6 or (onset and len(cur["v"]) >= min_frames)):
            notes.append(cur)
            cur = None
        if cur is None:
            cur = {"i0": i, "i1": i, "v": [], "ref": float(m)}
        cur["v"].append(float(m))
        cur["i1"] = i
        cur["peak"] = max(cur.get("peak", 0.0), float(rms[i]))
        cur["ref"] = float(np.median(cur["v"]))
    if cur:
        notes.append(cur)
    out = []
    for c in notes:
        if len(c["v"]) < min_frames:
            continue
        v = np.array(c["v"][len(c["v"]) // 5: max(len(c["v"]) // 5 + 1, len(c["v"]) * 4 // 5)])   # meio da nota
        out.append({"midi": float(np.median(v)), "t0": c["i0"] * HOP / SR, "t1": (c["i1"] + 1) * HOP / SR})
    return out


def align(played: list[dict], expected: list[dict]):
    """Needleman–Wunsch: custo 0 para a mesma nota, 1 por meio-tom de diferença (máx. 3); falta/a mais = 2."""
    n, m = len(expected), len(played)
    D = np.zeros((n + 1, m + 1))
    D[:, 0] = np.arange(n + 1) * 2.0
    D[0, :] = np.arange(m + 1) * 2.0
    P = np.zeros((n + 1, m + 1), np.int8)
    for i in range(1, n + 1):
        e = expected[i - 1]["midi"]
        for j in range(1, m + 1):
            c = min(3.0, abs(round(played[j - 1]["midi"]) - e))
            opts = (D[i - 1, j - 1] + c, D[i - 1, j] + 2.0, D[i, j - 1] + 2.0)
            k = int(np.argmin(opts))
            D[i, j], P[i, j] = opts[k], k
    pairs, i, j = [], n, m
    while i > 0 or j > 0:
        k = P[i, j] if i > 0 and j > 0 else (1 if i > 0 else 2)
        if k == 0:
            pairs.append((i - 1, j - 1)); i -= 1; j -= 1
        elif k == 1:
            pairs.append((i - 1, None)); i -= 1
        else:
            pairs.append((None, j - 1)); j -= 1
    return pairs[::-1]


def evaluate(audio: bytes, expected: list[dict]) -> dict:
    x = read_wav(audio)
    if len(x) < SR * 0.5:
        raise ValueError("gravação demasiado curta")
    midi, rms = pitch_track(x)
    played = segment(midi, rms)
    if not played:
        raise ValueError("não detectei notas de violino na gravação (som demasiado baixo ou ruído?)")
    pairs = align(played, expected)
    rows, wrong, out_tune, slight, missing, extra = [], [], [], [], [], []
    dev_by_group: dict[str, list] = defaultdict(list)
    for ei, pj in pairs:
        if ei is None:
            extra.append(played[pj]); continue
        e = expected[ei]
        if pj is None:
            missing.append(e); rows.append({**e, "status": "em falta"}); continue
        p = played[pj]
        cents = (p["midi"] - e["midi"]) * 100
        if abs(cents) > 50:
            status = "errada"; wrong.append({**e, "played": round(p["midi"])})
        elif abs(cents) > TOL_OUT:
            status = "desafinada"; out_tune.append({**e, "cents": round(cents)})
        elif abs(cents) > TOL_OK:
            status = "baixa" if cents < 0 else "alta"; slight.append({**e, "cents": round(cents)})
        else:
            status = "afinada"
        if status != "errada":
            dev_by_group[f"dedo {e.get('finger')} na corda {e.get('string')}"].append(cents)
            if e.get("finger"):                     # o mesmo dedo em várias cordas (forma da mão)
                dev_by_group[f"dedo {e.get('finger')} (todas as cordas)"].append(cents)
            if "b" in e["name"][1:2]:
                dev_by_group["notas com bemol"].append(cents)
            if "#" in e["name"]:
                dev_by_group["notas com sustenido"].append(cents)
            if e.get("shift"):
                dev_by_group["chegada de mudança de posição"].append(cents)
        rows.append({**e, "status": status, "cents": round(cents), "t": round(p["t0"], 2)})

    # tendências sistemáticas (≥ 3 notas, média |dev| ≥ 12 cents, mesmo sinal na maioria)
    trends = []
    for g, devs in dev_by_group.items():
        if len(devs) >= 3:
            mean = float(np.mean(devs))
            same = sum(1 for d in devs if np.sign(d) == np.sign(mean)) / len(devs)
            if abs(mean) >= 12 and same >= 0.7:
                trends.append({"group": g, "mean_cents": round(mean), "notes": len(devs),
                               "direction": "baixo" if mean < 0 else "alto"})
    trends.sort(key=lambda t: -abs(t["mean_cents"]))
    per_string = {t["group"].split(" na corda")[0] for t in trends if " na corda " in t["group"]}
    trends = [t for t in trends if not (t["group"].endswith("(todas as cordas)") and
                                         t["group"].split(" (")[0] in per_string)]

    causes = []
    for t in trends:
        g, d = t["group"], t["direction"]
        why = f"(média {t['mean_cents']:+d} cents em {t['notes']} notas)"
        if g == "notas com bemol" and d == "baixo":
            causes.append(f"Notas com bemol sistematicamente baixas {why}. Hipótese: a nota é pensada «baixa» "
                          "(ex.: lá♭ como 4.º dedo na corda Ré) e o dedo recua demais; procurar a altura pelo ouvido, "
                          "não pelo nome.")
        elif g == "notas com sustenido" and d == "alto":
            causes.append(f"Notas com sustenido sistematicamente altas {why}. Hipótese: o dedo avança demais ao "
                          "pensar a nota como sensível; verificar contra a corda solta/oitava.")
        elif g.startswith("dedo 4") and d == "baixo":
            causes.append(f"{g[0].upper() + g[1:]} tende a ficar baixo {why}. Hipótese: 4.º dedo curto ou mão recuada; "
                          "trazer a mão um pouco à frente e o pulso alinhado, sem esticar só o dedo.")
        elif g.endswith("(todas as cordas)"):
            causes.append(f"{g[0].upper() + g[1:]}: tendência para {d} {why}. Hipótese: o espaço entre os dedos "
                          "(a «moldura» da mão) não está estável; afinar esse dedo contra uma corda solta ou a oitava, "
                          "em todas as cordas, devagar.")
        elif g == "chegada de mudança de posição":
            causes.append(f"Notas de chegada de mudança tendem a ficar {d}s {why}. Hipótese: a mudança não "
                          "termina no sítio; estudar a mudança devagar com o dedo-guia (Ševčík Op. 1 L. 3).")
        else:
            causes.append(f"{g[0].upper() + g[1:]}: tendência para {d} {why}. Hipótese: forma/posição da mão nessa "
                          "corda; comparar com a corda solta e com a oitava.")

    # ritmo: duração tocada vs esperada (escala de andamento estimada)
    durs = [(played[pj]["t1"] - played[pj]["t0"], expected[ei]["seconds"]) for ei, pj in pairs
            if ei is not None and pj is not None and expected[ei].get("seconds")]
    rhythm = None
    if len(durs) >= 4:
        ratio = np.median([a / b for a, b in durs if b > 0])
        irregular = sum(1 for a, b in durs if b > 0 and not 0.7 <= (a / b) / ratio <= 1.4)
        rhythm = {"tempo_ratio": round(float(ratio), 2), "irregular_notes": irregular,
                  "note": "andamento mais lento que o escrito" if ratio > 1.25 else
                          ("mais rápido que o escrito" if ratio < 0.8 else "andamento próximo do escrito")}

    total = len(expected)
    ok = sum(1 for r in rows if r.get("status") == "afinada")
    improve, evolve, todo = [], [], []
    if wrong:
        improve.append(f"{len(wrong)} nota(s) errada(s): " + ", ".join(f"c.{w['measure']} {w['name']}" for w in wrong[:8]))
        todo.append("Tocar o trecho lento, nota a nota, a ler a partitura; marcar as notas erradas a lápis.")
    if missing:
        improve.append(f"{len(missing)} nota(s) não ouvida(s): " + ", ".join(f"c.{w['measure']} {w['name']}" for w in missing[:8]))
    if out_tune:
        improve.append(f"{len(out_tune)} nota(s) desafinada(s): " + ", ".join(f"c.{w['measure']} {w['name']} ({w['cents']:+d})" for w in out_tune[:8]))
        todo.append("Afinação lenta com bordão/corda solta; parar em cada nota desafinada e corrigir com o ouvido.")
    if slight:
        evolve.append(f"{len(slight)} nota(s) ligeiramente baixa(s)/alta(s) — menos grave do que desafinada.")
    evolve += causes
    if rhythm and rhythm["irregular_notes"]:
        evolve.append(f"Ritmo: {rhythm['irregular_notes']} nota(s) com duração irregular; {rhythm['note']}.")
        todo.append("Metrónomo lento; subir 4 bpm só quando 3 repetições seguidas saírem limpas.")
    if not (wrong or missing or out_tune or slight):
        evolve.append("Notas e afinação sólidas neste trecho: subir o andamento ou trabalhar som e fraseado.")
    return {
        "ok": True,
        "summary": {"expected": total, "played_notes": len(played), "in_tune": ok, "wrong": len(wrong),
                    "out_of_tune": len(out_tune), "slightly_off": len(slight), "missing": len(missing),
                    "extra": len(extra)},
        "melhorar": improve, "evoluir": evolve, "fazer": todo, "trends": trends, "rhythm": rhythm,
        "notes": rows,
        "nao_avaliado": ["cordas dobradas e acordes", "harmónicos", "qualidade do golpe de arco", "fraseado e dinâmica"],
        "tolerancias": {"afinada_ate_cents": TOL_OK, "desafinada_acima_cents": TOL_OUT},
        "aviso": "Avaliação automática com tolerância humana. As causas são hipóteses baseadas nas medições.",
    }


def evaluate_request(files, fields) -> dict:
    try:
        if not files:
            raise ValueError("envie a gravação (WAV)")
        expected = json.loads(fields.get("esperado") or "[]")
        if not expected:
            raise ValueError("faltam as notas esperadas do trecho (gere primeiro o plano de estudo)")
        return evaluate(files[0][1], expected[:2000])
    except (ValueError, wave.Error, json.JSONDecodeError) as exc:
        return {"ok": False, "mensagem": str(exc)}
