"""The look of the video and the base class of the scenes.

This module has three parts:

- the palette and the LaTeX template,
- drawing helpers: text, boxes, arrows, stacks, and a small chart kit,
- NarratedScene, the Manim scene whose animations follow the narration clips.
"""

from __future__ import annotations

import json
import os
import re
from contextlib import contextmanager
from dataclasses import dataclass

import numpy as np
from manim import *
from PIL import Image

from videogen import config as video_config
from videogen import langs, paths, speech, style
from videogen.narration import Script, load_script
from videogen.speech import track_hash

# Manim looks for latex and dvisvgm on the PATH. Put the portable TeX Live of the cache
# first, so that the scenes compile also when they start without the command line.
_TEX_BIN = paths.tex_bin()
if _TEX_BIN is not None:
    os.environ["PATH"] = str(_TEX_BIN) + os.pathsep + os.environ.get("PATH", "")

BACKGROUND = "#161C20"

# Text and chart chrome. Text never wears a series color.
INK = {
    "primary": "#F0EFEC",
    "secondary": "#C3C2B7",
    "muted": "#8E979E",
    "grid": "#272E34",
    "axis": "#3A444C",
}

# Categorical series colors, in fixed slot order, validated for the dark surface
# (lightness band, chroma floor, colorblind separation, contrast). Assign slots in
# order and never put "amber" next to "orange": that pair fails the separation checks.
SERIES = {
    "blue": "#3F95FD",
    "orange": "#E56F00",
    "aqua": "#18AF7C",
    "amber": "#C98500",
    "magenta": "#E03FA5",
    "green": "#2AA832",
    "violet": "#907FFC",
    "red": "#EF5048",
    "gray": "#6B7780",
}

# Lighter steps of the same families (plus a few illustrative hues) for diagrams,
# where color labels parts of a drawing instead of encoding a data series.
BRIGHT = {
    "blue": "#7FB9FF",
    "orange": "#FF9A4A",
    "aqua": "#45D6A3",
    "amber": "#FFCF5C",
    "violet": "#B8A8FF",
    "red": "#FF7A70",
    "green": "#8FDB8F",
    "cyan": "#7CD6F5",
    "yellow": "#FFE066",
}

TEX_TEMPLATE = TexTemplate()
TEX_TEMPLATE.preamble = "\\usepackage{amsmath}\n\\usepackage{amssymb}\n\\usepackage[T1]{fontenc}\n\\usepackage{lmodern}\n"


# --------------------------------------------------------------------------- text




def T(string, size=36, color=INK["primary"], **kwargs) -> Tex:
    """LaTeX text (text mode). Use $...$ for inline math."""
    return Tex(string, tex_template=TEX_TEMPLATE, font_size=size, color=color, **kwargs)


# A hyphen is written `{-}`: in LaTeX, two hyphens make an en dash ("--input" became "–input").
TEX_SPECIAL = {
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "\\": r"\textbackslash{}", "-": "{-}",
}


def plain(string, size=36, color=INK["primary"], **kwargs) -> Tex:
    """Text that comes from the configuration or from data. The characters that LaTeX reads
    as commands keep their normal meaning."""
    escaped = "".join(TEX_SPECIAL.get(character, character) for character in string)
    return Tex(escaped, tex_template=TEX_TEMPLATE, font_size=size, color=color, **kwargs)


def M(string, size=48, color=INK["primary"], **kwargs) -> MathTex:
    """LaTeX math."""
    return MathTex(string, tex_template=TEX_TEMPLATE, font_size=size, color=color, **kwargs)


def lines(*strings, size=34, color=INK["primary"], buff=0.18, aligned_edge=LEFT) -> VGroup:
    """A left-aligned block of text lines."""
    return VGroup(*[T(string, size=size, color=color) for string in strings]).arrange(
        DOWN, buff=buff, aligned_edge=aligned_edge
    )


def rows(*items, buff=0.14, aligned_edge=LEFT) -> VGroup:
    """Left-aligned lines given as (text, size, color) tuples."""
    return VGroup(*[T(string, size=size, color=color) for string, size, color in items]).arrange(
        DOWN, buff=buff, aligned_edge=aligned_edge
    )


def muted(mobject, shade="muted"):
    mobject.set_color(INK[shade])
    return mobject


# ------------------------------------------------------------------------- shapes


class LabeledBox(VGroup):
    """A rounded box that hugs its label: box[0] is the frame, box[1] the label."""

    def __init__(self, label, color, fill=0.2, pad_x=0.42, pad_y=0.24, radius=0.14, stroke=2.5,
                 size=34, width=None, height=None, **kwargs):
        text = label if isinstance(label, Mobject) else T(label, size=size)
        frame = RoundedRectangle(
            corner_radius=radius,
            width=width or text.width + 2 * pad_x,
            height=height or text.height + 2 * pad_y,
        )
        frame.set_stroke(color, width=stroke).set_fill(color, opacity=fill)
        text.move_to(frame)
        super().__init__(frame, text, **kwargs)

    @property
    def frame(self):
        return self[0]

    @property
    def label(self):
        return self[1]


def slab(width, height, color, fill=0.22, stroke=2.0, radius=0.06) -> RoundedRectangle:
    rect = RoundedRectangle(corner_radius=radius, width=width, height=height, stroke_width=stroke)
    rect.set_stroke(color).set_fill(color, opacity=fill)
    return rect


def arr(start, end, color, buff=0.1, stroke=5, tip=0.22, arc=0.0) -> Arrow:
    """A straight (or single-arc) arrow whose tip size does not shrink on short arrows."""
    return Arrow(
        start, end, buff=buff, color=color, stroke_width=stroke, tip_length=tip, path_arc=arc,
        max_tip_length_to_length_ratio=1.0, max_stroke_width_to_length_ratio=100.0,
    )


def path_arrow(points, color, stroke=5, tip=0.22) -> Arrow:
    """An arrow that follows an orthogonal polyline `points`, head at points[-1]."""
    points = [np.array(point, dtype=float) for point in points]
    arrow = arr(points[-2], points[-1], color, buff=0, stroke=stroke, tip=tip)
    trunk = VMobject(stroke_color=color, stroke_width=stroke)
    trunk.set_points_as_corners([points[0], *points[1:-1], arrow.points[-1]])
    arrow.points = trunk.points
    return arrow


def wire(points, color, stroke=4) -> VMobject:
    """A plain orthogonal polyline."""
    vmobject = VMobject(stroke_color=color, stroke_width=stroke)
    vmobject.set_points_as_corners([np.array(point, dtype=float) for point in points])
    return vmobject


def marker(point, color, radius=0.07, ring=0.03) -> VGroup:
    """A data-point dot with a ring in the surface color, so it stays legible on a line."""
    return VGroup(
        Dot(point, radius=radius + ring, color=BACKGROUND, fill_opacity=1, stroke_width=0),
        Dot(point, radius=radius, color=color, fill_opacity=1, stroke_width=0),
    )


def stack(count, width, height, color, gap=0.05, fill=0.2, stroke=1.6, radius=0.05) -> VGroup:
    """A vertical stack of `count` slabs; index 0 is the bottom one, so data flows
    through them in index order, bottom to top."""
    slab_height = (height - gap * (count - 1)) / count
    slabs = VGroup(*[slab(width, slab_height, color, fill=fill, stroke=stroke, radius=radius) for _ in range(count)])
    slabs.arrange(DOWN, buff=gap)
    return VGroup(*reversed(slabs))


# --------------------------------------------------------------------- animations


def appear(mobject):
    """A calm entrance that suits the kind of thing being shown."""
    if isinstance(mobject, LabeledBox):
        return Succession(
            DrawBorderThenFill(mobject.frame), FadeIn(mobject.label, shift=UP * 0.06), lag_ratio=0.4
        )
    if isinstance(mobject, VGroup):
        return LaggedStart(*[appear(child) for child in mobject], lag_ratio=0.07)
    if isinstance(mobject, (Tex, MathTex)):
        return FadeIn(mobject, shift=UP * 0.08)
    if isinstance(mobject, VMobject):
        return DrawBorderThenFill(mobject)
    return FadeIn(mobject)


def sweep(blocks, color=BRIGHT["cyan"], upward=True, lag=0.1):
    """A wave of light running through a stack of slabs, as data would."""
    order = list(blocks) if upward else list(blocks)[::-1]
    return LaggedStart(*[Indicate(slab, color=color, scale_factor=1.0) for slab in order], lag_ratio=lag)


def vanish(mobject):
    return FadeOut(mobject, shift=DOWN * 0.06)


def glow(mobject, color=BRIGHT["yellow"], run_time=1.0):
    return Circumscribe(mobject, color=color, fade_out=True, run_time=run_time, buff=0.1)


def focus(mobject, color=BRIGHT["yellow"], buff=0.12, radius=0.1) -> SurroundingRectangle:
    rect = SurroundingRectangle(mobject, color=color, buff=buff, corner_radius=radius)
    rect.set_stroke(width=3)
    return rect


# ------------------------------------------------------------------------ charts


def make_axes(x_range, y_range, x_length, y_length, center=ORIGIN) -> Axes:
    """Hairline axes, positioned by the center of their box. Ticks and labels are added
    with `chrome` so they can use the LaTeX font."""
    axes = Axes(
        x_range=[x_range[0], x_range[1], 1],
        y_range=[y_range[0], y_range[1], 1],
        x_length=x_length,
        y_length=y_length,
        tips=False,
        axis_config={
            "stroke_color": INK["axis"],
            "stroke_width": 2,
            "include_ticks": False,
            "include_numbers": False,
        },
    )
    axes.move_to([*center, 0, 0][:3])  # accepts (x, y) as well as (x, y, z)
    return axes


def chrome(axes, x_range, y_range, x_ticks=(), y_ticks=(), x_fmt=str, y_fmt=str, x_label=None,
           y_label=None, grid="y", size=24) -> VGroup:
    """Tick marks, tick labels, solid hairline gridlines and axis titles for `make_axes`."""
    parts = []
    x0, x1 = axes.c2p(x_range[0], 0)[0], axes.c2p(x_range[1], 0)[0]
    y0, y1 = axes.c2p(0, y_range[0])[1], axes.c2p(0, y_range[1])[1]
    for value in y_ticks:
        y = axes.c2p(0, value)[1]
        if grid in ("y", "both"):
            parts.append(Line([x0, y, 0], [x1, y, 0], stroke_width=1.4, color=INK["grid"]))
        parts.append(Line([x0 - 0.07, y, 0], [x0, y, 0], stroke_width=2, color=INK["axis"]))
        parts.append(T(y_fmt(value), size=size, color=INK["muted"]).next_to([x0, y, 0], LEFT, buff=0.16))
    y_labels = VGroup(*[part for part in parts if isinstance(part, Tex)])
    for value in x_ticks:
        x = axes.c2p(value, y_range[0])[0]
        if grid in ("x", "both"):
            parts.append(Line([x, y0, 0], [x, y1, 0], stroke_width=1.4, color=INK["grid"]))
        parts.append(Line([x, y0, 0], [x, y0 - 0.07, 0], stroke_width=2, color=INK["axis"]))
        parts.append(T(x_fmt(value), size=size, color=INK["muted"]).next_to([x, y0, 0], DOWN, buff=0.16))
    x_labels = VGroup(*[part for part in parts if isinstance(part, Tex) and part not in y_labels])
    if x_label:
        parts.append(T(x_label, size=size + 4, color=INK["secondary"]).next_to(x_labels, DOWN, buff=0.3))
    if y_label:
        parts.append(
            T(y_label, size=size + 4, color=INK["secondary"]).rotate(PI / 2).next_to(y_labels, LEFT, buff=0.28)
        )
    return VGroup(*parts)


def bar(axes, x, value, baseline=0, width=0.34, color=SERIES["blue"]) -> VGroup:
    """A column with a rounded top and a square baseline, growing from `baseline`."""
    left, right = axes.c2p(x - width / 2, baseline)[0], axes.c2p(x + width / 2, baseline)[0]
    bottom, top = axes.c2p(x, baseline)[1], axes.c2p(x, value)[1]
    w, h = right - left, top - bottom
    radius = min(0.1, w / 2, abs(h) / 2)
    body = RoundedRectangle(corner_radius=radius, width=w, height=h, stroke_width=0).set_fill(color, 1)
    body.move_to([(left + right) / 2, (bottom + top) / 2, 0])
    foot = Rectangle(width=w, height=radius, stroke_width=0).set_fill(color, 1)
    foot.move_to([(left + right) / 2, bottom + radius / 2, 0])
    return VGroup(body, foot)


def hbar(axes, value, y, baseline=0, thickness=0.36, color=SERIES["blue"]) -> VGroup:
    """A horizontal bar with a rounded end and a square baseline."""
    left, right = axes.c2p(baseline, y)[0], axes.c2p(value, y)[0]
    low, high = axes.c2p(0, y - thickness / 2)[1], axes.c2p(0, y + thickness / 2)[1]
    w, h = right - left, high - low
    radius = min(0.1, abs(w) / 2, h / 2)
    body = RoundedRectangle(corner_radius=radius, width=w, height=h, stroke_width=0).set_fill(color, 1)
    body.move_to([(left + right) / 2, (low + high) / 2, 0])
    foot = Rectangle(width=radius, height=h, stroke_width=0).set_fill(color, 1)
    foot.move_to([left + radius / 2, (low + high) / 2, 0])
    return VGroup(body, foot)


def data_line(axes, points, color, stroke=4) -> VMobject:
    """Straight segments through (x, y) data points."""
    line = VMobject(stroke_color=color, stroke_width=stroke)
    line.set_points_as_corners([axes.c2p(x, y) for x, y in points])
    return line


def legend(entries, key="line", size=26, buff=0.55) -> VGroup:
    """entries: (color, label) pairs. Labels stay in text ink; the key carries identity."""
    items = []
    for color, label in entries:
        if key == "line":
            glyph = Line(ORIGIN, RIGHT * 0.42, color=color, stroke_width=5)
        elif key == "dot":
            glyph = Dot(radius=0.075, color=color, fill_opacity=1, stroke_width=0)
        else:
            glyph = RoundedRectangle(corner_radius=0.04, width=0.24, height=0.24, stroke_width=0).set_fill(color, 1)
        items.append(VGroup(glyph, T(label, size=size)).arrange(RIGHT, buff=0.14))
    return VGroup(*items).arrange(RIGHT, buff=buff)


# ------------------------------------------------------------------ narration sync


# ------------------------------------------------- synchronization with the voice


def _letters(word: str) -> str:
    return "".join(character for character in word.lower() if character.isalnum())


def _phrase_start(words: list, target: list) -> float | None:
    """The start of the first run of timed words that reads as `target` (in letters), or None."""
    for index in range(len(words) - len(target) + 1):
        if [_letters(word[2]) for word in words[index:index + len(target)]] == target:
            return float(words[index][0])
    return None


class BeatTrack:
    """The narration clips of one scene: their length, and the time of each word."""

    def __init__(self, script: Script, scene_key: str):
        path = speech.timing_path(script.root, scene_key)
        if not path.is_file():
            raise FileNotFoundError(f"No voice clips for {scene_key} ({path}). Do: videogen tts")
        data = json.loads(path.read_text(encoding="utf-8"))
        self.scene_key = scene_key
        self.beats = script.beats[scene_key]
        self.keys = [beat.key for beat in self.beats]
        self.durations = {}
        self.words = {}
        self.entries = {}
        self.shown = {}
        for beat in self.beats:
            entry = data["beats"].get(beat.key)
            if entry is None or entry.get("text") != beat.text:
                raise RuntimeError(f"The voice clip of {scene_key}/{beat.key} is older than its text. Do: videogen tts")
            self.durations[beat.key] = float(entry["dur"])
            self.words[beat.key] = entry.get("words", [])
            self.entries[beat.key] = entry
        self.hash = track_hash(script, scene_key, data)
        self.cursor = 0

    def _tokens(self, key: str) -> list:
        """The words of clip `key` as the subtitles show them: the tokens of the script, each one
        from its first word of the voice to its last, when a rule of spoken_rules.py reads one
        token in several words ("pom.xml" read "pom dot xml"). Without a rule, they are the
        words of the voice."""
        if key not in self.shown:
            from videogen.cli import subtitle_words   # here, not at the top: the command line imports this module
            self.shown[key] = subtitle_words(self.entries.get(key, {}))
        return self.shown[key]

    def spoken_at(self, key: str, phrase: str) -> float:
        """Seconds from the start of clip `key` to the first word of `phrase`. The phrase is
        written as in narration.py, or as the voice reads it. When the clip does not say it,
        the time of its first word, if the clip says that one, else half the clip (and [cue])."""
        words = self.words.get(key, [])
        target = [_letters(word) for word in phrase.split()]
        target = [word for word in target if word]
        if target:
            found = _phrase_start(words, target)
            if found is None:
                found = _phrase_start(self._tokens(key), target)   # the phrase as the script writes it
            if found is not None:
                return found
            for word in words:
                if _letters(word[2]) == target[0]:
                    return float(word[0])
        print(f"[cue] {self.scene_key}/{key}: '{phrase}' is not in the word timings of the clip")
        return 0.5 * self.durations[key]


# --------------------------------------------------------- verification of the layout

FRAME_MARGIN = 0.1
# The lowest line of text of a screen at 1080p, with the band of the subtitles of the look of
# the template under it. The blocks place their lowest text above this line.
STAGE_BOTTOM = -2.9

# The defaults of the section `[check]` of video.toml (`config.CheckOptions`).
COVERS = 0.5          # the fill opacity from which a shape hides the text under it
VISIBLE = 0.2         # the opacity under which an object is not on the stage
INSIDE = 0.25         # the part of the box of a text that a line has to cross to be through it

TEXT_TYPES = (Tex, MathTex, Text, MarkupText, SingleStringMathTex)
NAMES = {
    "Line": "line", "Arrow": "arrow", "DashedLine": "dashed line", "VMobject": "line",
    "ArrowTriangleFilledTip": "arrow tip", "ArrowTriangleTip": "arrow tip",
    "ArrowSquareFilledTip": "arrow tip", "ArrowSquareTip": "arrow tip",
    "RoundedRectangle": "rounded box", "Rectangle": "box", "Circle": "circle", "Dot": "dot",
}
SIDES = (("left", "x"), ("bottom", "y"), ("right", "x"), ("top", "y"))


@dataclass(frozen=True)
class LayoutIssue:
    kind: str                 # "overlap", "out-of-frame", "in-band", "under-logo", "near-border", "covers", ...
    first: str
    second: str = ""

    def describe(self) -> str:
        if self.kind == "overlap":
            return f'overlap: "{self.first}" on "{self.second}"'
        if self.kind == "in-band":
            return f'in the subtitle band: "{self.first}"'
        if self.kind == "under-logo":
            return f'under the logo: "{self.first}"'
        if self.kind == "near-border":
            return f"near the border: {self.first}"
        if self.kind == "in-band-object":
            return f"in the subtitle band: {self.first}"
        if self.kind == "under-logo-object":
            return f"under the logo: {self.first}"
        if self.kind == "covers":
            return f'covers the text: {self.first} over "{self.second}"'
        if self.kind == "crosses":
            return f'crosses the text: {self.first} through "{self.second}"'
        if self.kind == "small-text":
            return f"small text: {self.first} ({self.second})"
        if self.kind == "out-of-frame":
            return f'out of frame: "{self.first}"'
        return f"out of frame: {self.first}"


def _text_lines(mobject: Mobject, inside_text: bool, found: list) -> None:
    """Collect the text lines: the highest Tex or MathTex object of each branch."""
    is_text = isinstance(mobject, (Tex, MathTex))
    if is_text and not inside_text:
        opacities = [submobject.get_fill_opacity() or 0.0 for submobject in mobject.get_family()]
        if max(opacities, default=0.0) >= 0.2:
            text = getattr(mobject, "text", None) or getattr(mobject, "tex_string", "")
            if not isinstance(text, str):
                text = " ".join(str(part) for part in text)
            corners = (mobject.get_left()[0], mobject.get_bottom()[1], mobject.get_right()[0], mobject.get_top()[1])
            found.append((text[:40], corners))
    for child in mobject.submobjects:
        _text_lines(child, inside_text or is_text, found)


def text_boxes(mobjects) -> list[tuple[str, tuple]]:
    """The visible lines of text: (text, (left, bottom, right, top)).
    Objects redrawn at each frame are not stable: they are not included."""
    found = []
    for mobject in mobjects:
        if not mobject.updaters:
            _text_lines(mobject, False, found)
    return found


def overlaps(first: tuple, second: tuple, tolerance: float = 0.05) -> bool:
    """True when two boxes share more than a thin strip. A box is (left, bottom, right, top)."""
    width = min(first[2], second[2]) - max(first[0], second[0]) - 2 * tolerance
    height = min(first[3], second[3]) - max(first[1], second[1]) - 2 * tolerance
    return width > 0 and height > 0


# ------------------------------------------------------- the objects of the stage

# One object of the stage that is not text, or one line of text.
#   kind:  "text", "shape" (filled) or "line" (strokes only)
#   unit:  the child of the mobject of the stage that holds it: the reports of the border, of
#          the logo and of the band name one object per unit
#   order: the position in the order in which the camera draws: the higher, the more on top


@dataclass
class _Part:
    kind: str
    mobject: Mobject
    parent: Mobject
    top: Mobject
    unit: Mobject
    name: str
    order: int
    box: tuple                 # (left, bottom, right, top)
    text: str = ""
    font: float | None = None
    fill: float = 0.0


def _is_text(mobject: Mobject) -> bool:
    return isinstance(mobject, TEXT_TYPES)


def _opacity(mobject: Mobject) -> float:
    """How visible one primitive is: its fill, or its stroke when it has a width. A mobject
    that is not a vector shape (the empty object Manim puts on every stage) has neither."""
    if not isinstance(mobject, VMobject):
        return 0.0
    fill = mobject.get_fill_opacity() or 0.0
    stroke = mobject.get_stroke_opacity() or 0.0 if (mobject.get_stroke_width() or 0.0) > 0 else 0.0
    return max(fill, stroke)


def _visible(mobject: Mobject) -> bool:
    return any(_opacity(member) >= VISIBLE for member in mobject.get_family())


def _box(mobject: Mobject) -> tuple:
    return (mobject.get_left()[0], mobject.get_bottom()[1], mobject.get_right()[0], mobject.get_top()[1])


def _kind(mobject: Mobject) -> str:
    return NAMES.get(type(mobject).__name__, type(mobject).__name__)


def _parts(mobjects) -> list[_Part]:
    """Every visible object on the stage: the lines of text, the filled shapes and the strokes,
    with their box and the order in which the camera draws them (the list of the family, sorted
    by the z index). A text is one object: its glyphs are not shapes. Objects redrawn at each
    frame are not stable: they are not included."""
    flat = [member for top in mobjects for member in top.get_family() if len(member.points)]
    drawn = {id(member): index for index, member in enumerate(sorted(flat, key=lambda member: member.z_index))}
    parts = []

    def order_of(mobject):
        positions = [drawn[id(member)] for member in mobject.get_family() if id(member) in drawn]
        return positions[0] if positions else -1

    def primitive(mobject, parent, top, unit, path):
        """A shape or a line of its own: the trunk of an arrow, the line of an axis, a box, a rule."""
        if not len(mobject.points) or not _visible(mobject):
            return
        fill = mobject.get_fill_opacity() or 0.0
        kind = _kind(mobject)
        name = kind if path == type(mobject).__name__ else f"{kind} in {path}"   # alone on the stage, or in a group
        parts.append(_Part("shape" if fill >= VISIBLE else "line", mobject, parent, top, unit, name, order_of(mobject),
                           _box(mobject), fill=fill))

    def walk(mobject, parent, top, unit, path, inside_text):
        if _is_text(mobject):
            if not inside_text and _visible(mobject):
                text = getattr(mobject, "text", None) or getattr(mobject, "tex_string", "")
                if not isinstance(text, str):
                    text = " ".join(str(part) for part in text)
                font = getattr(mobject, "font_size", None)
                parts.append(_Part("text", mobject, parent, top, mobject, text[:40], order_of(mobject), _box(mobject),
                                   text[:40], float(font) if isinstance(font, (int, float)) else None))
            return
        if not inside_text:
            primitive(mobject, parent, top, unit, path)
        for index, child in enumerate(mobject.submobjects):
            walk(child, mobject, top, unit, f"{path}[{index}]", inside_text)

    for top in mobjects:
        if top.updaters or not _visible(top):
            continue
        name = type(top).__name__
        if _is_text(top) or not top.submobjects:
            walk(top, top, top, top, name, False)
            continue
        primitive(top, top, top, top, name)   # an arrow or an axis: a line of its own, with a tip or ticks under it
        for index, child in enumerate(top.submobjects):
            walk(child, top, top, child, f"{name}[{index}]", False)
    return parts


def _beyond(box: tuple, limits: tuple, side: int) -> bool:
    """True when a box crosses the limit of one side (0 left, 1 bottom, 2 right, 3 top)."""
    return box[side] < -limits[side] if side < 2 else box[side] > limits[side]


def _extreme(parts: list[_Part], side: int) -> _Part:
    """The object of a unit that goes furthest towards one side."""
    return (min if side < 2 else max)(parts, key=lambda part: part.box[side])


def _samples(mobject) -> list:
    """Points along the path of a line, every 0.03 units."""
    try:
        count = max(2, int(mobject.get_arc_length() / 0.03) + 1)
        return [mobject.point_from_proportion(index / (count - 1)) for index in range(count)]
    except (ValueError, ZeroDivisionError, IndexError):
        return []


def _through(point, box: tuple) -> bool:
    """True when a point is well inside a box, not on its edge: the line passes through the text."""
    left, bottom, right, top = box
    height = top - bottom
    dx, dy = INSIDE * min(height, right - left), INSIDE * height
    return left + dx < point[0] < right - dx and bottom + dy < point[1] < top - dy


def _stage_issues(parts: list[_Part], width: float, height: float, margin: float, band: float, corner, logo: tuple,
                  border: float) -> list[LayoutIssue]:
    """The frame: the lines of text out of it, one on the other, in the band, under the logo; and
    every other object near the border of the frame, out of it, in the band and under the logo."""
    frame, near = (width / 2 - margin, height / 2 - margin) * 2, (width / 2 - border, height / 2 - border) * 2
    issues = []
    texts = [part for part in parts if part.kind == "text"]
    for text in texts:
        left, bottom, right, top = text.box
        if any(_beyond(text.box, frame, side) for side in range(4)):
            issues.append(LayoutIssue("out-of-frame", text.text))
        elif band > 0 and bottom < -height / 2 + band:
            issues.append(LayoutIssue("in-band", text.text))
        elif corner and right > corner[0] and top > corner[1]:
            issues.append(LayoutIssue("under-logo", text.text))
        elif any(_beyond(text.box, near, side) for side in range(4)):
            issues.append(LayoutIssue("near-border", f'"{text.text}"'))
    for index, text in enumerate(texts):
        for other in texts[index + 1:]:
            if overlaps(text.box, other.box):
                issues.append(LayoutIssue("overlap", text.text, other.text))
    units = {}
    for part in parts:
        if part.kind != "text":
            units.setdefault(id(part.unit), []).append(part)
    for members in units.values():
        box = (min(m.box[0] for m in members), min(m.box[1] for m in members),
               max(m.box[2] for m in members), max(m.box[3] for m in members))
        out = [side for side in range(4) if _beyond(box, frame, side)]
        limit = out or [side for side in range(4) if _beyond(box, near, side)]
        if limit:
            side = limit[0]
            issues.append(LayoutIssue("out-of-frame-object" if out else "near-border",
                                      f"{_extreme(members, side).name} at {SIDES[side][1]} = {box[side]:.2f}"
                                      f" ({SIDES[side][0]})"))
        if band > 0 and box[1] < -height / 2 + band:
            issues.append(LayoutIssue("in-band-object", f"{_extreme(members, 1).name} at y = {box[1]:.2f}"))
        if logo and overlaps(box, logo, tolerance=0):
            issues.append(LayoutIssue("under-logo-object", _extreme(members, 2).name))
    return issues


def _strike(mobject: Mobject, boxes: list[tuple]) -> bool:
    """True when a horizontal line goes from one side of the texts it passes to the other: a
    strikethrough, drawn on purpose over the words, not a line that crosses them by mistake."""
    start, end = mobject.get_start(), mobject.get_end()
    left, right = min(box[0] for box in boxes), max(box[2] for box in boxes)
    return (abs(start[1] - end[1]) < 0.02 and left - 0.12 <= min(start[0], end[0])
            and max(start[0], end[0]) <= right + 0.12)


def _text_covered_or_crossed(parts: list[_Part], arrows: bool) -> list[LayoutIssue]:
    """A filled shape drawn over a line of text that is not its own, and a line drawn over a line
    of text of another object (a line under the text, as a ring under its nodes, hides nothing)."""
    issues = []
    texts = [part for part in parts if part.kind == "text"]
    for shape in (part for part in parts if part.kind == "shape" and part.fill >= COVERS):
        left, bottom, right, top = shape.box
        for text in texts:
            x, y = (text.box[0] + text.box[2]) / 2, (text.box[1] + text.box[3]) / 2
            own = shape.parent is text.parent or shape.mobject is text.parent or text.mobject is shape.parent
            if left <= x <= right and bottom <= y <= top and shape.order > text.order and not own:
                issues.append(LayoutIssue("covers", shape.name, text.text))
    if arrows:
        for line in (part for part in parts if part.kind == "line"):
            points = _samples(line.mobject)
            hits = []
            for text in texts:
                if line.top is text.top or line.order < text.order:
                    continue   # its own label, as the line of a legend; or under the text
                if any(_through(point, text.box) for point in points):
                    hits.append(text)
            if hits and not _strike(line.mobject, [text.box for text in hits]):
                issues += [LayoutIssue("crosses", line.name, text.text) for text in hits]
    return issues


def _exempt(part: _Part) -> bool:
    """An object marked `layout_exempt = True` (a backdrop that must touch the borders of the frame), and
    what is inside it, is not checked."""
    node = part.mobject
    while node is not None:
        if getattr(node, "layout_exempt", False):
            return True
        node = getattr(node, "parent", None)
    return False


def _small_texts(parts: list[_Part], min_font: float) -> list[LayoutIssue]:
    """The lines of text under `min_font`, one report for each size: a sentence shown word by
    word, or a ruler of numbers, is a handful of reports, not one per line."""
    issues = []
    small = [part for part in parts if part.kind == "text" and part.font is not None
             and round(part.font, 2) < min_font]   # the sizes carry the noise of the floats: a 17 is a 17
    for font in dict.fromkeys(round(part.font, 1) for part in small):   # the sizes carry the noise of the floats
        lines = [part for part in small if round(part.font, 1) == font]
        if len(lines) == 1:
            issues.append(LayoutIssue("small-text", f'"{lines[0].text}"', f"size {font:g}"))
        else:
            issues.append(LayoutIssue("small-text", ", ".join(f'"{line.text}"' for line in lines[:3]),
                                      f"size {font:g}, {len(lines)} lines"))
    return issues


def layout_issues(mobjects, width: float | None = None, height: float | None = None, margin: float = FRAME_MARGIN,
                  band: float = 0.0, corner: tuple | None = None, logo: tuple | None = None,
                  options: video_config.CheckOptions | None = None) -> list[LayoutIssue]:
    """The problems of the layout at one moment, for the mobjects of the stage.

    The lines of text that go out of the frame, that are one on the other, that (with a `band`)
    are in the band at the bottom that the project keeps free for its subtitles, and that (with
    a `corner`, the bottom-left point of the zone of the logo) are under the logo. Then every
    object on the stage (a box, a card, an arrow, a rule, a table: and the text too):
    `near the border` when it is closer than `border_margin` to the border of the frame and
    `out of frame` when it crosses it, `under the logo` when it enters the box of the image of
    the logo (`logo`, from `logo_box`) plus `logo_margin`, `in the subtitle band` when its
    lowest point is below the top of the band; `covers the text` when a filled shape drawn
    over a line of text that is not its own contains its center; `crosses the text` when a line
    drawn over a line of text of another object passes well inside its box (`arrows`; a line
    under the text, a strikethrough that spans it, and its own label are fine); and `small text`
    under `min_font_size`, one report for each size. The options are the section
    `[check]` of video.toml; without them there is no project, and the objects are reported at
    the margin `margin` of the frame, as the text."""
    width = config.frame_width if width is None else width
    height = config.frame_height if height is None else height
    options = options or video_config.CheckOptions(border_margin=margin)
    if logo:
        air = options.logo_margin
        logo = (logo[0] - air, logo[1] - air, logo[2] + air, logo[3] + air)
    parts = [part for part in _parts(mobjects) if not _exempt(part)]
    issues = _stage_issues(parts, width, height, margin, band, corner, logo, options.border_margin)
    issues += _text_covered_or_crossed(parts, options.arrows)
    issues += _small_texts(parts, options.min_font_size)
    return issues


def logo_box(config: video_config.VideoConfig, width: float, height: float) -> tuple | None:
    """The box of the image of the logo in the units of a scene of `width` by `height`:
    (left, bottom, right, top). None when the project has no logo."""
    if not config.logo:
        return None
    path = (config.root / config.logo).resolve()
    if not path.is_file():
        raise LookupError(f"No image: {path}")
    with Image.open(path) as picture:
        wide = config.logo_height * picture.width / picture.height
    unit = height / 1080
    return (
        width / 2 - (style.LOGO_MARGIN + wide) * unit,
        height / 2 - (style.LOGO_MARGIN + config.logo_height) * unit,
        width / 2 - style.LOGO_MARGIN * unit,
        height / 2 - style.LOGO_MARGIN * unit,
    )


# ------------------------------------------------------------------------ the scene


def apply_background(camera, config: video_config.VideoConfig) -> None:
    """The background of the camera: the image of the project (section `[style]` of video.toml),
    or the color of the template."""
    image = style.background_image(config, camera.pixel_width, camera.pixel_height, base=BACKGROUND)
    camera.background_image = str(image) if image else None
    camera.init_background()


class NarratedScene(Scene):
    """A scene that follows its narration clips.

    Put the visuals of each beat (one or two sentences of the script) in
    `with self.beat("key"):`. The block continues for the full length of the clip, however
    long the animations are. Inside the block, `self.hold_until("key", "a phrase")` waits
    for the voice to say that phrase: use it to put a visual on the word that explains it.

    Scenes have `self.config` (video.toml), `self.lang` (the language) and `self.script`.
    """

    scene_key = ""
    lead_in = 1.3     # silence before the first clip
    lead_out = 0.9    # the time of the fade at the end
    tail = 0.3        # a pause after each clip

    def setup(self):
        self.camera.background_color = BACKGROUND
        self.root = paths.in_video()
        self.config = video_config.load(self.root)
        apply_background(self.camera, self.config)
        # The band at the bottom that the project keeps free for its subtitles, in scene units,
        # the corner of its logo for the lines of text, and the box of its image for the rest.
        self.band = self.config.subtitle_band * config.frame_height / 1080
        self.corner = style.logo_corner(self.config, config.frame_width, config.frame_height)
        self.logo = logo_box(self.config, config.frame_width, config.frame_height)
        self.lang = self.config.lang
        self.script = load_script(self.root)
        self.track = BeatTrack(self.script, self.scene_key)
        self.timeline = []
        self._beat_end = None
        self._beat_start = {}

    def construct(self):
        self.wait(self.lead_in)
        self.build()
        self.wrap_up()

    def build(self):
        raise NotImplementedError

    def wrap_up(self, fade: bool = True):
        """Fade all (or only wait), then save the real timeline for the assembly step."""
        for mobject in self.mobjects:
            mobject.clear_updaters()
        if self.mobjects and fade:
            self.play(*[FadeOut(mobject) for mobject in list(self.mobjects)], run_time=self.lead_out)
        else:
            self.wait(self.lead_out)
        leftover = self.track.keys[self.track.cursor:]
        if leftover:
            raise RuntimeError(f"{self.scene_key}: narration beats never played: {leftover}")
        out = self.root / "build" / "timing" / os.environ.get("VIDEOGEN_QUALITY", "l")
        out.mkdir(parents=True, exist_ok=True)
        payload = {
            "track_hash": self.track.hash,
            "lead_in": self.lead_in,
            "lead_out": self.lead_out,
            "total": round(self.time, 4),
            "beats": self.timeline,
        }
        (out / f"{self.scene_key}.json").write_text(json.dumps(payload, indent=1), encoding="utf-8")

    @contextmanager
    def beat(self, key: str, tail: float | None = None):
        position = self.track.cursor
        expected = self.track.keys[position] if position < len(self.track.keys) else None
        if key != expected:
            raise RuntimeError(f"{self.scene_key}: beat '{key}' is out of order (expected '{expected}')")
        start = self.time
        self._beat_end = start + self.dur(key) + (self.tail if tail is None else tail)
        self._beat_start[key] = start
        yield
        slack = self._beat_end - self.time
        if slack < -0.05:
            print(f"[pace] {self.scene_key}/{key}: the visuals are {-slack:.2f} s longer than the voice clip")
        self.pause(slack)
        for issue in layout_issues(self.mobjects, band=self.band, corner=self.corner, logo=self.logo,
                                   options=self.config.check):
            print(f"[layout] {self.scene_key}/{key}: {issue.describe()}")
        self.timeline.append([key, round(start, 4), round(self.time, 4)])
        self.track.cursor += 1

    def dur(self, key: str) -> float:
        """The length of a narration clip: use it to divide one beat into timed steps."""
        return self.track.durations[key]

    def beat_left(self, reserve: float = 0.0) -> float:
        """Seconds left in the current beat, less `reserve`."""
        return max(0.0, self._beat_end - self.time - reserve)

    def spoken_at(self, key: str, phrase: str) -> float:
        """The scene time at which the voice says `phrase` in clip `key`."""
        return self._beat_start.get(key, self.time) + self.track.spoken_at(key, phrase)

    def hold_until(self, key: str, phrase: str, lead: float = 0.0) -> float:
        """Wait until the voice says `phrase` in the clip of the current beat (no wait if
        the voice said it already). `lead` starts the wait early, so that the visual is
        complete when the voice says the phrase."""
        left = self.spoken_at(key, phrase) - lead - self.time
        self.pause(left)
        return left

    def pause(self, seconds: float) -> None:
        """Wait, unless the time is so short that it is not worth a frame."""
        if seconds > 0.08:
            self.wait(seconds)

    def title(self, key: str, until: str | None = None):
        """Show the title of the chapter, then park it at the top left. Use inside the beat
        `key`. With `until` (a phrase of the clip), the title parks on that phrase and the
        rest of the beat is available. Without `until`, the title uses the full beat."""
        number, chapter_title = self.script.chapters[self.scene_key]
        heading = T(f"{number}.\\ {chapter_title}" if number else chapter_title, size=60)
        self.play(Write(heading), run_time=1.4)
        if until:
            self.hold_until(key, until, lead=1.4)
        else:
            self.pause(self.beat_left(reserve=1.3))
        parked = heading.copy().scale(0.6).set_color(INK["muted"]).to_corner(UL, buff=0.6)
        self.play(heading.animate.scale(0.6).set_color(INK["muted"]).move_to(parked), run_time=1.1)
        self.heading = heading
        return heading

    def chapter(self, key: str):
        """Play a beat that only introduces the chapter."""
        with self.beat(key):
            return self.title(key)

    def clear_stage(self, run_time: float = 0.7, shift=DOWN * 0.1):
        """Fade all, except the title of the chapter."""
        heading = getattr(self, "heading", None)
        keep = []
        for mobject in list(self.mobjects):
            if mobject is heading:
                continue
            if mobject.updaters:
                mobject.clear_updaters()
                self.remove(mobject)   # this object is redrawn at each frame: it cannot fade
            else:
                keep.append(mobject)
        if keep:
            self.play(*[FadeOut(mobject, shift=shift) for mobject in keep], run_time=run_time)
