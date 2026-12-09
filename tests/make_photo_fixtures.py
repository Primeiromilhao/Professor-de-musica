"""Gera fotografias sintéticas (reprodutíveis) de uma página para testar o fluxo por foto.

    python tests/make_photo_fixtures.py
"""
from pathlib import Path

import cv2
import numpy as np
import pymupdf

FIX = Path(__file__).resolve().parent / "fixtures"


def page_gray(dpi=300):
    d = pymupdf.open(str(FIX / "wohlfahrt_no1_other_edition.pdf"))
    pix = d[0].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).astype(np.float32)


def shade_noise(img, seed):
    h, w = img.shape
    yy, xx = np.mgrid[0:h, 0:w]
    shade = 0.6 + 0.4 * (xx / w) * (0.75 + 0.25 * yy / h)
    out = img * shade + np.random.default_rng(seed).normal(0, 6, img.shape)
    return cv2.GaussianBlur(np.clip(out, 0, 255).astype(np.uint8), (3, 3), 0.8)


def perspective_photo():
    g = page_gray()
    h, w = g.shape
    H, W = int(h * 1.25), int(w * 1.3)
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[W * 0.12, H * 0.08], [W * 0.86, H * 0.12], [W * 0.95, H * 0.93], [W * 0.05, H * 0.9]])
    m = cv2.getPerspectiveTransform(src, dst)
    canvas = cv2.warpPerspective(g * 0.94 + 10, m, (W, H), borderValue=70)
    img = shade_noise(canvas, 3)
    cv2.imwrite(str(FIX / "foto_perspectiva.jpg"), cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])


def rotated_png():
    g = page_gray(dpi=250)
    img = shade_noise(g * 0.95 + 6, 5)
    img = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)   # foto "deitada", sem EXIF
    cv2.imwrite(str(FIX / "foto_rodada_90.png"), img)


if __name__ == "__main__":
    perspective_photo()
    rotated_png()
    print("ok")
