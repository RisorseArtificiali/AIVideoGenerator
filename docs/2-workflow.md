# The workflow, step by step

This document shows the complete procedure for one video, with the commands. The skill does the same procedure: it shows one menu at the start, then it follows these steps to the end.

The commands need the folder of a video project. Go to that folder first, or use `--root <folder>`. If `videogen` is not on the `PATH`, use `tools/videogen` of the repository of the template in place of `videogen`.

## Step 1 — Start the video project

```bash
videogen new videos/my-video --language en --title "Title of the video"
```

The command makes the folder with:

- `video.toml`: the configuration, with the look of the video (the background, the logo, the band and the subtitles).
- `narration.py`: the script, with two beats as an example.
- `spoken_rules.py`: how the voice reads some names.
- `scenes/ch00_intro.py`: the first scene, as an example.
- `.gitignore`: the generated files stay out of git.

`--language` is the language of the video: `en` or `it`. It is independent of the language of the source. `--engine` selects the speech engine. `--voice` selects a voice. If you do not give a voice, the engine uses the first voice of the language.

To read the text with a sample of your voice, on your computer, install the optional engine `omnivoice`, then add `--engine omnivoice --voice <name of your voice>`. The skill `omnivoice-voice` prepares that voice with you from your recordings; without an agent, `videogen voice-prepare` makes it. A voice can have its speed (`voices/<name>.toml`): `videogen new` writes it as `rate` in `video.toml`. See [Speech engines](5-tts-engines.md).

## Step 2 — Read the source

For a web page:

```bash
videogen extract https://example.org/the-article
```

The command makes `build/source/article.md` with the text of the article, and `build/source/figures/` with the figures. `figures/index.md` has the list of the figures with their addresses.

For a local file:

```bash
videogen extract ~/Documents/report.pdf
videogen extract ~/Documents/notes.md
```

Read the complete text. Look at each figure: the video must redraw the diagrams of the figures.

## Step 3 — Write the narration

Write `narration.py`: the chapters, and the beats of each chapter. One beat is one or two short sentences, with a note on what is on the screen. For the rules, see [The video project](3-video-project.md).

Write the narration in short clauses, because the subtitles end a line on the punctuation. After the narration, and before the voice, verify it:

```bash
videogen lines
videogen lines ch03 ch04
```

`lines` predicts the lines of the subtitles of each beat from the tokens of the script, with a fake timing. It reports a line of one word, a line of two words under 12 characters, the last clause of a beat under 12 characters (it joins the next beat), and a beat under 10 words or over 30. It exits with the code 1 when there is a problem. Correct the text, then start the command again.

## Step 4 — Make the voice clips

```bash
videogen tts
videogen transcript
```

- `tts` makes one clip for each beat, and records the length of the clip and the time of each word.
- `transcript` transcribes the clips with an offline speech recognizer, and compares the result with the script. When a clip is different from the script, the voice reads a name badly. Write a rule in `spoken_rules.py`, then start `videogen tts` again.

`tts` makes only the clips that are new or that changed.

A path written in the narration (`pom.xml`, `examples/`) does not need a rule in `spoken_rules.py` to keep its form in the subtitles. The voice service reads it in pieces, and the engine gives the pieces back to the token. Thus the phrases of `hold_until` can be written with the token of the script. A rule is necessary only when the voice reads a name badly.

## Step 5 — Write the scenes

Write one file for each chapter in `scenes/`. Use the blocks. For the rules, see [Scenes and blocks](4-scenes.md).

Before an agent reads the files of the project to build or review a chapter, it reads the brief of the chapter and the sheet of the API:

```bash
videogen brief --root <project> ch03
videogen api
videogen api card table
```

- `brief` prints what one chapter needs, and nothing else: its number and title, each beat with its key, its number of words, its text and its visual note, the rules of `spoken_rules.py`, the rows of `storyboard.md` of the chapter, and the names in capitals of its visual notes with their value from `scenes/video_data.py`.
- `api` prints the public functions and classes of `videogen.theme` and `videogen.blocks`, and the public methods of the classes: the signature on one line and the first line of the docstring. With words, only the names that contain one of them.

## Step 6 — Verify the scenes without a video

```bash
videogen check
```

The command runs the scenes and reports:

- `[layout]`: text out of the frame, text on text, text in the band of the subtitles or under the logo.
- `[cue]`: a phrase of `hold_until` that is not in the clip.
- `[pace]`: a beat with visuals longer than the voice clip.

Correct the scenes. Start the command again until the report is clean.

## Step 7 — Look at the preview

```bash
videogen render --quality l
videogen sheet
```

`render --quality l` makes a video at 480p. `sheet` makes contact sheets in `build/sheets/l/`: one frame at the end of each beat. Open and look at each sheet. Correct the scenes, then start Steps 6 and 7 again.

The states in the middle of a beat are where many defects hide: a highlight that passes over a label for a second, an animation that ends in the wrong place. In the loop of correction of a scene, look at them with the moments:

```bash
videogen sheet --moments ch03
videogen sheet --moments --film --quality h
```

`sheet --moments` makes three frames for each beat: 0.4 seconds after its start, the middle, and the end. The sheets have three beats each, one row for each beat, with the key of the beat and the time under each frame. The files are `build/sheets/<quality>/<scene>_m_01.png`, `<scene>_m_02.png`: they do not replace the sheets of the end of the beats. With `--film`, the frames come from the film and show the subtitles.

The preview has the background and the logo, but not the subtitles. Step 8 shows them.

## Step 8 — Make the film

```bash
videogen render
videogen assemble
videogen sync
videogen script
videogen sheet --film --quality h
```

- `render` makes the scenes at 1080p60.
- `assemble` joins the scenes, adds the voice, draws the subtitles into the film, and makes `out/<name>_1080p.mp4` and `chapters.txt`.
- `sync` verifies that each voice clip starts at the correct time in the film.
- `script` makes `script.md`: the narration with time codes.
- `sheet --film --quality h` makes contact sheets from the film in `build/sheets/h-film/`: one frame at the end of each beat, with its subtitle. Open and look at each sheet. It is the last verification: the background, the logo, the subtitles in the band at the bottom, and no content in that band.

## A different voice, or your voice

- To change the voice: change `voice` in `video.toml`, then start `videogen tts --force`. The scenes follow the new length of the clips.
- To read the text with a sample of your voice: see the engine `omnivoice` in [Speech engines](5-tts-engines.md).
- To use your recordings: see [Speech engines](5-tts-engines.md).

## The duration of the steps

| Step | Duration |
|---|---|
| `tts` | seconds |
| `check` | 10 to 30 seconds for each chapter |
| `render --quality l` | 1 to 3 minutes for each chapter |
| `render` at 1080p60 | 3 to 8 minutes for each chapter, in parallel |
| `assemble` | seconds |
| Writing the narration and the scenes | the largest part of the work |
