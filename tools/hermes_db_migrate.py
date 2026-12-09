"""Migração auditável da base de treino do HERMES (idempotente).

    python tools/hermes_db_migrate.py          # aplica e grava
    python tools/hermes_db_migrate.py --check  # só verifica (exit 1 se houver alterações por fazer)

Regras:
* Só se corrige uma página de lição quando há evidência no próprio PDF local
  (cabeçalho lido por OCR + inspecção visual). A evidência fica registada.
* Compassos NUNCA são inventados: sem edição confirmada o trecho fica
  ``PENDING_SCORE_MAPPING``.
* Problemas são ligados a competências do grafo CVC por tabela fixa (sem inferência).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "08_DADOS" / "hermes_training_database_v2.json"
DATE = "2026-11-19"
PENDING = "PENDING_SCORE_MAPPING"

# --- páginas verificadas nos PDFs locais (evidência: texto do cabeçalho da página) ---
VERIFIED_PAGES = {
    "SEVCIK_OP2_P1": {
        "OP2P1_01": (1, 1, "p.1: 'No.1 — How to Hold the Bow'"),
        "OP2P1_02": (1, 1, "p.1: 'No.2 — How to Guide the Bow'"),
        "OP2P1_03": (2, 4, "p.2: 'No.3 — Example in Whole Notes With 57 Variants'; p.5 inicia o No.4"),
        "OP2P1_04": (5, 6, "p.5: 'No.4 — Study in Half-Notes with 75 Variants'; p.7 inicia o No.5"),
        "OP2P1_05": (7, 14, "p.7: 'No.5 — The Détaché and Springing Bow'; p.15 inicia o No.6"),
        "OP2P1_06": (15, 20, "p.15: 'No.6 — Study in Eighth-notes With 214 Variants'; p.21 inicia o No.7"),
    },
    "SEVCIK_OP1_B4": {
        "OP1B4_01": (1, None, "p.1: 'Exercises in Double Stops — Octaves'"),
        "OP1B4_10": (21, None, "p.21: '9. 10. Sexten. Sixths.' (a base indicava p.11 — erro corrigido)"),
        "OP1B4_12": (26, None, "p.26: 'Dezimen. Tenths.' (a base indicava p.13 — erro corrigido)"),
        "OP1B4_19": (36, None, "p.36: '19. Übungen im Pizzicato der linken Hand'"),
        "OP1B4_21": (39, None, "p.39: '21. Übungen in Flageolettönen / Exercises in Harmonics' (a base indicava p.38)"),
        "OP1B4_23": (41, None, "p.41: '23. Dur-Tonleitern in Terzen / Major Scales in Thirds' (a base indicava p.31)"),
    },
}

# --- lições novas, indexadas pelos cabeçalhos das páginas (OCR, auditoria de 2026-11-19) ---
# fim de cada lição = página anterior ao cabeçalho seguinte
ADD_LESSONS = {
    "SEVCIK_OP1_B2": ("Ševčík Op.1 — Livro 2", "methods/Sevcik_Op1_Book2.pdf", [
        ("OP1B2_POS2", "Exercícios na 2.ª posição", 1, 2, "p.1: 'Exercises in the 2d Position'", "Posições"),
        ("OP1B2_POS1_2", "Exercícios na 1.ª e 2.ª posições", 3, 14, "p.3: 'Exercises in the 1st and 2d Positions'", "Mudança 1.ª↔2.ª"),
        ("OP1B2_POS3", "Exercícios na 3.ª posição", 15, 18, "p.15: '12. Exercises in the 3d Position'", "Posições"),
        ("OP1B2_POS1_3", "Exercícios na 1.ª e 3.ª posições", 19, 28, "p.19: '16. Exercises in the 1st and 3d Positions'", "Mudança 1.ª↔3.ª"),
        ("OP1B2_POS1_4", "Exercícios na 1.ª e 4.ª posições", 29, 35, "p.29: 'Exercises in the 1st and 4th Positions'", "Mudança 1.ª↔4.ª"),
        ("OP1B2_POS5", "Exercícios na 5.ª posição", 36, 41, "p.36: '30. Exercises in the 5th Position'", "Posições altas"),
        ("OP1B2_POS6", "Exercícios na 6.ª posição", 42, 45, "p.42: '35. Exercises in the 6th Position'", "Posições altas"),
        ("OP1B2_POS7", "Exercícios na 7.ª posição", 46, 48, "p.46: '39. Exercises in the 7th Position'", "Posições altas"),
    ]),
    "SEVCIK_OP1_B3": ("Ševčík Op.1 — Livro 3", "methods/Sevcik_Op1_Book3.pdf", [
        ("OP1B3_ESC1CORDA", "Mudança de posição — escalas numa só corda", 1, 4, "p.1: 'Shifting — Scales on One String'", "Mudanças"),
        ("OP1B3_ARP1CORDA", "Arpejos numa só corda", 5, 5, "p.5: 'Arpeggios on One String'", "Arpejos"),
        ("OP1B3_ARP3OIT", "Arpejos em três oitavas", 6, 15, "p.6: 'Arpeggios through Three Octaves'", "Arpejos"),
        ("OP1B3_CROMATICA", "Escala cromática", 16, 16, "p.16: 'Chromatic Scale'", "Cromatismo"),
        ("OP1B3_MUDANCAS", "Exercícios para mudar de posição", 17, 28, "p.17: 'Exercises for Changing Positions'", "Mudanças"),
    ]),
}

# --- problema (texto usado nas sessões) -> competências do grafo CVC ---
PROBLEM_NORMALIZE = {"cordas_duplas": "cordas duplas", "cordas_triplas": "cordas triplas",
                     "independencia": "independência"}
PROBLEM_TO_CVC = {
    "afinação": ["CVC_AFINACAO"],
    "arco": ["CVC_ARCO"],
    "coordenação": ["CVC_COORDENACAO"],
    "musicalidade": ["CVC_MUSICALIDADE"],
    "velocidade": ["CVC_VELOCIDADE"],
    "resistência": [],
    "mudança de posição": ["CVC_MUDANCA_POSICAO"],
    "cordas duplas": ["CVC_CORDAS_DUPLAS"],
    "cordas triplas": ["CVC_CORDAS_DUPLAS"],
    "arpejos": ["CVC_ARPEJOS"],
    "ritmo": [],
    "independência": ["CVC_INDEPENDENCIA"],
}

# problema -> competência do mapa de competências (camada pedagógica visível)
PROBLEM_TO_COMPETENCY = {
    "afinação": ["afinacao"], "arco": ["arco"], "coordenação": ["coordenacao"],
    "musicalidade": ["musicalidade", "fraseado"], "velocidade": ["velocidade"], "resistência": ["resistencia"],
    "mudança de posição": ["mudancas_posicao", "afinacao"], "cordas duplas": ["mao_esquerda"],
    "cordas triplas": ["mao_esquerda"], "arpejos": ["mao_esquerda"], "ritmo": ["ritmo"],
    "independência": ["mao_esquerda"],
}

# Competências do futuro mapa (pedido do utilizador) e ligação ao CVC quando existe.
COMPETENCY_MAP = [
    ("afinacao", "Afinação", ["CVC_AFINACAO"]),
    ("ritmo", "Ritmo", []),
    ("arco", "Arco", ["CVC_ARCO"]),
    ("mao_esquerda", "Mão esquerda", ["CVC_INDEPENDENCIA", "CVC_CORDAS_DUPLAS"]),
    ("mudancas_posicao", "Mudanças de posição", ["CVC_MUDANCA_POSICAO"]),
    ("coordenacao", "Coordenação", ["CVC_COORDENACAO"]),
    ("som", "Som", ["CVC_ARCO"]),
    ("fraseado", "Fraseado", ["CVC_MUSICALIDADE"]),
    ("musicalidade", "Musicalidade", ["CVC_MUSICALIDADE"]),
    ("ouvido_interno", "Ouvido interno", []),
    ("velocidade", "Velocidade", ["CVC_VELOCIDADE"]),
    ("articulacao", "Articulação", ["CVC_ARCO"]),
    ("interpretacao", "Interpretação", ["CVC_MUSICALIDADE"]),
    ("consistencia", "Consistência", []),
    ("autonomia", "Autonomia", []),
    ("resistencia", "Resistência", []),   # usada nas sessões existentes; não está na lista base
]


def migrate(db: dict) -> list[str]:
    log: list[str] = []

    def setv(obj, key, val, where):
        if obj.get(key) != val:
            log.append(f"{where}: {key} {obj.get(key)!r} -> {val!r}")
            obj[key] = val

    # 0. Lições novas (indexação por cabeçalho de página)
    for mid, (label, src, items) in ADD_LESSONS.items():
        info = db["methodLessons"].setdefault(mid, {"label": label, "source": src, "lessons": []})
        have = {l["id"] for l in info["lessons"]}
        for lid, ex, p0, p1, ev, desc in items:
            if lid in have:
                continue
            info["lessons"].append({"id": lid, "exercise": ex, "page": p0, "pdfPage": p0,
                                    "pageEnd": p1 if p1 != p0 else None, "verified": True, "description": desc})
            log.append(f"methodLessons.{mid}: nova lição {lid} (p.{p0}–{p1})")
        for lid, ex, p0, p1, ev, desc in items:
            les = next(l for l in info["lessons"] if l["id"] == lid)
            setv(les, "verification", {"status": "VERIFIED_PDF_PAGE", "method": "OCR do cabeçalho da página",
                                       "date": DATE, "evidence": ev + " (fim = página anterior ao cabeçalho seguinte)"},
                 f"{mid}.{lid}")

    # 1. Lições: páginas e disponibilidade dos ficheiros
    for mid, info in db["methodLessons"].items():
        available = (ROOT / info["source"]).exists()
        setv(info, "fileAvailable", available, f"methodLessons.{mid}")
        if not available:
            setv(info, "fileNote", "PDF não está no repositório (só existe no acervo local do professor); "
                                   "as lições não podem ser abertas no site até o ficheiro ser adicionado.",
                 f"methodLessons.{mid}")
        for les in info["lessons"]:
            fix = VERIFIED_PAGES.get(mid, {}).get(les["id"])
            if fix:
                p0, p1, ev = fix
                setv(les, "page", p0, f"{mid}.{les['id']}")
                setv(les, "pdfPage", p0, f"{mid}.{les['id']}")
                if p1 is not None:
                    setv(les, "pageEnd", p1 if p1 != p0 else None, f"{mid}.{les['id']}")
                setv(les, "verification", {"status": "VERIFIED_PDF_PAGE", "method": "OCR do cabeçalho + inspecção visual",
                                           "date": DATE, "evidence": ev}, f"{mid}.{les['id']}")
            elif not available:
                setv(les, "verification", {"status": "FILE_NOT_IN_REPOSITORY", "date": DATE,
                                           "evidence": "página indicada pelo professor; não verificável sem o PDF"},
                     f"{mid}.{les['id']}")

    lessons = {(mid, l["id"]): l for mid, info in db["methodLessons"].items() for l in info["lessons"]}

    # 2. Concertos e sessões
    for c in db["concerts"]:
        setv(c, "mappingStatus", PENDING, c["id"])
        score = {"localPdf": None, "edition": None, "sourcePage": c.get("source"),
                 "licenseStatus": "VERIFICAR_EDICAO",
                 "note": "Partitura ainda não está no acervo local. O aluno pode carregar a sua edição para a ver no HERMES."}
        if "score" not in c:
            setv(c, "score", score, c["id"])
        for s in c["sessions"]:
            where = f"{c['id']}.{s['id']}"
            probs = [PROBLEM_NORMALIZE.get(p, p) for p in s.get("problems", [])]
            setv(s, "problems", probs, where)
            comps, cvc = [], []
            for p in probs:
                for cid in PROBLEM_TO_COMPETENCY.get(p, []):
                    if cid not in comps:
                        comps.append(cid)
                for cid in PROBLEM_TO_CVC.get(p, []):
                    if cid not in cvc:
                        cvc.append(cid)
            setv(s, "competencies", comps, where)
            setv(s, "cvc", cvc, where)
            sel = s.get("selection")
            if isinstance(sel, dict):
                setv(sel, "mappingStatus", PENDING, where + ".selection")
            excerpt = s.get("excerpt") or {}
            want = {"movement": s.get("title"), "description": s.get("critical"),
                    "measures": excerpt.get("measures"), "edition": excerpt.get("edition"),
                    "page": excerpt.get("page"),
                    "status": excerpt.get("status") if excerpt.get("measures") and excerpt.get("edition") else PENDING,
                    "rule": "Compassos só são registados com a edição da partitura confirmada."}
            setv(s, "excerpt", want, where)
            if "fingering" not in s:
                setv(s, "fingering", {"status": "NAO_GERADO", "engine": "violin_annotator",
                                      "note": "Gerado a pedido sobre a partitura da obra. Proposta automática: "
                                              "não validada até revisão do professor."}, where)
            setv(s, "studyCycle", ["trecho", "problema", "competencia", "dedilhado", "metodo", "exercicio", "retorno"], where)
            for sup in s.get("support", []):
                les = lessons.get((sup.get("method"), sup.get("lessonId")))
                if not les:
                    continue
                for k in ("page", "pdfPage", "pageEnd"):
                    setv(sup, k, les.get(k), where + "." + sup["lessonId"])
                ver = les.get("verification", {})
                if ver.get("status") == "VERIFIED_PDF_PAGE" and "ainda não verificada" in sup.get("evidence", ""):
                    setv(sup, "evidence", f"página verificada no PDF local ({ver['evidence']})", where + "." + sup["lessonId"])

    # 3. Estruturas para o futuro (sem dados inventados)
    setv(db, "competencyMap", [{"id": i, "label": l, "cvc": cv} for i, l, cv in COMPETENCY_MAP], "root")
    setv(db, "studentProfileSchema", {
        "authority": "professor",
        "statuses": ["nao_avaliado", "em_desenvolvimento", "necessita_trabalho", "consolidado"],
        "record": {"competency": "id de competencyMap", "status": "um dos estados", "setBy": "professor",
                   "date": "AAAA-MM-DD", "basedOnEvidence": ["ids de evidência"], "note": "texto do professor"},
        "rule": "O HERMES nunca atribui um estado automaticamente; recolhe evidências para o professor interpretar.",
    }, "root")
    setv(db, "evidenceSchema", {
        "record": {"id": "uuid", "date": "ISO", "concertId": "", "sessionId": "", "step": "um dos studyCycle",
                   "kind": "exercicio_praticado | trecho_retomado | dedilhado_gerado | nota_do_aluno",
                   "source": "aluno | hermes", "note": "texto livre"},
        "rule": "Evidência descreve o que foi feito; não é uma nota nem uma avaliação.",
    }, "root")
    setv(db, "mastersLibrary", "08_DADOS/hermes_biblioteca_mestres_v1.json", "root")
    return log


def main() -> int:
    db = json.loads(DB.read_text(encoding="utf-8"))
    log = migrate(db)
    if "--check" in sys.argv:
        print("\n".join(log) or "sem alterações pendentes")
        return 1 if log else 0
    DB.write_text(json.dumps(db, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(log)} alterações aplicadas")
    for line in log[:400]:
        print(" ", line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
