"""Estruturas de dados internas do assistente de dedilhados.

Tudo o que o OMR extrai, o que as referências fornecem e o que o motor
decide passa por estas classes. Cada elemento crítico tem um nível de
confiança para que o sistema nunca confie cegamente no OMR.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional

STEP_TO_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
STEPS = ["C", "D", "E", "F", "G", "A", "B"]

# Abaixo deste valor um elemento é marcado para revisão.
REVIEW_THRESHOLD = 0.6


def diatonic_to_pitch(diatonic: int, alter: int) -> tuple[str, int, int]:
    """diatonic = índice diatónico absoluto (C4 = 28). Devolve (step, octave, midi)."""
    octave, idx = divmod(diatonic, 7)
    step = STEPS[idx]
    midi = 12 * (octave + 1) + STEP_TO_PC[step] + alter
    return step, octave, midi


def pitch_name(step: str, octave: int, alter: int) -> str:
    acc = {-2: "bb", -1: "b", 0: "", 1: "#", 2: "##"}[alter]
    return f"{step}{acc}{octave}"


@dataclass
class BBox:
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2


@dataclass
class Staff:
    page: int
    index: int              # índice global do pentagrama no documento
    lines_y: list[float]    # 5 linhas, de cima para baixo (px da imagem)
    x0: float
    x1: float
    spacing: float
    scale: float            # px de imagem por ponto PDF

    @property
    def top(self) -> float:
        return self.lines_y[0]

    @property
    def bottom(self) -> float:
        return self.lines_y[4]


@dataclass
class Note:
    id: int
    page: int
    staff: int
    measure: int
    x: float                 # centro da cabeça (px de imagem)
    y: float
    head_w: float
    head_h: float
    step: str
    octave: int
    alter: int
    midi: int
    duration: float          # em semínimas (1.0 = semínima)
    onset: float = 0.0       # em semínimas desde o início
    stem_dir: int = 0        # +1 haste para cima, -1 para baixo, 0 sem haste
    slur_start: bool = False
    slur_end: bool = False
    slur_id: Optional[int] = None
    tie_to_next: bool = False
    chord_id: Optional[int] = None
    printed_finger: Optional[int] = None    # dedilhado já impresso na partitura
    printed_finger_conf: float = 0.0
    confidence: float = 1.0
    confidence_notes: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        return pitch_name(self.step, self.octave, self.alter)

    def needs_review(self) -> bool:
        return self.confidence < REVIEW_THRESHOLD

    def to_dict(self) -> dict:
        d = asdict(self)
        d["name"] = self.name
        return d


@dataclass
class Barline:
    page: int
    staff: int
    x: float


@dataclass
class Slur:
    id: int
    page: int
    staff: int
    bbox: BBox
    above: bool
    confidence: float


@dataclass
class ExtractedScore:
    """Resultado da leitura do PDF (antes da identificação)."""
    source_pdf: str
    page_sizes: list[tuple[float, float]]
    staves: list[Staff]
    notes: list[Note]
    barlines: list[Barline]
    slurs: list[Slur]
    key_fifths: int = 0
    key_confidence: float = 1.0
    text: str = ""
    warnings: list[str] = field(default_factory=list)

    def pitch_sequence(self) -> list[int]:
        return [n.midi for n in self.notes]


@dataclass
class HandState:
    """S_L(i) = (corda, posição, dedo, extensão)."""
    string: int          # 0=G(IV) 1=D(III) 2=A(II) 3=E(I)
    finger: int          # 0 = corda solta, 1..4
    base: int            # semitom (acima da corda solta) onde está o 1.º dedo
    extension: int = 0   # semitons de extensão relativamente à mão natural

    def key(self) -> tuple:
        return (self.string, self.finger, self.base)


@dataclass
class BowStroke:
    """S_R para um golpe: (direcção, x_ini, x_fin, ...)."""
    notes: list[int]       # ids das notas
    direction: str         # "down" | "up"
    x_start: float         # 0 = talão, 1 = ponta
    x_end: float
    length: float          # fracção do arco
    retake: bool = False   # retomada do arco antes deste golpe
    split_from_slur: bool = False
    reason: str = ""
