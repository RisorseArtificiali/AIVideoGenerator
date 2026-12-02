# Review: the corrections and the final tests

Read this at Step 5 and Step 6 of the skill.

## What `videogen check` reports

| Report | Meaning | Correction |
|---|---|---|
| `[layout] ... out of frame` | A line of text is outside the frame, or touches the border | Move the object, or make the text smaller |
| `[layout] ... overlap` | Two lines of text are one on the other | Move one of them, or delete one |
| `[layout] ... in the subtitle band` | A line of text is in the band at the bottom, where the subtitles are drawn | Move the content up, above `y = -2.9`. With a block, use its default position |
| `[layout] ... under the logo` | A line of text is in the corner at the top right, where the logo is | Move the text to the left, or down |
| `[cue]` | The phrase of `hold_until` is not in the clip | Copy the phrase from the text of the beat. If a rule in `spoken_rules.py` changes the words, write the changed words |
| `[pace]` | The visuals of the beat are longer than the voice clip | Make the animations shorter, or divide the visuals between two beats. The video stays correct: the voice of the next beat starts later |

`check` reports these for **every object on the stage**, not only the lines of text:

| Report | Meaning | Correction |
|---|---|---|
| `near the border` | The object is closer to the border than `[check] border_margin` (default 0.25 units) | Move the object toward the center, or make it smaller For a backdrop that must touch the border, `backdrop.layout_exempt = True` before the beat ends. |
| `under the logo` | The object is in the rectangle of the logo, at the top right | Move the object to the left, or down |
| `in the subtitle band` | The object is in the band at the bottom | Move the object up, above `y = -2.9` |
| `covers the text` | A filled shape is over a line of text that is not its own | Move the shape or the text, or make the shape transparent (`set_opacity` on a white card makes it lighter: see the traps) |
| `crosses the text` | An arrow or a line goes through a text | Move the arrow, or its ends, around the text |
| `small text` | A line of text is under `[check] min_font_size` (default 16) | Make the text larger: at least 16, or 20 for a label that matters |

The section `[check]` of `video.toml` is optional: without it, the defaults are `border_margin = 0.25` and `min_font_size = 17`. Change them only when the video needs it, and say it in `BRIEF.md`.

A false positive is possible: two lines of text with large letters can touch. Verify on the contact sheet, then change the position a little.

## What to look for on the contact sheets

Open every sheet with the Read tool. For each frame, compare the frame with the narration of the beat:

- Is each object completely in the frame, far from the border?
- Is a line, an arrow or a box on text?
- Does the frame agree with what the voice says at that moment?
- Are the small labels readable? At 480p the small text is difficult to read, and easy to read wrong: verify it on the film at 1080p when in doubt.
- Is the title of the chapter free (top left)?

### The middle of the beats

A sheet at the end of a beat shows the final state only. Run `videogen sheet --root <project> --moments <chapter>` too: three frames per beat (the start, the middle, the end). They show what passes in the middle:

- a highlight (`Circumscribe`, `Indicate`) that passes over a label;
- an animation that ends in the wrong place (a box, an arrow, a sweep);
- a box that slides over another on its way.

Look at the three frames of each beat that has an animation. The builders of the last video all said CLEAN on the sheets at the end of the beats, and the reviewers corrected 7 chapters of 12 on frames in the middle.

### The small text at 1080p

At the end, once, look at the small text at the final quality. Run `videogen render --root <project> <chapter>` (1080p), then take a frame at the end of each beat with small labels, and open it:

```bash
ffmpeg -ss <time in seconds> -i <scene video> -frames:v 1 frame.png
```

The time of the end of a beat is the sum of the lengths of the clips of the beats before it, plus the length of its own clip. A label that you can read wrong at 1080p is a defect, even when it looks right at 480p.

Correct, then start `check`, `render --quality l` and the two `sheet` again.

The preview has no subtitles. After the assembly, `videogen sheet --film --quality h` makes the contact sheets of the film: each frame is at the end of its beat. Open them and verify the look in each frame:

- Are the background and the logo at the top right there?
- Is the subtitle in the band at the bottom, in the font and the color of the look?
- Is a visual in the band, under the subtitles, or under the logo?

The frame comes 0.3 seconds before the end of the beat. When the voice ended earlier, the band is empty in that frame: it is not a defect. To see the subtitle of the last words of a beat, take a frame of the film one second before, and open it:

```bash
ffmpeg -ss <time in seconds> -i <film> -frames:v 1 frame.png
```

When a frame is wrong, correct the scene, render only that scene, then start `assemble` and `sheet --film` again.

The start and the duration of each beat are in `script.md` of the project: the main agent writes it after the voice, with `videogen script`.

## Traps of Manim 0.22.1 and of the template

The list is in `scenes.md`, section 7. On the sheets, these are the ones that you see, and what they look like:

- `Circumscribe` and `Indicate` pass over a label for a second: on the sheet of the middle of the beat, the label is under the shape. Give them a target that holds the label too, or a small `scale_factor`.
- A `Tex` with two lines has the second line centered: the sheet shows a line that does not start at the left. Use `T()` with a list of lines, or `lines()`.
- A mobject animated twice in one `play` keeps only the last animation: the sheet shows the object in a state that no animation explains.
- `set_opacity` on a white card makes it lighter: the sheet shows a card that does not cover what is under it.
- A line of code written in LaTeX loses its indentation: the window of code shows all the lines at the left. Use the block `code_window`.

## The tests of the voice

- `videogen lines`: before the voice, it predicts the lines of the subtitles from `narration.py`, and reports the clauses and the beats to correct (a line of one word, the last clause of a beat under 12 characters). Run it at Step 3, and correct until it prints no problem: the voice is made once.
- `videogen transcript`: the offline recognizer transcribes the clips. A clip with a similarity below 0.9 is different from the script: usually a name that the voice reads badly. Read the transcription to know what the voice says. Probe only the names that are not in `pronunciation.md`.
- `videogen sync`: after the assembly, it verifies that each clip starts when its scene put it on the time line.

## The report to the user

The user must know what is approximate and what was not verified:

- The pronunciation is verified with a recognizer, not with ears. The user must hear the voice and the rhythm.
- The numbers read from figures are approximate. The video must show a note on the charts.
- If the source contradicts itself, say it in the report, and say which version the video uses.
- There is one round of review. The report gives the candidates for a second review: each beat
  that a reviewer corrected, its start and its end in the film, what changed, and a frame of the
  middle of the beat in `out/review/`. The user watches those parts and asks for a second
  reviewer of a chapter only when something is wrong.
