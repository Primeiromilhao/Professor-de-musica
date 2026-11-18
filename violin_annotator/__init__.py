"""Assistente automático de dedilhados e arcadas para violino.

Produto: o utilizador entrega o PDF de uma partitura de violino e recebe o
mesmo PDF anotado com dedilhados, cordas, posições/mudanças e arcadas.

    python -m violin_annotator partitura.pdf -o saida --perfil pedagogico
"""
from .pipeline import run  # noqa: F401
