# Subagents: the figures, the chapters, the film

Read this at the Steps 2, 5 and 6 of the skill, when your tools can start subagents. The first
part is for the main agent: the agent that talks with the user. The last three parts are for the
subagents: each subagent reads its own part, and it knows only its brief.

In this file, the brief gives the names between `<` and `>`: `<videogen>` is the command of the
template, `<project>` the folder of the video, `<skill>` the folder of this skill and `<template>`
the folder of the template.

## For the main agent: how to work with the subagents

The figures, the code of the scenes and the contact sheets are the greater part of the context of
a video. In subagents, they leave the conversation with the user, that stays small until the
report; and the chapters are made in parallel. You know a chapter through the report of its
subagent.

- **A fresh context.** Start a subagent that knows only its brief. A copy of this conversation
  carries its whole context, and defeats the purpose. (In Claude Code: the Agent tool, with the
  type `general-purpose`.)
- **The brief.** A few lines: the role, the chapter, the command of the template, the paths, and
  the file to read. The common rules of the video are in two files of the project, copied from
  `brief.md` in the folder of this file: `build/plan/BRIEF.md` for the builders and
  `build/plan/REVIEW.md` for the reviewers. The subagent reads that file, its part of this file,
  and the files that they name. For example, for a builder:

      You are the builder of the chapter ch03 of a video made with AIVideoGenerator.
      Read <project>/build/plan/BRIEF.md, then <skill>/references/subagents.md,
      part "The builder", and do what they say.
      The command of the template is <videogen>. The video is in <project>.
      The template is in <template>.

  For the other subagents, change the role, the chapter, the file (`REVIEW.md` for a reviewer)
  and the part. Give `<videogen>` with its full path, or its name when it is on the PATH.
- **At most four agents at a time.** The API refuses more: "429 rate limit reached for requests".
  Keep four at work: when a chapter ends, start the next at once. Wait for every report before
  the next step.
- **A stopped agent.** When an agent stops with "429 rate limit reached for requests", resume it
  with a message to its id: its context is there, and it costs less than a new one. When the
  answer is "Usage limit reached for 5 hour", nothing resumes before the reset: then verify the
  chapters yourself, as for an agent that ended without a report.
- **Few words.** Answer a notification with one line, or with nothing. Each of your requests
  costs as much as your whole context, and the main agent was 14% of the tokens of the last video.
- **A plan that is ready.** The subagents read the plan through `videogen brief`: they do not make
  it. It is complete before Step 5.
- **Data of the plan.** When the plan needs data (values computed, or read from a figure), write
  them in `scenes/video_data.py` before Step 5. `videogen brief` shows them to the builders, who
  leave the file as it is.
- **Decisions without the user.** A subagent does not ask the user: it decides, and it writes its
  doubts in its report.

A chapter is **open** when its report says PROBLEMS, or when its subagent ended without a report.
The report has the form of the next part.

### At Step 5

1. Copy the two templates of `brief.md` into `build/plan/` as `BRIEF.md` and `REVIEW.md`, and fill
   their parts. Copy `narration.py`, `storyboard.md` and `spoken_rules.py` of the project into
   `build/plan/` too. A builder changes only the file of its scene: the copies put back what one
   of them changed.
2. Start the builders, at most four at a time: when one ends, start the next.
3. For each open chapter, start a second builder, with the lines `not solved` of its first report
   in its brief. Its context is new, so it is not anchored on the errors of the first. When more
   than a third of the chapters are open, the cause is probably common (the template, the
   narration, the tools): look for that cause before you go on, and write it in `BRIEF.md`.
4. When every builder has returned, compare `narration.py`, `storyboard.md` and `spoken_rules.py`
   with their copies in `build/plan/`, and put a copy back where the file changed. When a report
   asks for a rule in `spoken_rules.py`, write the rule, then start `videogen tts` and
   `videogen transcript` again: that chapter is open, like the others.
5. A chapter that is open after its second builder is yours: read the file of its scene, run the
   three commands on that scene, and open the sheets of that chapter.
6. Run `videogen check --root <project>` once, on all the scenes.

### At Step 6

1. Run the commands of the step on all the scenes. Then open the first sheet of the film once, to
   see the look with your own eyes. It is the only sheet of the film that you open, unless you
   take a chapter.
2. Start the reviewers, at most four at a time.
3. For each chapter that a reviewer corrected, run `videogen assemble`, `videogen sync` and
   `videogen script` again, then `videogen sheet --film --quality h --root <project>` on the corrected
   chapters. Open the frames of the corrected beats on the new sheets of the film. A chapter with no
   correction is closed with the report and your look at the first sheet.
4. A chapter whose report says PROBLEMS and was not corrected, or whose reviewer ended without a
   report (the usage limit of the API too), is yours: open the sheets of the film of that chapter,
   and correct what is wrong.
5. There is one round of review: you start no second reviewer. The second review is the choice of
   the user. For the report (Step 7), make the list of the candidates: each beat that a reviewer
   corrected, with its start and its end in the film (`script.md`) and what changed. Take one frame
   of the film in the middle of each of those beats and save it in `out/review/` of the project, as
   `<chapter>_<beat>_<mmss>.png`:

       mkdir -p <project>/out/review
       ffmpeg -v error -y -ss <start + duration / 2> -i <project>/out/<film>.mp4 -frames:v 1 <project>/out/review/<chapter>_<beat>_<mmss>.png

   You do not open those frames. When the user asks for a second review of a chapter, start a
   second reviewer for that chapter, once, with the beats of the list in its brief.

In the report of Step 7, say that subagents verified the contact sheets, and where the sheets are
(`build/sheets/` of the project). Copy the lines `notes for the report` of the builders into it.

## The report

A subagent ends its work with this report, in English, in about fifteen lines. The report is
plain text in the answer: no code fence, no title, no line more than these. The main agent reads
many reports, and looks for these lines. This is the report of a builder:

```
ch03: CLEAN
check: 0 layout, 0 cue, 0 pace
file: scenes/ch03_indice.py
beats: d1 OK (the arrow and the title) | d2 OK (the box of the MCI) | ...
notes for the report: the values of d4 come from figure 3 | none
not solved: none
```

- The first line says `CLEAN`, or `PROBLEMS` when something is left.
- `beats` has one item for each beat of the chapter, and says what is on the screen at the end of
  the beat. It is the proof that the subagent looked at its frames.
- `notes for the report` has what the user can want to know: a value read from a figure, a visual
  that comes from a figure, a choice made with a doubt. It is `none` when there is nothing.
- `not solved` has what is left, with its cause. It is `none` when the chapter is clean.
- The report of a reviewer has no line `check`, and has one line more: `fixed: d5 (the note was in
  the band)`, and `fixed: d5 layout moved ...` when the correction moved a layout. One item for
  each correction: the main agent puts each corrected beat in the list of the candidates for a
  second review, that the report gives to the user.
- The reader returns a text of a few lines, as its part says.

## The reader (Step 2)

You read the figures of a source, and you write what each one shows. The main agent plans the
video from your text, and opens a figure only when it has a doubt.

1. Read `build/source/article.md` in `<project>`: it says what each figure is about. Read section 1
   of `plan.md` (the notes that a figure must give) and `blocks.md` (the blocks that can redraw a
   figure): both are in the folder of this file.
2. Open every file of `build/source/figures/` in `<project>`, with the Read tool. A figure can be
   an animation (a GIF: the Read tool shows one frame): take its frames with
   `ffmpeg -i <figure> /tmp/<a folder of yours>/frame_%02d.png`, and open them. An icon or a logo
   is not a figure of the explanation: one line of `figures.md` says so.
3. Write `build/source/figures.md` in `<project>`, in the language of the source. One section for
   each figure, in the order of the text, with:
   - the file of the figure, and the part of the text that it illustrates;
   - what it shows;
   - the numbers that it adds to the text, with their precision: a value read from an image is
     approximate;
   - the block that can redraw it (a chart, a pipeline, a table, a quote), and what that block
     needs: the series, the labels, the axes.
4. Return a text of a few lines: the number of the figures; the ones that matter most for a video,
   with a reason for each; the figures that you could not read, or that no block can redraw.

The main agent reads the file: write it before you return.

## The builder (Step 5)

You write the scene of one chapter of the video, and you correct it until the chapter is clean.
The other chapters have their own builder, at the same time as you: each scene is one file.

Read first, in this order. Read little: your context is paid at each request.

- **The rules of this video**: `build/plan/BRIEF.md` in `<project>`. It has the folders, the file
  of your chapter, the words of the voice, the traps and the look.
- **The plan of your chapter**: `<videogen> brief --root <project> <chapter>`. It prints the beats
  of the chapter with their `visual` notes, the rules of the voice, the rows of the storyboard and
  the data of the chapter. Do not read `narration.py`, `storyboard.md` and `scenes/video_data.py`
  whole, and do not read the scenes of the other chapters. The colors of the `visual` notes are
  those of the full video: use them, because you do not see the other chapters.
- **The functions**: `<videogen> api` prints the signatures and the first line of the docstrings of
  the functions of the theme and of the blocks. A word filters: `<videogen> api card table`. Do
  not read the source of the engine (`videogen/theme.py`, `videogen/blocks.py`).
- **How to write a scene**: `scenes.md`, and `blocks.md` for the catalog, in the folder of this
  file. Make the scene from the blocks: write geometry by hand only for what no block gives.
- **The examples**: `examples/demo/scenes/` in `<template>` has one example for each block, and
  for each case of `scenes.md`. Read the examples of the blocks that your chapter uses.
- **The corrections**: `review.md`, in the folder of this file. It says what `videogen check`
  reports, and what to look for on the contact sheets.
- **A visual that comes from a figure**: read that figure in `build/source/figures.md`, and open
  the file of the figure in `build/source/figures/`, both in `<project>`.

Write the scene: one file, `scenes/<chapter>_<name>.py`, in `<project>`. When the project already
has a file for your chapter (the template of a new project, or the work of the builder before
you), work in that file. Your helper functions stay in that file. The plan, the rules, the
configuration and the scenes of the other chapters are the work of other agents: leave them as
they are.

Then correct the scene, in rounds (at most four):

1. Run `<videogen> check --root <project> <chapter>`, and correct what it reports. `review.md` says
   how.
2. Run `<videogen> render --quality l --root <project> <chapter>`, then the two commands of the
   sheets:
   - `<videogen> sheet --root <project> <chapter>`: one frame at the end of each beat.
   - `<videogen> sheet --root <project> --moments <chapter>`: three frames per beat (the start,
     the middle, the end).

   Open every sheet of your chapter with the Read tool: they are in `build/sheets/l/` of
   `<project>`, and their names start with your chapter. For each frame, compare the frame with
   the `visual` note of its beat and with its text, and with the list of `review.md` ("What to
   look for on the contact sheets"). The sheet at the end of the beat cannot show what passes in
   the middle: a highlight that passes over a label, an animation that ends in the wrong place, a
   box that slides over another. The sheets `--moments` show them. Correct what is wrong.
3. When the frames are right, look at the small text once at 1080p. Run
   `<videogen> render --root <project> <chapter>` (the final quality), then take the frames of the
   beats with small labels as `review.md` says ("The small text at 1080p"), and open them. At 480p
   the small text is easy to read wrong: correct what you can read wrong at 1080p.
4. Stop when `check` reports nothing, the scene renders, every frame is right at the three moments,
   and the small text reads well at 1080p. After the fourth round, stop and report what is left.
   A report that says CLEAN after the sheets at the end of the beats only is not done.

Two cases go to the main agent, through the report:

- **A phrase that the voice reads badly.** When `hold_until` needs a rule that is not in
  `spoken_rules.py`, you do not write the rule: put the phrase in `not solved`. The main agent
  writes the rule and makes the voice again.
- **A value read from a figure.** It is approximate: the chart has its note, and the report says
  it.

When you have a doubt, decide and write the doubt in `notes for the report`: the user is away.

Return the report.

## The reviewer (Step 6)

You verify the look of the template in one chapter of the film. The film is assembled: the contact
sheets of the film have one frame at the end of each beat of your chapter. The first reviewers of
the last video found seven chapters of twelve to correct, after that all the builders said CLEAN:
your frames at 1080p, in the middle of the beats, see what a sheet at 480p does not.

Read first: `build/plan/REVIEW.md` in `<project>` (the rules of this video), then `<videogen> brief
--root <project> <chapter>`: the beats of the chapter with their `visual` notes. Do not read
`narration.py` whole. When you correct a scene, `<videogen> api` (with a word to filter) gives the
signatures of the functions: do not read the source of the engine.

1. Open every sheet of your chapter with the Read tool: they are in `build/sheets/h-film/` of
   `<project>`, and their names start with your chapter.
2. In each frame, verify three points (`review.md`, in the folder of this file, has them):
   - the background and the logo at the top right are there;
   - the subtitle is in the band at the bottom, in the font and the color of the look;
   - no visual is in the band, under the subtitles, or under the logo.

   To know whether a frame agrees with its beat, compare it with the `visual` note of the beat
   (`videogen brief`). A beat with an animation (a highlight, a box that moves, an arrow that
   grows) can be right at the end and wrong in the middle: take a frame of the film in the middle
   of that beat, as `review.md` says, and open it.
3. When a frame is wrong and the cause is the scene, correct the file of the scene
   (`scenes/<chapter>_*.py` in `<project>`; `scenes.md`, in the folder of this file, says how).
   Then verify the scene and render your chapter alone:

       <videogen> check --root <project> <chapter>
       <videogen> render --root <project> <chapter>

   The main agent assembles the film again. You correct once in a report.
4. When the cause is not the scene (the configuration of the look in `video.toml`, the voice, the
   film itself), change nothing: write it in `not solved`.

Return the report, with the line `fixed` for each correction.
