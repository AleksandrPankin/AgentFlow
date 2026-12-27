"""Checks of the statistics collector (stats/app/collect.py) in a throwaway home folder: python dev/test_stats.py"""
import datetime as dt, json, os, platform, shutil, subprocess, sys, tempfile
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
    """call = (id, model, text or tool input, input, cache read, output); a string: an order of a person; a dict: another user line"""
    lines = []
    for i, c in enumerate(calls):
        if isinstance(c, tuple):
            part = {"type": "text", "text": c[2]} if isinstance(c[2], str) else {"type": "tool_use", "input": c[2]}
            c = {"type": "assistant", "message": {"id": c[0], "model": c[1], "content": [part], "usage": {"input_tokens": c[3], "cache_read_input_tokens": c[4], "output_tokens": c[5]}}}
        elif isinstance(c, str):
            c = {"type": "user", "message": {"content": c}}
        lines.append(json.dumps({"cwd": str(cwd), "timestamp": f"2026-12-20T10:00:{i:02}.000Z", "type": "user", **c}) + "\n")
    (home / ".claude/projects/p" / f"{name}.jsonl").write_text("".join(lines), encoding="utf-8")


def rows(kind="usage"):
    return [json.loads(l) for f in (out / "store").glob(f"{kind}-*.jsonl") for l in f.read_text(encoding="utf-8").splitlines()]


def page():
    t = (out / "dashboard.html").read_text(encoding="utf-8")
    return json.loads(t[t.index("const D=") + 8:t.index(";\n", t.index("const D="))].replace("<\\/", "</"))


def cost(p, i):  # exact, named, shared of a task, or of every round of a request
    d = page()
    kind = "requests" if i.startswith("REQ") else "tasks"
    return d["units"]["tok"][kind][[(x["p"], x["id"]) for x in d[kind]].index((p, i))]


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

# owner requests: AgentFlow 3.1.0
new = top / "new"
(new / "docs/tasks").mkdir(parents=True)
(new / "docs/tasks/tasks.md").write_text("| ID | Title | Stage | Role | Tool | Status | Depends on | Commit / artifact | Notes | Updated | Origin |\n|---|---|\n" + "".join(
    f"| {t} | x | 1 | {r} | claude | done | | | | | {o} |\n" for t, r, o in (("T-001", "developer", "REQ-001.1"), ("T-002", "developer", "REQ-001.2"), ("T-003", "deployer", "REQ-001.2, REQ-002.1"), ("T-004", "developer", "none - ci"))), encoding="utf-8")
(new / "docs/tasks/owner-requests.md").write_text("# x\n\n## REQ-001 · Excel\n\nStatus: ready\nВид: пожелание\n\n### Круг 1\n\n- **Получен:** 2026-12-18 10:00+03:00\n- **Слова владельца:**\n  > дай\n- **Готов:** 2026-12-19 10:00+03:00\n"
    "- **Отзыв:** 2026-12-19 12:00+03:00, chat\n\n### Круг 2\n\n- **Получен:** 2026-12-19 12:00+03:00\n- **Готов:** 2026-12-20 20:00+03:00\n\n## REQ-002 · Два\n\nStatus: open\n\n### Круг 1\n\n- **Получен:** 2026-12-21 10:00+03:00\n", encoding="utf-8")
for k, t in (("n1", "001"), ("n2", "002"), ("n3", "003")):
    session(k, top / f"new-t-{t}-x", (k, H, "x", 1000, 0, 0))
session("infra", top / "infra", "look at the server", ("i1", H, "ok", 7, 0, 0), "new#REQ-001 needs a port; T-001 is ours", ("i2", H, "opening", 300, 0, 0), ("i3", H, "done", 100, 0, 0), "thanks", ("i4", H, "bye", 9, 0, 0),
        f"deploy {new}\\docs\\tasks\\T-003-x.md", ("i5", H, "go", 50, 0, 0))
run("--project", str(new))
session("norch", new, ("o1", H, "REQ-001: what does the owner want", 40, 0, 0), ("o2", H, "REQ-001 -> T-002", 20, 0, 0), ("o3", H, "new#T-002", 10, 0, 0))
run()
case("a request has the cost of its tasks by round, a shared deploy is split", [r[0] for r in cost("new", "REQ-001")] == [1000, 1500] and cost("new", "REQ-002")[0][0] == 500, (cost("new", "REQ-001"), cost("new", "REQ-002")))
case("a call that names a request and no task goes to the round of that day", cost("new", "REQ-001")[0][1] == 0 and cost("new", "REQ-001")[1][1] == 300 + 100 + 25 + 40 + 20 + 10, cost("new", "REQ-001"))
case("an agent of another project: only the orders that name our work", cost("new", "T-003")[1] == 50 and cost("new", "T-001")[1] == 0 and [r["names"] for r in rows() if r["session"] == "infra" and not r["names"]] == [[]], [r for r in rows() if r["session"] == "infra"])
case("the page still adds up", all(abs(u["check"][0] - u["check"][1]) < .01 for u in page()["units"].values()), page()["units"]["tok"]["check"])
q = [json.loads(l) for f in (out / "store").glob("requests.*.jsonl") for l in f.read_text(encoding="utf-8").splitlines()]
case("store: one line per round, with its times", [(x["id"], x["round"], x["tok"][0]) for x in q] == [("REQ-001", 1, 1000), ("REQ-001", 2, 1500), ("REQ-002", 1, 500)] and q[0]["times"] == ["2026-12-18 10:00+03:00", "2026-12-19 10:00+03:00", "2026-12-19 12:00+03:00"] and q[2]["times"][1:] == [None, None], q)

# what the independent review of 3.1.0 found: a second project with the same folder name, damage, service lines, orders to a project with AgentFlow
two = top / "b" / "new"
(two / "docs/tasks").mkdir(parents=True)
(two / "docs/tasks/tasks.md").write_text("| ID | Title | Stage | Role | Tool | Status | Depends on | Commit / artifact | Notes | Updated | Origin |\n|---|---|\n" + "".join(
    f"| {t} | <!-- <script> | 1 | developer | claude | done | | | | | {o} |\n" for t, o in (("T-001", "REQ-001.1"), ("T-002", "none - found in T-001 of REQ-001"), ("T-003", ""), ("T-004", "REQ-001.1, REQ-009.1"))), encoding="utf-8")
(two / "docs/tasks/owner-requests.md").write_text("## REQ-001 · Один\n\nStatus: open\n\n### Круг 1\n\n- **Получен:** 2026-12-18 10:00+03:00\n\n## REQ-003 · Без кругов\n\nStatus: open\n", encoding="utf-8")
run("--project", str(two))
user = lambda text, **k: {"message": {"content": text}, **k}
notice = "<task-notification>\n<task-id>x</task-id>\n</task-notification>"
session("two", top / "infra", "look around", ("p1", H, "ok", 7, 0, 0), ("p2", H, "it is b/new#T-001", 100, 0, 0), ("p3", H, "go", 100, 0, 0), user("Base directory for this skill: x", isMeta=True), ("p4", H, "go", 100, 0, 0),
        user(notice), ("p5", H, "go", 100, 0, 0), user("This session is being continued", isCompactSummary=True), ("p6", H, "go", 100, 0, 0), "thanks", ("p7", H, "bye", 9, 0, 0),
        user("Another Claude session sent a message: <cross-session-message from=\"a\">do b/new#T-001</cross-session-message>", isMeta=True), ("p8", H, "go", 100, 0, 0),
        "now the other one", ("p9", H, {"command": "cat <<E\nb/new#T-002\nE", "n": [1, {"x": None}]}, 200, 0, 0))
case("another project's agent: from the call that names the task to the next order; service lines are no orders", cost("b/new", "T-001")[1] == 0 and run() and cost("b/new", "T-001")[1] == 600, cost("b/new", "T-001"))
case("an id at the start of a line of a command", cost("b/new", "T-002")[1] == 200, cost("b/new", "T-002"))
low = two.as_posix().lower()
session("three", top / "infra", f"open {two}\\docs\\tasks\\.runtime\\T-003.json", ("q1", H, "x", 10, 0, 0), f"open {'/' + low[0] + low[2:] if low[1] == ':' else low}/docs/tasks/T-003-x.md", ("q2", H, "x", 20, 0, 0),
        "open new/docs/tasks/T-003-x.md", ("q3", H, "x", 40, 0, 0), "see old/b/new#T-003 and x-new#T-003", ("q4", H, "x", 80, 0, 0))
session("mine", proj, "look at b/new#T-003", ("r1", H, "x", 100, 0, 0), ("r2", H, "T-001 is ours", 300, 0, 0), user(notice), ("r3", H, "x", 500, 0, 0))
was = cost("мой проект", "T-001")[1], cost("new", "T-003")[1]
run()
case("two projects with one folder name: only a whole path or the registered name tells which", cost("b/new", "T-003")[1] == 10 + 20 + 100 and cost("new", "T-003")[1] == was[1], (cost("b/new", "T-003"), cost("new", "T-003")))
case("an order about another project inside a project with AgentFlow: not its own calls, not after a notice", cost("мой проект", "T-001")[1] == was[0] + 300, (was, cost("мой проект", "T-001")))
session("early", top / "infra", "new#REQ-002 is asked for tomorrow", ("t1", H, "x", 70, 0, 0))
session("lead", two, ("s1", H, "T-004", 60, 0, 0), ("s2", H, "x", 90, 0, 0))
run()
d = page()
w, ts = d["units"]["tok"]["whole"]["b/new"], [sum(cost("b/new", f"T-00{i}")) for i in (1, 2, 3, 4)]
case("requests + without a request + no record = everything spent on the project", abs(sum(w) - (600 + 200 + 130 + 60 + 90)) <= 2 and abs(w[0] - ts[0] - ts[3] / 2) <= 2 and abs(w[1] - ts[1]) <= 2 and abs(w[2] - ts[2] - ts[3] / 2) <= 2 and w[3] == 0, (w, ts))
case("a request named before the day it was asked for has no cost of it", cost("new", "REQ-002")[0][1] == 25, cost("new", "REQ-002"))
case("a request without rounds does not break the page", next(q for q in d["requests"] if q["p"] == "b/new" and q["id"] == "REQ-003")["rounds"] == [[None] * 3] and len(cost("b/new", "REQ-003")) == 1, d["requests"])
case("markup in a title does not break the page", "<!-- <script>" not in (out / "dashboard.html").read_text(encoding="utf-8") and any(t["title"] == "<!-- <script>" for t in d["tasks"]))
case("the page adds up after all this", all(abs(u["check"][0] - u["check"][1]) < .01 for u in d["units"].values()), d["units"]["tok"]["check"])

# what the page counts from: 3.1.1
q = top / "q"
(q / "docs/tasks/.runtime").mkdir(parents=True)
(q / "docs/tasks/tasks.md").write_text("| ID | Title | Stage | Role | Tool | Status | Depends on | Commit / artifact | Notes | Updated | Origin |\n|---|---|\n" + "".join(
    f"| {t} | x | 1 | {r} | claude | {s} | | | {n} | {u} | REQ-001.1 |\n" for t, r, s, n, u in (
        ("T-001", "developer", "rejected", "cause=defect; -> T-003", "2026-12-20 21:30"), ("T-002", "tester", "done", "", "2026-12-20"), ("T-003", "coder", "done", "", ""), ("T-004", "auditor", "ready", "", ""))), encoding="utf-8")
(q / "docs/tasks/owner-requests.md").write_text("".join(
    f"## REQ-00{i} · x\n\nStatus: ready\nВид: {k}\n\n### Круг 1\n\n- **Получен:** 2026-12-18 10:00+03:00\n- **Слова владельца:**\n  > - **Сломалось:** T-009\n{b}\n" for i, k, b in (
        (1, "пожелание", ""), (2, "проблема", "- **Сломалось:** T-001, REQ-001\n"), (3, "проблема", "- **Сломалось:** none - так задумано в T-001\n"))), encoding="utf-8")
(q / "docs/tasks/.runtime/T-003.json").write_text(json.dumps({"attempts": [{"n": i, "tool": "claude", "role": "developer", "status": st, "model": H, "session": sid, "limitType": None,
    "startedAt": f"2026-12-20T1{i}:00:00Z", "finishedAt": f"2026-12-20T1{i}:{m}:00Z"} for i, st, sid, m in ((1, "exited", "k1", "20"), (2, "exited", "nowhere", "30"))]}), encoding="utf-8")
(q / "docs/tasks/.runtime/T-003.verify.json").write_text(json.dumps([
    {"at": "2026-12-20T11:21:00+00:00", "ok": False, "problems": ["independent check pending: no accepted tester task"]},
    {"at": "2026-12-20T11:22:00+00:00", "ok": False, "problems": ["Result Summary: empty", "changed file outside Allowed files: x.md", "check failed (exit 1): pytest", "Result Checks: empty", "something new"]},
    {"at": "2026-12-20T12:31:00+00:00", "ok": True, "problems": []}]), encoding="utf-8")
(q / "docs/tasks/.runtime/T-002.verify.json").write_text("[{\"at\": ", encoding="utf-8")
session("k1", top / "q-t-003-x", ("u1", H, "x", 5000, 0, 100))
(out / "store" / f"since.{platform.node()}.txt").write_text("2026-12-10\n", encoding="utf-8")
run("--project", str(q))
d = page()
T, R = {t["id"]: t for t in d["tasks"] if t["p"] == "q"}, {r["id"]: r for r in d["requests"] if r["p"] == "q"}
here = lambda x: dt.datetime.fromisoformat(x).astimezone().strftime("%Y-%m-%dT%H:%M")
case("the end of a task: the ledger's UTC time as local, a bare day as it is, else the end of the last attempt, else empty",
     [T[t]["end"] for t in sorted(T)] == [here("2026-12-20T21:30:00+00:00"), "2026-12-20", here("2026-12-20T12:30:00+00:00"), ""], T)
case("a project role counts by its base role", [T[t]["base"] for t in sorted(T)] == ["developer", "tester", "developer", "tester"], T)
case("a launch: day, tokens, dollars, start context; one whose session is missing is marked", T["T-003"]["att"][0][:2] + T["T-003"]["att"][0][5:] == [H, "exited", "2026-12-20", 5500, round((5000 * .1 + 100 * .5) / 1e6, 4), 5000, True]
     and T["T-003"]["att"][1][6:] == [None, None, None, False], T["T-003"])
case("refusals of the acceptance with their causes; waiting for a Tester is none; a half-written file is skipped",
     T["T-003"]["checks"] == [["2026-12-20", False, ["check", "form", "other", "scope"]], ["2026-12-20", True, []]] and T["T-002"]["checks"] == [], T["T-003"]["checks"])
case("a defect after acceptance: only the field of a problem, not the owner's words, not \"none\"", [(r["problem"], r["broke"]) for r in R.values()] == [(False, []), (True, ["T-001", "REQ-001"]), (True, [])], R)
case("complete spend starts 30 days before the first pass, and a later pass does not move it", d["full"] == "2026-11-10" and d["begin"] <= d["full"], (d["full"], d["begin"]))

ps = [start(*(["--project", str(proj)] if i % 2 else [])) for i in range(6)]
texts = [p.communicate()[0] for p in ps]
keys = [r["key"] for r in rows()]
case("six starts at once: no error, no broken or double row, no mark left", all(p.returncode == 0 for p in ps) and len(keys) == len(set(keys)) and not list(tmp.glob("*again*")) and not list((out / "store").glob("*.tmp")), texts)
shutil.rmtree(top, ignore_errors=True)
print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(bool(fails))
