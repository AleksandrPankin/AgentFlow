"""Regression check of .agentflow/tools/run-task.ps1 with stand-ins for codex and claude: no model call, hidden windows only.

  python dev/test_launcher.py [<AgentFlow root> [<scenario>...]]

Every scenario has its own throwaway project and home folder in the temp folder; scenarios run in parallel.
The stand-in does what plans/T-NNN.json says (print, commit, write the Result, sleep, exit code) and records what it was given.
"""
import concurrent.futures as cf
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
top = Path(tempfile.mkdtemp(prefix="af301l-"))
FAKE = r'''
import json, os, re, subprocess, sys, time
from pathlib import Path
tool, args = sys.argv[1], sys.argv[2:]
if args[:2] == ["features", "list"]: print("apps stable true\nplugins stable true\nshell_tool stable true\ngoals stable false"); sys.exit()
if "--help" in args: print("--no-subagents"); sys.exit()
stdin = sys.stdin.buffer.read().decode("utf-8")
text = stdin if tool == "codex" else args[args.index("-p") + 1]
f = Path(re.search(r"Your Task File: (.+?)\. Fill", text).group(1)); tid = f.name[:5]; box = f.parents[2]
plan = json.loads((box / "plans" / f"{tid}.json").read_text(encoding="utf-8"))
mcp = args[args.index("--mcp-config") + 1] if "--mcp-config" in args else None
(box / "seen").mkdir(exist_ok=True)
(box / "seen" / f"{tid}.json").write_text(json.dumps({"args": args, "stdin": stdin, "cwd": os.getcwd(), "mcp": mcp, "mcpText": Path(mcp).read_text() if mcp else None,
    "env": {k: v for k, v in os.environ.items() if k.startswith(("GIT_", "AGENTFLOW_", "CLAUDE_CODE_PROMPT"))}}), encoding="utf-8")
for name, body in plan.get("files", {}).items():
    Path(name).parent.mkdir(parents=True, exist_ok=True); Path(name).write_text(body, encoding="utf-8")
sha = ""
if plan.get("commit"):
    for c in (["add", *plan["commit"]], ["commit", "-q", "-m", f"[{tid}] feat: x"]): subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *c], check=True)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
for line in plan.get("lines", []): print(line if isinstance(line, str) else json.dumps(line), flush=True)
if plan.get("result"):
    f.write_text(f.read_text(encoding="utf-8").rstrip() + "\n\n" + plan["result"].replace("{sha}", sha) + "\n", encoding="utf-8")
time.sleep(plan.get("sleep", 0))
sys.exit(plan.get("exit", 0))
'''
DONE = "**Outcome:** Completed.\nChange: `{sha}` on branch"
INIT = {"type": "system", "subtype": "init", "session_id": "11111111-2222-3333-4444-555555555555", "model": "m", "tools": []}
REJECTED = [INIT, {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 1798338000, "rateLimitType": "five_hour"}},
            {"type": "result", "subtype": "success", "is_error": True, "result": "You've hit your 5-hour limit"}]


class Box:
    def __init__(self, name):
        self.name, self.out = name, []
        self.dir, self.home, self.bin = top / name / "box", top / name / "home", top / name / "bin"
        for part in ("tools", "templates", "roles"):
            shutil.copytree(SRC / ".agentflow" / part, self.dir / ".agentflow" / part, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(SRC / ".agentflow" / "protocol.md", self.dir / ".agentflow")
        for d in ("docs/tasks", "plans", "src", "lib"):
            (self.dir / d).mkdir(parents=True)
        (self.dir / "lib" / "keep.txt").write_text("main folder file", encoding="utf-8")
        (self.dir / "src" / "old.py").write_text("print('old')\n", encoding="utf-8")
        (self.dir / ".gitignore").write_text("plans/\nseen/\n__pycache__/\ndocs/tasks/\nlib/\n", encoding="utf-8")
        (self.dir / "AGENTS.md").write_text("# Rules\n", encoding="utf-8")
        (self.home / ".codex").mkdir(parents=True)
        (self.home / ".codex" / "config.toml").write_text('[mcp_servers.browse]\ncommand = "x"\n', encoding="utf-8")
        (self.home / ".claude.json").write_text(json.dumps({"mcpServers": {"mail": {"command": "x"}, "other": {"command": "y"}}}), encoding="utf-8")
        self.bin.mkdir()
        (self.bin / "fake.py").write_text(FAKE, encoding="utf-8")
        for t in ("codex", "claude"):
            (self.bin / f"{t}.ps1").write_text(f'$input | & python "{self.bin}\\fake.py" {t} @args\nexit $LASTEXITCODE\n', encoding="utf-8")
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("AGENTFLOW_", "CODEX_HOME", "GIT_"))}, "USERPROFILE": str(self.home), "HOME": str(self.home),
                    "PATH": f"{self.bin};{os.environ['PATH']}", "AGENTFLOW_WINDOW": "Hidden", "AGENTFLOW_CODEX": str(self.bin / "codex.ps1"),
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")

    def run(self, *a, **env):
        r = subprocess.run(a, cwd=self.dir, capture_output=True, encoding="utf-8", errors="replace", env={**self.env, **env}, stdin=subprocess.DEVNULL, timeout=120)
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    def git(self, *a):
        return self.run("git", "-c", "core.autocrlf=false", *a)[1].strip()

    def rt(self, *a, **env):
        return self.run("pwsh", "-NoProfile", "-File", str(self.dir / ".agentflow" / "tools" / "run-task.ps1"), *a, **env)

    def ledger(self, *a):
        return self.run(sys.executable, str(self.dir / ".agentflow" / "tools" / "ledger.py"), *a)

    def task(self, tid, plan, role="developer", checks='- `python -c "print(1)"` - works', allowed="- `src/`", **f):
        base = {"Tool": "codex", "Risk": "low", "Kind": "feature", "Independent check": "none - sandbox", "Branch": f"{tid.lower()}-x", "Worktree": str(self.wt(tid))}
        f = {**(base if role == "developer" else {"Tool": "claude"}), **f}
        (self.dir / "docs" / "tasks" / f"{tid}-x.md").write_text(
            f"# {tid}: x\n\nRole: {role}\n" + "\n".join(f"{k}: {v}" for k, v in f.items()) + f"\n\n## Allowed files\n\n{allowed}\n\n## Do not touch\n\n- `docs/`\n\n"
            f"## Setup\n\n- link: lib\n\n## Acceptance criteria\n\n- [ ] it works\n\n## Checks\n\n{checks}\n\n## Result\n", encoding="utf-8")
        self.plan(tid, plan)
        self.ledger("add", tid, "--role", role, "--title", f"title {tid}")
        self.ledger("set", tid, "--status", "in progress")

    def plan(self, tid, plan):
        (self.dir / "plans" / f"{tid}.json").write_text(json.dumps(plan), encoding="utf-8")

    def wt(self, tid):
        return top / self.name / f"wt-{tid.lower()}"

    def att(self, tid):
        return json.loads((self.dir / "docs/tasks/.runtime" / f"{tid}.json").read_text(encoding="utf-8"))["attempts"][-1]

    def seen(self, tid):
        return json.loads((self.dir / "seen" / f"{tid}.json").read_text(encoding="utf-8"))

    def wait(self, *a):
        return self.rt("-Wait", *a, "-PollSec", "1", "-TimeoutMin", "1")

    def case(self, name, ok, text=""):
        self.out.append((bool(ok), f"[{self.name}] {name}", str(text)))


def full_cycle(b):
    (b.dir / "AGENTS.md").write_text('# Rules\n\nFull test command: `python src/a.py`\n', encoding="utf-8")
    b.git("commit", "-qam", "rules")
    b.task("T-001", {"files": {"src/a.py": "print('a')\n"}, "commit": ["src/a.py"], "lines": ["session id: 01a2b477-1658-7380-b201-3affa79db66a", "working", "tokens used", "5"], "result": DONE},
           checks="- `python src/a.py` - works")
    code, out = b.rt("T-001", "codex")
    b.case("launch", code == 0, out)
    code, out = b.wait()
    b.case("-Wait reports the finished developer", "T-001 finished: attempt=exited result=completed Change=" in out, out)
    s, a = b.seen("T-001"), b.att("T-001")
    b.case("codex reads the brief, then the task, from stdin", s["stdin"].startswith("# Worker brief") and s["stdin"].rstrip().endswith("exactly this path.") and s["args"][-1] == "-", s["stdin"][-300:])
    j = " ".join(s["args"])
    b.case("codex starts lean", all(x in j for x in ("--disable apps", "--disable plugins", "--no-subagents", "mcp_servers.browse.enabled=false", "approval_policy=never")) and "goals" not in j, j)
    b.case("no prompt can wait for an answer", s["env"].get("GIT_ASK_YESNO") == "false" and s["env"].get("GIT_CONFIG_KEY_0") == "gc.auto" and s["env"].get("AGENTFLOW_TARGET") == "local", s["env"])
    b.case("the session is recorded", a.get("session") == "01a2b477-1658-7380-b201-3affa79db66a", a)
    b.case("the setup link is there", (b.wt("T-001") / "lib" / "keep.txt").exists())
    code, out = b.rt("T-001", "-Accept")
    b.case("-Accept: verified, merged, suite green, cleaned", code == 0 and "suite: PASS" in out and "worktree and branch removed" in out, out)
    b.case("  the ledger says done", " | done | " in b.ledger("show", "T-001")[1])
    b.case("  the change is on main", (b.dir / "src" / "a.py").exists() and "Merge [T-001] title T-001" in b.git("log", "--oneline", "-3"))
    b.case("  worktree and branch are gone, no archive tag", not b.wt("T-001").exists() and not b.git("branch", "--list", "t-001-x") and not b.git("tag"))
    b.case("  the linked folder of the main project is untouched", (b.dir / "lib" / "keep.txt").exists())
    code, out = b.rt("T-001", "-Accept")
    b.case("-Accept again changes nothing", code == 0 and "suite:" not in out, out)


def limit_and_archive(b):
    b.task("T-001", {"files": {"src/a.py": "print('a')\n", "src/draft.py": "draft\n"}, "commit": ["src/a.py"], "lines": REJECTED, "exit": 1}, Tool="claude")
    b.rt("T-001", "claude")
    code, out = b.wait()
    b.case("a Claude limit is seen with its reset time", "attempt=error result=none limit resetsAt=2026-12-27T02:20:00Z" in out, out)
    a = b.att("T-001")
    b.case("  recorded with cause limit and the session", a["limitHit"] and a["cause"] == "limit" and a["session"].startswith("1111"), a)
    s = b.seen("T-001")
    j = " ".join(s["args"])
    b.case("claude starts lean with the brief as system prompt", all(x in j for x in ("--strict-mcp-config", "--setting-sources project,local", "--disable-slash-commands", "--append-system-prompt-file", "stream-json")) and "--mcp-config" not in j, j)
    b.case("  the 5-minute cache", s["env"].get("CLAUDE_CODE_PROMPT_CACHE_TTL") == "5m")
    b.case("-Limits shows the reset", "resets 2026-12-27T02:20:00Z" in b.rt("-Limits")[1])
    sha = b.git("rev-parse", "t-001-x")
    code, out = b.rt("T-001", "-Cleanup")
    b.case("-Cleanup keeps unmerged commits and the draft", code == 0 and "archive/t-001-x" in out and "uncommitted changes saved" in out, out)
    b.case("  the tag holds the commit", b.git("rev-parse", "archive/t-001-x") == sha, b.git("tag"))
    b.case("  the draft file is kept", len(list((b.dir / "docs/tasks/.runtime/T-001.evidence").glob("draft-*/src/draft.py"))) == 1)
    b.plan("T-001", {"files": {"src/a.py": "print('b')\n"}, "commit": ["src/a.py"], "result": DONE})
    code, out = b.rt("T-001", "codex")
    b.case("after a limit another tool starts without -Cause", code == 0, out)
    b.wait()
    b.rt("T-001", "-Cleanup")
    b.case("a second archive does not overwrite the first", set(b.git("tag").split()) == {"archive/t-001-x", "archive/t-001-x-2"} and b.git("rev-parse", "archive/t-001-x") == sha, b.git("tag"))


def tester(b):
    b.task("T-001", {"files": {"src/a.py": "print('a')\n"}, "commit": ["src/a.py"], "result": DONE}, **{"Independent check": "tester"})
    b.rt("T-001", "codex")
    b.wait()
    sha = b.git("rev-parse", "--short=8", "t-001-x")
    b.task("T-002", {"files": {"audit.md": "findings\n"}, "lines": [INIT, {"type": "result", "subtype": "success", "is_error": False, "result": "the edit rate limit works"}],
                     "result": "Outcome: completed\nVerdict: pass\nCriteria:\n- it works - pass - evidence: x"}, role="tester", Verifies=f"T-001 @ {sha}", Needs="mcp:mail", Kind="check")
    code, out = b.rt("T-002", "claude")
    b.case("tester launch", code == 0, out)
    code, out = b.wait()
    b.case("-Wait shows the verdict and the saved files", "result=completed Verdict=pass" in out and "checkout-leftovers" in out and " limit" not in out, out)
    b.case("  the report left in the checkout survives", (b.dir / "docs/tasks/.runtime/T-002.evidence/checkout-leftovers-1/audit.md").exists())
    s = b.seen("T-002")
    b.case("only the needed MCP server, in a file that is gone", json.loads(s["mcpText"])["mcpServers"].keys() == {"mail"} and not Path(s["mcp"]).exists(), s["mcpText"])
    j = " ".join(s["args"])
    b.case("the tester may write its Result and evidence", "--add-dir" in j and "Write" in j and "mcp__mail" in j and "--dangerously-skip-permissions" not in j, j)
    b.case("  the evidence folder is absolute in the prompt", "T-002.evidence" in s["args"][1], s["args"][1])
    code, out = b.rt("T-001", "-Accept")
    b.case("-Accept refuses before the Tester is accepted", code == 1 and "independent check pending" in out, out)
    code, out = b.rt("T-002", "-Accept")
    b.case("-Accept of the Tester", code == 0 and " | done | " in out, out)
    code, out = b.rt("T-001", "-Accept")
    b.case("-Accept of the checked task", code == 0 and "worktree and branch removed" in out, out)


def refusals(b):
    b.task("T-001", {"exit": 1, "lines": ["boom"]})
    b.rt("T-001", "codex")
    code, out = b.wait()
    b.case("a plain error is not a limit", "attempt=error result=none" in out and " limit" not in out, out)
    code, out = b.rt("T-001", "codex")
    b.case("a new attempt needs a cause", code != 0 and "-Cause" in out, out)
    code, out = b.rt("T-001", "codex", "-Cause", "task-file")
    b.case("with a cause it starts", code == 0, out)
    b.wait()
    first = json.loads((b.dir / "docs/tasks/.runtime/T-001.json").read_text(encoding="utf-8"))["attempts"][0]
    b.case("  the cause belongs to the failed attempt", first["cause"] == "task-file", first)
    b.task("T-002", {}, checks="- `python src/nosuch.py` - x", allowed="- `other/`")
    code, out = b.rt("T-002", "codex")
    b.case("a wrong Check stops the launch, nothing is created", code != 0 and "can't open file" in out and not b.wt("T-002").exists(), out)


def attention(b):
    m = b.dir / ".agentflow/tools/models.json"
    b.task("T-001", {"result": "Outcome: blocked\nQuestion or reason: x", "sleep": 90})
    b.rt("T-001", "codex")
    code, out = b.wait("-StuckMin", "0")
    b.case("a worker that does not exit after its Result", "T-001 stuck: result=blocked" in out, out)
    b.rt("T-001", "-Stop")
    b.case("  -Stop ends it as exited", b.att("T-001")["status"] == "exited", b.att("T-001"))
    b.task("T-002", {"lines": ["ERROR: You’ve hit your usage limit. Try again at 6:11 PM."], "sleep": 90}, allowed="- `two/`")
    b.rt("T-002", "codex")
    code, out = b.wait("T-002")
    b.case("a limit in a process that is still there", "T-002 limit: ERROR" in out and "resetsAt=" in out, out)
    b.rt("T-002", "-Stop")
    b.case("  -Stop records the limit", b.att("T-002")["limitHit"] and b.att("T-002")["cause"] == "limit", b.att("T-002"))
    b.task("T-003", {"lines": ["thinking"], "sleep": 90}, allowed="- `three/`")
    b.rt("T-003", "codex")
    time.sleep(3)
    m.write_text(m.read_text(encoding="utf-8").replace('"quietMin": 20', '"quietMin": 0'), encoding="utf-8")
    b.case("-Status marks a quiet worker", " quiet" in b.rt("-Status")[1])
    code, out = b.wait("T-003")
    b.case("-Wait reports a quiet worker once", "T-003 quiet: no output for" in out and b.att("T-003").get("quietSeen"), out)
    b.rt("T-003", "-Stop")


def merge_trouble(b):
    (b.dir / "AGENTS.md").write_text('# Rules\n\nFull test command: `python src/old.py`\n', encoding="utf-8")
    b.git("commit", "-qam", "rules")
    b.task("T-001", {"files": {"src/old.py": "raise SystemExit(1)\n"}, "commit": ["src/old.py"], "result": DONE}, allowed="- `src/old.py`")
    b.task("T-002", {"files": {"src/c.py": "x\n"}, "commit": ["src/c.py"], "result": DONE}, allowed="- `src/c.py`")
    b.task("T-003", {"files": {"src/d.py": "mine\n"}, "commit": ["src/d.py"], "result": DONE}, allowed="- `src/d.py`")
    for t in ("T-001", "T-002", "T-003"):
        b.rt(t, "codex")
    for t in ("T-001", "T-002", "T-003"):
        b.wait(t)
    code, out = b.rt("T-001", "-Accept")
    b.case("a merge that breaks the full suite is reported", code == 1 and "full suite is red" in out, out)
    code, out = b.rt("T-002", "-Accept")
    b.case("the next merge waits", code == 1 and "not accepted: the full suite is red" in out and "in progress" in b.ledger("show", "T-002")[1], out)
    (b.dir / "src" / "old.py").write_text("print('fixed')\n", encoding="utf-8")
    b.git("commit", "-qam", "fix")
    code, out = b.rt("T-002", "-Accept", "-Fix")
    b.case("the fix is merged with -Fix and turns it green", code == 0 and "suite: PASS" in out, out)
    (b.dir / "src" / "d.py").write_text("theirs\n", encoding="utf-8")
    b.git("add", "src/d.py")
    b.git("commit", "-qm", "conflict")
    code, out = b.rt("T-003", "-Accept")
    b.case("a merge conflict is undone", code == 1 and "git could not merge it and nothing changed" in out and not (b.dir / ".git" / "MERGE_HEAD").exists(), out)
    b.case("  the branch is still there, the task is not done", b.git("branch", "--list", "t-003-x") and " | done | " not in b.ledger("show", "T-003")[1])
    b.git("merge", "--no-ff", "--no-commit", "t-003-x")
    (b.dir / "src" / "d.py").write_text("both\n", encoding="utf-8")
    b.git("add", "src/d.py")
    code, out = b.rt("T-003", "-Accept")
    b.case("a resolution by hand is not thrown away", code == 1 and "a merge is open" in out and b.git("show", ":src/d.py") == "both" and (b.dir / ".git" / "MERGE_HEAD").exists(), out)
    b.git("commit", "-qm", "Merge [T-003] by hand")
    code, out = b.rt("T-003", "-Accept")
    b.case("a task merged by hand is accepted", code == 0 and " | done | " in b.ledger("show", "T-003")[1] and "worktree and branch removed" in out, out)


def nothing_lost(b):
    """The human's git settings, Cyrillic names, locked files, links: a cleanup keeps every file git does not have."""
    b.git("config", "diff.external", "nosuchdiff")
    b.git("config", "color.ui", "always")
    b.git("config", "diff.noprefix", "true")
    rt = b.dir / "docs/tasks/.runtime"
    b.task("T-001", {"files": {"src/a.py": "a\n", "src/отчёт по проверке.md": "итог\n"}, "commit": ["src/a.py"], "lines": ["boom"], "exit": 1})
    b.rt("T-001", "codex")
    b.wait("T-001")
    wt = b.wt("T-001")
    (wt / "src" / "old.py").write_text("print('changed')\n", encoding="utf-8")
    (wt / "seen").mkdir()
    (wt / "seen" / "x.txt").write_text("x", encoding="utf-8")
    f = b.dir / "docs/tasks/T-001-x.md"
    head = f.read_text(encoding="utf-8")
    f.write_text(head.replace("Role: developer", "Role: developer\nResume: start fresh - the draft went the wrong way"), encoding="utf-8")
    b.plan("T-001", {"files": {"src/черновик.txt": "два\n"}, "lines": ["boom"], "exit": 1})
    code, out = b.rt("T-001", "codex", "-Cause", "model")
    d = next(iter(rt.glob("T-001.evidence/draft-*")), rt / "none")
    b.case("start fresh saves a file with a Cyrillic name", code == 0 and (d / "src/отчёт по проверке.md").exists(), out)
    patch = (d / "changes.patch").read_text(encoding="utf-8") if (d / "changes.patch").exists() else ""
    b.case("  and a patch git can read, whatever the human's diff settings", "+print('changed')" in patch and "--- a/src/old.py" in patch and "\x1b" not in patch, patch)
    b.wait("T-001")
    out_dir = top / b.name / "outside"
    out_dir.mkdir()
    (out_dir / "mine.txt").write_text("x", encoding="utf-8")
    (wt / "deep" / "er").mkdir(parents=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(wt / "deep" / "er" / "link"), str(out_dir)], capture_output=True)
    lock = open(wt / "src" / "old.py", "rb")   # Windows cannot delete an open file
    code, out = b.rt("T-001", "-Cleanup")
    b.case("a locked file: the branch stays, the message says repeat", code != 0 and "repeat -Cleanup" in out and b.git("branch", "--list", "--no-color", "t-001-x"), out)
    lock.close()
    code, out = b.rt("T-001", "-Cleanup")
    b.case("the repeat finishes it", code == 0 and not wt.exists() and not b.git("branch", "--list", "--no-color", "t-001-x"), out)
    b.case("  a file behind a link deep in the folder is untouched", (out_dir / "mine.txt").exists())
    b.case("  the second draft is there too", len(list(rt.glob("T-001.evidence/draft-*/src/черновик.txt"))) >= 1, list(rt.glob("T-001.evidence/*")))
    sha = b.git("rev-parse", "archive/t-001-x")
    f.write_text(head.replace("Role: developer", f"Role: developer\nResume: {sha[:9]} - go on from the archived commit"), encoding="utf-8")
    b.plan("T-001", {"lines": ["boom"], "exit": 1})
    code, out = b.rt("T-001", "codex", "-Cause", "model")
    b.case("Resume: <SHA> after a cleanup starts from that commit", code == 0 and b.git("rev-parse", "t-001-x") == sha, out)
    b.wait("T-001")
    b.rt("T-001", "-Cleanup")
    b.task("T-002", {"files": {"two/b.py": "b\n"}, "commit": ["two/b.py"], "result": DONE}, allowed="- `two/`", **{"Independent check": "tester"})
    b.rt("T-002", "codex")
    b.wait("T-002")
    (b.wt("T-002") / "seen").mkdir()
    (b.wt("T-002") / "seen" / "x.txt").write_text("x", encoding="utf-8")
    b.task("T-003", {"files": {"снимок экрана.md": "x\n"}, "sleep": 90}, role="tester", allowed="- `three/`", Verifies=f"T-002 @ {b.git('rev-parse', '--short=8', 't-002-x')}", Needs="mcp:mail", Kind="check")
    code, out = b.rt("T-003", "claude")
    b.case("a tester starts", code == 0, out)
    for _ in range(60):
        if (b.dir / "seen" / "T-003.json").exists():
            break
        time.sleep(0.5)
    time.sleep(1)
    mcp = Path(b.seen("T-003")["mcp"])
    was = mcp.exists()
    b.rt("T-003", "-Stop")
    b.case("-Stop of a tester keeps its files", (rt / "T-003.evidence/checkout-leftovers-1/снимок экрана.md").exists(), b.att("T-003"))
    b.case("  and deletes its MCP config", was and not mcp.exists(), mcp)
    code, out = b.rt("T-002", "-Cleanup")
    b.case("a git-ignored folder that is lost is named", "git-ignored files are not kept: seen" in out, out)


def one_session(b):
    """An Orchestrator accepts several tasks in one PowerShell session: no lock may outlive its -Accept, also after a refusal."""
    b.task("T-001", {"exit": 1, "lines": ["boom"]}, allowed="- `one/`")
    b.task("T-002", {"files": {"two/a.py": "x\n"}, "commit": ["two/a.py"], "result": DONE}, allowed="- `two/`")
    b.task("T-003", {"files": {"three/a.py": "x\n"}, "commit": ["three/a.py"], "result": DONE}, allowed="- `three/`")
    for t in ("T-001", "T-002", "T-003"):
        b.rt(t, "codex")
    for t in ("T-001", "T-002", "T-003"):
        b.wait(t)
    f = str(b.dir / ".agentflow/tools/run-task.ps1")
    code, out = b.run("pwsh", "-NoProfile", "-Command", f"foreach ($t in 'T-001','T-002','T-003') {{ & '{f}' $t -Accept }}")
    b.case("three -Accept in one session: one refused, two done", "T-001 not accepted: verify failed" in out and "another -Accept" not in out
           and all(" | done | " in b.ledger("show", t)[1] for t in ("T-002", "T-003")), out)


def guards(b):
    (b.dir / "AGENTS.md").write_text("# Rules\n\n## Preflight\n\n- deny: marker\n", encoding="utf-8")
    b.git("commit", "-qam", "rules")
    b.task("T-001", {}, checks="""- `python -c "open('marker.txt', 'w')"` - x""")
    code, out = b.rt("T-001", "codex")
    b.case("a forbidden Check never runs, not even as a dry run", code != 0 and "deny rule" in out and not (b.dir / "marker.txt").exists(), out)
    b.task("T-002", {"sleep": 90}, allowed="- `two/`")
    b.rt("T-002", "codex")
    subprocess.run(["taskkill", "/PID", str(b.att("T-002")["pid"]), "/T", "/F"], capture_output=True)
    b.plan("T-002", {"lines": ["boom"], "exit": 1})
    code, out = b.rt("T-002", "codex")
    first = json.loads((b.dir / "docs/tasks/.runtime/T-002.json").read_text(encoding="utf-8"))["attempts"][0]
    b.case("a closed window counts as environment, not as the model", code == 0 and first["cause"] == "environment" and first["status"] == "error", first)
    b.wait("T-002")
    ps = [subprocess.Popen(["pwsh", "-NoProfile", "-File", str(b.dir / ".agentflow/tools/run-task.ps1"), "T-002", "codex", "-Cause", "task-file"], cwd=b.dir, env=b.env,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for _ in range(2)]
    outs = [(p.communicate()[0].decode("utf-8", "replace"), p.returncode) for p in ps]
    b.case("two launches of one task at once start one worker", sorted(c != 0 for _, c in outs) == [False, True], outs)
    b.wait("T-002")


def scenario(f):
    b = Box(f.__name__)
    try:
        f(b)
    except Exception:
        b.case("scenario crashed", False, traceback.format_exc()[-900:])
    return b.out


ALL = [nothing_lost, merge_trouble, attention, tester, refusals, limit_and_archive, full_cycle, guards, one_session]
ALL = [f for f in ALL if f.__name__ in (sys.argv[2:] or f.__name__)]
fails = 0
with cf.ThreadPoolExecutor(9) as ex:
    for out in ex.map(scenario, ALL):
        for ok, name, text in out:
            fails += not ok
            print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f": {text.strip()[-900:]}"), flush=True)
time.sleep(1)
shutil.rmtree(top, onexc=lambda f, path, _: (os.chmod(path, stat.S_IWRITE), f(path)) if os.path.exists(path) else None)
print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)
