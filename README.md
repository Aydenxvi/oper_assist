# Oper Assist

[![Tests](https://github.com/Aydenxvi/oper_assist/actions/workflows/tests.yml/badge.svg)](https://github.com/Aydenxvi/oper_assist/actions/workflows/tests.yml)

**A multilingual support queue with a C17 matching engine, a portable Python implementation and a SQLite-backed local app.** Operators handle tickets in English, Kyrgyz, Russian, Turkish and Kazakh.

![English ticket 1047 goes to Deniz, leaving Aida available for Kyrgyz ticket 1048](docs/routing.svg)

A first-available dispatcher might assign the English ticket to Aida. The Kyrgyz customer would then wait even though Deniz still has space. Oper Assist can move a *proposed* assignment to make room for both. Tickets already assigned to an agent stay with them.

## Try the example

[Download the project ZIP](https://github.com/Aydenxvi/oper_assist/archive/refs/heads/main.zip) and extract it. Open **`preview.html`** in a browser for an offline, read-only demonstration. Check **Kamila Bek** to see the number of matches rise from five to seven. All 32 shift configurations are precomputed from the same fictional queue.

For the full app, install Python 3.10 or newer. The server, database and portable matcher use only the standard library.

| Platform | Run from the extracted project directory |
| --- | --- |
| Windows | Double-click `start_windows.cmd` or run `py -3 run.py --open` |
| macOS or Linux | `python3 run.py --open` |

The app runs at [127.0.0.1:8765](http://127.0.0.1:8765/). The default database is `desk.sqlite3`. Use `python run.py --temporary --open` for a fresh session that leaves saved work untouched. Stop the server with Ctrl+C.

1. Select **Review assignments**. Check which agents receive tickets #1047 and #1048. The preview covers the whole waiting queue, even when a search filter is active.
2. Close the preview, bring Kamila online and confirm **Assign 7 tickets**.
3. Find #1048, enter a resolution note and resolve it. A free slot becomes available for a new Kyrgyz ticket.
4. For a concurrency demo, open a second tab and change an agent's availability while the first tab is reviewing a plan. The stale confirmation gets HTTP 409 and the queue refreshes.

## Engineering decisions

| Component | Responsibility |
| --- | --- |
| [C17 matcher](native/matcher.c) | Uses a five-bit skill mask and an augmenting-path search. The fixed array limit is 128 slots. No global mutable state or heap allocation. |
| [Python adapter](oper/routing.py) | Builds free slots, calls the native function through `ctypes`, and provides a portable implementation with identical tie-breaks. |
| [Storage](oper/store.py) and [schema](oper/schema.sql) | Order requests, validate actions, preserve ticket history and commit each dispatch in one transaction. |
| [Local API](run.py) and [inbox](web/app.js) | Search, filter, preview, create and resolve tickets. No frontend build step. |

### Why the matching works

Tickets are ordered by urgency, then creation time, then ID. Each free slot is a vertex. A ticket connects to a slot when the agent speaks its requested language. Paused agents contribute no slots. When several choices work, the search checks lower projected utilization first, breaking ties by agent ID.

For each new ticket, the search first tries a free compatible slot. If necessary, it follows tentative matches until it finds a free slot. It only changes earlier matches when the whole path succeeds. Each successful search adds exactly one match without dropping an earlier ticket. If no path exists, the matching for that prefix is already maximum. This yields maximum coverage with priority preserved. Load balancing serves only as a tie-breaker.

With `T` tickets and `S` free slots the dense search takes at most `O(T × S²)` time. Each root visits at most `S` occupied slots, scanning at most `S` candidates at each step. The C search uses `O(S)` working space in addition to the output array.

### Why two dispatchers cannot apply the same plan

The board includes a revision number. A write obtains a SQLite `BEGIN IMMEDIATE` lock, checks the revision and recomputes the plan on the server. A successful write increments the revision. A stale write fails with HTTP 409. An exception rolls back the whole batch. The database also enforces agent-language compatibility with a composite foreign key.

## Build, test and measure

Use `py -3` or `python3` in place of `python` if needed. Building the C library is optional and requires GCC or Clang, for example MinGW-w64 GCC on Windows. Build for the same architecture as your Python interpreter.

```sh
python -m unittest discover -s tests -v
python tools/build_native.py
python -m unittest discover -s tests -v
python -m tools.benchmark
python run.py --engine native --temporary --open
```

On startup, `auto` loads the locally built library if present. Use `--engine python` to select the portable implementation explicitly. The active engine is visible in the footer.

- [Independent oracle](tests/test_matching.py) checks the matched count and priority order by exhaustive search on 1,240 small two-language cases and 240 seeded five-language cases. With the library built, the native slot choices must also agree with Python.
- [Integration tests](tests/test_desk.py) cover parallel dispatchers, rollback, stale previews, invalid input, persistence and the HTTP lifecycle.
- [CI](.github/workflows/tests.yml) runs the portable tests on Windows and Linux, compiles C on Linux, checks native boundaries with sanitizers and runs [Chromium scenarios](tests/browser_smoke.py) on desktop and mobile layouts.
- [Benchmark](tools/benchmark.py) reports median time over seven rounds. It includes Python validation and native call overhead. Its synthetic queues differ from the inbox example. Compare results on the same machine.
- [Preview exporter](tools/export_preview.py) regenerates the embedded data with `python -m tools.export_preview`. CI checks that this fixture stays in sync.

## Scope

This is a local portfolio demo with synthetic data. Language is selected explicitly. There is no translation service, authentication, external messaging or production deployment. Use fictional tickets. The app reads the full demo queue into memory and is designed for a small team.
