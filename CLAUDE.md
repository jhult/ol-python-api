## Commit Style

Use conventional commit messages. subject under 72 chars, imperative mood (write like a command: "add feature" not "added feature"). body with soft wrapping. types: build, ci, docs, feat, fix, perf, refactor, style, test. commit after each logical unit of work not just at the end of a feature. always commit `prompt-log.md` alongside code changes.

## Prompt Log

Log EVERY single prompt, tool call, and AI response to `prompt-log.md` in the repo root. Format:

```
---
### 1:40 PM (use date '+%-I:%-M %p' to get current local time)
---
#### Prompt
> my prompt **verbatim**; allow multi-line text
#### Tool Calls
> `Write(.gitignore)`, `Edit(CLAUDE.md)`
#### Response
> if response is long, condense it to summary (key decisions, files changed, test results); allow multi-line text
```