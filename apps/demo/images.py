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


def pcb(d: ImageDraw.ImageDraw, size: tuple[int, int]) -> None:
    """Routage d'une carte vu dans le logiciel de CAO : pistes, pastilles, contour."""
    w, h = size
    d.rectangle((0, 0, w, h), fill=(20, 20, 30))
    d.rectangle((250, 200, w - 250, h - 200), outline=(230, 230, 60), width=6)
    pads = [(400 + 120 * i, 350) for i in range(8)] + [(400 + 120 * i, h - 350) for i in range(8)]
    for i, (x, y) in enumerate(pads[:8]):
        tx, ty = pads[8 + (i * 3) % 8]
        color = (200, 40, 40) if i % 2 else (40, 90, 220)
        d.line([(x, y), (x, (y + ty) / 2), (tx, (y + ty) / 2), (tx, ty)], fill=color, width=12)
    for x, y in pads:
        d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=(210, 170, 60))
    d.rectangle((700, 500, 900, 700), outline=(240, 240, 240), width=4)


def chart(d: ImageDraw.ImageDraw, size: tuple[int, int]) -> None:
    """Courbe de température sur 24 h, avec axes et seuil."""
    w, h = size
    d.rectangle((0, 0, w, h), fill="white")
    d.line([(150, 100), (150, h - 150), (w - 100, h - 150)], fill="black", width=4)
    for i in range(7):
        y = h - 150 - i * 140
        d.line([(140, y), (w - 100, y)], fill=(225, 225, 225), width=2)
        d.text((60, y - 15), f"{15 + 2 * i} °C", fill="black", font_size=26)
    points = [(150 + x, h - 450 - 220 * math.sin(x / 220) - 30 * math.sin(x / 23)) for x in range(0, w - 260, 6)]
    d.line(points, fill=(220, 60, 30), width=5)
    d.line([(150, 330), (w - 100, 330)], fill=(40, 120, 220), width=3)
    d.text((w - 420, 280), "seuil d'alerte 26 °C", fill=(40, 120, 220), font_size=28)


def whiteboard(d: ImageDraw.ImageDraw, size: tuple[int, int]) -> None:
    """Tableau blanc d'une séance : un calcul et un petit schéma."""
    w, h = size
    d.rectangle((60, 60, w - 60, h - 60), fill=(250, 250, 250), outline=(160, 160, 160), width=10)
    lines = [
        "P = (Ve - Vs) x I = (9 - 5) x 0,5 = 2 W",
        "Rth j-a = (Tj max - Ta) / P - Rth j-c",
        "      = (125 - 40) / 2 - 5 = 37,5 °C/W",
        "=> dissipateur < 37 °C/W",
    ]
    for i, line in enumerate(lines):
        d.text((160, 200 + 130 * i), line, fill=(30, 60, 160), font_size=56)
    d.rectangle((1150, 800, 1350, 950), outline=(200, 40, 40), width=6)
    d.line([(1050, 875), (1150, 875)], fill=(200, 40, 40), width=6)
    d.line([(1350, 875), (1450, 875)], fill=(200, 40, 40), width=6)


def firmware(d: ImageDraw.ImageDraw, size: tuple[int, int]) -> None:
    """Carte à microcontrôleur reliée à la sonde de programmation, LED allumée."""
    w, h = size
    d.rectangle((0, 0, w, h), fill=(200, 205, 210))
    d.rectangle((300, 300, 1100, 900), fill=(20, 80, 150), outline=(10, 40, 80), width=8)
    d.rectangle((600, 500, 800, 700), fill=(25, 25, 25))
    for i in range(10):
        d.line([(600 + 20 * i, 490), (600 + 20 * i, 470)], fill=(200, 200, 200), width=6)
    d.ellipse((950, 380, 1010, 440), fill=(60, 255, 90))
    d.rectangle((1250, 450, 1500, 650), fill=(40, 40, 40))
    for i in range(6):
        d.line([(1100, 480 + 25 * i), (1250, 500 + 25 * i)], fill=(240, 120 + 20 * i, 40), width=6)


def pdf(lines: list[str], diagram: str | None = "Alimentation 5 V") -> bytes:
    """Une page A4 : un titre, quelques lignes et, si demandé, un schéma-bloc."""
    image = Image.new("RGB", (1240, 1754), "white")
    d = ImageDraw.Draw(image)
    y = 120
    for i, line in enumerate(lines):
        d.text((120, y), line, fill="black", font_size=44 if i == 0 else 30)
        y += 80 if i == 0 else 50
    if diagram:
        d.rectangle((420, 900, 820, 1100), outline="black", width=4)
        d.text((450, 980), diagram, fill="black", font_size=34)
        for x0, label in [(150, "Entrée"), (1000, "Sortie")]:
            d.ellipse((x0 - 60, 940, x0 + 60, 1060), outline="black", width=3)
            d.text((x0 - 50, 1080), label, fill="black", font_size=26)
        d.line([(210, 1000), (420, 1000)], fill="black", width=3)
        d.line([(820, 1000), (940, 1000)], fill="black", width=3)
    buffer = io.BytesIO()
    image.save(buffer, "PDF", resolution=150)
    return buffer.getvalue()
