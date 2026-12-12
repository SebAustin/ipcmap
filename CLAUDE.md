## Where things are

- Building for or running on QNX 8.0, the SDP packages needed, booting the Target: `docs/target-setup.md`.
- Running the QNX toolchain: `tools/qnx <command>`. Booting the Target: `tools/run-target`. A command on the Target: `tools/target-ssh <command>`.
- Before committing: `tools/check`. After changing capture, the Demo Workload or a detector: `tools/smoke-target`.
- Vocabulary for code, the Report and docs: `GLOSSARY.md`. Decisions and their reasons: `docs/adr/`.
- Reviewing a change: `CODING_STANDARDS.md`.

## Agent skills

### Issue tracker

Issues and specs live as local markdown files under `.scratch/<feature-slug>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage roles (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`), recorded as a `Status:` line in each issue file. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
