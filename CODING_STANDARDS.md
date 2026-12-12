# Coding standards

Read when reviewing a change, not while writing one. Formatting, imports, types and tests are checked by `tools/check` and by CI; this file holds only what a check cannot decide.

## Claims match the Trace

- A number in the README, a doc or a Report is one the code computed from a Trace in `tests/traces/`, or one the Target printed. Check it against its source.
- Words like "always", "exactly" and "every" about live behaviour need more than one run behind them. `tools/smoke-target 5` is the way to get them.
- A statement about timing says it comes from an emulated Target. Nothing claims anything about QNX's own performance.

## The format comes from real Traces

- A change to the parser or to how events are paired is backed by an event sequence found in a Trace from a real Target, quoted in the test or the commit message.
- Hand-written trace text is used only to check arithmetic, and is labelled as not a recording.

## A Finding is something the reader can verify

- Every Finding carries the threads, the Edges it runs along, and an evidence timeline.
- A new detector is tested on all three fixtures: it reports what it should on one, and nothing on the others, with and without `--only`.

## Trace content is untrusted

- Names from a Trace reach the Report only as escaped text or attribute values. Nothing from a Trace goes into the stylesheet or the script.
- Values interpolated into a command run on the Target are quoted.

## Vocabulary

- Code, the Report, the summary and the docs use the terms in `GLOSSARY.md` and none of the words it lists to avoid.

## The repository stays free of QNX software

- No QNX binaries, images or licence files are committed. `target-vm/` stays ignored.
