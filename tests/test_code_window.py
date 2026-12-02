"""The block code_window: the indentation, the special characters, the room on the stage."""

from __future__ import annotations

from manim import config

from videogen import blocks
from videogen.blocks import card, code_window, statement, takeaways
from videogen.theme import INK


LINES = [
    "channels:",
    "  triggers:",
    "    - name: on_push",
    "      # the branches_{main} & more",
    "    - name: on_pull_request",
    "",
]


def left_edges(tex):
    """The left edge of the first and of the second line of a Tex that has two lines."""
    glyphs = tex[0].submobjects
    middle = tex.get_y()
    top = [glyph.get_left()[0] for glyph in glyphs if glyph.get_center()[1] > middle]
    bottom = [glyph.get_left()[0] for glyph in glyphs if glyph.get_center()[1] <= middle]
    assert top and bottom, "the text must have two lines"
    return min(top), min(bottom)


def test_indentation_is_kept():
    window = code_window("channels.yaml", LINES)
    x = [window.line(index).get_left()[0] for index in range(6)]
    assert 0.2 < x[1] - x[0] < 0.25   # two typewriter spaces at size 20
    # four spaces against two, then six against four: two cells to the right each time
    assert abs((x[2] - x[1]) - (x[1] - x[0])) < 1e-6
    assert abs((x[3] - x[2]) - (x[1] - x[0])) < 1e-6
    # four spaces against six: two cells to the left
    assert abs((x[4] - x[3]) + (x[1] - x[0])) < 1e-6
    # the first column, then one line per row; an empty line sits at the first column
    assert x[0] < x[1] < x[2] and abs(x[5] - x[0]) < 0.05
    ys = [line.get_y() for line in window.lines]
    assert ys == sorted(ys, reverse=True) and len(set(ys)) == len(LINES)


def test_tab_counts_as_four_spaces():
    window = code_window("Makefile", ["all:", "\t$(MAKE) build"])
    tab = window.line(1).get_left()[0] - window.line(0).get_left()[0]
    four = code_window("Makefile", ["all:", "    $(MAKE) build"])
    assert abs(tab - (four.line(1).get_left()[0] - four.line(0).get_left()[0])) < 1e-6
    assert tab > 4 * 0.08


def test_special_characters_appear_as_written():
    window = code_window("channels.yaml", LINES)
    line = window.line(3)
    # the line with _, #, {, } and & is set: every character is a glyph (the braces too)
    glyphs = line[0].submobjects
    body = LINES[3].strip()
    assert len(glyphs) == len(body.replace(" ", ""))
    assert line.width > 0.1 * len(body)


def test_the_lines_stay_inside_the_window_and_the_frame():
    window = code_window("channels.yaml", LINES)
    rectangle = window.frame[0]
    assert rectangle.width <= config.frame_width
    assert rectangle.get_left()[0] > -config.frame_width / 2 and rectangle.get_right()[0] < config.frame_width / 2
    for line in window.lines:
        assert line.get_left()[0] > rectangle.get_left()[0]
        assert line.get_right()[0] < rectangle.get_right()[0]
        assert line.get_bottom()[1] > rectangle.get_bottom()[1]
    # the window is as wide as its longest line: the right padding is the same as the left one
    longest = max(window.lines, key=lambda line: line.get_right()[0])
    right_pad = rectangle.get_right()[0] - longest.get_right()[0]
    left_pad = window.line(0).get_left()[0] - rectangle.get_left()[0]
    assert abs(right_pad - left_pad) < 0.01


def test_a_width_given_is_kept():
    window = code_window("x.txt", ["ab"], width=9.0)
    assert abs(window.frame[0].width - 9.0) < 1e-6
    huge = code_window("x.txt", ["a" * 200])
    assert huge.frame[0].width <= config.frame_width


def test_title_is_above_the_body():
    window = code_window("channels.yaml", LINES)
    assert window.title.get_bottom()[1] > window.body.get_top()[1]
    assert window.title.get_left()[0] > window.frame[0].get_left()[0]
    assert window.title.get_left()[0] < window.line(0).get_left()[0] + 1.0   # at the top left


def test_ten_lines_stay_above_the_subtitle_band():
    window = code_window("pom.xml", [f"    <module>m{i}_#{i}</module>" for i in range(10)])
    assert window.frame[0].get_bottom()[1] > blocks.STAGE_BOTTOM
    assert window.frame[0].get_top()[1] < 2.9   # the title of the chapter is parked at the top left
    assert len(window.lines) == 10


def test_highlight_and_line_color():
    window = code_window("channels.yaml", LINES)
    row = window.highlight(2, INK["muted"])
    assert abs(row.get_y() - window.line(2).get_y()) < 1e-6
    assert row.get_left()[0] > window.frame[0].get_left()[0] and row.get_right()[0] < window.frame[0].get_right()[0]
    assert row.get_bottom()[1] < window.line(2).get_bottom()[1] < window.line(2).get_top()[1] < row.get_top()[1]
    assert row.get_fill_opacity() == 0 and row.get_stroke_width() > 0
    assert row not in window.submobjects
    # an empty line can be highlighted too
    assert window.highlight(5).get_y() == window.line(5).get_y()
    line = window.line_color(3, "#FF0000")
    assert line is window.line(3)
    assert str(line[0][0].get_fill_color()) == "#FF0000"
    assert str(window.line(2)[0][0].get_fill_color()) == INK["primary"]


def test_a_string_with_newlines():
    window = code_window("x.txt", "a:\n  b: 1\n")
    assert len(window.lines) == 3


def test_takeaways_card_and_statement_keep_one_left_edge():
    broken = r"a long detail that the builder breaks\\here at the second line"
    points = takeaways([("Title", broken, "#ffffff")])
    first, second = left_edges(points.detail(0))
    assert abs(first - second) < 0.01
    first, second = left_edges(card("Heading", broken).label[1])
    assert abs(first - second) < 0.01
    first, second = left_edges(statement([broken])[0])
    assert abs(first - second) < 0.01


def test_code_window_keeps_two_hyphens():
    """The option of a command line has two hyphens: LaTeX makes an en dash of "--"."""
    one = blocks._code_text("-agent-dir", 20).width - blocks._code_text("agent-dir", 20).width
    two = blocks._code_text("--agent-dir", 20).width - blocks._code_text("agent-dir", 20).width
    assert abs(two - 2 * one) < 0.005 and two > 1.5 * one
