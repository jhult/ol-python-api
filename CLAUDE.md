## Commit Style

Use conventional commit messages. subject under 72 chars, imperative mood (write like a command: "add feature" not "added feature"). body with soft wrapping — each paragraph is one continuous line with no internal newlines; the viewer handles wrapping at display time. types: build, ci, docs, feat, fix, perf, refactor, style, test. commit after each logical unit of work not just at the end of a feature. always commit `prompt-log.md` alongside code changes.

## Testing

Write tests FIRST. No production code without a failing test.

Red-green-refactor (failing test, passing test with minimal code, then refactor).

One behavior per test.

All tests should call the live Open Library API, not mock it.

Test error scenarios should also hit the live API. Use a very short timeout (0.001s) to trigger real timeouts, request non-existent works for real 404s. Be respectful of OL's rate limits in tests (3 req/s with User-Agent).

## Migrations

Any time models change (new table, new column, new constraint), generate an Alembic migration and run it. Don't let schema drift from the database.

## Prompt Log

Log EVERY single prompt, tool call, and AI response to `prompt-log.md` in the repo root — including prompts that are interrupted, stopped, or don't produce code changes. No exceptions. Format:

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