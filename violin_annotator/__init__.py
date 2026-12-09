"""Assistente automático de dedilhados e arcadas para violino.

Produto: o utilizador entrega o PDF de uma partitura de violino e recebe o
mesmo PDF anotado com dedilhados, cordas, posições/mudanças e arcadas.

    python -m violin_annotator partitura.pdf -o saida --perfil pedagogico
"""
import os

# limite de píxeis por imagem descodificada pelo OpenCV (antes de qualquer import de cv2)
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(60_000_000))

from .pipeline import run  # noqa: E402,F401
