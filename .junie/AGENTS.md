# Junie Harness Bugs And Workarounds

## RedRibbon — Agent Shell and direnv

**direnv is not loaded in agent shells and can't be made to be**: agent commands run as a fresh non-interactive, non-login `bash -c` (bash 3.2, `$BASH_ENV`/`$ENV` unset) that reads no startup files, so the `direnv hook zsh` in `~/.zshrc` never fires. Don't try to activate it — use the venv by its exact path (see the project's `AGENTS.md`, "Python Toolchain").

- Don't glob `.direnv/python-*`: the version suffix isn't stable across shells, since `layout python3` picks `/opt/homebrew/bin/python3` (3.15) interactively but `/usr/bin/python3` (3.9) in an agent shell, and running `direnv` from here would build a second, dependency-free `python-3.9` venv that a glob might pick.
- The IDE's configured project interpreter is the same venv, so anything launched through the IDE already uses it — only agent terminal commands need the explicit path.
- Never mask a wrong interpreter with `2>/dev/null || true` or a `|| python3` fallback — fail loudly.

## File Reading Tool Line Truncation

The file-reading tools truncate long lines, which can make you miss content when reading files with
long lines (minified code, base64-encoded strings, long log entries, generated data). Measured on
2026-12-16 with a probe file whose lines were 400–20007 characters, each ending in a marker.

### Truncation Behavior by Tool

| Tool | Truncates? | Threshold | Behavior |
|------|------------|-----------|----------|
| File attachment (PyCharm) | Yes | ~500 chars | Appends `... (truncated)` |
| `open` | Yes | ~2000 chars | Shows first ~30 chars + `...(N characters truncated, it's impossible to view or edit this line)` |
| `open_entire_file` | Yes | ~2000 chars | Identical to `open` |
| `mcp_pycharm_read_file` | Yes | ~2000 chars per line | Clipped like any other tool result; passing `limit` is worse — a single long line can come back as nothing but `…N lines truncated…` |
| Whole tool result (any tool) | Yes | ~17 KB | Result is replaced by a pointer to `$JUNIE_TMPDIR/.output.txt`; **that log truncates lines at ~2000 chars too**, so it is not a way around the limit |
| `cat` / `head` / `sed` (via bash) | **No** | None | Returns full untruncated content (verified on 5,006- and 20,007-char lines) |

### Workaround

- **Use `bash` with `cat` (or `head`/`sed`) whenever you need the full content of a long line.** It is
  the only reliable way to get it.
- **`open` and `open_entire_file` are fine** for normal code files with lines under ~2000 characters, as
  they provide good context. Just be aware they won't show longer lines in full.
- **Treat a truncated line from `mcp_pycharm_read_file` as a signal to re-read that region with `cat`.**
  The IDE reader is still the better choice for ordinary code — it can read dependency and jar sources
  and gives numbered lines — but not for long lines.
- **Be watchful for `... (truncated)` markers on attached files.** That string is incredibly rare in
  real files, it's safe to assume that there's more content there.
