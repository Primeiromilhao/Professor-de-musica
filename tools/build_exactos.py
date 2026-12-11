#!/usr/bin/env python3
"""Troca as notas lidas automaticamente (Audiveris) pelas notas exactas de uma edição digital gravada
nota a nota (MIDI do Mutopia Project, domínio público / CC), mantendo as caixas dos compassos do PDF.

Como as duas edições podem numerar os compassos de forma diferente (e a leitura automática perde
barras), o encaixe é feito por alinhamento das alturas (Needleman-Wunsch semi-global): cada compasso
do PDF recebe o(s) compasso(s) exactos que lhe correspondem. Se menos de MIN_ACERTO das notas lidas
batem com a edição exacta, a página fica como estava (sem inventar).

Uso: python tools/build_exactos.py <pdf> <midi> --fonte "texto da fonte"
"""
import argparse, copy, json, sys, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "08_DADOS" / "livros_lidos"
STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
DIV = 96
MIN_ACERTO = 0.75   # acerto global mínimo
MIN_CAIXA = 0.8     # cada compasso só troca se as suas notas lidas batem com as exactas


def omr_compassos(xml):
    """[[midi de cima de cada ataque] por compasso] da página lida."""
    r = ET.fromstring(xml)
    out = []
    for m in r.iter("measure"):
        seq = []
        for n in m.findall("note"):
            p = n.find("pitch")
            if p is None or n.find("grace") is not None:
                continue
            v = 12 * (int(p.findtext("octave")) + 1) + STEP[p.findtext("step")] + int(float(p.findtext("alter") or 0))
            if n.find("chord") is not None and seq:
                seq[-1] = max(seq[-1], v)
            else:
                seq.append(v)
        out.append(seq)
    return out, r


def exacto(midi_path):
    import music21 as m21
    s = m21.converter.parse(str(midi_path), quantizePost=False)
    medidas = []
    ts = None
    for me in s.parts[0].getElementsByClass("Measure"):
        t = me.getTimeSignatures(returnDefault=False)
        novo_ts = t[0].ratioString if t else None
        bar = me.barDuration.quarterLength
        grupos = {}
        for n in me.flatten().notes:
            if n.tie is not None and n.tie.type in ("stop", "continue"):
                continue
            o = round(float(n.offset), 6)
            g = grupos.setdefault(o, [0, set()])
            g[0] = max(g[0], float(n.quarterLength))
            g[1].update(p.midi for p in n.pitches)
        medidas.append({"bar": float(bar), "ts": novo_ts if novo_ts != ts else None,
                        "ons": sorted((o, d, sorted(ps)) for o, (d, ps) in grupos.items())})
        ts = novo_ts or ts
    return medidas


def alinhar(a, b):
    """NW semi-global (pontas livres em b). Devolve pares (i, j)."""
    n, m = len(a), len(b)
    G = -2
    INF = -10 ** 9
    S = [[0] * (m + 1) for _ in range(n + 1)]
    T = [[0] * (m + 1) for _ in range(n + 1)]  # 0 diag, 1 cima (gap em b), 2 esquerda (gap em a)
    for i in range(1, n + 1):
        S[i][0] = S[i - 1][0] + G
        T[i][0] = 1
    for i in range(1, n + 1):
        ai, Si, Sp, Ti = a[i - 1], S[i], S[i - 1], T[i]
        for j in range(1, m + 1):
            bj = b[j - 1]
            sc = 3 if ai == bj else (1 if (ai - bj) % 12 == 0 else -2)
            d, u, l = Sp[j - 1] + sc, Sp[j] + G, Si[j - 1] + G
            if d >= u and d >= l:
                Si[j], Ti[j] = d, 0
            elif u >= l:
                Si[j], Ti[j] = u, 1
            else:
                Si[j], Ti[j] = l, 2
    j = max(range(m + 1), key=lambda k: S[n][k])
    i, pares = n, []
    while i > 0:
        if j == 0:
            i -= 1
            continue
        t = T[i][j]
        if t == 0:
            pares.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif t == 1:
            i -= 1
        else:
            j -= 1
    return pares[::-1]


def medida_xml(num, me, primeira, fifths):
    el = ET.Element("measure", number=str(num))
    if primeira or me["ts"]:
        at = ET.SubElement(el, "attributes")
        if primeira:
            ET.SubElement(at, "divisions").text = str(DIV)
            k = ET.SubElement(at, "key")
            ET.SubElement(k, "fifths").text = str(fifths)
        ts = me["ts"] or me.get("ts_vigente")
        if ts:
            b, bt = ts.split("/")
            t = ET.SubElement(at, "time")
            ET.SubElement(t, "beats").text = b
            ET.SubElement(t, "beat-type").text = bt
    pos = 0.0
    ons = me["ons"]
    for k, (o, d, ps) in enumerate(ons):
        if o > pos + 1e-6:
            fw = ET.SubElement(el, "forward")
            ET.SubElement(fw, "duration").text = str(round((o - pos) * DIV))
        prox = ons[k + 1][0] if k + 1 < len(ons) else me["bar"]
        dur = max(1e-3, min(d, prox - o)) if prox > o else d
        for q, mi in enumerate(ps):
            n = ET.SubElement(el, "note")
            if q:
                ET.SubElement(n, "chord")
            p = ET.SubElement(n, "pitch")
            nomes = ["C", "C", "D", "D", "E", "F", "F", "G", "G", "A", "A", "B"]
            alt = [0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 1, 0]
            pc = mi % 12
            if fifths < 0 and alt[pc]:  # bemóis nas tonalidades com bemóis
                ET.SubElement(p, "step").text = nomes[(pc + 1) % 12]
                ET.SubElement(p, "alter").text = "-1"
                oc = (mi + 1) // 12 - 1
            else:
                ET.SubElement(p, "step").text = nomes[pc]
                if alt[pc]:
                    ET.SubElement(p, "alter").text = "1"
                oc = mi // 12 - 1
            ET.SubElement(p, "octave").text = str(oc)
            ET.SubElement(n, "duration").text = str(max(1, round(dur * DIV)))
            ET.SubElement(n, "voice").text = "1"
        pos = o + dur
    if me["bar"] > pos + 1e-6:
        fw = ET.SubElement(el, "forward")
        ET.SubElement(fw, "duration").text = str(round((me["bar"] - pos) * DIV))
    return el


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("midi")
    ap.add_argument("--fonte", required=True)
    a = ap.parse_args()
    pdf = Path(a.pdf).resolve()
    pasta = OUT / pdf.relative_to(ROOT).with_suffix("")
    paginas = sorted(pasta.glob("p*.json"), key=lambda p: int(p.stem[1:]))
    paginas = [p for p in paginas if not p.stem.endswith(".cor") and p.stem[1:].isdigit()]
    dados = [json.loads(p.read_text(encoding="utf-8")) for p in paginas]
    if any(d.get("fonte") for d in dados):
        print(pdf.name, "já tem notas exactas")
        return
    ex = exacto(a.midi)
    ts = None
    for me in ex:
        ts = me["ts"] or ts
        me["ts_vigente"] = ts
    b, bm = [], []
    for k, me in enumerate(ex):
        for o, d, ps in me["ons"]:
            b.append(ps[-1])
            bm.append(k)
    a_seq, am = [], []  # (página, compasso local)
    omr = []
    for pi, d in enumerate(dados):
        comps, raiz = omr_compassos(d["xml"])
        omr.append((comps, raiz))
        for ci, seq in enumerate(comps):
            for v in seq:
                a_seq.append(v)
                am.append((pi, ci))
    pares = alinhar(a_seq, b)
    acerto = sum(1 for i, j in pares if a_seq[i] == b[j]) / max(1, len(a_seq))
    print(f"{pdf.name}: {len(a_seq)} notas lidas, {len(b)} exactas, acerto {acerto:.0%}")
    if acerto < MIN_ACERTO:
        print("  acerto baixo: fica a leitura automática")
        return
    # compasso lido -> compassos exactos
    votos, bate = {}, {}
    for i, j in pares:
        bate.setdefault(am[i], [0, 0])
        bate[am[i]][0] += a_seq[i] == b[j]
        bate[am[i]][1] += 1
        votos.setdefault(am[i], {}).setdefault(bm[j], 0)
        votos[am[i]][bm[j]] += 1
    ordem = [(pi, ci) for pi, (comps, _) in enumerate(omr) for ci in range(len(comps))]
    faixa, ult = {}, -1
    for key in ordem:
        v = votos.get(key)
        n_lidas = sum(1 for x in am if x == key)
        if not v or bate[key][0] < MIN_CAIXA * max(n_lidas, 1):
            continue
        tot = sum(v.values())
        ok = [k for k, c in v.items() if c >= max(1, 0.25 * tot) and k > ult]
        if not ok:
            continue
        n_ex = sum(1 for k in range(min(ok), max(ok) + 1) for _ in ex[k]["ons"])
        if not (0.75 * n_lidas <= n_ex <= 1.34 * n_lidas):  # quantidade de notas tem de bater
            continue
        faixa[key] = [min(ok), max(ok)]
        ult = max(ok)
    # compassos exactos que ficaram de fora entre dois lidos vão para o anterior
    chaves = [k for k in ordem if k in faixa]
    for x, y in zip(chaves, chaves[1:]):
        if faixa[y][0] > faixa[x][1] + 1 and ordem.index(y) == ordem.index(x) + 1:
            if x[0] == y[0]:
                faixa[x][1] = faixa[y][0] - 1
            else:  # na mudança de página, os que faltam vão para o 1.º compasso da página seguinte
                faixa[y][0] = faixa[x][1] + 1
    fifths = None
    for comps, raiz in omr:
        f = raiz.find(".//key/fifths")
        if f is not None:
            fifths = int(f.text)
            break
    for pi, (p, d) in enumerate(zip(paginas, dados)):
        comps, raiz = omr[pi]
        part = ET.Element("score-partwise", version="3.1")
        pl = ET.SubElement(part, "part-list")
        sp = ET.SubElement(pl, "score-part", id="P1")
        ET.SubElement(sp, "part-name").text = "Violin"
        pt = ET.SubElement(part, "part", id="P1")
        caixas, primeira, div_atual, n_ex, n_omr = [], True, None, 0, 0
        div_omr = raiz.findtext(".//divisions") or "1"
        medidas_omr = list(raiz.iter("measure"))
        ts_omr = raiz.find(".//time")
        for ci in range(len(comps)):
            f = faixa.get((pi, ci))
            if not f:  # sem correspondência segura: fica a leitura automática deste compasso
                el = copy.deepcopy(medidas_omr[ci])
                at = el.find("attributes")
                if at is None:
                    at = ET.Element("attributes")
                    el.insert(0, at)
                if div_atual != div_omr:
                    for x in at.findall("divisions"):
                        at.remove(x)
                    dv = ET.Element("divisions")
                    dv.text = div_omr
                    at.insert(0, dv)
                    if at.find("time") is None and ts_omr is not None:
                        at.append(copy.deepcopy(ts_omr))
                    div_atual = div_omr
                el.set("data-leitura", "auto")
                pt.append(el)
                caixas.append(d["compassos"][ci])
                n_omr += 1
                continue
            for k in range(f[0], f[1] + 1):
                el = medida_xml(k + 1, ex[k], primeira, fifths or 0)
                if not primeira and div_atual != str(DIV):
                    at = el.find("attributes")
                    if at is None:
                        at = ET.Element("attributes")
                        el.insert(0, at)
                    dv = ET.Element("divisions")
                    dv.text = str(DIV)
                    at.insert(0, dv)
                    if at.find("time") is None and ex[k].get("ts_vigente"):
                        b_, bt_ = ex[k]["ts_vigente"].split("/")
                        t_ = ET.SubElement(at, "time")
                        ET.SubElement(t_, "beats").text = b_
                        ET.SubElement(t_, "beat-type").text = bt_
                div_atual = str(DIV)
                pt.append(el)
                primeira = False
                caixas.append(d["compassos"][ci])
                n_ex += 1
        if not n_ex:
            print(f"  {p.name}: nenhum compasso com encaixe seguro; fica a leitura automática")
            continue
        novo = {"xml": ET.tostring(part, encoding="unicode"), "compassos": caixas,
                "fonte": a.fonte, "acerto": round(acerto, 3)}
        p.write_text(json.dumps(novo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"  {p.name}: {n_ex} compassos exactos, {n_omr} da leitura automática")


if __name__ == "__main__":
    main()
