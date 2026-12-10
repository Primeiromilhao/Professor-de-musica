"""Trechos difíceis de um Capricho de Paganini, prontos a estudar (Escola Paganini do HERMES).

Para cada linha (sistema) do capricho: OMR → análise do Plano de estudo (posições, mudanças, extensões, arpejos,
cruzamentos de corda, notas rápidas, cordas duplas) → índice de dificuldade. Escolhe as linhas mais difíceis e
guarda, para cada uma: zona na página, compassos (aprox., OMR), dificuldades encontradas, exercícios EXACTOS do
acervo que as treinam, escada de metrónomo e passos de estudo. O professor confirma ou troca os trechos.

Uso: python tools/build_paganini_trechos.py 16 [n.º de trechos]   → 08_DADOS/paganini_trechos.json (acrescenta/actualiza)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from violin_annotator.omr import extract_score  # noqa: E402
from violin_annotator.plan import analyze  # noqa: E402
from violin_annotator.service import process  # noqa: E402

import pymupdf  # noqa: E402


def band_pdf(src: bytes, page: int, y0: float, y1: float, out: Path) -> None:
    """PDF de uma página com a faixa do trecho partida em 2 metades empilhadas (lê-se bem no telemóvel ao alto);
    as metades sobrepõem-se 4 % para não se perder a nota do corte. Imagem a 220 dpi: leve."""
    d = pymupdf.open(stream=src, filetype="pdf")
    p = d[page - 1]
    r = p.rect
    top, bot = r.height * y0, r.height * y1
    halves = [pymupdf.Rect(0, top, r.width * 0.52, bot), pymupdf.Rect(r.width * 0.48, top, r.width, bot)]
    w, h = halves[0].width, halves[0].height
    new = pymupdf.open()
    pg = new.new_page(width=w, height=2 * h + 8)
    for i, clip in enumerate(halves):
        pix = p.get_pixmap(dpi=220, clip=clip)
        pg.insert_image(pymupdf.Rect(0, i * (h + 8), w, i * (h + 8) + h), stream=pix.tobytes("jpeg", jpg_quality=82))
    pg.draw_line(pymupdf.Point(0, h + 4), pymupdf.Point(w, h + 4), color=(0.6, 0.6, 0.6), width=0.6, dashes="[3 3] 0")
    out.parent.mkdir(parents=True, exist_ok=True)
    new.save(out, garbage=4, deflate=True)


# tonalidade de cada capricho (armação em quintas, modo) — conferida com a armação impressa na edição Fischer
KEYS = {1: (4, "maior"), 2: (2, "menor"), 3: (1, "menor"), 4: (-3, "menor"), 5: (0, "menor"), 6: (-2, "menor"),
        7: (0, "menor"), 8: (-3, "maior"), 9: (4, "maior"), 10: (-2, "menor"), 11: (0, "maior"), 12: (-4, "maior"),
        13: (-2, "maior"), 14: (-3, "maior"), 15: (1, "menor"), 16: (-2, "menor"), 17: (-3, "maior"), 18: (0, "maior"),
        19: (-3, "maior"), 20: (2, "maior"), 21: (3, "maior"), 22: (-1, "maior"), 23: (-3, "maior"), 24: (0, "menor")}

# escada de metrónomo (semínima); regra: subir um degrau só depois de 3 repetições seguidas limpas
LADDER = [52, 60, 69, 80, 92, 104, 116, 126, 138]


def _num(rx: str, lines: list[str], default=0) -> int:
    for l in lines:
        m = re.search(rx, l)
        if m:
            return int(m.group(1))
    return default


def difficulty(rep: dict) -> tuple[float, list[str]]:
    L = rep["mao_esquerda"] + rep["mao_direita_arco"]
    pos = _num(r"Posições até à (\d+)", L, 1)
    shifts = _num(r"(\d+) mudança", L)
    ext = _num(r"Extensões da mão em (\d+)", L)
    cross = _num(r"cruzamentos de corda \((\d+)\)", L)
    dbl = _num(r"(\d+) cordas? duplas?|cordas duplas \((\d+)", L)
    score = 3 * shifts + 2 * max(0, pos - 1) + 0.5 * ext + 0.3 * cross + 1.5 * dbl
    return round(score, 1), L


def pick_exercises(rep_lines: list[str], exercicios: list[dict], k: int = 2) -> list[dict]:
    """Só os exercícios das 2 dificuldades que mais pesam neste trecho (não saturar o aluno)."""
    L = rep_lines
    pos = _num(r"Posições até à (\d+)", L, 1)
    factors = {"posicao": 2 * max(0, pos - 1), "mudanca": 3 * _num(r"(\d+) mudança", L),
               "arco": 0.3 * _num(r"cruzamentos de corda \((\d+)\)", L) + 0.1 * _num(r"rápidas separadas \((\d+)", L),
               "arpejo": 1.0 * _num(r"Arpejos \((\d+)", L)}
    lesson_of = {"posicao": lambda e: e["lessonId"].startswith("OP1B2_POS"),
                 "mudanca": lambda e: e["lessonId"] in ("OP1B3_MUDANCAS", "OP1B3_ESC1CORDA"),
                 "arco": lambda e: e["lessonId"].startswith("OP2P1"),
                 "arpejo": lambda e: e["lessonId"].startswith("OP1B3_ARP")}
    out = []
    for f, _ in sorted(factors.items(), key=lambda t: -t[1]):
        e = next((x for x in exercicios if lesson_of[f](x) and x not in out), None)
        if e:
            out.append(dict(e, motivo=f))
        if len(out) == k:
            break
    return out


def steps_for(rep_lines: list[str]) -> list[str]:
    txt = " ".join(rep_lines).lower()
    s = ["Ler o trecho sem o violino: dedilhado (o da edição ou «🎻 Fazer dedilhado») e cordas marcados a lápis."]
    if "mudança" in txt:
        s.append("Mudanças: tocar só a nota de partida e a de chegada, deslizando no dedo antigo (dedo-guia) — "
                 "ouvir a chegada antes de mudar.")
    if "extens" in txt:
        s.append("Extensões: preparar a mão aberta antes do grupo; verificar a afinação do dedo esticado com a "
                 "corda solta vizinha.")
    if "cruzamento" in txt:
        s.append("Arco: tocar o trecho em cordas soltas (mesmas cordas, mesmo arco) até o braço mudar de nível "
                 "sem esforço.")
    if "rápidas" in txt:
        s.append("Ritmos: pontuado (longa-curta) e ao contrário (curta-longa); depois grupos de 4 com paragem "
                 "na 1.ª nota de cada grupo.")
    s.append(f"Metrónomo: começar em ♩={LADDER[0]}; subir um degrau ({', '.join(map(str, LADDER[1:]))}) só "
             "depois de 3 repetições seguidas limpas. O andamento final fica com o professor.")
    s.append("Juntar: o compasso antes + o trecho + o compasso depois; só então a frase inteira.")
    return s


def build(cap: int, n_trechos: int = 4) -> dict:
    pdf = f"repertorio/paganini/Capricho_{cap:02d}.pdf"
    fifths, mode = KEYS[cap]
    sc = extract_score(str(ROOT / pdf), key_override=fifths)
    rows = []
    for st in sc.staves:
        W, H = sc.page_sizes[st.page]
        y0 = max(0.0, (st.top - 7 * st.spacing) / st.scale / H)
        y1 = min(1.0, (st.lines_y[-1] + 5.5 * st.spacing) / st.scale / H)
        sel = [{"pagina": st.page + 1, "x0": 0.0, "x1": 1.0, "y0": y0, "y1": y1}]
        try:
            r = analyze(str(ROOT / pdf), sel, score=sc, mode_hint=mode)
        except RuntimeError:
            continue
        sc_, lines = difficulty(r["report"])
        ms = sorted({e["measure"] + 1 for e in r["expected"]})
        rows.append({"pagina": st.page + 1, "y0": round(y0, 3), "y1": round(y1, 3), "dificuldade": sc_,
                     "compassos": f"≈ c. {ms[0]}–{ms[-1]}" if ms else "", "notas": len(r["expected"]),
                     "encontrado": lines,
                     "exercicios": [{k: p.get(k) for k in ("lessonId", "method", "methodLabel", "exercise", "page",
                                                            "pageEnd", "why", "how", "zone")}
                                    for p in r["plan"] if p.get("kind") == "exercicio" and p.get("status") == "OK"],
                     "escala": next((p for p in r["plan"] if p.get("kind") == "escala"), None)})
    top = sorted(sorted(rows, key=lambda x: -x["dificuldade"])[:n_trechos], key=lambda x: (x["pagina"], x["y0"]))
    # um só cálculo de dedilhado com todos os trechos (a música inteira dá o contexto; só os trechos são anotados)
    src = (ROOT / pdf).read_bytes()
    v = None
    if top:
        res = process([(Path(pdf).name, src, "application/pdf")], variantes=["confortavel"], key_fifths=fifths,
                      trecho=[{"pagina": t["pagina"], "x0": 0, "x1": 1, "y0": t["y0"], "y1": t["y1"]} for t in top])
        if res.ok:
            v = res.variants[0] if res.variants else {"pdf": res.pdf, "summary": res.summary}
    for i, t in enumerate(top):
        t["id"] = f"c{cap}_t{i + 1}"
        t["titulo"] = f"Trecho {i + 1} ({t['compassos']})" if t["compassos"] else f"Trecho {i + 1}"
        t["como"] = steps_for(t["encontrado"])
        t["todosExercicios"] = len(t["exercicios"])
        t["exercicios"] = pick_exercises(t["encontrado"], t["exercicios"])
        base = ROOT / "repertorio" / "paganini" / "trechos" / t["id"]
        band_pdf(src, t["pagina"], t["y0"], t["y1"], base.with_suffix(".pdf"))
        t["pdfTrecho"] = f"repertorio/paganini/trechos/{t['id']}.pdf"
        if v:
            band_pdf(v["pdf"], t["pagina"], t["y0"], t["y1"], base.parent / (t["id"] + "_dedilhado.pdf"))
            t["pdfDedilhado"] = f"repertorio/paganini/trechos/{t['id']}_dedilhado.pdf"
            t["dedilhadoResumo"] = (v.get("summary") or [])[:4]
    return {"capricho": cap, "pdf": pdf, "tonalidade": KEYS[cap], "escada": LADDER,
            "linhasAnalisadas": len(rows), "trechos": top,
            "metodo": "OMR + análise do Plano de estudo por linha; dificuldade = 3·mudanças + 2·(posição−1) + "
                      "0,5·extensões + 0,3·cruzamentos + 1,5·cordas duplas. Compassos aproximados (OMR)."}


if __name__ == "__main__":
    # uso: build_paganini_trechos.py 16 [5 11 ...]  — vários caprichos seguidos; cada um é gravado logo a seguir
    out = ROOT / "08_DADOS" / "paganini_trechos.json"
    for a in sys.argv[1:]:
        cap = int(a)
        try:
            r = build(cap)
        except Exception as exc:                       # um capricho que o OMR não lê não pára o lote
            print(cap, "FALHOU:", exc, flush=True)
            continue
        part = ROOT / "08_DADOS" / f".trechos_{cap}.json"
        part.write_text(json.dumps(r, ensure_ascii=False), "utf-8")
        print(cap, "ok", [(t["id"], t["dificuldade"], t["compassos"], [e["lessonId"] for e in t["exercicios"]])
                         for t in r["trechos"]], flush=True)
    # juntar as partes gravadas (seguro com vários lotes em paralelo)
    data = json.loads(out.read_text("utf-8")) if out.exists() else {}
    for part in sorted((ROOT / "08_DADOS").glob(".trechos_*.json")):
        data[part.stem.split("_")[1]] = json.loads(part.read_text("utf-8"))
    out.write_text(json.dumps(dict(sorted(data.items(), key=lambda kv: int(kv[0]))), ensure_ascii=False, indent=1), "utf-8")
