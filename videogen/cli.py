"""The command line. `videogen --help` shows the commands; `videogen <command> --help` the options."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

import numpy as np

from videogen import __version__, langs, paths, speech, voices
from videogen import config as video_config
from videogen import subtitles
from videogen.narration import load_script
from videogen.tts import ENGINES, SAMPLE_RATE, get_engine, load_env

# quality -> (Manim flag, name for the output file)
QUALITIES = {"l": ("-ql", "480"), "m": ("-qm", "720"), "h": ("-qh", "1080")}   # flag, name for files
NOISE = re.compile(r"SyntaxWarning|re\.match|^\s*$|Manim Community|^\s+│|^\s+╭|^\s+╰|^\s+\S+\.py:\d+$")
SCENE_FILE = re.compile(r"^(ch\d{2})_.*\.py$")

LATEX_TEST = (
    "import tempfile, manim\n"
    "manim.config.media_dir = tempfile.mkdtemp()\n"
    "manim.config.verbosity = 'WARNING'\n"
    "from manim import MathTex\n"
    "print('LATEX_OK' if MathTex(r'\\frac{1}{2}').width > 0 else 'LATEX_FAIL')\n"
)


def tool_env(root: Path, quality: str) -> dict:
    """The environment of the child processes: the tools on the PATH, and the video folder."""
    env = dict(os.environ)
    extra = [str(folder) for folder in (paths.tex_bin(), paths.venv_bin()) if folder and folder.is_dir()]
    env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
    env["VIDEO_ROOT"] = str(root)
    env["VIDEOGEN_QUALITY"] = quality
    env["PYTHONPATH"] = os.pathsep.join([str(paths.template_root()), env.get("PYTHONPATH", "")])
    env["PYTHONWARNINGS"] = "ignore"   # the dependencies of Manim show SyntaxWarning at import
    return env


def scene_files(root: Path, script, scenes: list[str] | None = None) -> dict[str, Path]:
    """The files of the scenes, scenes/<scene>_*.py. Without `scenes`, the file of each scene of
    the script must be there. With `scenes`, only theirs: a command on some scenes operates
    while the other scenes are not written yet (the skill writes them at the same time)."""
    found = {}
    for path in sorted((root / "scenes").glob("ch*.py")):
        match = SCENE_FILE.match(path.name)
        if match:
            if match.group(1) in found:
                raise RuntimeError(f"Two scene files for {match.group(1)}: {found[match.group(1)].name} and {path.name}. Keep one.")
            found[match.group(1)] = path
    wanted = script.order if scenes is None else scenes
    missing = [scene for scene in wanted if scene not in found]
    if missing:
        raise RuntimeError(f"No scene file for: {', '.join(missing)}. The file name is scenes/<scene>_<name>.py, for example scenes/ch02_idea.py.")
    return found


def scene_class(path: Path) -> str:
    match = re.search(r"^class (\w+)\(NarratedScene\)", path.read_text(encoding="utf-8"), re.MULTILINE)
    if not match:
        raise RuntimeError(f"{path.name} has no class that inherits from NarratedScene: `class Name(NarratedScene):`.")
    return match.group(1)


def run_scenes(root: Path, script, scenes, quality: str, jobs: int, dry_run: bool = False, log=print) -> dict:
    """Render scenes with Manim, in parallel. With `dry_run` there is no video: the scenes
    only run, and report layout, cue and pace problems."""
    files = scene_files(root, script, scenes)
    env = tool_env(root, "dry" if dry_run else quality)
    tag = "dry" if dry_run else quality
    results = {}

    def one(scene: str):
        media = root / "build" / "media" / tag / scene
        command = [
            sys.executable, "-m", "manim", "--dry_run" if dry_run else QUALITIES[quality][0], "--disable_caching",
            "-v", "WARNING", "--progress_bar", "none", "--media_dir", str(media), str(files[scene]), scene_class(files[scene]),
        ]
        started = time.time()
        done = subprocess.run(command, env=env, capture_output=True, text=True)
        return scene, done, time.time() - started

    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for scene, done, seconds in pool.map(one, scenes):
            output = [line for line in (done.stdout + "\n" + done.stderr).splitlines() if line.strip() and not NOISE.search(line)]
            if done.returncode != 0:
                output = output[-25:]
            results[scene] = {"code": done.returncode, "seconds": seconds, "output": output}
    stats = {"layout": 0, "cue": 0, "pace": 0, "failed": []}
    for scene in scenes:
        result = results[scene]
        counts = {"layout": 0, "cue": 0, "pace": 0}
        for line in result["output"]:
            for kind in counts:
                if line.startswith(f"[{kind}]"):
                    counts[kind] += 1
            if line.startswith("["):
                log("  " + line)
        if result["code"] != 0:
            stats["failed"].append(scene)
            log(f"  FAILED {scene} (exit {result['code']}):")
            for line in result["output"]:
                log("    " + line[:200])
        else:
            log(f"{scene}: {'dry run' if dry_run else 'rendered'} in {result['seconds']:.0f} s, "
                f"{counts['layout']} layout, {counts['cue']} cue, {counts['pace']} pace")
        for kind in counts:
            stats[kind] += counts[kind]
    return stats


# ------------------------------------------------------------------------- commands


def cmd_tts(args):
    config = video_config.load(args.root)
    script = load_script(config.root)
    engine = get_engine(config.engine)
    speech.synthesize(script, config, engine, scenes=args.scenes or None, force=args.force, workers=args.workers)
    print(f"Voice clips ready: {script.beat_count} beats, {config.resolved_voice}, {config.rate}")


def cmd_check(args):
    config = video_config.load(args.root)
    script = load_script(config.root)
    print(f"Layout verification of {', '.join(args.scenes or script.order)} (no video):")
    stats = run_scenes(config.root, script, args.scenes or script.order, "l", args.jobs, dry_run=True)
    total = stats["layout"] + stats["cue"] + stats["pace"]
    print(f"{stats['layout']} layout problems, {stats['cue']} phrases not found, {stats['pace']} beats longer than the voice."
          + ("" if total or stats["failed"] else " The scenes are clean."))
    return 1 if total or stats["failed"] else 0


def cmd_render(args):
    config = video_config.load(args.root)
    script = load_script(config.root)
    stats = run_scenes(config.root, script, args.scenes or script.order, args.quality, args.jobs)
    if stats["failed"]:
        print(f"Not rendered: {', '.join(stats['failed'])}")
        return 1
    print(f"Rendered {len(args.scenes or script.order)} scenes at {QUALITIES[args.quality][1]}p in {config.root / 'build' / 'media' / args.quality}")
    return 0


def scene_videos(root: Path, quality: str, scene: str) -> list[Path]:
    folder = root / "build" / "media" / quality / scene / "videos"
    return sorted((path for path in folder.rglob("*.mp4") if path.is_file()), key=lambda path: path.stat().st_mtime) if folder.is_dir() else []


def video_length(path: Path) -> tuple[float, float]:
    """The exact length of a video: frames divided by the frame rate."""
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
         "stream=nb_read_frames,r_frame_rate", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout)["streams"][0]
    rate = Fraction(probe["r_frame_rate"])
    return int(probe["nb_read_frames"]) / rate, 1 / rate


def cmd_assemble(args):
    config = video_config.load(args.root)
    script = load_script(config.root)
    language = config.lang
    quality = args.quality
    out = config.root / "out"
    out.mkdir(exist_ok=True)
    film, parts, chapters, words = [], [], [], []
    cursor = 0.0
    print("Scene videos on the timeline:")
    for scene in script.order:
        timing = speech.load_timing(config.root, scene)
        timeline_path = config.root / "build" / "timing" / quality / f"{scene}.json"
        if not timeline_path.is_file():
            raise RuntimeError(f"{scene}: no timeline at quality '{quality}'. Do: videogen render --quality {quality} {scene}")
        actual = json.loads(timeline_path.read_text(encoding="utf-8"))
        if actual["track_hash"] != speech.track_hash(script, scene, timing):
            raise RuntimeError(f"{scene}: the video is older than the narration. Do: videogen render --quality {quality} {scene}")
        videos = scene_videos(config.root, quality, scene)
        if not videos:
            raise RuntimeError(f"{scene}: no video at quality '{quality}'. Do: videogen render --quality {quality} {scene}")
        video = videos[-1]
        if video.stat().st_mtime < timeline_path.stat().st_mtime - 5:
            raise RuntimeError(f"{scene}: the video is older than its timeline. Do: videogen render --quality {quality} {scene}")
        length, frame = video_length(video)
        if abs(length - actual["total"]) > 1.5 * frame:
            raise RuntimeError(f"{scene}: the video is {length:.3f} s long, its timeline {actual['total']:.3f} s. Do: videogen render --quality {quality} {scene}")
        track = np.zeros(int(round(length * SAMPLE_RATE)), dtype=np.float32)
        for key, start, _end in actual["beats"]:
            clip = speech.read_wav(speech.clip_path(config.root, scene, key))
            offset = int(round(start * SAMPLE_RATE))
            if offset + len(clip) > len(track):
                raise RuntimeError(f"{scene}/{key}: the voice clip does not fit in its beat.")
            track[offset:offset + len(clip)] += clip
            # The subtitles show the tokens of the script, as they are written.
            for word_start, word_duration, text in subtitle_words(timing["beats"][key]):
                words.append((cursor + start + word_start, word_duration, text))
        film.append(track)
        parts.append(video)
        number, title = script.chapters[scene]
        chapters.append((cursor, f"{number}. {title}" if number else title or language.text["opening"]))
        print(f"  {scene}: {length:7.2f} s, starts at {cursor:7.2f} s")
        cursor += length

    with tempfile.TemporaryDirectory() as tmp:
        listing = Path(tmp) / "concat.txt"
        listing.write_text("".join(f"file '{path}'\n" for path in parts), encoding="utf-8")
        silent = Path(tmp) / "video_only.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(silent)], check=True)
        voice = out / "voice.wav"
        speech.write_wav(voice, np.concatenate(film))
        final = out / f"{config.out}_{QUALITIES[quality][1]}p.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(silent), "-i", str(voice), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
             "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", "-shortest", str(final)],
            check=True,
        )
    cues = subtitles.group_cues(words, language.function_words)
    stem = f"{config.out}_{QUALITIES[quality][1]}p"
    if config.subtitles:
        # The subtitles are drawn into the film (section `[subtitles]` of video.toml), and no
        # file of subtitles stays with the film: a player looks for one next to the film and in
        # the folders under it, and shows it over the subtitles that are in the film.
        for stale in (out / f"{stem}.srt", out / f"{stem}.ass"):
            stale.unlink(missing_ok=True)
    else:
        (out / f"{stem}.srt").write_text(subtitles.srt_text(cues, cursor), encoding="utf-8")
    if config.subtitles:
        fonts = config.root / config.subtitles.fonts if config.subtitles.fonts else None
        factor = subtitles.letters_factor(config.subtitles.font, fonts)
        work = config.root / "build" / "subtitles"   # the .ass file is a step of the work: it stays here
        work.mkdir(parents=True, exist_ok=True)
        ass = work / f"{stem}.ass"
        ass.write_text(subtitles.ass_text(cues, config.subtitles, cursor, factor), encoding="utf-8")
        subtitles.burn(final, ass, fonts)
    def clock(seconds: float) -> str:
        return f"{int(seconds // 60):02d}:{seconds % 60:05.2f}".replace(".", language.decimal_separator)

    (out / "chapters.txt").write_text("".join(f"{clock(start)} {title}\n" for start, title in chapters), encoding="utf-8")
    (out / "film.json").write_text(json.dumps(
        {"file": final.name, "duration": round(cursor, 3), "chapters": [{"start": round(start, 3), "title": title} for start, title in chapters]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{final}\n{cursor / 60:.1f} minutes, {len(cues)} subtitle lines. Files in {out}")


def _origins(written: list[str], spoken: list[str]) -> list[int] | None:
    """For each word that the voice reads, the index of the token of the script that it comes
    from. None when the correspondence is not sure."""
    from difflib import SequenceMatcher

    origin = []
    for tag, first, last, _from, to in SequenceMatcher(None, written, spoken, autojunk=False).get_opcodes():
        if tag == "equal":
            origin += range(first, last)
        elif tag == "replace" and last - first == 1:
            origin += [first] * (to - _from)           # one token of the script, read in several words
        elif tag != "delete":                          # "delete": a token that the rules take out
            return None
    return origin


_PUNCT = ".,;:!?"


def _segmented(written: list[str], spoken: list[str]) -> list[int] | None:
    """Map the words of the voice service to the tokens of the script when the service gives
    more words than the tokens and no rule is involved: a written path comes back in pieces
    ("pom.xml" as "pom", ".", "xml"; "examples/" as "examples", "/"). The words are joined in
    order, and each token must be equal to the concatenation of its words; a punctuation at the
    end of the token is tolerated when the service gives it as a word of its own or drops it.
    When the whole sequence segments cleanly, return for each word the index of its token (as
    `_origins`); None when it does not."""
    origin, position = [], 0
    for index, token in enumerate(written):
        joined, first = "", position
        while position < len(spoken) and token.startswith(joined + spoken[position]):
            joined += spoken[position]
            position += 1
        if not _ends_token(joined, token):
            return None
        origin += [index] * (position - first)
    return origin if position == len(spoken) else None


def _ends_token(joined: str, token: str) -> bool:
    """`joined` is the token, or the token without its last character, a punctuation."""
    return joined == token or (len(token) == len(joined) + 1 and token[:-1] == joined and token[-1] in _PUNCT)


def subtitle_words(entry: dict) -> list[tuple[float, float, str]]:
    """The timed words of one beat, for the subtitles: (start, duration, token). The subtitles
    show the tokens of the script as they are written. The voice reads the text after the rules
    of `spoken_rules.py`: a rule can change one token in several words ("GPT-5.6" becomes
    "GPT 5 punto 6"), and the engine gives its own words, usually without the punctuation. A
    token of the script goes from its first word to its last one. When the words of the voice do
    not correspond to the tokens, the subtitles show the words of the voice. Without a rule, the
    service can also give a written path in pieces ("pom.xml" as "pom", ".", "xml"): then the
    words are mapped to the tokens by segmentation (`_segmented`)."""
    words = [(float(start), float(duration), word) for start, duration, word in entry.get("words", [])]
    written = (entry.get("text") or "").split()
    spoken = (entry.get("spoken") or "").split()
    if len(spoken) == len(words):
        origin = _origins(written, spoken)     # the voice read the text after the rules, one word for each token
    elif written == spoken and len(written) == len(words):
        origin = list(range(len(written)))     # no rule changed the tokens, and the voice gives one word for each
    elif written == spoken and len(words) > len(written):
        origin = _segmented(written, [word for _start, _duration, word in words])   # a path read in pieces, no rule
    else:
        origin = None                          # the engine gives other words: the subtitles show them
    if origin is None:
        return words
    shown, index = [], 0
    while index < len(origin):
        last = index
        while last + 1 < len(origin) and origin[last + 1] == origin[index]:
            last += 1
        start, _duration, _word = words[index]
        shown.append((start, words[last][0] + words[last][1] - start, written[origin[index]]))
        index = last + 1
    return shown


def cmd_script(args):
    """script.md: the narration with time codes, for the user and for a new voice."""
    config = video_config.load(args.root)
    script = load_script(config.root)
    language = config.lang
    text = language.text
    cursor, rows = 0.0, []

    def clock(seconds: float) -> str:
        return f"{int(seconds // 60):02d}:{seconds % 60:05.2f}".replace(".", language.decimal_separator)

    for scene in script.order:
        timeline_path = config.root / "build" / "timing" / (args.quality or "") / f"{scene}.json"
        if not timeline_path.is_file():
            print(f"No timeline for {scene} at quality '{args.quality}'. The time codes start from zero for each chapter.")
        timeline = json.loads(timeline_path.read_text(encoding="utf-8")) if timeline_path.is_file() else {"beats": [[beat.key, 0.0, 0.0] for beat in script.beats[scene]], "total": 0.0}
        starts = {key: start for key, start, _end in timeline["beats"]}
        timing = speech.load_timing(config.root, scene)["beats"]
        number, title = script.chapters[scene]
        heading = f"{number}. {title}" if number else (title or text["opening"])
        rows.append(f"\n## {heading}  ({clock(cursor)})\n")
        rows.append(f"| {text['id']} | {text['start']} | {text['narration']} | {text['duration']} | {text['on_screen']} |")
        rows.append("|---|---|---|---|---|")
        for beat in script.beats[scene]:
            start = cursor + starts.get(beat.key, 0.0)
            seconds = f"{timing[beat.key]['dur']:.1f}".replace(".", language.decimal_separator)
            rows.append(f"| {beat.key} | {clock(start)} | {beat.text} | {seconds} | {beat.visual} |")
        cursor += timeline["total"]
    voice = f"{config.resolved_voice} ({config.engine}, {config.rate})"
    header = (
        f"# {config.title}: {text['script_title']}\n\n"
        f"- {text['duration']}: {int(cursor // 60)} min {cursor % 60:.0f} s\n"
        f"- {text['voice']}: {voice}\n"
        f"- {len(script.order)} {text['chapters']}, {script.beat_count} {text['beats']}\n\n"
        f"{text['note']}\n"
    )
    target = config.root / "script.md"
    target.write_text(header + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"{target} ({int(cursor // 60)} min {cursor % 60:.0f} s, {script.beat_count} beats)")


def assembled_film(config, quality: str, script) -> tuple[Path, dict[str, float]]:
    """The film of `out/` at a quality, and the time at which each scene starts in it. The film
    must be at that quality, made from this narration, and newer than the videos of the scenes."""
    out = config.root / "out"
    film = out / f"{config.out}_{QUALITIES[quality][1]}p.mp4"
    record = out / "film.json"
    if not film.is_file() or not record.is_file():
        raise RuntimeError(f"No film at quality '{quality}' in {out}. Do: videogen assemble --quality {quality}")
    data = json.loads(record.read_text(encoding="utf-8"))
    if data["file"] != film.name or len(data["chapters"]) != len(script.order):
        raise RuntimeError(f"The film in {out} is not a film of this narration at quality '{quality}'. "
                           f"Do: videogen assemble --quality {quality}")
    for scene in script.order:
        timeline_path = config.root / "build" / "timing" / quality / f"{scene}.json"
        if film.stat().st_mtime < timeline_path.stat().st_mtime - 5:
            raise RuntimeError(f"The film is older than the video of {scene}. "
                               f"Do: videogen assemble --quality {quality}")
    return film, {scene: chapter["start"] for scene, chapter in zip(script.order, data["chapters"])}


def cmd_sheet(args):
    """One frame at the end of each beat, in contact sheets: to verify the visuals fast. With
    `--film`, the frames come from the film in `out/`: they show the subtitles. With
    `--moments`, three frames per beat (0.4 s after its start, the middle, the end) in sheets of
    three beats, one row for each: the states in the middle of a beat."""
    config = video_config.load(args.root)
    script = load_script(config.root)
    out = config.root / "build" / "sheets" / (f"{args.quality}-film" if args.film else args.quality)
    out.mkdir(parents=True, exist_ok=True)
    width, columns, per_sheet = (768, 3, 9) if args.quality == "l" else (960, 2, 8)
    if args.moments:
        columns, per_sheet = 3, 9
    film, starts = assembled_film(config, args.quality, script) if args.film else (None, {})
    for scene in args.scenes or script.order:
        videos = [film] if film else scene_videos(config.root, args.quality, scene)
        timeline_path = config.root / "build" / "timing" / args.quality / f"{scene}.json"
        if not videos or not timeline_path.is_file():
            print(f"{scene}: no video at quality '{args.quality}'")
            continue
        actual = json.loads(timeline_path.read_text(encoding="utf-8"))
        base = starts.get(scene, 0.0)
        wanted = []                                     # (key of the beat, time of the frame)
        for key, start, end in actual["beats"]:
            if args.moments:
                wanted += [(key, base + start + 0.4), (key, base + (start + end) / 2), (key, base + max(0.0, end - 0.3))]
            else:
                wanted.append((key, max(0.0, base + end - 0.3)))
        prefix = f"{scene}_m_" if args.moments else f"{scene}_"
        # Write the whole set before replacing any previous sheets for this scene.
        with tempfile.TemporaryDirectory(dir=out) as folder:
            tmp = Path(folder)
            frames = []
            for key, stamp in wanted:
                target = tmp / f"{key}_at_{stamp:05.1f}s.png"   # the label under the frame: key and time
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{stamp:.3f}", "-i", str(videos[-1]), "-frames:v", "1", "-vf", f"scale={width}:-1", str(target)], check=True)
                frames.append(target)
            sheets = []
            for index in range(0, len(frames), per_sheet):
                number = index // per_sheet + 1
                sheet = out / f"{prefix}{number:02d}.png"
                subprocess.run(
                    ["magick", "montage", "-label", "%t", *map(str, frames[index:index + per_sheet]), "-tile", f"{columns}x",
                     "-geometry", "+6+6", "-background", "#0b0f12", "-fill", "white", "-pointsize", "18", str(tmp / sheet.name)],
                    check=True,
                )
                sheets.append(sheet)
            for sheet in sheets:
                (tmp / sheet.name).replace(sheet)

        current = {sheet.name for sheet in sheets}
        generated = re.compile(rf"{re.escape(prefix)}(?:0[1-9]|[1-9][0-9]+)\.png")
        for previous in out.iterdir():
            if previous.name not in current and generated.fullmatch(previous.name) and previous.is_file():
                previous.unlink(missing_ok=True)
        for sheet in sheets:
            print(sheet)


def cmd_voice_adopt(args):
    config = video_config.load(args.root)
    script = load_script(config.root)
    adopted, skipped = speech.adopt_recordings(script, config, Path(args.folder), force=args.force)
    print(f"{adopted} beats adopted, {skipped} skipped. The scenes follow the new length of the clips when they render again.")


def cmd_voice_prepare(args):
    """Make a voice for the engine omnivoice from your recordings: the pauses become short, and the
    voice goes to the folder `voices` with its transcript and, with --rate, its speed."""
    voices.prepare(args.root, args.name, [Path(recording) for recording in args.recordings], args.text,
                    rate=args.rate, cut=args.pauses == "cut", force=args.force)


def cmd_voice_compare(args):
    """Make the voices of omnivoice read test sentences: one file to listen, the measures of the
    pace of each voice, and the verification of the recognizer on each clip."""
    engine = ENGINES["omnivoice"]
    status = engine.status()
    if not status.available:
        raise RuntimeError(f"The engine omnivoice is not available: {status.detail}")
    language = langs.get(args.language)
    sentences = voices.sentences_of(args.text, language)

    def listener():
        """The recognizer, when the comparison needs it: after it verifies the voices."""
        try:
            return _recognizer(args.model, args.threads)
        except Exception as error:      # the file to listen is the product: without the recognizer, the clips are not verified
            print(f"NOTE: {error} The clips are not verified.")
            return None
    return voices.compare(engine, args.voices, sentences, rates=voices.rates_of(args.rates), root=args.root, language=language,
                          out=args.out, labels=ENGINES["edge-tts"] if args.labels else None,
                          recognizer=None if args.no_check else listener, similarity=_similarity, threshold=args.threshold)


def cmd_options(args):
    """The data for the menus of the skill: languages, engines, voices."""
    data = {
        "template": str(paths.template_root()), "version": __version__,
        "videogen": str(paths.template_root() / "tools" / "videogen"), "tools": str(paths.tools_root()),
        "languages": [], "engines": [],
    }
    for code, language in langs.LANGS.items():
        data["languages"].append({"code": code, "name": language.name, "voices": {engine.id: engine.voices(language) for engine in ENGINES.values()}})
    for engine in ENGINES.values():
        status = engine.status()
        data["engines"].append({"id": engine.id, "name": engine.name, "available": status.available, "detail": status.detail,
                                "optional": engine.optional, "voices_help": engine.voices_help})
    if args.online:
        online = {}
        for code in langs.LANGS:
            try:
                online[code] = [voice["ShortName"] for voice in ENGINES["edge-tts"].online_voices(code)]
            except Exception as error:   # no connection: the menus use the default voices
                online[code] = []
                print(f"No online voices for {code}: {error}", file=sys.stderr)
        data["online_voices"] = online
    print(json.dumps(data, indent=1, ensure_ascii=False))


def cmd_new(args):
    folder = Path(args.folder).resolve()
    if folder.exists() and any(folder.iterdir()):
        raise RuntimeError(f"{folder} is not empty. `videogen new` needs a new or empty folder.")
    if args.language not in langs.LANGS:
        raise ValueError(f"Unknown language '{args.language}'. Available: {', '.join(langs.LANGS)}")
    if args.engine not in ENGINES:
        raise ValueError(f"Unknown engine '{args.engine}'. Available: {', '.join(ENGINES)}")
    # A voice can have its speed (the file voices/<name>.toml of omnivoice): the project starts with it.
    rate = ENGINES[args.engine].default_rate(args.voice, folder)
    config = video_config.VideoConfig(root=folder, title=args.title or folder.name, language=args.language, engine=args.engine,
                                      voice=args.voice, rate=rate or "+0%")
    text = config.lang.text
    templates = paths.template_root() / "videogen" / "templates"
    for source in sorted(templates.rglob("*.tmpl")):
        relative = source.relative_to(templates).as_posix()[:-5]
        content = source.read_text(encoding="utf-8")
        for name, value in {"__TITLE__": config.title, "__LANGUAGE__": config.language, "__SLUG__": config.out,
                            "__BEAT_1__": text["beat_1"], "__VISUAL_1__": text["visual_1"],
                            "__BEAT_2__": text["beat_2"], "__VISUAL_2__": text["visual_2"]}.items():
            content = content.replace(name, value)
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    configuration = video_config.render(config) + video_config.look_text(folder.resolve())
    (folder / paths.CONFIG_NAME).write_text(configuration, encoding="utf-8")
    (folder / ".gitignore").write_text("build/\nout/\nscript.md\n", encoding="utf-8")
    print(f"Video project in {folder}: narration.py, scenes/ch00_intro.py, {paths.CONFIG_NAME}")
    if rate:
        print(f"Rate {rate}: the speed of the voice {config.resolved_voice}, from voices/{config.resolved_voice}.toml. "
              f"Change `rate` in {paths.CONFIG_NAME} for this video only.")
    print("Next: videogen extract <url>  (optional), then write narration.py and the scenes, then videogen tts, check, render, assemble.")


def fetch(url: str, timeout: int = 60) -> bytes:
    import urllib.request

    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AIVideoGenerator"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def cmd_extract(args):
    """A web article (or a local file) to text and figures, in build/source."""
    root = _video_root_or_here(args.root)
    out = root / "build" / "source"
    figures = out / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    source = args.source
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            import trafilatura
    except ImportError as error:
        raise RuntimeError("The package trafilatura is not installed. Do: uv pip install -e '.[extract]' in the template folder") from error
    source_language = ""
    if re.match(r"https?://", source):
        html = fetch(source).decode("utf-8", errors="replace")
        found = re.search(r"<html[^>]+lang=[\"']([A-Za-z-]+)", html)
        source_language = found.group(1).split("-")[0].lower() if found else ""
        document = trafilatura.extract(html, output_format="markdown", include_images=True, include_links=True, with_metadata=True)
        if not document:
            raise RuntimeError("The page has no readable article text. The site can need a login, or it can block the download. Read it with your tools and save the text in build/source/article.md.")
        header = f"source: {source}\n"
        raw = html
    else:
        path = Path(source)
        if not path.is_file():
            raise LookupError(f"No file: {path}")
        header = f"source: {path.resolve()}\n"
        if path.suffix.lower() in (".html", ".htm"):
            raw = path.read_text(encoding="utf-8", errors="replace")
            document = trafilatura.extract(raw, output_format="markdown", include_images=True, include_links=True, with_metadata=True) or ""
        elif path.suffix.lower() == ".pdf":
            if not shutil.which("pdftotext"):
                raise RuntimeError("For a PDF, install poppler-utils (pdftotext), or change the PDF to text with your tools.")
            document = subprocess.run(["pdftotext", "-layout", str(path), "-"], check=True, capture_output=True, text=True).stdout
            raw = ""
        else:
            document = path.read_text(encoding="utf-8", errors="replace")
            raw = ""
    if source_language:
        header += f"language of the source: {source_language}\n"
    (out / "article.md").write_text(header + document + "\n", encoding="utf-8")
    urls = []
    for url in re.findall(r"!\[[^\]]*\]\(([^)\s]+)", document):
        if url not in urls:
            urls.append(url)
    match = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', raw)
    if match and match.group(1) not in urls:
        urls.insert(0, match.group(1))
    index = []
    for number, url in enumerate(urls[: args.limit], start=1):
        try:
            data = fetch(url)
            suffix = Path(url.split("?")[0]).suffix.lower()
            if suffix not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"):
                suffix = ".img"
            name = f"fig_{number:02d}{suffix}"
            (figures / name).write_bytes(data)
            index.append(f"- {name}: {url}")
        except Exception as error:
            index.append(f"- (not downloaded: {error}) {url}")
    (figures / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"{out / 'article.md'}: {len(document)} characters, {document.count(chr(10) + chr(10))} paragraphs"
          + (f", source language {source_language}" if source_language else ""))
    print(f"{figures}: {len(urls)} figures in the article, {min(len(urls), args.limit)} downloaded (index.md has the list)")


def _video_root_or_here(root):
    try:
        return paths.in_video(root)
    except LookupError:
        return Path(root or Path.cwd()).resolve()


def cmd_doctor(args):
    """Verify the tools. Exit status 1 when something necessary is missing."""
    tools = paths.tools_root()
    problems, notes = [], []

    def line(ok: bool, name: str, detail: str, necessary: bool = True) -> None:
        print(f"{'OK      ' if ok else 'MISSING '}{name}: {detail}")
        if not ok:
            (problems if necessary else notes).append(f"{name}: {detail}")

    template = paths.template_root()
    try:
        revision = subprocess.run(["git", "-C", str(template), "describe", "--always", "--dirty"], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        revision = "no git"
    print(f"AIVideoGenerator {__version__} in {template} ({revision})")
    print(f"Tools in {tools}" + ("  (set by AIVIDEOGEN_TOOLS)" if os.environ.get("AIVIDEOGEN_TOOLS") else ""))
    if tools.parent != template:
        notes.append(f"the tools are not in the folder of the repository ({tools}). A sandbox can delete that folder between two sessions")
    in_venv = Path(sys.prefix).resolve() == (tools / "venv").resolve()
    line(in_venv, "python environment", f"{'the Python environment of the tools' if in_venv else sys.prefix} (Python {sys.version.split()[0]})")
    for module, necessary in (("manim", True), ("edge_tts", True), ("faster_whisper", False), ("trafilatura", False)):
        try:
            imported = __import__(module)
            line(True, f"package {module}", f"version {getattr(imported, '__version__', '?')}", necessary)
        except ImportError:
            line(False, f"package {module}", "not installed" + ("" if necessary else " (optional: see the extras in pyproject.toml)"), necessary)
    for tool, necessary in (("ffmpeg", True), ("ffprobe", True), ("magick", False), ("pdftotext", False)):
        found = shutil.which(tool) or shutil.which(str(paths.venv_bin() / tool)) or None
        line(found is not None, tool, found or "not found", necessary)
    tex = paths.tex_bin()
    line(tex is not None, "TeX Live", str(tex) if tex else "not installed")
    if tex:
        done = subprocess.run([sys.executable, "-c", LATEX_TEST], env=tool_env(template, "dry"), capture_output=True, text=True)
        line("LATEX_OK" in done.stdout, "LaTeX compilation", "MathTex compiles" if "LATEX_OK" in done.stdout else "MathTex does not compile: " + done.stderr.strip()[-300:])
    for engine in ENGINES.values():
        status = engine.status()
        if engine.optional:
            # An optional engine has an installer of its own: when it is not there, it is not a problem.
            print(f"{'OK      ' if status.available else 'OPTIONAL '}speech engine {engine.id}: {status.detail}")
        else:
            line(status.available, f"speech engine {engine.id}", status.detail)
    if args.online:
        edge = ENGINES["edge-tts"]
        for language in langs.LANGS.values():
            voice = language.voices[edge.id][0]
            try:
                clip = edge.synthesize(language.text["test_sentence"], voice, "+0%")
                line(len(clip.samples) > 1000, f"voice {voice}", f"{len(clip.samples) / SAMPLE_RATE:.2f} s of audio from the service", False)
            except Exception as error:
                line(False, f"voice {voice}", str(error)[:160], False)
    print(f"GPU: {'nvidia-smi found' if shutil.which('nvidia-smi') else 'no nvidia-smi'} (only for local speech engines)")
    for note in notes:
        print(f"NOTE: {note}")
    if problems:
        print(f"\n{len(problems)} problem(s). Correct them with: tools/setup.sh")
        if args.fix:
            subprocess.run([str(template / "tools" / "setup.sh")], check=True)
            return cmd_doctor(argparse.Namespace(online=False, fix=False))
        return 1
    print("\nAll the necessary tools are ready.")
    return 0


def cmd_selftest(args):
    """The full pipeline on examples/demo: the proof that the tools work on this computer."""
    demo = paths.template_root() / "examples" / "demo"
    config = video_config.load(demo)
    script = load_script(demo)
    started, failures = time.time(), []
    print(f"Selftest of videogen {__version__} on {demo.name} ({script.beat_count} beats)")
    try:
        if not args.skip_tts:
            speech.synthesize(script, config, get_engine(config.engine), log=lambda message: None)
        print("OK      tts")
        stats = run_scenes(demo, script, script.order, "l", args.jobs, dry_run=True, log=lambda message: print("        " + message))
        if stats["failed"] or stats["layout"]:
            raise RuntimeError(f"{stats['layout']} layout problems, failed: {stats['failed']}")
        print("OK      check (no layout problem)")
        if not args.skip_render:
            stats = run_scenes(demo, script, script.order, "l", args.jobs, log=lambda message: None)
            if stats["failed"]:
                raise RuntimeError(f"render failed: {stats['failed']}")
            print("OK      render")
            cmd_assemble(argparse.Namespace(root=demo, quality="l"))
            final = demo / "out" / f"{config.out}_480p.mp4"
            length, _frame = video_length(final)
            if length < 30:
                raise RuntimeError(f"the film is only {length:.1f} s long")
            print(f"OK      assemble ({final.stat().st_size / 1048576:.1f} MB, {length:.1f} s)")
        print(f"SELFTEST PASSED in {time.time() - started:.0f} s")
        return 0
    except Exception as error:
        print(f"SELFTEST FAILED: {error}")
        return 1


def _normalize(text: str) -> str:
    return " ".join("".join(character if character.isalnum() else " " for character in text.lower()).split())


def _numbers_in_words(text: str, language: str) -> str:
    """The text with the numbers in words (Italian and English). The text itself when the package
    num2words is not installed, or when the language has no numbers in words."""
    try:
        from videogen.tts.numbers import spoken_text

        return spoken_text(text, language)
    except (ImportError, ValueError, OverflowError, NotImplementedError):
        return text


def _similarity(heard: str, language: str, *texts: str) -> float:
    """How much the text of the recognizer agrees with the script. `texts` are the forms of the
    text of a beat: as the voice reads it, and as it is written (the rules of spoken_rules.py can
    change it). The recognizer writes a number as digits or as words, as it likes, and an engine
    can read the numbers in words: each text is compared as it is, and with the numbers in words.
    The best comparison is the one that counts."""
    from difflib import SequenceMatcher

    in_words = _numbers_in_words(heard, language)
    comparisons = [(text, heard) for text in texts] + [(_numbers_in_words(text, language), in_words) for text in texts]
    return max(SequenceMatcher(None, _normalize(wanted), _normalize(found)).ratio() for wanted, found in comparisons)


def _recognizer(model: str, threads: int):
    """The offline speech recognizer of faster-whisper, on the processor. Its model stays with the
    tools: it downloads the model at the first use."""
    try:
        import faster_whisper
    except ImportError as error:
        raise RuntimeError("The package faster-whisper is not installed. Install the extra 'qa' of the template.") from error
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return faster_whisper.WhisperModel(
            model, device="cpu", compute_type="int8", cpu_threads=threads,
            download_root=str(paths.models_root() / "whisper"),   # the model stays with the tools
        )


def cmd_transcript(args):
    """Transcribe the voice clips with an offline speech recognizer, and compare the result
    with the script. This is how you verify the pronunciation of names: you cannot hear the clips."""
    model = _recognizer(args.model, args.threads)
    config = video_config.load(args.root)
    script = load_script(config.root)
    clips, expected, cursor, gap = [], [], 0.0, 0.6
    for scene in script.order:
        timing = speech.load_timing(config.root, scene)
        for beat in script.beats[scene]:
            raw = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", str(speech.clip_path(config.root, scene, beat.key)), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                check=True, capture_output=True,
            ).stdout
            audio = np.frombuffer(raw, dtype=np.float32)
            entry = timing["beats"][beat.key]
            expected.append((cursor, cursor + len(audio) / 16000, f"{scene}/{beat.key}", entry.get("spoken") or beat.text, beat.text))
            clips.extend([audio, np.zeros(int(gap * 16000), dtype=np.float32)])
            cursor += len(audio) / 16000 + gap
    # The recognizer gets the samples directly: its file reader does not agree with the
    # audio library that Manim uses.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        segments, _ = model.transcribe(np.concatenate(clips), language=config.language, beam_size=5, word_timestamps=True)
    words = [(word.start, word.end, word.word.strip()) for segment in segments for word in (segment.words or [])]
    rows = []
    for start, end, label, spoken_text, written_text in expected:
        heard = " ".join(word for begin, finish, word in words if start <= (begin + finish) / 2 < end)
        rows.append((_similarity(heard, config.language, spoken_text, written_text), label, spoken_text, heard))
    for ratio, label, spoken_text, heard in sorted(rows):
        if ratio < args.threshold or args.show:
            print(f"[{ratio:.2f}] {label}: {heard}" + ("" if ratio >= args.threshold else f"\n       script: {spoken_text}"))
    flagged = [label for ratio, label, _s, _h in rows if ratio < args.threshold]
    print(f"{len(rows)} clips transcribed. Mean similarity {np.mean([row[0] for row in rows]):.3f}. "
          + ("The voice says the script." if not flagged else f"{len(flagged)} clips are different from the script: {' '.join(flagged)}"))
    return 1 if flagged else 0


def cmd_sync(args):
    """Verify the film: each voice clip must start when its scene put it on the time line."""
    config = video_config.load(args.root)
    script = load_script(config.root)
    out = config.root / "out"
    film = out / f"{config.out}_{QUALITIES[args.quality][1]}p.mp4"
    if not film.is_file() or not (out / "film.json").is_file():
        raise LookupError(f"No film at quality '{args.quality}' in {out}. Do: videogen assemble --quality {args.quality}")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film), "-vn", "-f", "f32le", "-ac", "1", "-ar", str(SAMPLE_RATE), "-"], check=True, capture_output=True).stdout
    audio = np.frombuffer(raw, dtype=np.float32)
    starts = [chapter["start"] for chapter in json.loads((out / "film.json").read_text(encoding="utf-8"))["chapters"]]
    gaps = []
    for scene, chapter_start in zip(script.order, starts):
        actual = json.loads((config.root / "build" / "timing" / args.quality / f"{scene}.json").read_text(encoding="utf-8"))
        for key, start, _end in actual["beats"]:
            begin = chapter_start + start
            window = audio[int((begin - 0.25) * SAMPLE_RATE):int((begin + 1.5) * SAMPLE_RATE)]
            loud = np.flatnonzero(np.abs(window) > 0.015)
            gaps.append((begin - 0.25 + loud[0] / SAMPLE_RATE - begin if loud.size else float("nan"), f"{scene}/{key}"))
    values = np.array([gap for gap, _label in gaps])
    stray = [label for gap, label in gaps if not 0.02 < gap < 0.6]   # some voices start slowly
    print(f"{len(gaps)} clips. The voice starts {np.nanmean(values) * 1000:.0f} ms after the start of its beat on average "
          f"(the first word needs some time). Minimum {np.nanmin(values) * 1000:.0f} ms, maximum {np.nanmax(values) * 1000:.0f} ms.")
    print("OK: voice and video agree." if not stray else f"PROBLEM: {len(stray)} clips do not start where the time line says: {' '.join(stray[:8])}")
    return 0 if not stray else 1


CAPITAL_NAME = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b|\b[A-Z]{3,}\b")
LINE_CLAUSE = re.compile(r"(?<=[.,:;?!])\s+")     # the end of a clause: a punctuation, then a space ("pom.xml" stays whole)
SHORT_BEAT, LONG_BEAT = 10, 36                   # words: `lines` reports a beat out of these limits


def _video_data(path: Path) -> dict:
    """The constants of scenes/video_data.py, imported by its path (it is not a package). An
    empty dict when the file is missing or does not load: the caller says so."""
    if not path.is_file():
        return {}
    spec = importlib.util.spec_from_file_location("video_data", path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as error:                      # the file is being written: the brief goes on
        print(f"(scenes/video_data.py does not load: {error})")
        return {}
    return {name: value for name, value in vars(module).items() if not name.startswith("_")}


def cmd_brief(args):
    """Print what one chapter needs, and nothing else: its beats, the spoken rules, its rows in
    the storyboard and the data of its visual notes. For the agents that build or review it."""
    config = video_config.load(args.root)
    script = load_script(config.root)
    chapter = args.chapter
    if chapter not in script.beats:
        raise LookupError(f"No chapter '{chapter}' in narration.py. Chapters: {', '.join(script.order)}")
    number, title = script.chapters[chapter]
    print(f"{chapter}: {number + '. ' if number else ''}{title}")
    names = []
    for beat in script.beats[chapter]:
        print(f"- {beat.key} ({len(beat.text.split())} words): {beat.text}\n  visual: {beat.visual}")
        names += [name for name in CAPITAL_NAME.findall(beat.visual) if name not in names]
    print("\nSpoken rules (spoken_rules.py):" if script.spoken_rules else "\nNo spoken_rules.py.")
    for pattern, replacement in script.spoken_rules:
        print(f"- {pattern!r} -> {replacement!r}")
    storyboard = config.root / "storyboard.md"
    print(f"\nStoryboard ({storyboard.name}):" if storyboard.is_file() else "\nNo storyboard.md.")
    if storyboard.is_file():
        rows = [line.rstrip() for line in storyboard.read_text(encoding="utf-8").splitlines() if line.startswith(f"| {chapter}")]
        print("\n".join(rows) if rows else f"(no row that begins with '| {chapter}')")
    print("\nData (scenes/video_data.py):")
    data_path = config.root / "scenes" / "video_data.py"
    data = _video_data(data_path)
    for name in names:
        if name in data:
            print(f"- {name} = {data[name]!r}")
        elif "_" in name:                            # a plain acronym (JSON, RPC) is not a name of the data
            print(f"- {name}: not in video_data.py" + ("" if data else " (the file is missing)"))


def cmd_api(args):
    """A sheet of the API of the engine: the public functions and classes of videogen.theme and
    videogen.blocks, the public methods of the classes, with the first line of their docstring.
    With words, only the names that contain one of them."""
    import inspect

    from videogen import blocks, theme

    def line(name, member) -> str:
        try:
            signature = "" if inspect.isclass(member) and "__init__" not in vars(member) else str(inspect.signature(member))
        except (TypeError, ValueError):
            signature = "(...)"
        signature = re.sub(r"<function <lambda> at 0x[0-9a-f]+>", "<lambda>", signature)
        signature = re.sub(r"<class '([^']+)'>", r"\1", signature)
        doc = (inspect.getdoc(member) or "").strip().splitlines()
        return f"{name}{signature}  # {doc[0].strip() if doc else ''}"

    for module in (theme, blocks):
        shown = []
        seen = {}
        for name, member in vars(module).items():
            if name.startswith("_") or getattr(member, "__module__", None) != module.__name__:
                continue
            if not (inspect.isfunction(member) or inspect.isclass(member)):
                continue
            if id(member) in seen:
                shown.append(f"{name} = {seen[id(member)]}")
                continue
            seen[id(member)] = name
            methods = []
            if inspect.isclass(member):
                for method_name, method in vars(member).items():
                    if method_name.startswith("_") or not (inspect.isfunction(method) or isinstance(method, property)):
                        continue
                    target = method.fget if isinstance(method, property) else method
                    if getattr(target, "__module__", None) != module.__name__:
                        continue
                    methods.append((method_name, target))
            if args.words and not any(word in name for word in args.words) and not any(word in m for m, _t in methods for word in args.words):
                continue
            shown.append(line(name, member))
            shown += ["    " + line(method_name, target) for method_name, target in methods]
        if shown:
            print(f"== videogen.{module.__name__.split('.')[-1]}\n" + "\n".join(shown))


def cmd_lines(args):
    """Predict the lines of the subtitles of each beat, before the voice: a line of one word, a
    short last clause (it joins the next beat), a beat too short or too long. Exits with 1 when
    there is a problem."""
    config = video_config.load(args.root)
    if not config.lang.function_words:
        print(f"The language '{config.language}' has no function words: the lines of its subtitles cannot be predicted.")
        return 2
    script = load_script(config.root)
    wanted = args.chapters
    unknown = [chapter for chapter in wanted if chapter not in script.beats]
    if unknown:
        print(f"No chapter {', '.join(unknown)} in narration.py.")
    total, problems, count = 0, 0, 0
    for scene in script.order:
        if wanted and scene not in wanted:
            continue
        print(f"== {scene}")
        for beat in script.beats[scene]:
            tokens = beat.text.split()
            total += len(tokens)
            count += 1
            fake = [(0.3 * index, 0.25, token) for index, token in enumerate(tokens)]   # one word every 0.3 s, no pause
            cues = subtitles.group_cues(fake, config.lang.function_words)
            flags = []
            for _start, _end, line in cues:
                parts = line.split()
                if len(parts) == 1 and len(line) < 12:
                    flags.append(f"line of one word: '{line}'")
                elif len(parts) == 2 and len(line) < 12:
                    flags.append(f"short line: '{line}'")
            last = LINE_CLAUSE.split(beat.text)[-1].strip()
            if len(last) < 12:
                flags.append(f"last clause under 12 characters (it joins the next beat): '{last}'")
            if len(tokens) < SHORT_BEAT:
                flags.append(f"only {len(tokens)} words")
            elif len(tokens) > LONG_BEAT:
                flags.append(f"{len(tokens)} words")
            print(f"{'  !! ' if flags else '  OK '}{beat.key} ({len(tokens)} w): " + " | ".join(cue[2] for cue in cues))
            for flag in flags:
                print(f"        -> {flag}")
                problems += 1
    print(f"{count} beats, {total} words, {total / max(count, 1):.1f} words per beat, about {total / 150:.1f} minutes of voice; "
          f"{problems} problem{'' if problems == 1 else 's'}")
    return 1 if problems else 0


def _add_root(parser):
    parser.add_argument("--root", type=Path, default=None, help="the folder of the video project (default: the nearest video.toml)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="videogen", description=__doc__)
    parser.add_argument("--version", action="version", version=f"videogen {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, function, help_text in (
        ("doctor", cmd_doctor, "verify the tools of this computer"),
        ("options", cmd_options, "languages, engines and voices, in JSON: the data for the menus"),
        ("new", cmd_new, "start a video project in a new folder"),
        ("extract", cmd_extract, "a web article or a local file to text and figures"),
        ("tts", cmd_tts, "make the voice clips of the narration"),
        ("check", cmd_check, "run the scenes without a video: find layout, cue and pace problems"),
        ("render", cmd_render, "render the scenes"),
        ("sheet", cmd_sheet, "contact sheets with one frame at the end of each beat"),
        ("assemble", cmd_assemble, "join the scenes, add the voice and the subtitles, write the chapters"),
        ("script", cmd_script, "write script.md: the narration with time codes"),
        ("voice-adopt", cmd_voice_adopt, "use your recordings as the voice-over"),
        ("voice-prepare", cmd_voice_prepare, "make a voice for omnivoice from your recordings"),
        ("voice-compare", cmd_voice_compare, "compare voices or speeds of omnivoice: the file to listen, the pace, the recognizer"),
        ("selftest", cmd_selftest, "run the full pipeline on the demo video"),
        ("transcript", cmd_transcript, "transcribe the voice clips offline: verify the pronunciation"),
        ("sync", cmd_sync, "verify that voice and video agree in the film"),
        ("brief", cmd_brief, "what one chapter needs: its beats, the spoken rules, its rows of the storyboard, its data"),
        ("api", cmd_api, "the API of the engine: functions, classes and methods with the first line of their docstring"),
        ("lines", cmd_lines, "predict the lines of the subtitles of each beat, before the voice"),
    ):
        sub = commands.add_parser(name, help=help_text, description=function.__doc__)
        sub.set_defaults(function=function)
        if name in ("tts", "check", "render", "sheet", "assemble", "script", "extract", "voice-adopt", "transcript", "sync", "brief", "lines"):
            _add_root(sub)
        if name in ("check", "render", "selftest"):
            sub.add_argument("--jobs", type=int, default=max(1, min(6, (os.cpu_count() or 4) // 4)), help="scenes that render at the same time")
        if name in ("tts", "check", "render", "sheet"):
            sub.add_argument("scenes", nargs="*", help="only these scenes, for example ch02 ch03")
        if name in ("render", "assemble", "sheet"):
            sub.add_argument("--quality", choices=QUALITIES, default={"render": "h", "assemble": "h", "sheet": "l"}[name], help="l = 480p15 preview, h = 1080p60 final")
    commands.choices["doctor"].add_argument("--online", action="store_true", help="also test the speech service with one short sentence for each language")
    commands.choices["doctor"].add_argument("--fix", action="store_true", help="correct the problems with tools/setup.sh")
    commands.choices["options"].add_argument("--online", action="store_true", help="also get the full list of voices from the speech service")
    commands.choices["sheet"].add_argument(
        "--film", action="store_true",
        help="the frames come from the film in out/, at the quality of --quality: they show the subtitles",
    )
    commands.choices["sheet"].add_argument(
        "--moments", action="store_true",
        help="three frames per beat (0.4 s after its start, the middle, the end) in sheets of three beats: "
             "the states in the middle of a beat; files <scene>_m_01.png",
    )
    commands.choices["brief"].add_argument("chapter", help="the chapter, for example ch03")
    commands.choices["api"].add_argument("words", nargs="*", help="only the names that contain one of these words")
    commands.choices["lines"].add_argument("chapters", nargs="*", help="only these chapters, for example ch03 ch04")
    new = commands.choices["new"]
    new.add_argument("folder", help="the folder of the new video project")
    new.add_argument("--title", help="the title of the video (default: the name of the folder)")
    new.add_argument("--language", default="en", help="the narration language (default: en)")
    new.add_argument("--engine", default="edge-tts", help="the speech engine")
    new.add_argument("--voice", help="a voice of the engine (default: the first voice of the language)")
    extract = commands.choices["extract"]
    extract.add_argument("source", help="a URL, or a local file: .html, .md, .txt, .pdf")
    extract.add_argument("--limit", type=int, default=30, help="maximum number of figures to download (default: 30)")
    commands.choices["tts"].add_argument("--force", action="store_true", help="make all the clips again")
    commands.choices["tts"].add_argument("--workers", type=int, default=4, help="clips that are made at the same time")
    commands.choices["script"].add_argument(
        "--quality", choices=QUALITIES, default="h",
        help="use the time codes of a render at this quality (default: h, the final render)",
    )
    adopt = commands.choices["voice-adopt"]
    adopt.add_argument("folder", help="the folder of your recordings: <scene>_<beat>.wav")
    adopt.add_argument("--force", action="store_true", help="replace the beats that are already a recording")
    prepare = commands.choices["voice-prepare"]
    prepare.add_argument("name", help="the name of the voice")
    prepare.add_argument("recordings", nargs="+", help="your recordings, in the order of the words: any audio format")
    prepare.add_argument("--text", required=True, help="the words of the recordings, as the voice says them")
    prepare.add_argument("--rate", default="", help="the speed of the voice, for example +20%%: videogen new writes it in video.toml")
    prepare.add_argument("--pauses", choices=("cut", "keep"), default="cut",
                         help="cut: a pause longer than 0.26 s becomes 0.2 s. keep: the recording does not change (default: cut)")
    prepare.add_argument("--force", action="store_true", help="replace the voice that has that name")
    prepare.add_argument("--root", type=Path, default=None,
                         help="the folder of a video project: the voice goes to its folder voices (default: the folder voices of the template)")
    compare = commands.choices["voice-compare"]
    compare.add_argument("voices", nargs="+", help="the voices to compare: names of the folders voices, or paths of samples")
    compare.add_argument("--rates", default="", help="the speeds of every voice, for example +0%%,+20%%,+32%% (default: the speed of each voice)")
    compare.add_argument("--language", default="en", help="the language of the voices (default: en)")
    compare.add_argument("--text", type=Path, default=None,
                         help="a file with the sentences to read, one per line (default: the test sentences of the template)")
    compare.add_argument("--root", type=Path, default=None, help="the folder of a video project: its folder voices comes first")
    compare.add_argument("--labels", action="store_true",
                         help="before each clip, edge-tts says the name of the voice and its speed (it needs a connection)")
    compare.add_argument("--out", type=Path, default=None, help="the file to listen (default: voices/confronto/<date and time>-<voices>.wav)")
    compare.add_argument("--model", default="small", help="size of the offline recognizer: tiny, base, small, medium (default: small)")
    compare.add_argument("--threads", type=int, default=12, help="processor threads of the recognizer")
    compare.add_argument("--threshold", type=float, default=voices.THRESHOLD,
                         help="a clip with a lower similarity is different from its sentence (default: 0.9)")
    compare.add_argument("--no-check", action="store_true", help="do not verify the clips with the recognizer")
    test = commands.choices["selftest"]
    test.add_argument("--skip-tts", action="store_true", help="use the voice clips that are in the demo folder")
    test.add_argument("--skip-render", action="store_true", help="only the voice clips and the layout verification")
    listen = commands.choices["transcript"]
    listen.add_argument("--model", default="small", help="size of the offline recognizer: tiny, base, small, medium (default: small)")
    listen.add_argument("--threads", type=int, default=12, help="processor threads of the recognizer")
    listen.add_argument("--threshold", type=float, default=0.9, help="a clip with a lower similarity is different from the script")
    listen.add_argument("--show", action="store_true", help="print the transcription of each clip")
    commands.choices["sync"].add_argument("--quality", choices=QUALITIES, default="h", help="the quality of the film to verify")
    return parser


def main() -> int:
    load_env(paths.template_root() / ".env")
    parser = build_parser()
    args = parser.parse_args()
    if getattr(args, "root", None) is not None or hasattr(args, "scenes"):
        try:
            load_env(paths.in_video(args.root) / ".env")
        except LookupError:
            pass
    try:
        result = args.function(args)
        return int(result or 0)
    except (LookupError, ValueError, RuntimeError, KeyError, FileNotFoundError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
