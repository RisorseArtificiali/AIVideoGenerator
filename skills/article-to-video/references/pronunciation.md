# Pronunciation: the names in the voice

Read this at Step 3 of the skill, before writing a name in the narration, and at Step 4, before
probing the pronunciation. The main agent adds the names verified in a video to this file, at the
end of the video.

A name that is not a word of the language of the video (a product, a class, an abbreviation) can
be read badly by the voice. A probe costs a clip and a transcription, and a rule costs the voice
of the whole video again. Thus the names already verified are here: do not probe them.

## Paths and methods

A path or a method written in the narration (`pom.xml`, `examples/`, `conversations/send`) needs
no rule in `spoken_rules.py`: the subtitles keep the written token, and the voice says "dot" and
"slash". A phrase of `hold_until` can be written with the token of the script.

## The voice Andrew of edge-tts

Verified in three videos in English (2026-12-01, 2026-12-02).

### Read well as written

No rule, no probe:

`OneRing`, `Trigger`, `TriggerSink`, `LoopEngine`, `EffectExecutor`, `JournalStore`,
`ChannelAdapter`, `PolicyEnforcementHook`, `InputGuardrailHook`, `CronTrigger`,
`OneRingRuntimeBuilder`, `Quarkus`, `SnakeYAML`, `Jackson`, `JSON-RPC`, `MCP`, `A2A` ("A two A"),
`Javadoc`, `daemon`, `Java`, `LLM`, `SDK`, `ADR` ("A D R"), `temperature`, and the names of the
modules with hyphens.
- From the video of chapter 03 (33 probe clips, heard with the small and the medium recognizer):
  `AgentLoader`, `RunCommand`, `RunReportFormat`, `OneRingEnv`, `gpt-4o`, `openai-responses`,
  `vertex`, `anthropic`, `Maven`, `JDK`, `SQLite`, `MUTATING`.
- An option of a command line: the voice drops the two dashes and reads the name (`--input` is
  "input", `--recover` is "recover", `--agent-dir` is "agent dir", `--state-dir` is "state dir").
  The service gives one word for the token: the subtitles keep it.
- `.env`, `.gitignore`, `.onering` are read "dot env", and so on.
- `KEY=VALUE` is read "key equals value".

### To avoid in the voice

Write the sentence in another form, or say the meaning:

- "Trigger with": it sounds like "triggered". Put a comma, or another word, between them.
- "OneRing run": the voice reads it as one word. Write "the run of OneRing", or "OneRing runs".
- A name with an underscore: the voice says "underscore" (`OPENAI_API_KEY` is "OpenAI underscore
  A P I underscore key"). Write a rule, or say the meaning.
- `Picocli`, `TamboUI`: the voice does not read them as they are written. Say the meaning ("the
  parser of the command line", "the library of the interface"), and show the name on the screen.
- A name of a long class of test: say "the test of <what it tests>", and show the name on the
  screen.

### Read as the voice says them

A rule of ONE token each in `spoken_rules.py`. Two tokens give respelled subtitles (the origins
of the rule appear in the subtitles):

- `LangChain4j`: the voice says "LangChain for Java". The recognizer does not know "LangChain":
  hear the clip with a prompt before you change it.
- `ADR-0*(\d+)`: the voice says "A D R" and the number, as "A D R seven".
- `UC-46` is read "you see 46": write "use case 46" in the narration.
- `OPENAI_API_KEY` is read "OpenAI API key"; `ONERING_STATE_DIR` is read "OneRing state dir";
  `MODEL_PROVIDER` is read "model provider".
- `StateDir`: the voice drops the second syllable. It is read "State Dir".
- A chapter number in the voice is a word: "chapter three", not "chapter 3".

## The Italian voices (Isabella, Elsa)

A list for these voices does not exist in the skill yet. Until it exists, read the memory of the
project: the notes of the user on the pronunciation of the Italian voices (the dates and the
numbers that break the subtitles, the short clauses, the liaisons to avoid), and the notes on the
voice of the user with `omnivoice`. When a video in Italian verifies its names, write the list
here in the same form as the one above.

## The engine omnivoice

With `omnivoice`, a token of the text keeps its written form in the subtitles, and the voice reads
the numbers in words. The names verified with Andrew are not verified with omnivoice: a clone
copies the vowels of its sample. Probe a name only when the transcript of the clip is different
from the script.

## At the end of a video

1. Collect the names that the video probed, and what the voice did: read well, read badly, read
   in another form.
2. Add the names read well as written to the first list, the names to avoid to the second, and
   the rules of one token to the third. Write the date and the voice.
3. Leave out the names of one video only, when they are not likely to come back (a class of a
   project that the next video does not mention).
