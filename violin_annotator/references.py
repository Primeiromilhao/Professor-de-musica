"""Biblioteca de referências de dedilhados/arcadas, identificação e alinhamento.

Filosofia: primeiro procurar o que já existe; se existir, estudá-lo; se
existirem várias referências, compará-las (sem contar cópias como fontes
independentes); se não existir, o motor calcula.

Classes de licença (nunca assumir que um PDF da Internet pode ser guardado):
  PUBLIC_DOMAIN     — material que pode ser usado e guardado
  ACADEMIC_DATASET  — dados com licença própria (respeitar os termos)
  PRIVATE_USER      — PDF/edição fornecido pelo próprio utilizador
  METADATA_ONLY     — só metadados/referência; a partitura NÃO é guardada
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .fingering import RefPrior
from .model import STEP_TO_PC

LICENSE_CLASSES = {"PUBLIC_DOMAIN", "ACADEMIC_DATASET", "PRIVATE_USER", "METADATA_ONLY"}
CATEGORIES = {"HISTORICA", "PEDAGOGICA", "PERFORMATIVA", "EMPIRICA", "COMPUTACIONAL"}

# Peso de cada categoria de fonte para cada aspecto da decisão.
# HISTÓRICA serve sobretudo a estrutura/frase — não impõe dedilhado.
CATEGORY_FINGERING_WEIGHT = {
    "pedagogico": {"HISTORICA": 0.2, "PEDAGOGICA": 1.0, "PERFORMATIVA": 0.6, "EMPIRICA": 0.5, "COMPUTACIONAL": 0.3},
    "tecnico": {"HISTORICA": 0.2, "PEDAGOGICA": 0.8, "PERFORMATIVA": 0.9, "EMPIRICA": 0.6, "COMPUTACIONAL": 0.3},
    "cantabile": {"HISTORICA": 0.2, "PEDAGOGICA": 0.6, "PERFORMATIVA": 1.0, "EMPIRICA": 0.5, "COMPUTACIONAL": 0.3},
    "concerto": {"HISTORICA": 0.2, "PEDAGOGICA": 0.5, "PERFORMATIVA": 1.0, "EMPIRICA": 0.5, "COMPUTACIONAL": 0.3},
    "confortavel": {"HISTORICA": 0.2, "PEDAGOGICA": 1.0, "PERFORMATIVA": 0.5, "EMPIRICA": 0.5, "COMPUTACIONAL": 0.3},
    "barroco": {"HISTORICA": 0.5, "PEDAGOGICA": 0.9, "PERFORMATIVA": 1.0, "EMPIRICA": 0.5, "COMPUTACIONAL": 0.3},
    "classico": {"HISTORICA": 0.5, "PEDAGOGICA": 0.9, "PERFORMATIVA": 1.0, "EMPIRICA": 0.5, "COMPUTACIONAL": 0.3},
    "romantico": {"HISTORICA": 0.4, "PEDAGOGICA": 0.8, "PERFORMATIVA": 1.0, "EMPIRICA": 0.5, "COMPUTACIONAL": 0.3},
}

DEFAULT_LIBRARY = Path(__file__).resolve().parent.parent / "reference_library"


@dataclass
class RefNote:
    index: int
    midi: int
    duration: float
    measure: int
    finger: Optional[int] = None
    string: Optional[int] = None
    position: Optional[int] = None
    bow: Optional[str] = None          # "down" | "up"
    slur_start: bool = False
    slur_end: bool = False


@dataclass
class Reference:
    meta: dict
    notes: list[RefNote]
    path: Path

    @property
    def id(self) -> str:
        return self.meta["id"]

    @property
    def category(self) -> str:
        return self.meta.get("category", "PEDAGOGICA")

    @property
    def license_class(self) -> str:
        return self.meta.get("license_class", "METADATA_ONLY")

    def lineage_root(self, by_id: dict[str, "Reference"]) -> str:
        """Edições derivadas (cópias/revisões) colapsam na sua origem."""
        seen = set()
        cur = self
        while cur.meta.get("derived_from") and cur.meta["derived_from"] in by_id and cur.id not in seen:
            seen.add(cur.id)
            cur = by_id[cur.meta["derived_from"]]
        return cur.id


# ---------------------------------------------------------------------------
# Leitura da biblioteca
# ---------------------------------------------------------------------------

_NOTE_RE = re.compile(r"^([A-G])(#{1,2}|b{1,2})?(-?\d)$")


def parse_pitch(tok: str) -> int:
    m = _NOTE_RE.match(tok)
    if not m:
        raise ValueError(f"altura inválida: {tok}")
    step, acc, octv = m.groups()
    alter = 0 if not acc else (len(acc) if acc[0] == "#" else -len(acc))
    return 12 * (int(octv) + 1) + STEP_TO_PC[step] + alter


def parse_transcription(text: str) -> tuple[dict, list[RefNote]]:
    """Formato simples e verificável: ``NOTA:dur[:fD][:sS][:pP][:down|up][:(|)]`` e ``|`` para barras."""
    header: dict = {}
    notes: list[RefNote] = []
    measure = 0
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        first = line.split()[0]
        if first in ("key", "time", "tempo"):
            header[first] = line.split(None, 1)[1]
            continue
        for tok in line.split():
            if tok == "|":
                measure += 1
                continue
            parts = tok.split(":")
            if parts[0] == "R":
                continue
            rn = RefNote(index=len(notes), midi=parse_pitch(parts[0]), duration=float(parts[1]), measure=measure)
            for p in parts[2:]:
                if p.startswith("f"):
                    rn.finger = int(p[1:])
                elif p.startswith("s"):
                    rn.string = "GDAE".index(p[1:]) if p[1:] in "GDAE" else int(p[1:])
                elif p.startswith("p"):
                    rn.position = int(p[1:])
                elif p in ("down", "up"):
                    rn.bow = p
                elif p == "(":
                    rn.slur_start = True
                elif p == ")":
                    rn.slur_end = True
            notes.append(rn)
    return header, notes


def load_library(root: Path | str = DEFAULT_LIBRARY) -> list[Reference]:
    refs: list[Reference] = []
    root = Path(root)
    if not root.exists():
        return refs
    for meta_path in sorted(root.glob("*/meta.json")):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("license_class") not in LICENSE_CLASSES:
            continue
        notes: list[RefNote] = []
        tr = meta.get("transcription")
        if tr and (meta_path.parent / tr).exists() and meta["license_class"] != "METADATA_ONLY":
            _, notes = parse_transcription((meta_path.parent / tr).read_text(encoding="utf-8"))
        refs.append(Reference(meta=meta, notes=notes, path=meta_path.parent))
    return refs


def write_canonical_musicxml(ref_notes: list[RefNote], header: dict, out_path: Path, title: str = "") -> None:
    """Grelha canónica em MusicXML (com dedilhados, cordas e arcadas como marcas técnicas)."""
    from music21 import articulations, bar, clef, key, meter, metadata, note, spanner, stream, tempo  # noqa

    part = stream.Part()
    part.append(clef.TrebleClef())
    part.append(key.KeySignature(int(header.get("key", 0))))
    part.append(meter.TimeSignature(header.get("time", "4/4")))
    if header.get("tempo"):
        part.append(tempo.TempoText(header["tempo"]))
    slur_open = None
    for rn in ref_notes:
        n = note.Note(rn.midi, quarterLength=rn.duration)
        if rn.finger is not None:
            n.articulations.append(articulations.Fingering(rn.finger))
        if rn.string is not None:
            n.articulations.append(articulations.StringIndication(4 - rn.string))
        if rn.bow == "down":
            n.articulations.append(articulations.DownBow())
        elif rn.bow == "up":
            n.articulations.append(articulations.UpBow())
        part.append(n)
        if rn.slur_start:
            slur_open = [n]
        elif slur_open is not None:
            slur_open.append(n)
            if rn.slur_end:
                part.insert(0, spanner.Slur(slur_open))
                slur_open = None
    sc = stream.Score()
    sc.metadata = metadata.Metadata(title=title)
    sc.insert(0, part.makeMeasures())
    sc.write("musicxml", fp=str(out_path))


# ---------------------------------------------------------------------------
# Identificação
# ---------------------------------------------------------------------------

def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9. ]+", " ", s)


def text_score(text: str, ref: Reference) -> float:
    t = _norm(text)
    if not t.strip():
        return 0.0
    score = 0.0
    comp = _norm(ref.meta.get("composer", ""))
    if comp and comp.split()[-1] in t:
        score += 0.5
    hits = sum(1 for a in ref.meta.get("aliases", []) if _norm(a).strip() and _norm(a).strip() in t)
    score += min(0.5, 0.2 * hits)
    return score


@dataclass
class Alignment:
    ref: Reference
    score: float                 # pontuação normalizada 0..1
    pairs: list[tuple[int, int]]  # (índice na sequência extraída, índice na referência)
    exact_pitch_ratio: float
    text_score: float = 0.0

    @property
    def coverage(self) -> int:
        return len(self.pairs)


def smith_waterman(a: list[int], b: list[int], match: float = 2.0, mismatch: float = -1.0,
                   gap: float = -1.5) -> tuple[float, list[tuple[int, int]]]:
    """Alinhamento local de sequências de notas (Smith-Waterman).

    Compara intervalos (invariante à transposição) e premeia alturas iguais.
    Devolve pares (i, j) de índices de NOTAS alinhadas.
    """
    ia = [a[i + 1] - a[i] for i in range(len(a) - 1)]
    ib = [b[i + 1] - b[i] for i in range(len(b) - 1)]
    n, m = len(ia), len(ib)
    if n == 0 or m == 0:
        return 0.0, []
    H = [[0.0] * (m + 1) for _ in range(n + 1)]
    T = [[0] * (m + 1) for _ in range(n + 1)]  # 0 stop, 1 diag, 2 up, 3 left
    best, bi, bj = 0.0, 0, 0
    for i in range(1, n + 1):
        hi, hp, ti = H[i], H[i - 1], T[i]
        x = ia[i - 1]
        for j in range(1, m + 1):
            s = match if x == ib[j - 1] else mismatch
            if s > 0 and a[i - 1] == b[j - 1]:
                s += 0.5
            d = hp[j - 1] + s
            u = hp[j] + gap
            l_ = hi[j - 1] + gap
            v = max(0.0, d, u, l_)
            hi[j] = v
            ti[j] = 0 if v == 0 else (1 if v == d else (2 if v == u else 3))
            if v > best:
                best, bi, bj = v, i, j
    pairs_iv = []
    i, j = bi, bj
    while i > 0 and j > 0 and T[i][j] != 0:
        t = T[i][j]
        if t == 1:
            pairs_iv.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif t == 2:
            i -= 1
        else:
            j -= 1
    pairs_iv.reverse()
    # pares de intervalos -> pares de notas (início e fim de cada intervalo)
    note_pairs: dict[int, int] = {}
    for x, y in pairs_iv:
        note_pairs.setdefault(x, y)
        note_pairs.setdefault(x + 1, y + 1)
    return best, sorted(note_pairs.items())


def identify(seq: list[int], text: str, library: list[Reference], min_notes: int = 8) -> list[Alignment]:
    """Ordena as referências pela evidência (melodia + texto). Só devolve candidatos plausíveis."""
    out: list[Alignment] = []
    for ref in library:
        ts = text_score(text, ref)
        if not ref.notes:
            continue
        rseq = [r.midi for r in ref.notes]
        raw, pairs = smith_waterman(seq, rseq)
        if len(pairs) < min_notes:
            continue
        norm = raw / (2.5 * (len(pairs) - 1)) if len(pairs) > 1 else 0.0
        exact = sum(1 for i, j in pairs if seq[i] == rseq[j]) / len(pairs)
        al = Alignment(ref=ref, score=min(1.0, norm), pairs=pairs, exact_pitch_ratio=exact, text_score=ts)
        if al.score >= 0.55 and exact >= 0.6:
            out.append(al)
    out.sort(key=lambda a: (a.score + 0.2 * a.text_score) * min(1.0, a.coverage / 32), reverse=True)
    return out


# ---------------------------------------------------------------------------
# Comparação entre referências -> hipótese forte por nota
# ---------------------------------------------------------------------------

@dataclass
class ConsensusReport:
    sources: list[dict] = field(default_factory=list)
    independent_lineages: int = 0
    notes_with_reference: int = 0
    conflicts: list[dict] = field(default_factory=list)


def build_priors(alignments: list[Alignment], seq_note_ids: list[int], seq_midis: list[int], profile: str,
                 library: list[Reference]) -> tuple[dict[int, RefPrior], ConsensusReport]:
    """Combina várias referências alinhadas numa hipótese por nota.

    * Cópias/derivações (``derived_from``) contam como UMA linhagem.
    * Cada linhagem pesa segundo a categoria e o perfil escolhido.
    * Só se transfere informação para notas cuja altura coincide com a referência.
    """
    by_id = {r.id: r for r in library}
    weights = CATEGORY_FINGERING_WEIGHT[profile]
    report = ConsensusReport()
    # votos[note_id][lineage] = (finger, string, weight, ref_id)
    votes: dict[int, dict[str, list[tuple[Optional[int], Optional[int], float, str]]]] = {}
    lineages = set()
    for al in alignments:
        ref = al.ref
        root = ref.lineage_root(by_id)
        lineages.add(root)
        w = weights.get(ref.category, 0.3) * al.score
        report.sources.append({"id": ref.id, "category": ref.category, "license": ref.license_class,
                               "lineage": root, "alignment_score": round(al.score, 3),
                               "aligned_notes": al.coverage, "exact_pitch_ratio": round(al.exact_pitch_ratio, 3),
                               "edition": ref.meta.get("source", {}).get("edition", "")})
        for i, j in al.pairs:
            rn = ref.notes[j]
            if seq_midis[i] != rn.midi:
                continue
            if rn.finger is None and rn.string is None:
                continue
            votes.setdefault(seq_note_ids[i], {}).setdefault(root, []).append((rn.finger, rn.string, w, ref.id))
    report.independent_lineages = len(lineages)
    priors: dict[int, RefPrior] = {}
    for nid, by_lin in votes.items():
        # dentro de uma linhagem, a edição de maior peso representa-a
        reps = [max(v, key=lambda t: t[2]) for v in by_lin.values()]
        tally: dict[tuple, float] = {}
        for f, s, w, _ in reps:
            tally[(f, s)] = tally.get((f, s), 0.0) + w
        total = sum(tally.values())
        (f, s), wbest = max(tally.items(), key=lambda kv: kv[1])
        if len(tally) > 1:
            report.conflicts.append({"note_id": nid, "options": {f"{k[0]}/{k[1]}": round(v, 2) for k, v in tally.items()}})
        priors[nid] = RefPrior(finger=f, string=s, strength=min(1.0, wbest / max(total, 1e-9) * min(1.0, wbest + 0.2)),
                               source=",".join(sorted({r[3] for r in reps})))
    report.notes_with_reference = len(priors)
    return priors, report


def printed_fingering_priors(notes, strength: float = 0.9) -> dict[int, RefPrior]:
    """Dedilhados já impressos no PDF do utilizador = referência PRIVATE_USER da própria edição."""
    out = {}
    for n in notes:
        if n.printed_finger is not None:
            out[n.id] = RefPrior(finger=n.printed_finger, strength=strength * max(0.3, n.printed_finger_conf),
                                 source="PRIVATE_USER:dedilhado_impresso")
    return out
