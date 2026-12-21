"""Refresh the self-contained preview's 32 plans using only the fictional seed."""
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from oper.routing import plan, python_match
from oper.store import Desk

OUTPUT = Path(__file__).resolve().parents[1] / "preview.html"
MARKER = '<script id="sample" type="application/json">'


def data():
    with TemporaryDirectory() as folder:
        board = Desk(Path(folder) / "sample.sqlite3", "python").board()
    agents = board["agents"]
    tickets = [t for t in board["tickets"] if t["status"] == "waiting"]
    cases = {}
    for flags in product("01", repeat=len(agents)):
        team = [dict(a, online=flag == "1") for flag, a in zip(flags, agents)]
        rows = plan(team, tickets, python_match)
        cases["".join(flags)] = [row["agent"] or row["reason"] for row in rows]
    return {"team": agents, "queue": [{k: t[k] for k in ("id", "subject", "language", "priority")}
                                       for t in tickets], "cases": cases}


def main():
    original = OUTPUT.read_text(encoding="utf-8")
    header, rest = original.split(MARKER)
    _, footer = rest.split("</script>", 1)
    payload = json.dumps(data(), separators=(",", ":")).replace("<", r"\u003c")
    result = header + MARKER + payload + "</script>" + footer
    if "--check" in sys.argv:
        if result != original:
            raise SystemExit("Fixture changed. Run python -m tools.export_preview")
    else:
        OUTPUT.write_text(result, encoding="utf-8")


if __name__ == "__main__":
    main()
