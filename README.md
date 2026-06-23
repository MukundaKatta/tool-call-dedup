# tool-call-dedup

Detect exact duplicate tool calls within an agent session. Zero dependencies, pure standard library.

LLM agent loops frequently re-issue the *exact same* tool call — the same
search query, the same file read, the same API request — burning tokens and
latency on work that was already done. `tool-call-dedup` gives you a tiny,
session-scoped detector that recognizes a repeated `(tool_name, input)` pair so
you can skip it, short-circuit it, or surface it as an error.

- **Exact-match detection** on a stable, key-order-insensitive hash of the input.
- **Per-tool or cross-tool** tracking.
- **Skip or raise** on a duplicate — your choice.
- **Inspection helpers**: counts, summaries, and per-tool breakdowns.
- **Zero dependencies** (stdlib only: `hashlib`, `json`, `dataclasses`).

## Install

```bash
pip install tool-call-dedup
```

Requires Python 3.10+.

## Usage

Skip duplicate calls inside your agent loop:

```python
from tool_call_dedup import CallDedup

dedup = CallDedup()

for tool_use in response.tool_uses:
    # check_and_record returns False if we've already run this exact call.
    if not dedup.check_and_record(tool_use.name, tool_use.input):
        continue  # already ran this exact call — skip it
    result = call_tool(tool_use)
```

Prefer to treat a repeat as an error (e.g. to break a stuck loop)? Construct
with `raise_on_duplicate=True`:

```python
from tool_call_dedup import CallDedup, DuplicateCall

dedup = CallDedup(raise_on_duplicate=True)

try:
    dedup.check_and_record("search", {"query": "weather"})
    dedup.check_and_record("search", {"query": "weather"})  # raises
except DuplicateCall as exc:
    print(exc.tool_name, exc.call_count)  # 'search' 2
```

Inspect what happened over the session:

```python
dedup.summary()
# {'unique_calls': 1, 'total_calls': 2, 'duplicate_calls': 1, 'tools_seen': ['search']}
```

The hash is **key-order insensitive**, so semantically identical inputs are
treated as the same call:

```python
dedup = CallDedup()
dedup.record("tool", {"a": 1, "b": 2})
dedup.is_duplicate("tool", {"b": 2, "a": 1})  # True
```

By default each tool is tracked independently. Pass `track_per_tool=False` to
dedupe purely on input across all tools:

```python
dedup = CallDedup(track_per_tool=False)
dedup.record("search", {"q": "cats"})
dedup.is_duplicate("read_file", {"q": "cats"})  # True — same input, any tool
```

## API

### `CallDedup(*, raise_on_duplicate=False, track_per_tool=True)`

Session-scoped duplicate tool-call detector.

- `raise_on_duplicate` — when `True`, `check_and_record` raises
  [`DuplicateCall`](#duplicatecall) on a repeat instead of returning `False`.
- `track_per_tool` — when `True` (default), duplicates are tracked per
  `(tool_name, input)`. When `False`, the same input to *different* tools is
  also considered a duplicate.

**Core methods**

| Method | Returns | Description |
| --- | --- | --- |
| `check_and_record(tool_name, input_data)` | `bool` | Record the call and return `True` if it is the first time it has been seen, `False` if it is a duplicate. Raises `DuplicateCall` instead of returning `False` when `raise_on_duplicate=True`. |
| `is_duplicate(tool_name, input_data)` | `bool` | `True` if this call has been seen before. Does **not** record it. |
| `record(tool_name, input_data)` | `CallRecord` | Record the call (incrementing its count) without checking for duplicates. |

**Inspection methods**

| Method | Returns | Description |
| --- | --- | --- |
| `count(tool_name, input_data)` | `int` | How many times this exact call has been seen (`0` if never). |
| `seen_calls(tool_name=None)` | `list[CallRecord]` | All recorded calls, optionally filtered to one tool. |
| `unique_call_count(tool_name=None)` | `int` | Number of distinct `(tool, input)` pairs seen. |
| `total_call_count(tool_name=None)` | `int` | Total calls recorded, including duplicates. |
| `duplicate_count(tool_name=None)` | `int` | Number of duplicate calls (`count - 1` summed across entries). |
| `summary()` | `dict` | `{"unique_calls", "total_calls", "duplicate_calls", "tools_seen"}`. |
| `reset(tool_name=None)` | `None` | Clear all recorded calls, or just those for one tool. |

**Dunder support**

- `len(dedup)` — number of distinct calls tracked.
- `(tool_name, input_data) in dedup` — equivalent to `is_duplicate(...)`.

### `CallRecord`

Dataclass describing a recorded call: `tool_name`, `input_hash`, `count`,
`input_repr`.

### `DuplicateCall`

Exception raised by `check_and_record` when `raise_on_duplicate=True` and a
duplicate is detected. Carries `tool_name`, `call_count`, and `input_repr`.

## Development

Run the test suite (standard library only, no extra dependencies):

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
