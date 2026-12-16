# Junie Harness Bugs And Workarounds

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
