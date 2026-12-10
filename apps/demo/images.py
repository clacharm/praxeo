"""Pièces jointes factices de la démonstration : photos de TP et PDF dessinés à la volée."""

from __future__ import annotations

import io
import math
from collections.abc import Callable

from PIL import Image, ImageDraw

Drawing = Callable[[ImageDraw.ImageDraw, tuple[int, int]], None]


def jpeg(draw: Drawing, size: tuple[int, int] = (1600, 1200)) -> bytes:
    image = Image.new("RGB", size, (235, 238, 240))
    draw(ImageDraw.Draw(image), size)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=85)
    return buffer.getvalue()


def breadboard(d: ImageDraw.ImageDraw, size: tuple[int, int]) -> None:
    """Plaque d'essai vue de dessus : régulateur, condensateur, LED et fils."""
    w, h = size
    d.rectangle((150, 250, w - 150, h - 250), fill=(250, 250, 245), outline=(120, 120, 120), width=6)
    for x in range(200, w - 200, 40):
        for y in range(320, h - 320, 40):
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(90, 90, 90))
    d.rectangle((420, 480, 620, 620), fill=(30, 30, 30))
    d.rectangle((800, 430, 860, 680), fill=(20, 60, 160))
    d.ellipse((1000, 500, 1060, 560), fill=(220, 30, 30))
    wires = [
        ((200, 0, 0), [(250, 400), (420, 520)]),
        ((0, 0, 0), [(250, 800), (520, 620)]),
        ((0, 140, 0), [(620, 550), (800, 550)]),
        ((230, 160, 0), [(860, 550), (1000, 530)]),
    ]
    for color, points in wires:
        d.line(points, fill=color, width=10)


def oscilloscope(d: ImageDraw.ImageDraw, size: tuple[int, int]) -> None:
    """Écran d'oscilloscope : une sinusoïde et une ondulation."""
    w, h = size
    d.rectangle((0, 0, w, h), fill=(15, 20, 25))
    for x in range(0, w, 160):
        d.line([(x, 0), (x, h)], fill=(50, 60, 70), width=2)
    for y in range(0, h, 150):
        d.line([(0, y), (w, y)], fill=(50, 60, 70), width=2)
    d.line([(x, h / 2 - 300 * math.sin(x / 120)) for x in range(0, w, 4)], fill=(250, 220, 30), width=6)
    d.line([(x, h / 2 + 200 - 40 * math.sin(x / 15)) for x in range(0, w, 4)], fill=(40, 200, 250), width=4)


def solder(d: ImageDraw.ImageDraw, size: tuple[int, int]) -> None:
    """Carte imprimée verte avec des soudures."""
    w, h = size
    d.rectangle((200, 200, w - 200, h - 200), fill=(30, 110, 60), outline=(20, 70, 40), width=8)
    for i, x in enumerate(range(300, w - 300, 90)):
        y = 400 + (i % 3) * 180
        d.line([(x, y), (x, y + 300)], fill=(200, 170, 80), width=12)
        d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=(200, 200, 205))


def pdf(lines: list[str]) -> bytes:
    """Une page A4 : un titre, quelques lignes et un schéma-bloc."""
    image = Image.new("RGB", (1240, 1754), "white")
    d = ImageDraw.Draw(image)
    y = 120
    for i, line in enumerate(lines):
        d.text((120, y), line, fill="black", font_size=44 if i == 0 else 30)
        y += 80 if i == 0 else 50
    d.rectangle((420, 900, 820, 1100), outline="black", width=4)
    d.text((470, 980), "Alimentation 5 V", fill="black", font_size=34)
    for x0, label in [(150, "Secteur 230 V"), (1000, "Carte TP")]:
        d.ellipse((x0 - 60, 940, x0 + 60, 1060), outline="black", width=3)
        d.text((x0 - 90, 1080), label, fill="black", font_size=26)
    d.line([(210, 1000), (420, 1000)], fill="black", width=3)
    d.line([(820, 1000), (940, 1000)], fill="black", width=3)
    buffer = io.BytesIO()
    image.save(buffer, "PDF", resolution=150)
    return buffer.getvalue()
