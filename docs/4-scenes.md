# Scenes and blocks

A scene is a Manim scene that inherits from `NarratedScene`. The scene shows one beat of the narration at a time.

## The structure of a scene

```python
from manim import *

from videogen.blocks import pipeline
from videogen.theme import *


class Idea(NarratedScene):
    scene_key = "ch01"

    def build(self):
        with self.beat("b1"):
            self.title("b1", until="pipeline")
            line = pipeline([("input", BRIGHT["violet"]), ("step", BRIGHT["blue"]), ("output", BRIGHT["green"])],
                            loop=(1, 1, "repeat"))
            self.play(appear(line.stages), Create(line.arrows), run_time=1.6)

        with self.beat("b2"):
            self.hold_until("b2", "orange arrow")
            self.play(Create(line.loop), FadeIn(line.loop_label), run_time=1.4)
```

## The methods of NarratedScene

| Method | Operation |
|---|---|
| `with self.beat("key"):` | start a beat. The block continues for the length of the voice clip |
| `self.hold_until("key", "phrase", lead=0.0)` | wait until the voice says the phrase. `lead` starts the wait early |
| `self.title("key", until="phrase")` | show the title of the chapter, then park it at the top left |
| `self.chapter("key")` | use the full beat for the title of the chapter |
| `self.clear_stage()` | fade all, except the title of the chapter |
| `self.dur("key")` | the length of the voice clip, in seconds |
| `self.beat_left()` | the seconds left in the current beat |

In a scene you have `self.config` (the configuration of the video) and `self.lang` (the language). `self.lang.percent(38.26, 1)` gives `38,3\%` for Italian, and `38.3\%` for English.

## The blocks

The blocks are the screens that come back in each video. They are in `videogen.blocks`. A block builds the objects. The scene shows the parts on the words of the narration.

| Block | Screen |
|---|---|
| `column_chart` | columns from zero |
| `ranked_bars` | horizontal bars, the largest first |
| `dot_plot` | points for values that are near each other |
| `line_chart` | a trend, with one or more series |
| `small_multiples` | two to four line charts on the same axis |
| `pipeline` | the steps of a process, with an optional loop |
| `flow` | boxes with names, arrows, loops |
| `compare_table` | a table for a comparison |
| `quote` | a quotation with its source |
| `stat_tiles` | one to three key numbers |
| `card`, `cards` | a note, a definition, a limitation |
| `statement` | the conclusion of a part |
| `takeaways` | the points of the summary |
| `code_window` | a file or a piece of code, as it is written |
| `credits` | the last screen |

The complete catalog, with the arguments and the examples, is in [`skills/article-to-video/references/blocks.md`](../skills/article-to-video/references/blocks.md). The demo video `examples/demo/scenes/` uses each block one time.

## The block `code_window`

`code_window(title, lines, size=20, center=(0.4, 0.0), width=None)` draws a window of code or of a configuration file, like a terminal: `channels.yaml`, `pom.xml`, a class, a command. Do not draw it by hand: the indentation of a text is lost when Manim places it, and the block keeps it.

- `title` is the name of the file, in the bar at the top left, with the three dots of a terminal.
- `lines` are plain text: a list, or one string with newlines. `_`, `%`, `&`, `#`, `$`, `{`, `}`, `~` appear as they are written. Do not escape them and do not use `plain()`.
- **The indentation is kept**: a line with n leading spaces starts n typewriter spaces to the right of the first column, and a tab counts as four spaces. Write the lines with their indentation; the block shifts each line by hand, because a space has no ink and Manim places a text from its first glyph. `line(index)` is already at its place.
- The space after a colon or a period stays at one character (LaTeX makes it wide).
- Without `width`, the window is as wide as its longest line plus the padding, and never wider than the frame. With `width`, you decide the size so that the lines fit: the lines are never scaled, and a line longer than the window goes out of it.
- With 10 lines at size 20 and the default `center`, the window stays above the band of the subtitles and below the title of the chapter.

The parts: `frame` (the dark window with a thin border; `frame[0]` is the rectangle), `title` (the dots and the name), `body` (the lines). The methods: `line(index)`, `lines`, `highlight(index, color)` and `line_color(index, color)`.

```python
window = code_window("channels.yaml", ["channels:", "  triggers:", "    - name: on_push"])
self.play(Create(window.frame), FadeIn(window.title))
self.play(FadeIn(window.lines))
self.play(Create(window.highlight(2)))                                   # a rectangle around a line
self.play(window.line(2).animate.set_color(BRIGHT["aqua"]))             # the color of a line
```

`highlight` gives a new rectangle: the scene adds it with `Create` and removes it with `FadeOut`. `line_color` sets the color at once; to change it on the screen, use `line(index).animate.set_color(color)`.

## Rules for a good scene

- One screen for one beat. A screen with many objects is difficult to read.
- Put a visual on the word that explains it. Use `hold_until`.
- Use the blocks first. Write geometry by hand only for what no block gives.
- Keep the area at the top left free: the title of the chapter stays there.
- Keep the band at the bottom free: the subtitles are there. With the look of the template, the band is 140 pixels at 1080p, which is below `y = -2.9` in the units of a scene. Keep the corner at the top right free too: the logo is there. The blocks keep both free with their default positions.
- Use `plain()` for text that has `_`, `%`, `&`, `#` or `$`. `T()` reads LaTeX, and these characters are commands.
- Use the same color for the same thing in the full video.
- An entrance of 1 to 2 seconds is sufficient.

## Colors

- Data: `SERIES["blue"]`, `SERIES["orange"]`, `SERIES["aqua"]`, in this order. Do not use `SERIES["amber"]` near `SERIES["orange"]`: the two colors are near each other for a person who does not see all the colors.
- Diagrams: `BRIGHT["blue"]`, `["orange"]`, `["violet"]`, `["green"]`, `["amber"]`, `["cyan"]`, `["red"]`.
- Text: `INK["primary"]`. Text of less importance: `INK["secondary"]`. Notes: `INK["muted"]`.

The colors of the data are safe for the three usual types of color blindness, and have sufficient contrast on the dark background.

## The verification of the layout

At the end of each beat, the scene compares the boxes of the lines of text, and now the box of every object on the stage. `videogen check` shows the result.

For the lines of text:

- `out of frame`: a line of text is outside the frame.
- `overlap`: two lines of text are one on the other.
- `in the subtitle band`: a line of text is in the band at the bottom (with `subtitle_band`).
- `under the logo`: a line of text is in the corner at the top right (with a logo).

For every object on the stage:

- `near the border`: the object is closer to the border of the frame than `border_margin` (default 0.25 units).
- `under the logo`: the object enters the rectangle of the logo, with a margin of `logo_margin` (default 0.1).
- `in the subtitle band`: the object enters the band at the bottom.
- `covers the text`: a filled shape is over a line of text that is not its own.
- `crosses the text`: an arrow or a line goes through a text that is not its label (with `arrows`, true by default).
- `small text`: a text under `min_font_size` (default 16: raise a label to 18 when it must be read at a glance).
- An object that must touch the borders of the frame (a full-bleed backdrop) is not reported: set `backdrop.layout_exempt = True` before the beat ends.

The margins are in the section `[check]` of `video.toml`, which is optional: without it, the defaults are used.

```toml
[check]
border_margin = 0.25
logo_margin = 0.1
arrows = true
min_font_size = 16
```

The verification does not see a color that does not read, or a visual at a bad position that breaks none of these rules: look at the contact sheets (`videogen sheet`). The subtitles are not in these sheets. After the assembly, `videogen sheet --film --quality h` makes sheets from the film, with the subtitles: there you see if a visual is in the band.
