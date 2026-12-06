# SPDX-License-Identifier: GPL-3.0-or-later
#
# turing-smart-screen-python - a Python system monitor and library for USB-C displays like Turing Smart Screen or XuanFang
# https://github.com/mathoudebine/turing-smart-screen-python/
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

# Draws background.png for the CatNap theme (3.5" landscape, 480x320).
# Everything that never changes lives in the background: cards, icons, names, donut tracks and the cat.
# theme.yaml only places the live values on top, so the positions below must match theme.yaml.
#
# Usage, from the repository root:  python res/themes/CatNap/background.py

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

THEME_DIR = Path(__file__).parent.resolve()
FONTS_DIR = THEME_DIR.parent.parent / "fonts"

WIDTH, HEIGHT = 480, 320

# Palette
# Ground and card colours are exact 16-bit (5/6/5) levels, so the screen shows them as flat, unpatterned areas
GROUND = (0, 8, 16)
CARD = (8, 20, 48)
CARD_EDGE = (24, 36, 80)
TITLE = (213, 226, 255)
SUB = (159, 178, 216)
BLUE, BLUE_TRACK = (10, 147, 253), (13, 40, 110)
GREEN, GREEN_TRACK = (4, 230, 160), (4, 70, 64)
PURPLE, PURPLE_TRACK = (146, 85, 246), (48, 34, 108)
ORANGE, ORANGE_TRACK = (247, 179, 89), (84, 50, 36)
UP, DOWN = (7, 240, 132), (0, 145, 239)

# Layout
CARD_RADIUS = 10
TOP_Y, TOP_BOTTOM = 40, 204
DONUT_CARDS = [  # name, left edge, colours
    ("CPU", 118, BLUE, BLUE_TRACK),
    ("GPU", 238, GREEN, GREEN_TRACK),
    ("RAM", 358, PURPLE, PURPLE_TRACK),
]
DONUT_CARD_WIDTH = 114
DONUT_Y_IN_CARD, DONUT_RADIUS, DONUT_WIDTH = 74, 36, 8
BOTTOM_Y, BOTTOM_BOTTOM = 210, 312

REGULAR = "roboto/Roboto-Regular.ttf"
MEDIUM = "roboto/Roboto-Medium.ttf"

ICON_UNITS, ICON_SCALE = 16, 8  # icons are drawn on a 16x16 grid, 8x bigger, then reduced for smooth edges


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS_DIR / name), size)


class Icon:
    def __init__(self, color, size: int = 16):
        self.color, self.size = color, size
        self.image = Image.new("RGBA", (ICON_UNITS * ICON_SCALE,) * 2, (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)

    @staticmethod
    def _px(values):
        return [v * ICON_SCALE for v in values]

    def line(self, *points, width=1.4):
        self.draw.line(self._px(points), fill=self.color, width=round(width * ICON_SCALE), joint="curve")
        radius = width * ICON_SCALE / 2
        for x, y in zip(points[0::2], points[1::2]):  # round the ends
            self.draw.ellipse([x * ICON_SCALE - radius, y * ICON_SCALE - radius,
                               x * ICON_SCALE + radius, y * ICON_SCALE + radius], fill=self.color)
        return self

    def box(self, x0, y0, x1, y1, radius=1.5, width=1.4, fill=False):
        self.draw.rounded_rectangle(self._px([x0, y0, x1, y1]), radius=radius * ICON_SCALE,
                                    fill=self.color if fill else None, outline=self.color,
                                    width=round(width * ICON_SCALE))
        return self

    def circle(self, x, y, radius, width=1.4, fill=False):
        self.draw.ellipse(self._px([x - radius, y - radius, x + radius, y + radius]),
                          fill=self.color if fill else None, outline=self.color, width=round(width * ICON_SCALE))
        return self

    def paste_on(self, target: Image.Image, x: int, y: int):
        small = self.image.resize((self.size, self.size), Image.Resampling.LANCZOS)
        target.paste(small, (x, y), small)


def icon_cpu(color):
    icon = Icon(color).box(3, 3, 13, 13, radius=2).box(6.2, 6.2, 9.8, 9.8, radius=0.6, fill=True)
    for p in (5.6, 8, 10.4):
        icon.line(p, 0.9, p, 2.4, width=1.1).line(p, 13.6, p, 15.1, width=1.1)
        icon.line(0.9, p, 2.4, p, width=1.1).line(13.6, p, 15.1, p, width=1.1)
    return icon


def icon_gpu(color):
    icon = Icon(color).line(1.2, 3, 1.2, 14).box(3, 4, 15.3, 12, radius=1.5)
    return icon.circle(6.8, 8, 1.9, width=1.2).circle(11.6, 8, 1.9, width=1.2)


def icon_ram(color):
    icon = Icon(color).box(0.8, 4.2, 15.2, 11.2, radius=1.3)
    for x in (4.1, 6.7, 9.3, 11.9):
        icon.line(x, 6.7, x, 8.7, width=1.2)
    for x in (3.4, 8, 12.6):
        icon.line(x, 12.9, x, 13.5, width=1.1)
    return icon


def icon_storage(color):
    icon = Icon(color).line(4.2, 3, 11.8, 3, 14.6, 9, 14.6, 12.4, 13.4, 13.4, 2.6, 13.4, 1.4, 12.4, 1.4, 9, 4.2, 3)
    return icon.line(1.6, 9, 14.4, 9, width=1.2).circle(11.6, 11.2, 0.8, fill=True)


def icon_network(color):
    icon = Icon(color).line(2.2, 5.4, 13.4, 5.4).line(10.6, 2.8, 13.4, 5.4, 10.6, 8)
    return icon.line(2.6, 10.8, 13.8, 10.8).line(5.4, 8.2, 2.6, 10.8, 5.4, 13.4)


def icon_temperature(color):
    icon = Icon(color).box(6.1, 0.9, 9.9, 11.5, radius=1.9, width=1.2).circle(8, 11.9, 3.2, width=1.2)
    return icon.circle(8, 11.9, 1.5, fill=True).line(8, 6, 8, 11, width=1.2)


def icon_fan(color):
    icon = Icon(color).circle(8, 8.4, 1, fill=True)
    for angle in (90, 210, 330):
        x = 8 + 3.9 * math.cos(math.radians(angle))
        y = 8.4 - 3.9 * math.sin(math.radians(angle))
        icon.circle(x, y, 2.7, width=1.3)
    return icon


def icon_clock(color):
    return Icon(color, size=14).circle(8, 8, 6.6).line(8, 4.4, 8, 8.2, 10.6, 9.6, width=1.3)


def icon_arrow(color, up: bool):
    icon = Icon(color, size=12)
    if up:
        return icon.line(8, 13.5, 8, 3, width=2).line(3.6, 7.2, 8, 2.8, 12.4, 7.2, width=2)
    return icon.line(8, 2.5, 8, 13, width=2).line(3.6, 8.8, 8, 13.2, 12.4, 8.8, width=2)


def card(d: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int):
    d.rounded_rectangle([x0, y0, x1 - 1, y1 - 1], radius=CARD_RADIUS, fill=CARD, outline=CARD_EDGE)


def glow(img: Image.Image, x0: int, y0: int, x1: int, y1: int, color, height: int = 44, strength: float = 0.30):
    # Soft colour rising from the bottom of a card, kept inside its rounded shape (the live graph is drawn over it).
    # These screens show 16-bit colour (5/6/5 bits per channel), which turns a smooth dark fade into visible
    # bands: the fade is therefore rounded to those levels here, with a dither pattern that hides the steps.
    shape = Image.new("L", img.size, 0)
    ImageDraw.Draw(shape).rounded_rectangle([x0 + 1, y0 + 1, x1 - 2, y1 - 2], radius=CARD_RADIUS - 1, fill=255)

    rows = np.arange(height, dtype=float)[::-1]  # 0 on the bottom row
    alpha = (strength * (1 - rows / height) ** 1.6)[:, None, None]
    fade = np.array(CARD, dtype=float) * (1 - alpha) + np.array(color, dtype=float) * alpha
    fade = np.repeat(fade, x1 - x0, axis=1)

    bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.5
    pattern = np.tile(bayer, (height // 4 + 1, (x1 - x0) // 4 + 1))[:height, :x1 - x0, None]
    step = np.array([8, 4, 8], dtype=float)  # size of one 5/6/5-bit level
    fade = np.clip(np.floor(fade / step + pattern + 0.5) * step, 0, 255).astype(np.uint8)

    img.paste(Image.fromarray(fade, "RGB"), (x0, y1 - height), shape.crop((x0, y1 - height, x1, y1)))


def donut_track(img: Image.Image, cx: int, cy: int, color):
    # Same circle the app draws the live arc on (see DisplayRadialProgressBar), but with smooth edges
    scale = 4
    size = DONUT_RADIUS * 2
    layer = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([0, 0, (size - 1) * scale, (size - 1) * scale], outline=color,
                                  width=DONUT_WIDTH * scale)
    layer = layer.resize((size, size), Image.Resampling.LANCZOS)
    img.paste(layer, (cx - DONUT_RADIUS, cy - DONUT_RADIUS), layer)


def cat(img: Image.Image, x: int, y: int, width: int):
    art = Image.open(THEME_DIR / "cat.png").convert("RGB")
    height = round(art.height * width / art.width)
    art = art.resize((width, height), Image.Resampling.LANCZOS)
    # Fade the picture out towards its edges so it sits on the screen background without a visible box
    edge = 9
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle([edge, edge, width - 1 - edge, height - 1 - edge], radius=14, fill=255)
    img.paste(art, (x, y), mask.filter(ImageFilter.GaussianBlur(edge / 2)))


def draw_background() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), GROUND)
    d = ImageDraw.Draw(img)

    # Header: thin divider between the clock and the date (both are live)
    d.line([136, 11, 136, 29], fill=(52, 66, 104))

    # Cat and uptime
    cat(img, 8, 42, 104)
    card(d, 8, 150, 112, TOP_BOTTOM)
    icon_clock(SUB).paste_on(img, 17, 157)
    d.text((36, 164), "Uptime", font=font(REGULAR, 13), fill=SUB, anchor="lm")

    # CPU / GPU / RAM
    icons = {"CPU": icon_cpu, "GPU": icon_gpu, "RAM": icon_ram}
    for name, x, color, track in DONUT_CARDS:
        card(d, x, TOP_Y, x + DONUT_CARD_WIDTH, TOP_BOTTOM)
        glow(img, x, TOP_Y, x + DONUT_CARD_WIDTH, TOP_BOTTOM, color)
        icons[name](color).paste_on(img, x + 10, TOP_Y + 9)
        d.text((x + 32, TOP_Y + 18), name, font=font(MEDIUM, 15), fill=TITLE, anchor="lm")
        donut_track(img, x + DONUT_CARD_WIDTH // 2, TOP_Y + DONUT_Y_IN_CARD, track)

    # Network
    card(d, 8, BOTTOM_Y, 190, BOTTOM_BOTTOM)
    icon_network(SUB).paste_on(img, 18, BOTTOM_Y + 9)
    d.text((40, BOTTOM_Y + 18), "Network", font=font(MEDIUM, 15), fill=TITLE, anchor="lm")
    d.text((134, BOTTOM_Y + 18), "Ping", font=font(REGULAR, 12), fill=SUB, anchor="rm")  # before the live latency
    for up, y in ((True, 255), (False, 289)):
        icon_arrow(UP if up else DOWN, up).paste_on(img, 103, y - 6)
        d.line([18, y + 13, 95, y + 13], fill=CARD_EDGE)  # graph floor

    # Temperatures
    card(d, 196, BOTTOM_Y, 330, BOTTOM_BOTTOM)
    icon_temperature(SUB).paste_on(img, 205, BOTTOM_Y + 9)
    d.text((226, BOTTOM_Y + 18), "Temperatures", font=font(MEDIUM, 15), fill=TITLE, anchor="lm")
    for (name, color), y in zip((("CPU", BLUE), ("GPU", GREEN), ("SSD", PURPLE)), (250, 270, 290)):
        d.ellipse([210, y - 2, 215, y + 3], fill=color)
        d.text((223, y), name, font=font(REGULAR, 14), fill=SUB, anchor="lm")

    # Storage
    card(d, 336, BOTTOM_Y, 472, 268)
    icon_storage(ORANGE).paste_on(img, 346, BOTTOM_Y + 7)
    d.text((368, BOTTOM_Y + 16), "Storage", font=font(MEDIUM, 15), fill=TITLE, anchor="lm")
    d.rectangle([346, 238, 461, 243], fill=ORANGE_TRACK)

    # Fan
    card(d, 336, 274, 472, BOTTOM_BOTTOM)
    icon_fan(SUB).paste_on(img, 346, 285)
    d.text((368, 293), "Fan", font=font(MEDIUM, 15), fill=TITLE, anchor="lm")

    return img


if __name__ == "__main__":
    draw_background().save(THEME_DIR / "background.png")
    print("Wrote", THEME_DIR / "background.png")
