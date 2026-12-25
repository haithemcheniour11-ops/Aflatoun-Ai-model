from __future__ import annotations

from pathlib import Path
from random import Random
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont


WIDTH, HEIGHT = 1800, 1400
PAPER = "#f4f1e8"
INK = "#18324a"
TEAL = "#278d86"
CORAL = "#d96e5f"
GOLD = "#d1a64d"
MUTED = "#71818a"
PALE = "#e5ebe3"
WHITE = "#fffdf8"

PANELS = [
    ("01", "IT HAD A NAME.", "Science didn't know this cat.", "forest"),
    ("02", "TILCAYO", "People in the Yungas already called it that.", "name"),
    ("03", "A CLUE IS NOT PROOF", "It looked different. Looks were not enough.", "compare"),
    ("04", "BOLIVIA'S YUNGAS", "Cloud forest. A place, not a range map.", "map"),
    ("05", "38 GENOMES", "DNA showed 5 tiger cat species.", "genomes"),
    ("06", "ITS OWN BRANCH", "It split about 1.4 million years ago.", "branch"),
    ("07", "NOT A NEW SIGHTING", "The new part is the genetic evidence.", "evidence"),
    ("08", "STILL UNKNOWN", "Full range. Population. Habitat needs.", "unknown"),
    ("09", "WHAT DOES THE MAP MISS?", "Never new to its forest. New to science.", "closing"),
]


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    windows = Path("C:/Windows/Fonts")
    filename = "arialbd.ttf" if bold else "arial.ttf"
    candidate = windows / filename
    try:
        return ImageFont.truetype(str(candidate), size)
    except OSError:
        return ImageFont.load_default()


def centered(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, typeface: ImageFont.ImageFont, fill: str) -> None:
    box = draw.textbbox((0, 0), text, font=typeface)
    draw.text((x - (box[2] - box[0]) / 2, y), text, font=typeface, fill=fill)


def cat_icon(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float = 1.0, color: str = INK) -> None:
    body = (x, y + 36 * scale, x + 132 * scale, y + 92 * scale)
    head = (x + 112 * scale, y + 14 * scale, x + 167 * scale, y + 67 * scale)
    draw.ellipse(body, fill=color)
    draw.ellipse(head, fill=color)
    draw.polygon(
        [
            (x + 119 * scale, y + 29 * scale),
            (x + 124 * scale, y + 4 * scale),
            (x + 140 * scale, y + 23 * scale),
        ],
        fill=color,
    )
    draw.polygon(
        [
            (x + 144 * scale, y + 22 * scale),
            (x + 161 * scale, y + 2 * scale),
            (x + 160 * scale, y + 34 * scale),
        ],
        fill=color,
    )
    draw.line(
        [
            (x + 14 * scale, y + 76 * scale),
            (x - 12 * scale, y + 78 * scale),
            (x - 22 * scale, y + 61 * scale),
            (x - 15 * scale, y + 44 * scale),
        ],
        fill=color,
        width=max(3, round(7 * scale)),
        joint="curve",
    )
    for paw_x in (x + 30 * scale, x + 95 * scale):
        draw.line(
            (paw_x, y + 82 * scale, paw_x - 3 * scale, y + 110 * scale),
            fill=color,
            width=max(3, round(8 * scale)),
        )


def philosopher_icon(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float = 1.0) -> None:
    line_width = max(2, round(scale * 4))
    draw.ellipse(
        (x + 18 * scale, y + 4 * scale, x + 76 * scale, y + 63 * scale),
        outline=TEAL,
        width=line_width,
    )
    draw.polygon(
        [
            (x + 25 * scale, y + 43 * scale),
            (x + 43 * scale, y + 54 * scale),
            (x + 69 * scale, y + 43 * scale),
            (x + 62 * scale, y + 77 * scale),
            (x + 39 * scale, y + 87 * scale),
        ],
        outline=TEAL,
    )
    draw.arc(
        (x + 5 * scale, y + 50 * scale, x + 91 * scale, y + 129 * scale),
        start=185,
        end=355,
        fill=TEAL,
        width=line_width,
    )
    draw.line(
        (x + 85 * scale, y + 9 * scale, x + 96 * scale, y - 2 * scale),
        fill=GOLD,
        width=line_width,
    )
    draw.ellipse(
        (x + 89 * scale, y - 10 * scale, x + 103 * scale, y + 4 * scale),
        outline=GOLD,
        width=max(2, round(scale * 3)),
    )


def draw_forest(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int]) -> None:
    left, top, right, bottom = box
    horizon = top + 180
    for offset, color in ((0, "#dce8dd"), (38, "#cbdccf"), (76, "#b9d0c5")):
        draw.polygon(
            [
                (left + 18, horizon + offset),
                (left + 125, horizon - 22 + offset),
                (left + 235, horizon + 15 + offset),
                (left + 356, horizon - 28 + offset),
                (right - 18, horizon + 25 + offset),
                (right - 18, bottom - 24),
                (left + 18, bottom - 24),
            ],
            fill=color,
        )
    for tree_x in range(left + 36, right - 30, 58):
        tree_top = top + 54 + ((tree_x // 58) % 3) * 12
        draw.line((tree_x, tree_top + 80, tree_x, bottom - 28), fill=TEAL, width=3)
        draw.ellipse((tree_x - 19, tree_top, tree_x + 20, tree_top + 70), outline=TEAL, width=3)
    cat_icon(draw, left + 190, top + 125, 0.82, INK)


def panel_art(draw: ImageDraw.ImageDraw, kind: str, x: int, y: int, width: int, height: int) -> None:
    center_x = x + width // 2
    center_y = y + height // 2
    if kind == "forest":
        draw_forest(draw, (x + 28, y + 20, x + width - 28, y + height - 14))
        philosopher_icon(draw, x + 20, y + 12, 0.62)
        draw.text((x + 25, y + 107), "?", font=font(54, True), fill=CORAL)
    elif kind == "name":
        draw.rounded_rectangle((x + 20, y + 24, x + width - 20, y + height - 22), 24, fill=PALE, outline=TEAL, width=3)
        centered(draw, center_x, y + 49, "TILCAYO", font(46, True), INK)
        centered(draw, center_x, y + 112, "A NAME FROM THE YUNGAS", font(18, True), TEAL)
        cat_icon(draw, center_x - 58, y + 160, 0.68, INK)
        draw.line((x + 88, y + 151, x + width - 88, y + 151), fill=GOLD, width=4)
    elif kind == "compare":
        card_y = y + 32
        card_h = height - 68
        card_w = (width - 54) // 2
        for index, label in enumerate(("FIELD CLUE", "NOT PROOF")):
            card_x = x + 18 + index * (card_w + 18)
            draw.rounded_rectangle((card_x, card_y, card_x + card_w, card_y + card_h), 18, fill=WHITE, outline=TEAL if index == 0 else CORAL, width=3)
            centered(draw, card_x + card_w // 2, card_y + 15, label, font(17, True), TEAL if index == 0 else CORAL)
            cat_icon(draw, card_x + 77, card_y + 75, 0.72, INK)
            for dot in range(5):
                dot_x = card_x + 38 + dot * 18
                draw.ellipse((dot_x, card_y + 180 + (dot % 2) * 14, dot_x + 8, card_y + 188 + (dot % 2) * 14), fill=GOLD if index == 0 else MUTED)
        draw.line((center_x, card_y + 38, center_x, card_y + card_h - 8), fill=CORAL, width=3)
    elif kind == "map":
        map_points = [
            (center_x - 45, y + 23),
            (center_x + 17, y + 42),
            (center_x + 65, y + 106),
            (center_x + 41, y + 164),
            (center_x + 25, y + 239),
            (center_x - 8, y + height - 16),
            (center_x - 39, y + 235),
            (center_x - 64, y + 162),
            (center_x - 83, y + 95),
        ]
        draw.polygon(map_points, fill="#dfe8dc", outline=TEAL)
        draw.polygon(
            [(center_x - 60, y + 116), (center_x - 17, y + 107), (center_x - 9, y + 148), (center_x - 50, y + 163)],
            fill=GOLD,
            outline=INK,
        )
        draw.ellipse((center_x - 30, y + 120, center_x - 14, y + 136), fill=CORAL, outline=WHITE, width=2)
        draw.line((center_x - 6, y + 126, center_x + 70, y + 91), fill=INK, width=3)
        draw.text((center_x + 72, y + 76), "BOLIVIA", font=font(18, True), fill=INK)
        draw.text((center_x + 72, y + 100), "YUNGAS · TYPE LOCALITY", font=font(15), fill=TEAL)
        draw.text((x + 30, y + height - 34), "SCHEMATIC · NOT A RANGE MAP", font=font(15, True), fill=MUTED)
    elif kind == "genomes":
        start_x, start_y = x + 32, y + 44
        for index in range(38):
            row, col = divmod(index, 10)
            px = start_x + col * 23
            py = start_y + row * 26
            color = GOLD if index < 8 else TEAL
            draw.ellipse((px, py, px + 13, py + 13), fill=color, outline=INK, width=1)
        draw.text((x + 25, y + 171), "38 GENOMES", font=font(17, True), fill=INK)
        draw.text((x + 25, y + 195), "8 MUSEUM SAMPLES", font=font(15), fill=TEAL)
        tree_x = x + 310
        root_y = y + 145
        draw.line((tree_x, root_y, tree_x + 72, root_y), fill=INK, width=4)
        for index in range(5):
            tip_y = y + 46 + index * 38
            draw.line((tree_x + 72, root_y, tree_x + 130, tip_y), fill=CORAL if index == 2 else MUTED, width=4)
            draw.ellipse((tree_x + 124, tip_y - 6, tree_x + 136, tip_y + 6), fill=CORAL if index == 2 else MUTED)
        draw.text((tree_x + 72, y + height - 33), "5 DISTINCT SPECIES", font=font(15, True), fill=INK)
    elif kind == "branch":
        base_x, base_y = x + 70, y + height - 44
        draw.line((base_x, base_y, center_x, y + 42), fill=INK, width=5)
        draw.line((center_x, y + 42, x + width - 56, y + 64), fill=MUTED, width=4)
        draw.line((center_x, y + 42, x + width - 56, y + 120), fill=TEAL, width=6)
        draw.line((center_x, y + 42, x + width - 56, y + 176), fill=MUTED, width=4)
        draw.ellipse((x + width - 64, y + 112, x + width - 48, y + 128), fill=CORAL)
        centered(draw, x + width // 2, y + height - 36, "ESTIMATED SPLIT · ~1.4 MILLION YEARS", font(17, True), INK)
        draw.text((x + 36, y + 28), "Leopardus tilcayo · 2026", font=font(23, True), fill=TEAL)
    elif kind == "evidence":
        left, top = x + 24, y + 38
        card_w, card_h = (width - 62) // 2, height - 76
        for index, heading in enumerate(("LOCAL NAME", "GENOMIC EVIDENCE")):
            card_x = left + index * (card_w + 14)
            draw.rounded_rectangle((card_x, top, card_x + card_w, top + card_h), 18, fill=WHITE, outline=TEAL if index == 0 else CORAL, width=3)
            centered(draw, card_x + card_w // 2, top + 20, heading, font(16, True), INK)
        centered(draw, left + card_w // 2, top + 93, "TILCAYO", font(34, True), TEAL)
        for index in range(7):
            draw.line((left + card_w + 56, top + 80 + index * 18, left + card_w + 93, top + 80 + index * 18), fill=CORAL, width=3)
        draw.text((left + card_w + 107, top + 103), "distinct branch", font=font(15), fill=INK)
        draw.rounded_rectangle((center_x - 64, y + height - 32, center_x + 64, y + height - 4), 12, fill=PALE)
        centered(draw, center_x, y + height - 27, "NOT A NEW PHOTO", font(13, True), MUTED)
    elif kind == "unknown":
        draw.ellipse((x + 28, y + 31, x + 220, y + 223), outline=TEAL, width=4)
        draw.ellipse((x + 90, y + 91, x + 107, y + 108), fill=CORAL)
        draw.text((x + 143, y + 47), "?", font=font(48, True), fill=GOLD)
        labels = ("FULL RANGE · UNKNOWN", "WILD POPULATION · UNKNOWN", "HABITAT NEEDS · STUDY")
        for index, label in enumerate(labels):
            cy = y + 58 + index * 58
            draw.rounded_rectangle((x + 257, cy, x + width - 24, cy + 40), 13, fill=WHITE, outline=TEAL, width=2)
            draw.rectangle((x + 271, cy + 12, x + 286, cy + 27), outline=CORAL, width=2)
            draw.text((x + 300, cy + 9), label, font=font(15, True), fill=INK)
    elif kind == "closing":
        philosopher_icon(draw, x + 48, y + 65, 1.12)
        tree_x, tree_y = x + 275, y + height - 36
        draw.line((tree_x, tree_y, tree_x + 116, y + 48), fill=INK, width=5)
        for index, branch_color in enumerate((MUTED, TEAL, MUTED, CORAL)):
            branch_y = y + 60 + index * 52
            draw.line((tree_x + 116, y + 48, tree_x + 252, branch_y), fill=branch_color, width=4)
            draw.ellipse((tree_x + 246, branch_y - 6, tree_x + 258, branch_y + 6), fill=branch_color)
        cat_icon(draw, x + width - 180, y + height - 136, 0.65, INK)
        draw.text((x + 30, y + 15), "ASK WHAT THE MAP STILL MISSES", font=font(20, True), fill=TEAL)


def main() -> None:
    canvas = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    texture = ImageDraw.Draw(canvas)
    grain = Random(13)
    for _ in range(18000):
        x = grain.randrange(WIDTH)
        y = grain.randrange(HEIGHT)
        shade = grain.choice(("#eee9de", "#f8f5ec", "#e9e3d7"))
        texture.point((x, y), fill=shade)
    draw = ImageDraw.Draw(canvas)
    draw.text((42, 28), "AFLATOON · FIELD NOTES", font=font(20, True), fill=TEAL)
    draw.text((42, 59), "TILCAYO — 39.5-SECOND STORYBOARD", font=font(36, True), fill=INK)
    draw.text((43, 108), "16:9 · cream paper texture · original vector illustrations", font=font(19), fill=MUTED)

    margin, gap_x, gap_y = 38, 20, 18
    panel_top, panel_w, panel_h = 153, 561, 392
    for index, (number, title, summary, kind) in enumerate(PANELS):
        row, col = divmod(index, 3)
        x = margin + col * (panel_w + gap_x)
        y = panel_top + row * (panel_h + gap_y)
        draw.rounded_rectangle((x, y, x + panel_w, y + panel_h), 20, fill=WHITE, outline="#d4d8d1", width=2)
        draw.rounded_rectangle((x + 16, y + 14, x + 63, y + 48), 11, fill=TEAL)
        centered(draw, x + 39, y + 18, number, font(17, True), WHITE)
        draw.text((x + 76, y + 17), title, font=font(20, True), fill=INK)
        art_top, art_bottom = y + 66, y + panel_h - 100
        panel_art(draw, kind, x + 15, art_top, panel_w - 30, art_bottom - art_top)
        lines = wrap(summary, width=56)
        draw.multiline_text((x + 22, y + panel_h - 67), "\n".join(lines[:2]), font=font(15), fill=MUTED, spacing=3)

    draw.text(
        (42, HEIGHT - 29),
        "SOURCE-BOUNDED FACTS  |  ORIGINAL VECTORS  |  NO EXTERNAL PHOTOS OR MUSIC",
        font=font(16),
        fill=INK,
    )
    destination = Path(__file__).with_name("storyboard-sketch.png")
    canvas.save(destination, format="PNG", optimize=True)
    print(f"Wrote {destination} ({WIDTH}x{HEIGHT})")


if __name__ == "__main__":
    main()
