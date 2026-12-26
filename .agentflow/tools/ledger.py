#!/usr/bin/env python3
"""Edit the Task Ledger (docs/tasks/tasks.md) without one-off scripts.

  python .agentflow/tools/ledger.py add T-007 --title "Fix login" --stage 2 --role developer \
      --tool codex --status ready --depends "T-006" --notes "..."
  python .agentflow/tools/ledger.py set T-007 --status review
  python .agentflow/tools/ledger.py set T-007 --status done --commit abc1234      # acceptance: needs a passing gate.py verify on that SHA
  python .agentflow/tools/ledger.py set T-007 --status rejected --cause defect --notes "-> T-012: <why>"
  python .agentflow/tools/ledger.py waive T-007 --reason "..."      # accept a Risk: low task in spite of a blocking finding
  python .agentflow/tools/ledger.py new T-007 fix-login             # docs/tasks/T-007-fix-login.md from the template
  python .agentflow/tools/ledger.py show [T-007] [--field commit]

Only the Orchestrator (or a Single Mode session) runs this. Transitions follow .agentflow/protocol.md,
"Task lifecycle". A '|' inside a value is replaced with '/'. Task IDs are never reused.
"""
import argparse
import contextlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

COLS = ["ID", "Title", "Stage", "Role", "Tool", "Status", "Depends on", "Commit / artifact", "Notes", "Updated"]
FIELD = {  # CLI option -> column
    "title": "Title", "stage": "Stage", "role": "Role", "tool": "Tool", "status": "Status",
    "depends": "Depends on", "commit": "Commit / artifact", "notes": "Notes",
}
NEXT = {  # allowed status transitions; done, rejected, cancelled are final
    "ready": {"in progress", "blocked", "cancelled"},
    "in progress": {"review", "blocked", "rejected", "cancelled"},
    "review": {"done", "rejected", "in progress", "blocked"},
    "blocked": {"ready", "in progress", "review", "cancelled"},
    "done": set(), "rejected": set(), "cancelled": set(),
}
NEEDS_NOTES = {"rejected", "cancelled"}
CAUSES = ("model", "task-file", "template", "limit", "environment", "owner", "defect")  # protocol: Task lifecycle, Causes
PLACEHOLDER = re.compile(r"^\s*No tasks yet\.?\s*$", re.I)
HEAD = "# Task Ledger\n\nWritten only through `python .agentflow/tools/ledger.py`. Statuses: .agentflow/protocol.md, \"Task lifecycle\".\n\n"


def root() -> Path:  # project root; this file is .agentflow/tools/ledger.py
    return Path(__file__).resolve().parents[2]


def ledger_path() -> Path:
    return root() / "docs" / "tasks" / "tasks.md"


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def join_row(cells: list[str]) -> str:
    return "| " + " | ".join(c.replace("|", "/").replace("\n", " ") for c in cells) + " |"


def load(path: Path):
    """-> lines, columns (COLS), rows (padded to COLS), header index, end index. Older ledgers gain new columns."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(HEAD + join_row(COLS) + "\n" + "|---" * len(COLS) + "|\n", encoding="utf-8", newline="\n")
    lines = path.read_text(encoding="utf-8-sig").split("\n")
    head = next((i for i, l in enumerate(lines) if l.startswith("| ID ")), None)
    if head is None:
        sys.exit(f"{path}: table header '| ID | ...' not found")
    old = split_row(lines[head])
    end = head + 2  # header + separator
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    rows = []
    for l in lines[head + 2:end]:
        cells = dict(zip(old, split_row(l)))
        rows.append([cells.get(c, "") for c in COLS])
    return lines, COLS, rows, head, end


def save(path: Path, lines, head, end, rows):
    out = lines[:head] + [join_row(COLS), "|---" * len(COLS) + "|"] + [join_row(r) for r in rows] + lines[end:]
    if rows:  # drop the "No tasks yet." placeholder once there is a row
        out = [l for l in out if not PLACEHOLDER.match(l)]
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text("\n".join(out), encoding="utf-8", newline="\n")
    for i in range(60):  # OneDrive, an editor, or a reader may hold the file for a moment
        try:
            return os.replace(tmp, path)
        except PermissionError:
            time.sleep(0.05)
    sys.exit(f"{path} is in use by another program; nothing changed (the new text is in {tmp.name})")


@contextlib.contextmanager
def locked():
    """One writer at a time: two calls at once would each write back their own copy of the table."""
    p = root() / "docs" / "tasks" / ".runtime" / "ledger.lock"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a+") as f:  # the system frees the lock even when this process dies
        for i in range(400):
            try:
                if os.name == "nt":
                    import msvcrt
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                time.sleep(0.05)
        else:
            sys.exit("another ledger.py is writing for 20 s: try again")
        yield


def verified(tid: str, sha: str) -> bool:
    """A passing `gate.py verify` record for this task on this commit (protocol: Acceptance)."""
    p = root() / "docs" / "tasks" / ".runtime" / f"{tid}.verify.json"
    if not p.exists() or not sha:
        return False
    recs = json.loads(p.read_text(encoding="utf-8"))
    last = [r for r in recs if r.get("sha") and (r["sha"].startswith(sha) or sha.startswith(r["sha"]))]
    return bool(last) and last[-1]["ok"]


def task_text(tid: str) -> str:
    f = next(iter(sorted((root() / "docs" / "tasks").glob(f"{tid}-*.md"))), None)
    return f.read_text(encoding="utf-8-sig") if f else ""


def verifies(tid: str) -> str | None:  # the SHA a tester task checks
    m = re.search(r"(?m)^Verifies[ \t]*:[ \t]*T-\d+\s*@\s*([0-9a-fA-F]{7,40})", task_text(tid))
    return m.group(1).lower() if m else None


def waive(tid: str, reason: str, rows, cols) -> str:
    """Note text that lets a Risk: low task pass verify in spite of its Tester's blocking findings, or exit with the refusal."""
    import gate  # it imports this module, so not at the top
    t = gate.parse(tid)
    if t["risk"] != "low":
        sys.exit(f"{tid}: a waiver is only for Risk: low (this task: {t['risk']}); fix the finding or open an owner task")
    if len(reason.split()) < 3:
        sys.exit("--reason: say why the finding does not matter here")
    sha = (re.match(rf"({gate.SHA})", gate.field(t["result"], "Change") or "") or [None, ""])[1].lower()[:7]
    tests = [r[0] for r in rows if r[cols.index("Role")] == "tester" and (verifies(r[0]) or "").startswith(sha or "-")]
    found = [(k, b) for k in tests for b in gate.judge(gate.parse(k)["result"])["blocking"]]
    if not found:
        sys.exit(f"{tid} @ {sha or '?'}: no Tester result with a blocking finding, nothing to waive")
    if hard := [f"{k}: {x}" for k, (why, x) in found if gate.never_waived(why, x)]:
        sys.exit(f"{tid}: a leaked secret or data loss is never waived: " + "; ".join(hard))
    return f"waived @{sha}: {reason} ({', '.join(sorted({k for k, _ in found}))})"


def new_file(tid: str, slug: str) -> None:
    if not re.fullmatch(r"T-\d+", tid) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        sys.exit("usage: ledger.py new T-NNN lower-case-slug")
    if task_text(tid):
        sys.exit(f"{tid} already has a Task File")
    f = root() / "docs" / "tasks" / f"{tid}-{slug}.md"
    text = (root() / ".agentflow" / "templates" / "task.md").read_text(encoding="utf-8-sig")
    f.write_text(text.replace("T-NNN: ", f"{tid}: ", 1).replace("t-NNN-slug", f"{tid.lower()}-{slug}"), encoding="utf-8", newline="\n")
    print(f"docs/tasks/{f.name}")


def main() -> None:
    # ledger text is UTF-8 (emoji, Cyrillic); a cp1251/cp866 console or pipe must not crash the print
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("add", "set"):
        p = sub.add_parser(name)
        p.add_argument("id")
        for opt in FIELD:
            p.add_argument(f"--{opt}")
        p.add_argument("--cause", choices=CAUSES)
    sh = sub.add_parser("show")
    sh.add_argument("id", nargs="?")
    sh.add_argument("--field", choices=FIELD)
    wv = sub.add_parser("waive")
    wv.add_argument("id")
    wv.add_argument("--reason", required=True)
    nw = sub.add_parser("new")
    nw.add_argument("id")
    nw.add_argument("slug")
    a = ap.parse_args()
    if a.cmd == "new":
        return new_file(a.id, a.slug)
    with locked():
        edit(a)


def edit(a) -> None:
    path = ledger_path()
    lines, cols, rows, head, end = load(path)
    idx = {r[0]: i for i, r in enumerate(rows)}

    if a.cmd == "show":
        for r in rows:
            if a.id is None or r[0] == a.id:
                print(r[cols.index(FIELD[a.field])] if a.field else " | ".join(r))
        return
    if a.cmd == "waive":
        if a.id not in idx:
            sys.exit(f"{a.id} not in ledger")
        note = waive(a.id, a.reason, rows, cols)
        n = cols.index("Notes")
        a = argparse.Namespace(id=a.id, cmd="set", cause=None, **{k: None for k in FIELD} | {"notes": "; ".join(x for x in (rows[idx[a.id]][n], note) if x)})

    if not re.fullmatch(r"T-\d+", a.id):
        sys.exit(f"bad task id: {a.id} (expected T-NNN)")
    if a.status and a.status not in NEXT:
        sys.exit(f"bad status: {a.status}; allowed: {', '.join(NEXT)}")

    if a.cmd == "add":
        if a.id in idx:
            sys.exit(f"{a.id} already exists (IDs are never reused)")
        if (a.status or "ready") not in ("ready", "blocked"):
            sys.exit("a new task starts as ready or blocked")
        row = [""] * len(cols)
        row[0], row[cols.index("Status")] = a.id, "ready"
        rows.append(row)
        i = len(rows) - 1
    else:
        if a.id not in idx:
            sys.exit(f"{a.id} not in ledger")
        i = idx[a.id]
        cur = rows[i][cols.index("Status")]
        if a.status and a.status != cur and cur in NEXT and a.status not in NEXT[cur]:
            sys.exit(f"{a.id}: {cur} -> {a.status} is not allowed; from {cur}: {', '.join(sorted(NEXT[cur])) or 'final'}")
        if a.status in NEEDS_NOTES and not a.notes:
            sys.exit(f"{a.status} needs --notes (reason; for rejected also the successor task)")
        if a.status == "rejected" and not a.cause:
            sys.exit(f"rejected needs --cause {' | '.join(CAUSES)}: only model and defect count against the model")
        if a.status == "done":
            if not a.commit and not rows[i][cols.index("Commit / artifact")]:
                a.commit = verifies(a.id)  # a tester task: the commit it checked
            sha = a.commit or rows[i][cols.index("Commit / artifact")]
            if not verified(a.id, sha):
                sys.exit(f"{a.id}: no passing verify on commit '{sha}'. Run: python .agentflow/tools/gate.py verify {a.id}")

    if a.cause:
        a.notes = f"cause={a.cause}; {a.notes or rows[i][cols.index('Notes')]}"
    for opt, col in FIELD.items():
        v = getattr(a, opt)
        if v is not None:
            rows[i][cols.index(col)] = v
    rows[i][cols.index("Updated")] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")

    save(path, lines, head, end, rows)
    print(join_row(rows[i]))


if __name__ == "__main__":
    main()
