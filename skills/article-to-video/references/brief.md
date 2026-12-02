# Brief: the common rules of a video in two files

Read this at Step 5 and Step 6 of the skill, when your tools can start subagents.

In this file, the brief gives the names between `<` and `>`: `<videogen>` is the command of the
template, `<project>` the folder of the video, `<skill>` the folder of this skill and `<template>`
the folder of the template.

## Why two files

Every agent knows only its brief, and every brief costs the main agent a request. In the last
video the main agent wrote the rules of the video in `build/plan/BRIEF.md` for the builders and in
`build/plan/REVIEW.md` for the reviewers, and the brief of each agent was five lines. This is the
way of the skill:

- The **common rules of the video** (the folders, the file of each chapter, the words of the voice,
  the traps, the look) are written once, in the project, before the first agent starts.
- The **brief of an agent** has only the role, the chapter, the command of the template, the
  paths, and the file to read.

The two files are part of the plan: they are complete before Step 5, like `narration.py` and
`storyboard.md`. Write them when you have the plan, not at the last moment.

## The two files

Copy the two templates below into `build/plan/` of the project: `BRIEF.md` for the builders and
`REVIEW.md` for the reviewers. Fill every part between `<` and `>`. Delete the parts that the
video does not need, and add what the video found: a trap found by a builder goes in `BRIEF.md`
before the next builders start.

Keep each file short: the agent reads it at each request. The templates are the common rules of a
video; the catalog of the blocks (`blocks.md`) and the rules of the scenes (`scenes.md`) stay in
the skill, and the agent reads them from there.

## Template of `build/plan/BRIEF.md`

```markdown
# BRIEF: the rules of the builders of <title of the video>

The video is in <project>. The template is in <template>. The command is <videogen>.
Each builder reads this file, then `subagents.md`, part "The builder", in the folder of the skill.

## Folders

- Scenes: `scenes/` of <project>. One file for each chapter (see the table).
- Sheets of a chapter: `build/sheets/l/` of <project>, the names start with the chapter.
- Figures: `build/source/figures/`, with `build/source/figures.md`. Open a figure only when the
  `visual` note of a beat comes from it.
- Plan: `narration.py`, `storyboard.md`, `spoken_rules.py`, `scenes/video_data.py`. Read them
  through `<videogen> brief --root <project> <chapter>`: do not open them whole. Leave them as
  they are.

## The file of each chapter

| Chapter | File | Title | Beats |
|---|---|---|---|
| ch01 | `scenes/ch01_<name>.py` | <title> | <n> |
| ch02 | `scenes/ch02_<name>.py` | <title> | <n> |

The builders work at the same time, at most four: each one changes only the file of its chapter.

## The parts of the file

- One class that inherits from `NarratedScene`, with `scene_key` = the chapter. The visuals of each
  beat in `with self.beat("key"):`. The helper functions of the chapter stay in the file.
- `<videogen> api` gives the signatures of the functions of the theme and of the blocks
  (`<videogen> api card table` filters). Do not read `videogen/theme.py` and `videogen/blocks.py`.
- The examples of the blocks are in `examples/demo/scenes/` of <template>.
- <The conventions of this video: the keys of the beats, a helper common to more chapters and
  where it is, a block used in an unusual way.>

## The words of the voice

- The rules of this video are in `spoken_rules.py`: <list them, one line each, with the reason>.
- A phrase of `hold_until` is written as the voice reads it. A path or a method (`pom.xml`,
  `examples/`) is written with its token: the voice says "dot" and "slash".
- <The names that the voice reads in a special way in this video, and the form to use.>

## The traps of this video

- The traps of Manim and of the template are in `scenes.md`, section 7. Read them.
- <What the builders before you found: a block that needs a position, a figure that was read
  wrong, a label that does not read at 480p.>

## The look

- The band at the bottom is for the subtitles: content above `y = -2.9`. The logo is at the top
  right: keep free `x > 5.8` and `y > 2.2`. The title of the chapter is at the top left.
- The colors of the `visual` notes are those of the full video: keep them.
- Before you say CLEAN: `check` clean, the sheets at the end of the beats, the sheets of the three
  moments (`sheet --moments`), and the small text at 1080p once.

## The corrections

- `<videogen> check --root <project> <chapter>`, then `render --quality l`, then the two `sheet`.
  At most four rounds. `review.md`, in the folder of the skill, says what `check` reports.
- A phrase that the voice reads badly goes in `not solved`: you do not write the rule.
- A value read from a figure is approximate: the chart has its note, and the report says it.
```

## Template of `build/plan/REVIEW.md`

```markdown
# REVIEW: the rules of the reviewers of <title of the video>

The video is in <project>. The template is in <template>. The command is <videogen>.
Each reviewer reads this file, then `subagents.md`, part "The reviewer", in the folder of the skill.

## Folders

- Sheets of the film: `build/sheets/h-film/` of <project>, the names start with the chapter.
  The film is `out/<name>.mp4`. The scenes are in `scenes/`.
- The plan, through `<videogen> brief --root <project> <chapter>`: the `visual` note of each beat.
  Do not open `narration.py` whole.

## The file of each chapter

| Chapter | File | Beats |
|---|---|---|
| ch01 | `scenes/ch01_<name>.py` | <n> |

## What to verify

- The three points of the look (`review.md`, in the folder of the skill, has them): the background
  and the logo, the subtitle in the band, no visual in the band or under the logo.
- The middle of the beats: a beat with an animation can be right at the end and wrong in the
  middle. Take a frame of the film there, and open it.
- The small text at 1080p: read the labels that you can read wrong.
- <What the first builders found in this video, so that you know where to look.>

## How to correct

- Change only the file of the chapter. Then `<videogen> check --root <project> <chapter>` and
  `<videogen> render --root <project> <chapter>`. The main agent assembles the film again.
- `<videogen> api` (with a word to filter) gives the signatures of the functions: do not read the
  source of the engine. `scenes.md`, in the folder of the skill, says how to write a scene, and
  section 7 lists the traps.
- You correct once, in the report. When the cause is not the scene (`video.toml`, the voice, the
  film), change nothing: write it in `not solved`.
- One item in `fixed` for each correction, with the beat and what changed, and `layout moved`
  when you moved one: the main agent puts each corrected beat in the list that the user reads
  before asking for a second review.
```

## The brief of an agent

Five lines, no more. The agent reads the file of the project, its part of `subagents.md`, and the
files that they name. For a builder:

    You are the builder of the chapter ch03 of a video made with AIVideoGenerator.
    Read <project>/build/plan/BRIEF.md, then <skill>/references/subagents.md,
    part "The builder", and do what they say.
    The command of the template is <videogen>. The video is in <project>.
    The template is in <template>.

For a reviewer, change the role, the chapter, `BRIEF.md` into `REVIEW.md` and the part. For a
second builder, add one line: `A builder before you left these problems: <the lines not solved>`.

When an agent stops with "429 rate limit reached for requests", resume it with a message to its
id: "Continue." Its context is there. Do not start a new one for the same chapter.

## After the video

The two files stay in `build/plan/` of the project: the next video of the user starts from them,
and a trap found in this video goes into the templates of the next one.
