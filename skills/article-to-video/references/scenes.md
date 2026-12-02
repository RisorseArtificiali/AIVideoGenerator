# Scenes: how to write a chapter

Read this at Step 5 of the skill. The demo video `examples/demo/scenes/` of the template has one example for each case.

## 1. The file of a scene

One file for each chapter: `scenes/chNN_name.py`. The file has one class that inherits from `NarratedScene`. `scene_key` is the name of the chapter in `narration.py`.

```python
from manim import *

from videogen.blocks import column_chart
from videogen.theme import *


class Charts(NarratedScene):
    scene_key = "ch01"

    def build(self):
        with self.beat("b1"):
            self.title("b1", until="column chart")
            chart = column_chart(...)
            self.play(*[FadeIn(part) for part in chart.shell()], run_time=1.4)
```

In the scene you have `self.config` (the configuration), `self.lang` (the language: `self.lang.percent(38.26)`, `self.lang.number(x)`), `self.script` and `self.config.title`.

## 2. The beats

- Put the visuals of each beat in `with self.beat("key"):`. Use the keys in the order of `narration.py`.
- The block continues for the full length of the clip: you do not calculate the length. When the visuals are longer than the clip, `videogen check` reports `[pace]`. Make the animations shorter, or divide the visuals between two beats.
- `self.hold_until("key", "a phrase")` waits until the voice says the phrase. Use a phrase of 2 to 5 words of the text of the beat. Put the visual on the word that explains it: this is what makes the video easy to follow. The `lead` argument starts the animation before the phrase, so that the visual is complete when the voice says it.
- `check` reports `[cue]` when the phrase is not in the clip. Write the phrase in the form that the voice reads (a rule in `spoken_rules.py` changes the words).
- `self.title("key", until="phrase")` shows the title of the chapter, then parks it at the top left. Use it in the first beat of a chapter, and use the rest of the beat for the first visual. `self.chapter("key")` uses the full beat for the title.
- `self.clear_stage()` fades all before a new screen. It keeps the title of the chapter.
- `self.dur("key")` gives the length of the clip.

## 3. What is on the screen

- One screen for each beat, or a screen that changes a little during the beat. A screen with many objects is difficult to read.
- Use the blocks first. For the rest, use the helpers of `videogen.theme`: `T` (LaTeX text), `M` (math), `lines`, `LabeledBox`, `arr` (arrow), `path_arrow`, `stack`, `sweep`, `appear`.
- `T()` reads LaTeX. Use `plain()` for text with `_`, `%`, `&`, `#` or `$`: these characters are commands for LaTeX.
- The title of the chapter stays at the top left: keep that area free. Put content at `y < 3.0` on the left side.
- **The band at the bottom is for the subtitles.** Keep all the content above `y = -2.9`: with the look of the template, the band is 140 pixels at 1080p, and the subtitles are drawn there. The logo is in the corner at the top right: keep free the area with `x > 5.8` and `y > 2.2`. The blocks keep both free with their default positions. When you give a position or a height to a block, or you write geometry by hand, stay above the band.
- `videogen check` reports, for every object on the stage and not only for the lines of text, what is near the border, under the logo or in the band, and what covers or crosses a line of text (`references/review.md` has the table). It does not see a color that does not read, or a visual at the wrong place: the sheets at the three moments of the beat (`videogen sheet --moments`) and the sheets of the film (`videogen sheet --film`, Step 6 of the skill) show them.
- A window of code is made with the block `code_window(title, lines, size=20, center=(0.4, 0.0), width=None)`: it keeps the indentation of the lines. `window.frame`, `window.title` and `window.body` are its parts; `window.line(index)` is one line; `window.highlight(index, color)` points at one line; `window.color(index, color)` colors one line. Do not write code in `T()`: LaTeX loses the indentation.
- Colors: `SERIES["blue"]`, `["orange"]`, `["aqua"]` for data, in this order. `BRIGHT[...]` for diagrams. `INK["secondary"]` and `INK["muted"]` for text of less importance.
- Keep the same color for the same thing in the full video: the `visual` notes of the plan say the color of what comes back in several chapters.

## 4. The entrance of the objects

- `appear(object)`: the entrance that agrees with the type of the object (a box, text, a line).
- `FadeIn(object, shift=UP * 0.08)`: text.
- `Create(arrow)`: an arrow or a line. `GrowFromEdge(bar, DOWN)`: a bar from its base.
- `Write(text)`: only for a title.
- `Indicate`, `Circumscribe`: to point at an object on a word of the voice. They pass over what is near their target for a second: give them a target that holds the label too (`VGroup(box, label)`), or a small `scale_factor`, so that the label is never under the shape.
- To show one part of a block, use the parts that the block gives, as `points.row(2)` in the example of `takeaways`. `get_part_by_tex("a phrase")` gives None on a `T()` made from one string, and `FadeIn(None)` does nothing, without an error: `videogen check` cannot see it. Only the contact sheet shows the missing line.
- An entrance of 1 to 2 seconds. A list of objects: `LaggedStart` with `lag_ratio` 0.1 to 0.3.

## 5. Charts

- A bar starts at zero. When the values are near each other, use `dot_plot`.
- Put a note on the chart when the values are approximate or illustrative.
- The blocks put the colors, the axes, the labels and the legend in the correct form: do not rebuild them by hand.
- `references/blocks.md` has the catalog.

## 6. The end of a chapter

The scene fades all at the end. For the last chapter of the video, the credits stay on the screen:

```python
class Summary(NarratedScene):
    scene_key = "ch10"
    lead_out = 4.0

    def wrap_up(self):
        super().wrap_up(fade=False)
```

## 7. Traps of Manim 0.22.1 and of the template

Found in the last two videos. Each one costs a round of correction, and some are invisible on a sheet at the end of the beat.

- **An indentation written in LaTeX is lost** when the line is placed. A window of code is made with the block `code_window`: `code_window(title, lines, size=20, center=(0.4, 0.0), width=None)`. Its parts are `frame`, `title` and `body`; its methods are `line(index)`, `highlight(index, color)` and `line_color(index, color)`.
- **`Circumscribe` and `Indicate` pass over a label for a second.** Give them a target that holds the label too, or a small `scale_factor`.
- **A `Tex` with two lines has the second line centered.** Use `T()` with a list of lines, or `lines()`, when the lines must start at the left.
- **A mobject animated twice in one `play` keeps only the last animation.** The first is lost, without an error. Divide the `play`, or animate the mobject once.
- **`BRIGHT` has no "magenta".** It is in `SERIES`. The keys of `BRIGHT` are blue, orange, aqua, amber, violet, red, green, cyan, yellow.
- **A name of a module constant that hides a name of Manim**: `LEFT`, `RIGHT`, `UP`, `DOWN`, `Table`, `DEG`. The scene imports `manim` with `*`, and your constant replaces the name in the whole file: the error is far from the cause. Use another name (`MARGIN_LEFT`, `ComparisonTable`).
- **`set_opacity` on a white card makes it lighter**, not transparent: the card does not cover what is under it. Use a fill with a low opacity, or `set_fill(opacity=...)` on the card only.
- **A local variable with the name of a function of the module hides it in the whole function.** A variable named `lines` or `card` makes the call `lines(...)` fail below it. Use another name for the variable.
