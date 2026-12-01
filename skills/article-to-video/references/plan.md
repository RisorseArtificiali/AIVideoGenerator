# Plan: chapters, storyboard and narration

Read this at Step 2 and Step 3 of the skill. In the personalized mode, `personalized.md` comes first: the plan follows what the user decided there.

## 1. Understand the source

As you read, make these notes:

- The main claim, in one sentence.
- The parts of the argument, in the order of the source. The order of the source is usually good: the reader of the source and the viewer of the video learn in the same order.
- Each number that matters, with its source (a table or a figure) and its precision.
- What the figures add to the text: a number, a limit, a row where another option wins. They are part of the source. A full video reports them, and the screen says that they come from a figure.
- Each figure: what it shows and which block can redraw it (a chart, a pipeline, a table, a quote).
- What the source gives as a rumor, an opinion of the author, or a limitation of a study.

Know every figure: what it shows, and which block can redraw it. With subagents, `build/source/figures.md` has it. The figures show the structure of the explanation: a figure with a loop becomes a `pipeline` with a loop, a table becomes a `compare_table`.

## 2. Plan the chapters

- 6 to 12 chapters for a full video. Each chapter has one idea and a short title.
- Chapter 0 is the opening: the title of the video, and the question that the video answers. Chapter `ch00` has no number in `CHAPTERS`.
- The last chapter is the summary, with the credits at the end.
- For a short video: 3 to 5 chapters in all, the opening and the summary included, and only the core idea.
- A chapter of 5 to 10 beats is easy to build and to correct.

## 3. Write the narration

Write `narration.py` in the language of the video. The file has this form:

```python
from collections import namedtuple

Beat = namedtuple("Beat", "key text visual")

SCENE_ORDER = ["ch00", "ch01"]
CHAPTERS = {"ch00": ("", ""), "ch01": ("1", "The idea")}
NARRATION = {
    "ch00": [Beat("a1", "First sentence of the voice.", "Title of the video.")],
    "ch01": [Beat("b1", "Second sentence.", "A pipeline with a loop.")],
}
```

Rules:

- A beat is one or two short sentences: 10 to 30 words. It is one audio clip.
- The keys are short: `a1`, `a2` in the first chapter, `b1`, `b2` in the second, and so on. The scenes use the keys.
- The `visual` note says what is on the screen during the beat. The note is for the user and for the scenes. One screen for each beat.
- When a thing comes back in several chapters (a series, a model, a category), say its color in the `visual` note the first time and each time after. The scenes are made by agents that do not see the work of the others: the note keeps one color for one thing in the full video. The names of the colors are the keys of `SERIES` and `BRIGHT` in `videogen/theme.py`: for data, `SERIES` in its order (blue, orange, aqua, amber, magenta, green, violet, red, gray); for diagrams, `BRIGHT` (blue, orange, aqua, amber, violet, red, green, cyan, yellow).
- Write the numbers in the format of the language in the text that the voice reads. Write the text for the ear, not for the page: no parentheses, no citations in the middle of a sentence.
- Do not put in the voice what the viewer can read on the screen.
- Give each clause its punctuation, and keep the clauses short. The subtitles of the film end a line on the punctuation. After 36 characters they break between two content words, which leaves a line without an end. Thus prefer two short clauses to one long sentence. A line ends on the punctuation only from 12 characters, and the last clause of a beat, when it is shorter, joins the first words of the next beat: end each beat with a clause of 12 characters or more. Keep the clauses of 12 to 36 characters.
- The voice reads approximately 150 words each minute. A full video of 18 minutes has approximately 2,600 words.

### The lines of the subtitles

After writing `narration.py`, run:

```bash
videogen lines --root <project>
```

It predicts the lines of the subtitles before the voice, and reports the clauses and the beats to correct: a line of one word, the last clause of a beat under 12 characters. Correct the text, and start it again until it prints no problem. In this way the lines are right before `videogen tts` (Step 4), and the voice is made once. When you change a beat of `narration.py` after the voice, run `videogen lines` on it again.

### Names that the voice reads badly

Some names are not words of the language of the video: product names, benchmarks, abbreviations.

- Read `pronunciation.md`, in the folder of this file, before you write a name in the voice. It lists the names already verified with the voice Andrew of edge-tts, and the names to avoid in the voice. A name in the list needs no rule. Write a name of the list to avoid in another form, as the file says.
- A path or a method written in the narration (`pom.xml`, `examples/`, `conversations/send`) needs no rule in `spoken_rules.py`: the subtitles keep the written token, and the voice says "dot" and "slash". A phrase of `hold_until` can be written with the token of the script.

Two solutions for the other names:

1. Say the meaning in the voice, and show the name on the screen. Example: the voice says "a test of common sense", the screen shows "HellaSwag". Use this for names that the voice cannot say.
2. Write a rule in `spoken_rules.py`: a regular expression and the text that the voice reads. The script keeps the normal spelling. Example: `(r"v2\.1", "version 2 point 1")`.

`videogen transcript` (Step 4) shows which names need a rule. Probe the pronunciation only for the names that are not in `pronunciation.md`. At the end of a video in English, add the names verified in that video to the file.

## 4. The storyboard

Write the storyboard in `storyboard.md` of the project, after `narration.py`. It is the record of the plan: the skill goes on to Step 4 without an approval.

| Chapter | Title | Beats | On screen |
|---|---|---|---|
| ch01 | The idea | 9 | a pipeline with a loop, then two stacks |

Add the total of beats and the estimated duration. Then list the choices that the user can want to change, each with its beat: a point that comes from a figure, an opinion of the source, what a short video leaves out. In the personalized mode, mark the chapters and the beats that come from the content of the user or from an external source.
