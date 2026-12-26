"""Checks of the statistics collector (stats/app/collect.py) in a throwaway home folder: python dev/test_stats.py"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

REPO, top, fails = Path(__file__).resolve().parent.parent, Path(tempfile.mkdtemp(prefix="af-stats-")), 0
home, tmp, out, proj = top / "home", top / "tmp", top / "stat", top / "мой проект"
ENV = {**os.environ, "USERPROFILE": str(home), "HOME": str(home), "TEMP": str(tmp), "TMP": str(tmp), "TMPDIR": str(tmp), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
shutil.copytree(REPO / "stats" / "app", out / "app", ignore=shutil.ignore_patterns("__pycache__"))
for d in (tmp, home / ".claude/projects/p", home / ".codex/sessions/2026", proj / "docs/tasks/.runtime"):
    d.mkdir(parents=True)


def case(name, ok, text=""):
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f": {str(text)[:700]}"))


def start(*a):
    return subprocess.Popen([sys.executable, str(out / "app" / "collect.py"), *a], env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")


def run(*a):
    p = start(*a)
    text = p.communicate()[0]
    assert p.returncode == 0, text
    return text


def session(name, cwd, *calls):
    """call = (id, model, text, input, cache read, output)"""
    (home / ".claude/projects/p" / f"{name}.jsonl").write_text("".join(json.dumps({"type": "assistant", "cwd": str(cwd), "timestamp": "2026-12-20T10:00:0%d.000Z" % i, "message": {
        "id": c[0], "model": c[1], "content": [{"type": "text", "text": c[2]}], "usage": {"input_tokens": c[3], "cache_read_input_tokens": c[4], "output_tokens": c[5]}}}) + "\n"
        for i, c in enumerate(calls)), encoding="utf-8")


def rows(kind="usage"):
    return [json.loads(l) for f in (out / "store").glob(f"{kind}-*.jsonl") for l in f.read_text(encoding="utf-8").splitlines()]


def page():
    t = (out / "dashboard.html").read_text(encoding="utf-8")
    return json.loads(t[t.index("const D=") + 8:t.index(";\n", t.index("const D="))].replace("<\\/", "</"))


H, SO = "claude-haiku-5-5", "claude-sonnet-5-6"
(proj / "docs/tasks/tasks.md").write_text("| ID | Title | Stage | Role | Tool | Status | Depends on | Commit | Notes | Updated |\n|---|---|\n"
                                          "| T-001 | one | 1 | developer | claude | done | | | | |\n| T-002 | two | 1 | developer | claude | rejected | | | cause=model; -> T-003 | |\n", encoding="utf-8")
att = lambda sid, **k: json.dumps({"attempts": [{"n": 1, "tool": "claude", "role": "developer", "status": "exited", "model": H, "kind": "feature", "session": sid,
                                                 "startedAt": "2026-12-20T09:59:58Z", "finishedAt": "2026-12-20T10:01:00Z", **k}]})
(proj / "docs/tasks/.runtime/T-001.json").write_text(att("w1"), encoding="utf-8")
(proj / "docs/tasks/.runtime/T-002.json").write_text(att(None), encoding="utf-8")
session("w1", top / "мой проект-t-001-one", ("a", H, "x", 1000, 0, 100))
session("w2", top / "мой проект-t-002-two", ("b", SO, "x", 1000, 0, 100))
session("orch", proj, ("c", SO, "start T-001", 100, 0, 0), ("c", SO, "and T-002", 100, 0, 0), ("d", SO, "thinking", 50, 0, 0))
run("--project", str(proj))
d, tok = page(), lambda t: page()["units"]["tok"]["tasks"][[x["id"] for x in d["tasks"]].index(t)]
case("a worker's session belongs to its task", tok("T-001")[0] == 1500, tok("T-001"))
case("a call that names two tasks is split, one message on two lines counts once", tok("T-001")[1] == 50 and tok("T-002")[1] == 50, tok("T-002"))
case("the rest of the day is distributed", tok("T-001")[2] + tok("T-002")[2] == 50, tok("T-001"))
case("the page adds up", all(u["check"][0] == u["check"][1] for u in d["units"].values()), d["units"]["usd"]["check"])
case("prices differ between models", abs(d["units"]["usd"]["check"][0] - round((1000 * .1 + 100 * .5 + 1000 * 2 + 100 * 10 + 150 * 2) / 1e6, 2)) < .01)
a = {r["task"]: r for r in rows("attempts")}
case("an attempt without a session id finds it by time, with the model that ran", a["T-002"]["session"] == "w2" and a["T-002"]["ran"] == SO, a["T-002"])
case("the cause of a reject comes from the ledger", a["T-002"]["cause"] == "model" and a["T-001"]["cause"] is None)

n = sum(r["calls"] for r in rows())
session("orch", proj, ("c", SO, "start T-001", 100, 0, 0), ("c", SO, "and T-002", 100, 0, 0), ("d", SO, "thinking of T-001", 50, 0, 0), ("e", SO, "x", 1, 0, 0))
text = run()
case("only the changed file is read, its rows are replaced and not doubled", "read 1 of 3" in text and sum(r["calls"] for r in rows()) == n + 1, (text, rows()))
session("orch", proj, ("c", SO, "x", 1, 0, 0))
(home / ".claude/projects/p/w1.jsonl").unlink()
run("--full")
case("a shortened or deleted session file loses nothing", sum(r["calls"] for r in rows()) == n + 1, rows())
session("big", top / "other", ("f", H, "x", 60000, 60000, 0))
run()
case("a prompt over the limit has the higher price", [r for r in rows() if r.get("long")] and abs(page()["units"]["usd"]["check"][0] - page()["units"]["usd"]["check"][1]) < .01, rows())

ps = [start(*(["--project", str(proj)] if i % 2 else [])) for i in range(6)]
texts = [p.communicate()[0] for p in ps]
keys = [r["key"] for r in rows()]
case("six starts at once: no error, no broken or double row, no mark left", all(p.returncode == 0 for p in ps) and len(keys) == len(set(keys)) and not list(tmp.glob("*again*")) and not list((out / "store").glob("*.tmp")), texts)
shutil.rmtree(top, ignore_errors=True)
print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(bool(fails))
