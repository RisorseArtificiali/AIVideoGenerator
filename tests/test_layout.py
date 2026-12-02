"""Tests of the layout verification: the objects of the stage, the section `[check]` of
video.toml, and the phrases of `spoken_at` when a rule reads one token in several words."""

from __future__ import annotations

import json

from manim import BLUE, DOWN, LEFT, Line, ORIGIN, RIGHT

from videogen import config as video_config
from videogen import theme
from videogen.narration import Beat, Script

OPTIONS = video_config.CheckOptions()
LOGO = (5.4, 2.4, 6.8, 3.7)   # a logo 180 pixels high, 44 from the edges, like the one of the finished videos


def kinds(mobjects, **where) -> list[str]:
    return [issue.kind for issue in theme.layout_issues(mobjects, **where)]


def at_right_edge(mobject, x: float):
    """The mobject moved so that its right edge is at `x`."""
    return mobject.move_to([x - mobject.width / 2, 0, 0])


def test_an_object_near_the_border_is_reported():
    card = at_right_edge(theme.LabeledBox("card", BLUE), 6.9)   # its frame ends 0.2 from the border
    assert "near-border" in kinds([card], options=OPTIONS)
    assert "near-border" not in kinds([card])   # without a project, the margin is the one of the frame (0.1)
    assert kinds([card], options=video_config.CheckOptions(border_margin=0.1)) == []
    issue = next(issue for issue in theme.layout_issues([card], options=OPTIONS) if issue.kind == "near-border")
    assert issue.describe() == "near the border: rounded box in LabeledBox[0] at x = 6.90 (right)"
    out = theme.slab(1, 1, BLUE).move_to([7.0, 0, 0])
    assert "out-of-frame-object" in kinds([out])
    assert "near-border" not in kinds([out], options=OPTIONS)
    text = theme.T("border").move_to([-6.9 + theme.T("border").width / 2, 0, 0])   # its left edge at -6.9
    assert "near-border" in kinds([text], options=OPTIONS)   # the lines of text too


def test_an_object_under_the_logo_is_reported():
    box = theme.slab(1.0, 0.5, BLUE).move_to([6.0, 3.0, 0])
    assert kinds([box], logo=LOGO, options=OPTIONS) == ["under-logo-object"]
    assert theme.layout_issues([box], logo=LOGO, options=OPTIONS)[0].describe() == "under the logo: rounded box"
    assert kinds([box]) == []   # without a logo
    assert kinds([theme.slab(1.0, 0.5, BLUE).move_to([6.0, 1.8, 0])], logo=LOGO, options=OPTIONS) == []   # 0.35 below
    near = theme.slab(1.0, 0.5, BLUE).move_to([6.0, 2.1, 0])   # 0.05 below the image: in its air
    assert kinds([near], logo=LOGO, options=OPTIONS) == ["under-logo-object"]
    assert kinds([near], logo=LOGO, options=video_config.CheckOptions(logo_margin=0.05)) == []
    # The lines of text keep their check, with the wider zone of the logo: a line is not reported twice.
    text = theme.T("under").move_to([6.0, 3.0, 0])
    assert kinds([text, box], logo=LOGO, corner=(5.9, 2.3), options=OPTIONS) == ["under-logo", "under-logo-object"]


def test_an_object_in_the_subtitle_band_is_reported():
    low = theme.slab(2, 0.2, BLUE).move_to([0, -3.5, 0])
    high = theme.slab(2, 0.2, BLUE).move_to([0, -2.85, 0])   # ends at -2.95: above a band that starts at -3
    assert kinds([low], band=1.0) == ["in-band-object"]
    assert theme.layout_issues([low], band=1.0)[0].describe() == "in the subtitle band: rounded box at y = -3.60"
    assert kinds([high], band=1.0) == []
    assert kinds([low]) == []   # without a band
    text = theme.T("low").move_to([0, -3.5, 0])
    assert kinds([text, low], band=1.0) == ["in-band", "in-band-object"]


def test_a_shape_over_a_text_is_reported():
    word = theme.T("port").move_to(ORIGIN)
    jar = theme.slab(1.0, 1.0, BLUE, fill=1.0).move_to(ORIGIN)
    assert kinds([word, jar], options=OPTIONS) == ["covers"]
    assert theme.layout_issues([word, jar], options=OPTIONS)[0].describe() == (
        'covers the text: rounded box over "port"')
    assert kinds([jar, word], options=OPTIONS) == []            # the text is drawn over the shape: it is its label
    assert kinds([word, theme.slab(1.0, 1.0, BLUE, fill=0.3).move_to(ORIGIN)], options=OPTIONS) == []   # a tint
    assert kinds([word, jar.shift(RIGHT * 1.5)], options=OPTIONS) == []   # the center of the text is free
    assert kinds([theme.LabeledBox("port", BLUE, fill=1.0)]) == []        # the text of a shape is its own
    assert kinds([theme.VGroup(word, jar)], options=OPTIONS) == []         # a chip: the label and its slab


def test_a_line_through_a_text_is_reported():
    word = theme.T("port").move_to(ORIGIN)
    arrow = theme.arr(LEFT * 3, RIGHT * 3, BLUE)
    assert kinds([word, arrow], options=OPTIONS) == ["crosses"]
    assert kinds([arrow, word], options=OPTIONS) == []   # the arrow is under the text: the words stay readable
    strike = Line(word.get_left(), word.get_right()).set_stroke(BLUE, 3)   # a strikethrough: on purpose
    assert kinds([word, strike], options=OPTIONS) == []
    words = theme.VGroup(theme.T("the"), theme.T("root")).arrange(RIGHT, buff=0.11)
    both = Line(words[0].get_left(), words[1].get_right()).set_stroke(BLUE, 3)   # over two words
    assert kinds([words, both], options=OPTIONS) == []
    assert theme.layout_issues([word, arrow], options=OPTIONS)[0].describe() == (
        'crosses the text: arrow through "port"')
    assert kinds([word, arrow], options=video_config.CheckOptions(arrows=False)) == []
    assert kinds([word, theme.arr(RIGHT * 0.5, RIGHT * 3, BLUE)], options=OPTIONS) == []   # starts beside it
    assert kinds([word, theme.wire([[-3, -0.4, 0], [3, -0.4, 0]], BLUE)], options=OPTIONS) == []   # under its box
    assert kinds([theme.legend([(BLUE, "one")])], options=OPTIONS) == []   # a legend line does not cross its label
    assert kinds([theme.VGroup(word, arrow)], options=OPTIONS) == []       # the same object: its own label


def test_small_text_is_reported():
    assert kinds([theme.T("tiny", size=14)], options=OPTIONS) == ["small-text"]
    report = theme.layout_issues([theme.T("tiny", size=14)], options=OPTIONS)[0].describe()
    assert report == 'small text: "tiny" (size 14)'
    assert kinds([theme.M("x", size=15)], options=OPTIONS) == ["small-text"]
    assert kinds([theme.T("small", size=17)], options=OPTIONS) == []
    assert kinds([theme.T("small", size=30).scale(0.5)], options=OPTIONS) == ["small-text"]   # 15 after scaling
    sentence = theme.VGroup(theme.T("one", size=24), theme.T("tiny", size=14), theme.T("two", size=14)).arrange(DOWN)
    assert kinds([sentence], options=OPTIONS) == ["small-text"]   # one report for each size, not one per line
    report = theme.layout_issues([sentence], options=OPTIONS)[0].describe()
    assert report == 'small text: "tiny", "two" (size 14, 2 lines)'
    assert kinds([theme.T("tiny", size=14)], options=video_config.CheckOptions(min_font_size=12)) == []


def test_the_section_check_of_the_configuration(tmp_path):
    defaults = video_config.CheckOptions()
    assert defaults == video_config.CheckOptions(border_margin=0.25, logo_margin=0.1, arrows=True, min_font_size=16.0)
    wrong = {"border_margin": "wide", "logo_margin": -1, "arrows": "no", "min_font_size": None}
    for section in (None, "yes", [], wrong, {"border_margin": True}):
        assert video_config._check_options(section) == defaults, section
    given = {"border_margin": 0.4, "logo_margin": 0, "arrows": False, "min_font_size": 20}
    assert video_config._check_options(given) == video_config.CheckOptions(0.4, 0.0, False, 20.0)
    (tmp_path / "video.toml").write_text('title = "Prova"\n[check]\nborder_margin = 0.4\narrows = false\n',
                                         encoding="utf-8")
    assert video_config.load(tmp_path).check == video_config.CheckOptions(border_margin=0.4, arrows=False)
    (tmp_path / "video.toml").write_text('title = "Prova"\n', encoding="utf-8")
    assert video_config.load(tmp_path).check == defaults
    (tmp_path / "video.toml").write_text('title = "Prova"\n[check]\nborder_margin = "wide"\nmin_font_size = "17"\n',
                                         encoding="utf-8")
    assert video_config.load(tmp_path).check == defaults


def test_spoken_at_finds_a_phrase_written_as_in_the_script(tmp_path, capsys):
    beat = Beat("a1", "the root pom.xml", "")
    script = Script(root=tmp_path, order=["ch00"], chapters={"ch00": ("", "")}, beats={"ch00": [beat]})
    timing = tmp_path / "build" / "timing"
    timing.mkdir(parents=True)
    timing.joinpath("ch00.json").write_text(json.dumps({"beats": {"a1": {
        "text": "the root pom.xml", "spoken": "the root pom dot xml", "dur": 2.0,
        "words": [[0.0, 0.3, "the"], [0.3, 0.3, "root"], [0.6, 0.2, "pom"], [0.8, 0.2, "dot"], [1.0, 0.3, "xml"]],
    }}}), encoding="utf-8")
    track = theme.BeatTrack(script, "ch00")
    assert track.spoken_at("a1", "root pom.xml") == 0.3          # written as in narration.py
    assert track.spoken_at("a1", "the root pom.xml") == 0.0
    assert track.spoken_at("a1", "pom.xml") == 0.6
    assert track.spoken_at("a1", "root pom dot xml") == 0.3      # written as the voice reads it, as before
    assert track.spoken_at("a1", "root pom.xml today") == 0.3    # a token not in the clip: the first word, as before
    assert track.spoken_at("a1", "in the root pom.xml") == 1.0   # nothing of it in the clip: half the clip, and [cue]
    assert "[cue] ch00/a1: 'in the root pom.xml'" in capsys.readouterr().out


def test_a_backdrop_that_must_touch_the_borders_is_not_reported():
    from videogen import theme
    from videogen import config as video_config
    backdrop = theme.Rectangle(width=20, height=12, color=theme.INK["grid"])
    word = theme.T("over it", size=20).move_to([1.0, 0.5, 0])
    group = theme.VGroup(backdrop, word)
    assert theme.layout_issues([group], options=video_config.CheckOptions()) != []
    backdrop.layout_exempt = True
    assert theme.layout_issues([group], options=video_config.CheckOptions()) == []
