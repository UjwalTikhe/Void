"""Render the dataset metric marks to a contact sheet PNG for visual review.

Reads the geometry straight out of the app source so what is drawn here is what
ships. Usage:
    python tools/check_dataset_marks.py [out.png]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication

SOURCE = Path(__file__).resolve().parents[1] / "src" / "components" / "ui" / "icons" / "datasetMarks.tsx"
BLOCK = re.compile(r"^  (\w+): \{\n(.*?)\n  \},?$", re.MULTILINE | re.DOTALL)
PATHS = re.compile(r"paths: \[(.*?)\]", re.DOTALL)
STRINGS = re.compile(r"'([^']*)'")
DOTS = re.compile(r"\[([-\d.]+),\s*([-\d.]+),\s*([-\d.]+)\]")

TILE = 108
ICON = 56
LABEL_H = 26
PAGE_BG = "#020617"  # slate-950, the app page
CARD_BG = "#0f172a"  # slate-900, drawn at 50% like the Card class
# the marks ship monochrome: white glyph on a neutral slate chip
MARK_FG = "#ffffff"
MARK_CHIP = "#64748b"
VALUES = {
    "rows": "300",
    "columns": "8",
    "numeric": "2",
    "categorical": "4",
    "datetime": "1",
    "missing": "0.0%",
    "duplicates": "0.0%",
    "memory": "37.71 KB",
}


def parse_marks() -> dict[str, dict[str, list]]:
    text = SOURCE.read_text(encoding="utf-8")
    marks: dict[str, dict[str, list]] = {}
    for name, body in BLOCK.findall(text):
        paths: list[str] = []
        paths_block = PATHS.search(body)
        if paths_block:
            paths = STRINGS.findall(paths_block.group(1))
        dots = [tuple(map(float, m)) for m in DOTS.findall(body)]
        marks[name] = {"paths": paths, "dots": dots}
    return marks


def to_svg(mark: dict[str, list], color: str, size: int) -> bytes:
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24">'
        f'<g fill="none" stroke="{color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">'
    ]
    parts += [f'<path d="{d}"/>' for d in mark["paths"]]
    parts.append("</g>")
    for cx, cy, r in mark["dots"]:
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" stroke="none"/>')
    parts.append("</svg>")
    return "".join(parts).encode("utf-8")


def main() -> None:
    app = QApplication(sys.argv)
    marks = parse_marks()
    if not marks:
        raise SystemExit(f"No marks parsed from {SOURCE}")

    columns = 4
    rows = -(-len(marks) // columns)
    band_top = rows * (TILE + LABEL_H) + 14
    card_h = 108
    sheet = QImage(
        columns * TILE,
        band_top + rows * (card_h + 8) + 30,
        QImage.Format.Format_ARGB32,
    )
    sheet.fill(QColor(PAGE_BG))
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    font = QFont("Segoe UI")
    font.setPixelSize(15)
    painter.setFont(font)

    for index, (name, mark) in enumerate(marks.items()):
        col, row = index % columns, index // columns
        x, y = col * TILE, row * (TILE + LABEL_H)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#141b2e"))
        painter.drawRoundedRect(x + 10, y + 10, TILE - 20, TILE - 20, 12, 12)

        color = MARK_FG
        svg = to_svg(mark, color, ICON)
        renderer = QSvgRenderer(svg)
        if not renderer.isValid():
            raise SystemExit(f"SVG for {name} failed to parse")
        painter.save()
        renderer.render(painter, QRectF(x + (TILE - ICON) / 2, y + (TILE - ICON) / 2 - 8, ICON, ICON))
        painter.restore()

        painter.setPen(QColor("#94a3b8"))
        painter.drawText(x, y + TILE - 4, TILE, LABEL_H, Qt.AlignmentFlag.AlignCenter, name)

    painter.setPen(QColor("#64748b"))
    painter.drawText(12, band_top - 4, 400, 18, Qt.AlignmentFlag.AlignLeft, "as shipped")

    card = QColor(CARD_BG)
    card.setAlpha(128)
    for index, (name, mark) in enumerate(marks.items()):
        col, row = index % columns, index // columns
        x, y = col * TILE, band_top + 18 + row * (card_h + 8)
        fg, chip = MARK_FG, MARK_CHIP

        painter.setPen(QColor("#1e293b"))
        painter.setBrush(card)
        painter.drawRoundedRect(x + 2, y, TILE - 4, card_h - 8, 12, 12)

        tx, ty = x + (TILE - 40) // 2, y + 12
        chip_color = QColor(chip)
        chip_color.setAlpha(26)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(chip_color)
        painter.drawRoundedRect(tx, ty, 40, 40, 8, 8)

        svg = to_svg(mark, fg, 20)
        renderer = QSvgRenderer(svg)
        if not renderer.isValid():
            raise SystemExit(f"SVG for {name} failed to parse")
        renderer.render(painter, QRectF(tx + 10, ty + 10, 20, 20))

        painter.setPen(QColor("#e2e8f0"))
        painter.drawText(x, ty + 46, TILE, 22, Qt.AlignmentFlag.AlignCenter, VALUES.get(name, ""))
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(x, ty + 66, TILE, 16, Qt.AlignmentFlag.AlignCenter, name)

    painter.end()

    out = Path(sys.argv[1] if len(sys.argv) > 1 else "dataset_marks_contact.png")
    sheet.save(str(out))
    print(f"rendered {len(marks)} marks -> {out.resolve()}")
    for name, mark in marks.items():
        print(f"  {name}: {len(mark['paths'])} paths, {len(mark['dots'])} dots")


if __name__ == "__main__":
    main()
