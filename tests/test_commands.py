"""The commands of the CLI that do not make a video: the paths in the subtitles, `brief`, `api`,
`lines` and the sheets with the moments of a beat."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from videogen import cli

VIDEO_TOML = 'title = "Test"\nlanguage = "en"\nengine = "edge-tts"\n'

NARRATION = '''
from collections import namedtuple

Beat = namedtuple("Beat", "key text visual")

SCENE_ORDER = ["ch01", "ch02"]
CHAPTERS = {"ch01": ("1", "The idea"), "ch02": ("2", "The paths")}
NARRATION = {
    "ch01": [
        Beat("a1", "One idea, in ten words or more, that explains the thing.", "A card with IDEA_ROWS; the title in COLORS."),
        Beat("a2", "A channel reads one file. It is so.", "The JSON and the window."),
    ],
    "ch02": [Beat("b1", "The voice reads pom.xml in pieces. The subtitles keep the token as it is written.", "A code window with CHANNELS_YAML.")],
}
'''

STORYBOARD = "# Storyboard\n\n| Chapter | Title | Beats |\n|---|---|---|\n| ch01 | The idea | 2 |\n| ch02 | The paths | 1 |\n"


def a_project(folder: Path, narration: str = NARRATION, data: str | None = "IDEA_ROWS = ['one', 'two']\nCOLORS = {'a': 1}\n") -> Path:
    (folder / "video.toml").write_text(VIDEO_TOML, encoding="utf-8")
    (folder / "narration.py").write_text(narration.strip() + "\n", encoding="utf-8")
    (folder / "storyboard.md").write_text(STORYBOARD, encoding="utf-8")
    if data is not None:
        (folder / "scenes").mkdir()
        (folder / "scenes" / "video_data.py").write_text(data, encoding="utf-8")
    return folder


# ------------------------------------------------------------- the paths in the subtitles

@pytest.mark.parametrize("text, words", [
    ("Open pom.xml now", ["Open", "pom", ".", "xml", "now"]),
    ("in examples/ you", ["in", "examples", "/", "you"]),
    ("reads channels.yaml,", ["reads", "channels", ".", "yaml", ","]),
    ("See examples/pom.xml, then", ["See", "examples", "/", "pom", ".", "xml", ",", "then"]),
    ("docs/schemas/journal/ has", ["docs", "/", "schemas", "/", "journal", "/", "has"]),
    ("conversations/send.", ["conversations", "/", "send", "."]),
    ("pom.xml.", ["pom", ".", "xml"]),                       # the service drops the punctuation of the token
    ("pom.xml. Then", ["pom", ".", "xml", "Then"]),          # the same, with a token after it
])
def test_a_path_in_pieces_maps_to_its_token(text, words):
    tokens = text.split()
    origin = cli._segmented(tokens, words)
    assert origin is not None and len(origin) == len(words) and origin[-1] == len(tokens) - 1
    shown = cli.subtitle_words({"text": text, "spoken": text, "words": [(0.3 * i, 0.25, word) for i, word in enumerate(words)]})
    assert [token for _start, _duration, token in shown] == tokens      # the subtitles show the tokens of the script


def test_a_token_in_pieces_goes_from_its_first_word_to_its_last_one():
    words = [(0.0, 0.25, "Open"), (0.3, 0.25, "pom"), (0.6, 0.05, "."), (0.7, 0.25, "xml"), (1.0, 0.25, "now")]
    shown = cli.subtitle_words({"text": "Open pom.xml now", "spoken": "Open pom.xml now", "words": words})
    assert [token for _s, _d, token in shown] == ["Open", "pom.xml", "now"]
    assert shown[1][1] == pytest.approx(0.65)


@pytest.mark.parametrize("text, words", [
    ("Open pom.xml now", ["Open", "pom", "dot", "xml", "now"]),        # the service says something else
    ("pom.xml", ["pom", ".", "xml", "and"]),                           # a word left over
    ("See pom.xml now", ["See", "pom", ".", "now"]),                   # a piece is missing
])
def test_when_the_words_do_not_segment_the_subtitles_show_them(text, words):
    assert cli._segmented(text.split(), words) is None
    shown = cli.subtitle_words({"text": text, "spoken": text, "words": [(0.3 * i, 0.25, word) for i, word in enumerate(words)]})
    assert [word for _start, _duration, word in shown] == words


def test_a_rule_of_spoken_rules_still_gives_the_token_to_its_words():
    words = [(0.0, 0.3, "GPT"), (0.3, 0.2, "5"), (0.5, 0.4, "punto"), (0.9, 0.2, "6"), (1.2, 0.2, "is"), (1.5, 0.3, "here")]
    shown = cli.subtitle_words({"text": "GPT-5.6 is here", "spoken": "GPT 5 punto 6 is here", "words": words})
    assert [token for _s, _d, token in shown] == ["GPT-5.6", "is", "here"]
    assert [(round(s, 3), round(d, 3)) for s, d, _t in shown] == [(0.0, 1.1), (1.2, 0.2), (1.5, 0.3)]


# ----------------------------------------------------------------------- brief

def test_brief_prints_what_one_chapter_needs(tmp_path, capsys):
    root = a_project(tmp_path)
    assert cli.cmd_brief(SimpleNamespace(root=root, chapter="ch01")) is None
    out = capsys.readouterr().out
    assert out.startswith("ch01: 1. The idea\n")
    assert "- a1 (11 words): One idea, in ten words or more, that explains the thing.\n  visual: A card with IDEA_ROWS; the title in COLORS." in out
    assert "- a2 (8 words): A channel reads one file. It is so." in out
    assert "IDEA_ROWS = ['one', 'two']" in out
    assert "COLORS = {'a': 1}" in out                     # a name in capitals of the data, even with no underscore
    assert "| ch01 | The idea | 2 |" in out and "ch02 | The Paths" not in out and "b1" not in out     # nothing of the other chapter
    assert "No spoken_rules.py." in out and "JSON" not in out.split("Data (")[1]     # an acronym is not a name of the data


def test_brief_says_what_is_missing_and_goes_on(tmp_path, capsys):
    root = a_project(tmp_path, data=None)
    cli.cmd_brief(SimpleNamespace(root=root, chapter="ch02"))
    out = capsys.readouterr().out
    assert "CHANNELS_YAML: not in video_data.py (the file is missing)" in out
    assert "| ch02 | The paths | 1 |" in out
    with pytest.raises(LookupError, match="No chapter 'ch09'"):
        cli.cmd_brief(SimpleNamespace(root=root, chapter="ch09"))


def test_brief_with_a_rule_and_a_broken_data_file(tmp_path, capsys):
    root = a_project(tmp_path, data="import no_such_module\n")
    (root / "spoken_rules.py").write_text('RULES = [(r"pom\\.xml", "pom dot xml")]\n', encoding="utf-8")
    cli.cmd_brief(SimpleNamespace(root=root, chapter="ch02"))
    out = capsys.readouterr().out
    assert "Spoken rules (spoken_rules.py):\n- 'pom\\\\.xml' -> 'pom dot xml'" in out
    assert "video_data.py does not load" in out


# ------------------------------------------------------------------------- api

def test_api_prints_the_signature_and_the_first_line_of_the_docstring(capsys):
    cli.cmd_api(SimpleNamespace(words=[]))
    out = capsys.readouterr().out
    assert "== videogen.theme\n" in out and "== videogen.blocks\n" in out
    line = next(row for row in out.splitlines() if row.startswith("card("))
    assert line.startswith("card(heading, lines=()")
    assert "-> 'LabeledBox'  # A box with a heading and lines of text: a note, a definition, a limitation." in line
    assert "second line" not in line and len(line) < 250
    assert "\n    hold_until(self, key: 'str', phrase: 'str', lead: 'float' = 0.0) -> 'float'  # Wait until the voice says `phrase`" in out
    assert "NarratedScene  # " in out and "NarratedScene(renderer" not in out     # an inherited constructor is not the API


def test_api_with_a_word_prints_only_the_names_that_contain_it(capsys):
    cli.cmd_api(SimpleNamespace(words=["card"]))
    out = capsys.readouterr().out
    assert "card(heading" in out and "cards(items" in out
    assert "== videogen.theme" not in out and "quote(" not in out


def test_lines_on_the_finished_video():
    root = Path(__file__).resolve().parents[1] / "videos" / "02-the-onering-map"
    if not (root / "narration.py").is_file():
        pytest.skip("the finished video is not in this checkout")
    done = subprocess.run(
        ["python", "-m", "videogen.cli", "lines", "--root", str(root)],
        capture_output=True, text=True, check=False,
    )
    assert done.returncode in (0, 1), done.stderr
    assert "107 beats" in done.stdout
    assert "line of one word" not in done.stdout and "short line" not in done.stdout and "last clause" not in done.stdout


# ----------------------------------------------------------------------- lines

def test_lines_flags_a_short_last_clause_and_exits_with_one(tmp_path, capsys):
    root = a_project(tmp_path)
    assert cli.cmd_lines(SimpleNamespace(root=root, chapters=[])) == 1
    out = capsys.readouterr().out
    assert "!! a2 (8 w):" in out and "last clause under 12 characters (it joins the next beat): 'It is so.'" in out
    assert "OK b1 (15 w):" in out and "2 problems" in out


def test_lines_on_a_clean_text_and_on_some_chapters(tmp_path, capsys):
    text = NARRATION.replace("A channel reads one file. It is so.", "A channel reads one file with the settings of the platform.")
    text = text.replace("A card with", "A card with")
    root = a_project(tmp_path, narration=text)
    assert cli.cmd_lines(SimpleNamespace(root=root, chapters=["ch02"])) == 0
    out = capsys.readouterr().out
    assert "== ch02" in out and "a1" not in out and "1 beats, 15 words" in out and "0 problems" in out


def test_lines_without_function_words_says_it_and_exits_with_two(tmp_path, capsys, monkeypatch):
    root = a_project(tmp_path)
    language = SimpleNamespace(function_words=frozenset())
    monkeypatch.setattr(cli.video_config, "load", lambda _root: SimpleNamespace(lang=language, language="xx"))
    assert cli.cmd_lines(SimpleNamespace(root=root, chapters=[])) == 2
    assert "cannot be predicted" in capsys.readouterr().out


# ------------------------------------------------------------- contact sheets

@pytest.mark.parametrize("film, moments", [(False, False), (True, False), (True, True)])
def test_sheet_removes_only_surplus_sheets_after_success(tmp_path, monkeypatch, film, moments):
    root = a_project(tmp_path)
    timing = root / "build" / "timing" / "l"
    timing.mkdir(parents=True)
    beats = [[f"a{number}", number * 3.0, (number + 1) * 3.0] for number in range(10)]
    timeline = timing / "ch01.json"
    timeline.write_text(json.dumps({"beats": beats}), encoding="utf-8")
    (timing / "ch02.json").write_text('{"beats": []}', encoding="utf-8")
    if film:
        film_folder = root / "out"
        film_folder.mkdir()
        video = film_folder / f"{cli.video_config.load(root).out}_480p.mp4"
        chapters = [{"start": 0.0}, {"start": 30.0}]
        (film_folder / "film.json").write_text(json.dumps({"file": video.name, "chapters": chapters}), encoding="utf-8")
    else:
        video = root / "build" / "media" / "l" / "ch01" / "videos" / "ch01.mp4"
        video.parent.mkdir(parents=True)
    video.touch()

    sheets = root / "build" / "sheets" / ("l-film" if film else "l")
    prefix = "ch01_m_" if moments else "ch01_"
    first, second = (sheets / f"{prefix}{number:02d}.png" for number in (1, 2))
    fail_montage = False

    def run_media_tool(command, *, check):
        target = Path(command[-1])
        if fail_montage and command[0] == "magick" and target.name == second.name:
            raise subprocess.CalledProcessError(1, command)
        target.write_bytes(b"failed run" if fail_montage else b"sheet")

    monkeypatch.setattr(cli.subprocess, "run", run_media_tool)
    args = SimpleNamespace(root=root, quality="l", film=film, scenes=["ch01"], moments=moments)
    cli.cmd_sheet(args)
    assert first.is_file() and second.is_file()

    other_mode = "ch01_02.png" if moments else "ch01_m_02.png"
    neighbors = [sheets / name for name in (other_mode, "ch02_02.png", f"{prefix}002.png", "ch01_notes.png")]
    other_quality = sheets.with_name("h-film" if film else "h") / second.name
    other_quality.parent.mkdir()
    neighbors.append(other_quality)
    for path in neighbors:
        path.write_bytes(b"keep")

    timeline.write_text(json.dumps({"beats": beats[:1]}), encoding="utf-8")
    video.touch()
    cli.cmd_sheet(args)
    assert list(sheets.glob(f"{prefix}[0-9][0-9].png")) == [first]
    assert all(path.read_bytes() == b"keep" for path in neighbors)

    timeline.write_text(json.dumps({"beats": beats}), encoding="utf-8")
    video.touch()
    fail_montage = True
    with pytest.raises(subprocess.CalledProcessError):
        cli.cmd_sheet(args)
    assert first.read_bytes() == b"sheet"
    assert not second.exists()

def test_sheet_with_moments_on_a_small_fake_video(tmp_path, capsys):
    root = a_project(tmp_path)
    timing = root / "build" / "timing" / "l"
    timing.mkdir(parents=True)
    beats = [["a1", 1.0, 4.0], ["a2", 4.0, 7.0], ["a3", 7.0, 10.0], ["a4", 10.0, 12.0]]
    (timing / "ch01.json").write_text(json.dumps({"beats": beats, "total": 12.0}), encoding="utf-8")
    videos = root / "build" / "media" / "l" / "ch01" / "videos"
    videos.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=640x360:d=12", "-r", "15",
                    str(videos / "ch01_fake.mp4")], check=True)
    args = SimpleNamespace(root=root, quality="l", film=False, scenes=["ch01"], moments=True)
    cli.cmd_sheet(args)
    printed = capsys.readouterr().out.split()
    sheets = root / "build" / "sheets" / "l"
    assert [Path(row).name for row in printed] == ["ch01_m_01.png", "ch01_m_02.png"]
    assert (sheets / "ch01_m_01.png").is_file() and not (sheets / "ch01_01.png").exists()   # the sheets of today are not replaced
    args.moments = False
    cli.cmd_sheet(args)
    assert Path(capsys.readouterr().out.split()[-1]).name == "ch01_01.png"
