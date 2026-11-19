"""Gera 08_DADOS/hermes_biblioteca_mestres_v1.json a partir dos dados existentes.

Estrutura: PROBLEMA -> MESTRE -> MÉTODO -> EXERCÍCIO -> APLICAÇÃO.
Nada é inventado: exercícios só aparecem se existirem como lição na base; as
aplicações são as sessões de concerto que já citam essa lição; mestres sem
material curado ficam ``PENDENTE_CURADORIA``.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRAIN = json.loads((ROOT / "08_DADOS/hermes_training_database_v2.json").read_text(encoding="utf-8"))
CVC = json.loads((ROOT / "08_DADOS/hermes_cvc_graph_v1.json").read_text(encoding="utf-8"))
TEACHERS = json.loads((ROOT / "04_VIDEOS_REFERENCIA/hermes_teacher_registry_v1.json").read_text(encoding="utf-8"))
OUT = ROOT / "08_DADOS/hermes_biblioteca_mestres_v1.json"

# Autores de métodos: estado do material no acervo (verificado no repositório).
METHOD_AUTHORS = [
    {"id": "SEVCIK", "name": "Otakar Ševčík", "role": "primeira rota de apoio técnico",
     "methods": ["SEVCIK_OP1_B1", "SEVCIK_OP1_B2", "SEVCIK_OP1_B3", "SEVCIK_OP1_B4", "SEVCIK_OP2_P1", "SEVCIK_OP2_P2"]},
    {"id": "WOHLFAHRT", "name": "Franz Wohlfahrt", "role": "estudos complementares (iniciação)", "methods": ["WOHLFAHRT_OP45_B1"]},
    {"id": "KAYSER", "name": "Heinrich Ernst Kayser", "role": "estudos complementares", "methods": ["KAYSER_OP20"]},
    {"id": "KREUTZER", "name": "Rodolphe Kreutzer", "role": "estudos complementares", "methods": ["KREUTZER_42"]},
    {"id": "MAZAS", "name": "Jacques Féréol Mazas", "role": "estudos complementares", "methods": ["MAZAS_OP36"]},
    {"id": "FIORILLO", "name": "Federigo Fiorillo", "role": "estudos complementares", "methods": ["FIORILLO_36"]},
    {"id": "DONT", "name": "Jakob Dont", "role": "estudos complementares", "methods": ["DONT_OP35"]},
    {"id": "FLESCH", "name": "Carl Flesch", "role": "escalas", "methods": ["FLESCH_SCALE"]},
    {"id": "GALAMIAN", "name": "Ivan Galamian", "role": "pedagogia (referência bibliográfica)", "methods": [],
     "licenseNote": "obra protegida por direitos de autor: apenas metadados"},
]


def method_labels() -> dict[str, dict]:
    out = {}
    for lvl in TRAIN["levels"]:
        for m in lvl["methods"]:
            out.setdefault(m["id"], {"label": m.get("label", m["id"]), "levels": []})["levels"].append(lvl["id"])
    return out


def main() -> None:
    labels = method_labels()
    files = TRAIN.get("methodFiles", {})
    lessons = TRAIN.get("methodLessons", {})
    # lição -> sessões que a citam
    applications: dict[tuple[str, str], list[dict]] = {}
    for c in TRAIN["concerts"]:
        for s in c["sessions"]:
            for sup in s.get("support", []):
                if sup.get("lessonId"):
                    applications.setdefault((sup["method"], sup["lessonId"]), []).append(
                        {"concertId": c["id"], "sessionId": s["id"], "concert": c["title"], "session": s["title"],
                         "priority": sup.get("priority"), "competencies": s.get("competencies", [])})
    methods = []
    for a in METHOD_AUTHORS:
        for mid in a["methods"]:
            f = files.get(mid, {}).get("file") or lessons.get(mid, {}).get("source")
            available = bool(f) and (ROOT / f).exists()
            ex = []
            for les in lessons.get(mid, {}).get("lessons", []):
                ex.append({"lessonId": les["id"], "exercise": les["exercise"], "pdfPage": les.get("pdfPage"),
                           "pageEnd": les.get("pageEnd"), "verification": les.get("verification", {}).get("status"),
                           "applications": applications.get((mid, les["id"]), [])})
            methods.append({"id": mid, "author": a["id"], "label": labels.get(mid, {}).get("label", mid),
                            "levels": labels.get(mid, {}).get("levels", []), "localPdf": f if available else None,
                            "status": "PDF_LOCAL" if available else "SEM_PDF_LOCAL", "exercises": ex})
    masters = [{"id": a["id"], "name": a["name"], "type": "autor_de_metodo", "role": a["role"],
                "methods": a["methods"], **({"licenseNote": a["licenseNote"]} if "licenseNote" in a else {})}
               for a in METHOD_AUTHORS]
    for t in TEACHERS["teachers"]:
        if t.get("status") == "removido_da_prioridade":
            continue
        masters.append({"id": "PROF_" + t["name"].upper().replace(" ", "_").replace("Á", "A").replace("É", "E"),
                        "name": t["name"], "type": "professor_referencia", "priority": t.get("priority"),
                        "registryNote": t.get("notes"), "status": "PENDENTE_CURADORIA",
                        "materials": [], "rule": "Só entram vídeos/textos verificados (idioma, lição, acesso gratuito)."})
    problems = []
    for p in CVC["problems"]:
        comps = p.get("competencies", [])
        problems.append({"id": p["id"], "label": p["label"], "cvc": comps,
                         "curatedRoutes": [],
                         "observedInSessions": [{"method": m["id"], "exercises": [e["lessonId"] for e in m["exercises"]
                                                                     if any(set(comps) & set(_cvc_of(ap))
                                                                            for ap in e["applications"])]}
                                    for m in methods if m["exercises"]]})
    for p in problems:
        p["observedInSessions"] = [r for r in p["observedInSessions"] if r["exercises"]]
        p["observedBasis"] = ("co-ocorrência: exercícios citados em sessões cujas competências coincidem com este "
                              "problema. NÃO é uma rota validada; as rotas curadas pelo professor vão em curatedRoutes.")
    lib = {"schemaVersion": "1.0", "principle": "PROBLEMA → MESTRE → MÉTODO → EXERCÍCIO → APLICAÇÃO. "
                                               "Não é uma pasta de PDFs: cada exercício aponta para a página verificada e para as sessões onde se aplica.",
           "generatedBy": "tools/build_masters_library.py", "problems": problems, "masters": masters, "methods": methods}
    OUT.write_text(json.dumps(lib, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(problems)} problemas, {len(masters)} mestres, {len(methods)} métodos -> {OUT.relative_to(ROOT)}")


_SESSION_CVC = {(c["id"], s["id"]): s.get("cvc", []) for c in TRAIN["concerts"] for s in c["sessions"]}


def _cvc_of(app: dict) -> list[str]:
    return _SESSION_CVC.get((app["concertId"], app["sessionId"]), [])


if __name__ == "__main__":
    main()
