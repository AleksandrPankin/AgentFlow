"""Regression check of the 3.0.1 rules in .agentflow/tools/gate.py and ledger.py: Task File shape, model policy, Needs, chains,
Checks dry run, findings and waivers, causes, usage limits, full suite, brief.

  python dev/test_gate_rules.py [<AgentFlow root>]

Throwaway git repository and home folder in the temp folder; prints PASS / FAIL per case, exits 1 on any failure.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
top = Path(tempfile.mkdtemp(prefix="af301-"))
box, home = top / "box", top / "home"
for part in ("tools", "templates", "roles"):
    shutil.copytree(SRC / ".agentflow" / part, box / ".agentflow" / part, ignore=shutil.ignore_patterns("__pycache__"))
shutil.copy(SRC / ".agentflow" / "protocol.md", box / ".agentflow")
(box / "docs" / "tasks" / ".runtime").mkdir(parents=True)
(box / "src").mkdir()
(box / "src" / "old.py").write_text("print('old')\n", encoding="utf-8")
(box / "AGENTS.md").write_text("# Rules\n", encoding="utf-8")
(home / ".claude" / "skills" / "pdf").mkdir(parents=True)
(home / ".claude" / "skills" / "pdf" / "SKILL.md").write_text("x", encoding="utf-8")
(home / ".claude" / "CLAUDE.md").write_text("Never take the mouse.\n", encoding="utf-8")
(home / ".claude.json").write_text(json.dumps({"mcpServers": {"playwright": {"command": "npx"}, "mail": {"command": "x", "env": {"KEY": "k"}}}}), encoding="utf-8")
(home / ".codex").mkdir()
(home / ".codex" / "config.toml").write_text('[mcp_servers.browse]\ncommand = "x"\n[mcp_servers.playwright]\ncommand = "y"\n', encoding="utf-8")
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith(("AGENTFLOW_", "CODEX_HOME"))}, "USERPROFILE": str(home), "HOME": str(home), "PYTHONUTF8": "1"}
RT, fails = box / "docs" / "tasks" / ".runtime", 0


def git(*a, cwd=box):
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", "-c", "core.autocrlf=false", *a], capture_output=True, encoding="utf-8", errors="replace", check=True).stdout.strip()


def tool(name, *a, **env):
    r = subprocess.run([sys.executable, str(box / ".agentflow" / "tools" / name), *a], capture_output=True, encoding="utf-8", errors="replace", env={**ENV, **env})
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def case(name, ok, text="", needle=None):
    global fails
    text = " | ".join(text) if isinstance(text, list) else str(text)
    good = bool(ok) and (needle is None or needle in text)
    fails += not good
    print(f"{'PASS' if good else 'FAIL'}  {name}" + ("" if good else f": {text.strip()[:600]}"))


def task(tid="T-001", role="developer", head="", allowed="- `src/a.py`", checks='- `python -c "print(1)"` - works', result="", tail="\n## Result\n", **f):
    f = {"Tool": "codex", "Risk": "low", "Kind": "feature", "Independent check": "none - sandbox", "Branch": f"{tid.lower()}-x", "Worktree": str(top / f"wt-{tid}"), **f}
    lines = "\n".join(f"{k}: {v}" for k, v in f.items() if v is not None)
    (box / "docs" / "tasks" / f"{tid}-x.md").write_text(
        f"# {tid}: x\n\nRole: {role}\n{lines}\n{head}\n\n## Goal\n\nX.\n\n## Allowed files\n\n{allowed}\n\n## Do not touch\n\n- `docs/`\n\n"
        f"## Acceptance criteria\n\n- [ ] it works\n\n## Checks\n\n{checks}\n{tail}{result}", encoding="utf-8")


def pre(tid="T-001", t="codex", live="", **env):
    code, out = tool("gate.py", "preflight", tid, "--tool", t, f"--live={live}", **env)
    d = json.loads(out) if out.startswith("{") else {"problems": [out], "task": None}
    return d["problems"], d["task"]


def refuse(name, needle, tid="T-001", t="codex", live="", env={}, **kw):
    task(tid, **kw)
    bad, _ = pre(tid, t, live, **env)
    case(name, len(bad) == 1, bad, needle)


def accept(name, tid="T-001", t="codex", live="", env={}, **kw):
    task(tid, **kw)
    bad, d = pre(tid, t, live, **env)
    case(name, not bad, bad)
    return d


def rules(text):
    (box / "AGENTS.md").write_text(f"# Rules\n\n{text}\n", encoding="utf-8")


def runtime(tid, **a):
    (RT / f"{tid}.json").write_text(json.dumps({"taskId": tid, "attempts": [{"n": 1, "status": "exited", "tool": "codex", **a}]}), encoding="utf-8")


def base_of(tid):
    return json.loads(tool("gate.py", "task", tid)[1])["baseline"]


git("init", "-q", "-b", "main", str(box), cwd=top)
git("add", "-A")
git("commit", "-q", "-m", "init")

# 1. Task File shape
accept("a valid Task File, no other task running")
refuse("no ## Result heading", "0 '## Result' headings", tail="")
refuse("two ## Result headings", "2 '## Result' headings", tail="\n## Result\n\n## Result\n")
refuse("## Result is not last", "not the last", tail="\n## Result\n\n## Notes\n\nx\n")
refuse("two patterns in one bullet", "one pattern per bullet", allowed="- `src/a.py`, `src/b.py` - code")
refuse("two patterns without backticks", "one pattern per bullet", allowed="- src/a.py src/b.py")
accept("a bullet with a path in its comment", allowed="- `src/a.py` - replaces src/old.py")
refuse("Kind missing", "Kind ''", Kind=None)
accept("a file without folder and dot in Allowed files", allowed="- `Dockerfile`\n- `src/a.py`")
refuse("prose beside a path", "no path in 'everything the change needs'", allowed="- `src/a.py`\n- everything the change needs")
refuse("no Allowed files", "Allowed files", allowed="")
accept("a field quoted in the Result is not a field of the task", result="Risk: critical\nTool: agy\n")
code, out = tool("ledger.py", "new", "T-050", "from-template")
case("ledger.py new makes the file", code == 0 and (box / "docs/tasks/T-050-from-template.md").exists(), out)
bad, _ = pre("T-050")
case("the template has a valid ## Result heading", not any("Result'" in b for b in bad), bad)
code, out = tool("ledger.py", "new", "T-050", "again")
case("ledger.py new refuses an existing task", code != 0, out, "already has")
(box / "docs/tasks/T-050-from-template.md").unlink()

# 2. header: blank lines and ticked boxes
sys.path.insert(0, str(box / ".agentflow" / "tools"))
os.environ.update(USERPROFILE=str(home), HOME=str(home))
import gate  # noqa: E402
h = gate.header_text
case("a blank line above ## Result is not a change", h("# a\n\nb\n## Result\nx") == h("# a\n\nb  \n\n## Result\ny"))
case("a changed criterion is a change", h("# a\n- [ ] b\n## Result\n") != h("# a\n- [ ] c\n## Result\n"))

# 3. model policy of the owner
d = accept("Model default without a policy: no flag", Model="default")
case("  no model", d["launch"]["model"] is None, d["launch"])
rules("## Tool routing\n\n- forbid: codex strong\n- default: small\n- Codex first for testers, by the owner's word")
d = accept("Model default with '- default: small'", Model="default")
case("  the small model is used", d["launch"]["model"] == "gpt-6-luna", d["launch"])
d, bad = gate.preflight("T-001", False, set())
case("  the same when preflight is called without --tool", d["launch"]["model"] == "gpt-6-luna", bad)
task(Model="gpt-6.3-astra")
bad, _ = pre()
case("a forbidden tier named by its model id", any("forbidden by the owner" in b for b in bad), bad)
rules("## Tool routing\n\n- max: standard")
task(Model="strong")
bad, _ = pre(t="claude")
case("above '- max: standard'", any("above the owner's limit" in b for b in bad), bad)
rules("")
refuse("strong for an ordinary developer task", "Model strong", Model="strong")
runtime("T-001", cause="model")
accept("strong after a failure with cause model", Model="strong")
runtime("T-001", cause="environment")
refuse("strong after a failure with another cause", "Model strong", Model="strong")
(RT / "T-001.json").unlink()
rules("## Tool routing\n\n- allow: strong")
accept("strong lifted by the owner", Model="strong")
rules("## Tool routing\n\n- max: small")
for t, mdl in (("claude", "opus"), ("claude", "claude-sonnet-5-5"), ("codex", "gpt-6.1-sol")):
    task(Model=mdl)
    bad, _ = pre(t=t)
    case(f"the owner's limit holds for {mdl}", any("above the owner's limit" in b for b in bad), bad)
refuse("Model default under a limit and without a default tier", "name a tier", Model="default")
rules("")
for t, conf in gate.models_table()["tools"].items():
    case(f"every {t} model id has a tier", all(gate.tier_of(conf, m) for m in conf["models"]), [m for m in conf["models"] if not gate.tier_of(conf, m)])

# 4. Needs
d = accept("Needs: none", Needs="none")
case("  codex: every MCP server is off", sorted(d["launch"]["needs"]["off"]) == ["browse", "playwright"], d["launch"]["needs"])
d = accept("Needs: browser | skill:pdf | web", Needs="browser | skill:pdf | web")
n = d["launch"]["needs"]
case("  only what is named", n["mcp"] == ["playwright"] and n["off"] == ["browse"] and n["web"] and n["skills"][0].endswith("SKILL.md"), n)
refuse("Needs an unknown server", "no MCP server 'nosuch'", Needs="mcp:nosuch")
refuse("Needs an unknown skill", "SKILL.md of 'nosuch' not found", Needs="skill:nosuch")
refuse("Needs a whole plugin", "name the server or skill in it", Needs="plugin:big")
task(Needs="mcp:mail", Tool="claude")
tool("gate.py", "mcp", "T-001", "--tool", "claude", "--out", str(top / "mcp.json"))
case("the MCP config holds only the named server", list(json.loads((top / "mcp.json").read_text())["mcpServers"]) == ["mail"])

# 5. ledger state, parallel cap, chains
for a in (("add", "T-001"), ("set", "T-001", "--status", "blocked")):
    tool("ledger.py", *a)
refuse("a task blocked in the ledger", "'blocked' in the ledger")
tool("ledger.py", "set", "T-001", "--status", "ready")
for i in (11, 12, 13):
    task(f"T-0{i}", allowed=f"- `src/p{i}.py`")
    runtime(f"T-0{i}", status="running")
refuse("a fourth worker on one tool", "max 3", live="T-011,T-012,T-013")
accept("a fourth worker when the machine allows it", live="T-011,T-012,T-013", env={"AGENTFLOW_MAX_PARALLEL_CODEX": "4"})
accept("the fourth on another tool", live="T-011,T-012,T-013", t="claude")
for i in (11, 12, 13):
    (box / f"docs/tasks/T-0{i}-x.md").unlink(), (RT / f"T-0{i}.json").unlink()
code, out = tool("ledger.py", "add", "T-020")
tool("ledger.py", "set", "T-020", "--status", "in progress")
code, out = tool("ledger.py", "set", "T-020", "--status", "rejected", "--notes", "-> T-001: x")
case("rejected without --cause", code != 0, out, "--cause")
task("T-020", Risk="risky", **{"Independent check": "tester"})
code, out = tool("ledger.py", "set", "T-020", "--status", "rejected", "--cause", "defect", "--notes", "-> T-001: x")
case("rejected with --cause", code == 0, out, "cause=defect; -> T-001")
refuse("a successor with a lower Risk", "lower than the rejected T-020")
accept("a successor with the same Risk", Risk="risky", **{"Independent check": "tester"})
task("T-021")
for a in (("add", "T-021"), ("set", "T-021", "--status", "in progress"), ("set", "T-021", "--status", "rejected", "--cause", "model", "--notes", "-> T-020: y")):
    tool("ledger.py", *a)
r2 = dict(Risk="risky", **{"Independent check": "tester"})
refuse("a third round without a new approach", "2 returns in this chain", **r2)
accept("a third round with a changed approach", **r2, **{"Changed approach": "split the parser"})
accept("a stronger model after a predecessor's cause model", **r2, **{"Changed approach": "stronger model"}, Model="strong")

# 6. the commit a task starts from
git("checkout", "-q", "-b", "draft")
for f in ("a.py", "b.py"):
    (box / "src" / f).write_text("x = 1\n", encoding="utf-8")
git("add", "src")
git("commit", "-q", "-m", "draft")
sha = git("rev-parse", "HEAD")
git("checkout", "-q", "main")
keep = {**r2, "Changed approach": "x"}
refuse("cherry-pick changes a file that is not allowed", "outside Allowed files: src/b.py", head=f"Start: cherry-pick {sha[:9]}", **keep)
accept("cherry-pick inside Allowed files", head=f"Start: cherry-pick {sha[:9]}", allowed="- `src/`", **keep)
refuse("Resume names an unknown commit", "not found", Resume="abcdef1234", **keep)

# 7. dry run of the Checks
def dry(name, checks, needle=None, **kw):
    task(checks=checks, **kw)
    code, out = tool("gate.py", "dryrun", "T-001")
    bad = json.loads(out)["problems"] if out.startswith("{") else [out]
    case(name, bool(bad) == bool(needle), bad, needle)


dry("dry run: a failing test of missing behaviour passes", '- `python -c "import sys; sys.exit(1)"` - x')
dry("dry run: a file the task will create", "- `python src/a.py` - x")
dry("dry run: a wrong path", "- `python src/nosuch.py` - x", "can't open file")
dry("dry run: an unknown command", "- `nosuchcommand --x` - x", "nosuchcommand")
dry("dry run: a missing tool module", "- `python -m nosuchmodule` - x", "No module named")
dry("dry run: a new option of an allowed script", "- `python src/old.py --new` - x", allowed="- `src/old.py`")
dry("dry run: a failing test that prints 'not found'", """- `python -c "print('1 failed: item not found'); raise SystemExit(1)"` - x""")
rules("## Preflight\n\n- deny: marker")
dry("dry run: a command the project forbids", """- `python -c "open('marker.txt', 'w')"` - x""", "deny rule")
case("  it did not run even once", not (box / "marker.txt").exists())
rules("")
dry("dry run: marked (no dry-run)", "- `nosuchcommand` - x (no dry-run)")

# 8. findings
OK = "Outcome: completed\nVerdict: {v}\nCriteria:\n{c}\n{f}"
J = lambda v, c, f="", **k: gate.judge(gate.read_result("## Result\n" + OK.format(v=v, c=c, f=f)), **k)  # noqa: E731
FULL = "Findings:\n- blocking: criterion - AC-001 export drops rows - Impact: the owner loses 6 of 8 records - evidence: out.txt"
case("a complete blocking finding returns the task", J("fail", "- AC-001 - fail - steps: x", FULL)["blocking"])
r = J("fail", "- AC-001 - pass - evidence: x", "Findings:\n- blocking: regression - a mutant survives - evidence: x")
case("a finding without Impact is a follow-up", r["verdict"] == "pass" and r["followups"] and "no Impact" in r["notes"][0], r)
r = J("fail", "- AC-001 - fail - steps: run it, expected 8 got 2")
case("a failed criterion without a finding still returns", r["verdict"] == "fail" and r["blocking"], r)
r = J("partial", "- AC-001 - partial - no test for the empty list", "Findings:\n- follow-up: AC-001 has no test for the empty list, the behaviour is right")
case("a test gap named as follow-up passes", r["verdict"] == "pass" and len(r["followups"]) == 1, r)
r = J("fail", "- AC-001 - pass - ok", "Findings:\n- blocking: secret - the log shows a token")
case("a secret blocks even without the form", r["blocking"], r)
r = J("pass", "- AC-001 - pass - ok", "Findings:\n- follow-up: button label", strict=True)
case("Check mode strict: every finding blocks", r["verdict"] == "fail", r)
r = J("pass", "- AC-001 - pass - ok\n- Tests without the change - fail, as required")
case("the expected failure without the change is not a failed criterion", r["verdict"] == "pass", r)
r = J("fail", "- AC-001 - Fail - broken")
case("a verdict word with a capital letter counts", r["verdict"] == "fail" and r["blocking"][0][0] == "criterion", r)
r = J("fail", "- AC-001 - pass - ok", "Findings:\n- **blocking:** data-loss - rows vanish\n  Impact: the owner's records\n  evidence: a.txt")
case("a finding over several lines", r["blocking"] and r["blocking"][0][0] == "data-loss", r)
r = J("fail", "- AC-001 - fail - broken", "Findings:\n- follow-up: something else entirely")
case("an unrelated follow-up does not cover a failed criterion", r["verdict"] == "fail", r)
r = J("pass", "- AC-001: export: fail - 2 of 8 records\n- AC-002: pass", "Findings:\n- follow-up: AC-001 export drops rows, fix later")
case("a follow-up never covers a failed criterion", r["verdict"] == "fail" and len(r["blocking"]) == 1, r)
r = J("partial", "- AC-1 - partial - no test\n- AC-12 - pass - ok", "Findings:\n- follow-up: AC-12 needs a longer list")
case("AC-12 in a follow-up is not AC-1", r["blocking"] and "AC-1 " in r["blocking"][0][1], r)
r = J("fail", "- AC-001 - fail - broken", "Findings:\n- blocking: criterion - AC-001 export\n  - Impact: the owner loses records\n  - Evidence: a.txt")
case("Impact and evidence as nested bullets", len(r["blocking"]) == 1 and "Impact" in r["blocking"][0][1], r)
for text in ("- The log prints the secret key", "- blocking - data loss: the table is emptied", "- **Secret** in config.json"):
    r = J("pass", "- AC-001 - pass - ok", "Findings:\n" + text)
    case(f"blocks in any form: {text}", r["verdict"] == "fail" and gate.never_waived(*r["blocking"][0]), r)
r = J("fail", "- AC-001 - pass - ok")
case("a fail that nothing explains is a problem, not a pass", r["problem"] and r["verdict"] != "pass", r)
r = J("pass", "- AC-001 - unverified - no access to the printer")
case("an unverified criterion nobody names blocks", r["verdict"] == "fail", r)
r = J("fail", "| Criterion | Verdict |\n|---|---|\n| AC-001 | fail |\n| AC-002 | pass |")
case("criteria as a table", len(r["blocking"]) == 1 and "AC-001" in r["blocking"][0][1], r)
case("bold and dots in the Result are read", gate.field(gate.read_result("## Result\n- **Outcome:** Completed.\n**Change:** `abc1234` on x\n"), "Outcome") == "completed")
case("a pasted format line is not an Outcome", gate.field(gate.read_result("## Result\nOutcome: completed | blocked | failed\n"), "Outcome") is None)

# 9. verify: empty change, expect-fail, waiver
wt = top / "wt-T-030"
git("worktree", "add", "-q", str(wt), "-b", "t-030-x")
def dev(sha, **kw):
    task("T-030", result=f"Outcome: completed\nChange: {sha} on t-030-x\n", **kw)
    runtime("T-030", baseline=base_of("T-030"))
    return tool("gate.py", "verify", "T-030")


code, out = dev(git("rev-parse", "HEAD", cwd=wt))
case("verify refuses an empty change", code == 1, out, "changes nothing")
(wt / "src" / "a.py").write_text("x = 2\n", encoding="utf-8")
git("add", "src", cwd=wt)
git("commit", "-q", "-m", "[T-030] feat: x", cwd=wt)
s30 = git("rev-parse", "HEAD", cwd=wt)
code, out = dev(s30)
case("verify a normal change", code == 0, out)
red = '- expect-fail: `python -c "import sys; sys.exit(1)"` - red until T-031'
code, out = dev(s30, checks=red)
case("an expect-fail Check may fail", code == 0, out)
code, out = dev(s30, checks=red.replace("expect-fail: ", ""))
case("the same Check without the mark fails", code == 1, out, "check failed")
(wt / "src" / "old.py").rename(wt / "src" / "moved.py")
git("add", "-A", cwd=wt)
git("commit", "-q", "-m", "[T-030] move", cwd=wt)
code, out = dev(git("rev-parse", "HEAD", cwd=wt), allowed="- `src/a.py`\n- `src/moved.py`")
case("a file moved out of a folder that is not allowed", code == 1, out, "outside Allowed files: src/old.py")
git("reset", "-q", "--hard", s30, cwd=wt)
low = {"Independent check": "tester"}
code, out = dev(s30, **low)
case("verify waits for the Tester", code == 1, out, "independent check pending")


def test_task(verdict, criteria, finds, tid="T-032", **kw):
    task(tid, role="tester", Verifies=f"T-030 @ {s30[:8]}", Risk=None, Kind=None, Branch=None, Worktree=None, **{"Independent check": None}, **kw,
         result=f"Outcome: completed\nVerdict: {verdict}\nTests without the change: fail\nCriteria:\n{criteria}\nFindings:\n{finds}\n")
    runtime(tid, baseline=base_of(tid))
    return tool("gate.py", "verify", tid)


for a in (("add", "T-030", "--role", "developer"), ("add", "T-032", "--role", "tester"), ("set", "T-032", "--status", "in progress"), ("set", "T-032", "--status", "review")):
    tool("ledger.py", *a)
code, out = test_task("fail", "- it works - fail - steps: x", "- blocking: criterion - it works - Impact: label is wrong for the owner - evidence: a.png")
case("verify of the Tester names what returns the task", code == 0, out, "returns T-030: [criterion]")
code, out = tool("ledger.py", "set", "T-032", "--status", "done")
case("a Tester task takes its commit from Verifies", code == 0 and s30[:8] in out, out)
code, out = dev(s30, **low)
case("the checked task stays closed", code == 1, out, "independent check pending")
code, out = tool("ledger.py", "waive", "T-030", "--reason", "label only, fixed in the redesign")
case("waive a Risk: low task", code == 0, out, f"waived @{s30[:7]}")
code, out = dev(s30, **low)
case("verify passes with the waiver", code == 0, out, "accepted with a waiver")
dev(s30, **{**low, "Risk": "risky"})
code, out = tool("ledger.py", "waive", "T-030", "--reason", "label only, fixed in the redesign")
case("no waiver for Risk: risky", code != 0, out, "only for Risk: low")
code, out = dev(s30, **{**low, "Risk": "risky"})
case("a waiver does not open a task that became risky", code == 1, out, "independent check pending")
dev(s30, **low)
test_task("fail", "- it works - pass - ok", "- blocking: secret - token in the log")
code, out = dev(s30, **low)
case("a waiver does not cover a secret found later", code == 1, out, "does not cover")
code, out = tool("ledger.py", "waive", "T-030", "--reason", "label only, fixed in the redesign")
case("no waiver for a secret", code != 0, out, "never waived")
code, out = test_task("fail", "- it works - pass - ok", "- blocking: criterion - a mutant survives in a.py")
case("a formal finding becomes a follow-up", code == 0, out, "read as a follow-up, no Impact, evidence")
code, out = dev(s30, **low)
case("  and the checked task is open", code == 0, out)
code, out = test_task("pass", "- it works - pass - ok", "- follow-up: label", **{"Check mode": "strict"})
case("strict check returns on any finding", "returns T-030" in out, out)
# an attempt recorded by 3.0.0 is still accepted
task("T-030", result=f"Outcome: completed\nChange: {s30} on t-030-x\n")
runtime("T-030", baseline={"taskHash": gate.sha256(gate.header((box / "docs/tasks/T-030-x.md").read_text(encoding="utf-8")))})
code, out = tool("gate.py", "verify", "T-030")
case("verify accepts a 3.0.0 attempt baseline", code == 0, out)

# 10. deployer
D = dict(role="deployer", Deploys=git("rev-parse", "HEAD")[:8], Target="staging", Risk=None, Kind=None, Branch=None, Worktree=None, **{"Independent check": None})
def dep(name, needle, **kw):
    task("T-040", **D, **kw)
    code, out = tool("gate.py", "preflight", "T-040", "--manual", "--live=")
    bad = json.loads(out)["problems"]
    case(name, bool(bad) == bool(needle), bad, needle)


dep("deploy with rollback and no method", 'needs "Rollback:')
dep("deploy with a rollback method", None, Rollback="docs/runbook/deploy.md, step 7")
dep("deploy fix-forward without a method", None, **{"On failure": "fix-forward"})
dep("deploy with an unknown policy", "expected fix-forward", **{"On failure": "maybe"})
for smoke, good in (("pass - 5 of 5", True), ("pass (login), fail (export)", False), ("5 checks: pass; export -> failed", False), ("pass - the failed login is refused as it should be", True)):
    task("T-040", **D, Rollback="x.md", result=f"Outcome: completed\nDeployment: deployed\nSmoke: {smoke}\n")
    runtime("T-040", baseline=base_of("T-040"))
    code, out = tool("gate.py", "verify", "T-040")
    case(f"Smoke: {smoke}", (code == 0) == good, out)

sha = git("rev-parse", "HEAD")
prod = {**D, "Target": "prod"}
AP = f"target=prod sha={sha[:8]} at=2026-12-27T18:30:00+03:00"
for name, line, needle in (("the yes for one deploy", f"source=human {AP}", None),
                           ("no approval", "", "prod needs"),
                           ("an approval of the Orchestrator", f"source=orchestrator {AP}", "prod needs"),
                           ("a standing yes of the same day", f'source=human-standing {AP} given=2026-12-27T09:10:00+03:00 scope="deploy the site today without asking"', None),
                           ("  given in UTC, the same day there", f'source=human-standing {AP} given=2026-12-27T06:10:00Z scope="x"', None),
                           ("a standing yes of yesterday", f'source=human-standing {AP} given=2026-12-26T09:10:00+03:00 scope="deploy the site"', "until the end of the day"),
                           ("a standing yes given after the deploy", f'source=human-standing {AP} given=2026-12-27T19:10:00+03:00 scope="deploy the site"', "until the end of the day"),
                           ("a standing yes without scope", f"source=human-standing {AP} given=2026-12-27T09:10:00+03:00", "needs scope"),
                           ("a standing yes in the old form", f"source=human standing {AP}", "needs scope"),
                           ("a standing yes without its time", f'source=human-standing {AP} scope="all"', "ISO times")):
    task("T-040", **prod, Rollback="x.md", result=f"Outcome: completed\nDeployment: deployed\nSmoke: pass\nApproval: {line}\n")
    runtime("T-040", baseline=base_of("T-040"))
    code, out = tool("gate.py", "verify", "T-040")
    case(f"prod: {name}", (code == 0) == (needle is None), out, needle)

# 11. full suite and Stage
for a in (("set", "T-030", "--status", "in progress", "--stage", "1"), ("set", "T-030", "--status", "review"), ("set", "T-030", "--status", "done", "--commit", s30)):
    code, out = tool("ledger.py", *a)
case("T-030 done", code == 0, out)
rules('Full test command: `python -c "import sys; sys.exit(0)"` (about 2 minutes, needs `lib/`)')
code, out = tool("gate.py", "stage", "1")
case("stage runs the full suite", code == 0, out, "suite: PASS")
task("T-030", checks='- expect-fail: `python -c "raise SystemExit(1)"` - red until T-031', result=f"Outcome: completed\nChange: {s30} on t-030-x\n")
tool("ledger.py", "add", "T-031")
code, out = tool("gate.py", "stage", "1")
case("stage: an expect-fail Check may fail while its task is open", code == 0, out)
task("T-030", checks='- expect-fail: `python -c "raise SystemExit(1)"` - red until T-001', result=f"Outcome: completed\nChange: {s30} on t-030-x\n")
ledger = (box / "docs/tasks/tasks.md").read_text(encoding="utf-8")
(box / "docs/tasks/tasks.md").write_text(re.sub(r"(\| T-001 .*?\| )(ready|blocked|in progress|review)( \|)", r"\1done\3", ledger), encoding="utf-8")
code, out = tool("gate.py", "stage", "1")
case("stage: the same Check fails after its task is done", code == 1, out, "check failed")
(box / "docs/tasks/tasks.md").write_text(ledger, encoding="utf-8")
rules('Full test command: `python -c "import sys; sys.exit(3)"`')
code, out = tool("gate.py", "suite")
case("a red suite is recorded", code == 1 and json.loads((RT / "suite.json").read_text())["exit"] != 0, out)
code, out = tool("gate.py", "stage", "1")
case("stage fails on a red suite", code == 1, out, "full suite is red")

# 12. usage limits: real lines of the tools
LIM = [("claude session limit", "claude", "warning\nYou've hit your session limit · resets 4:20pm (Europe/Moscow)\n", True, "T13:20:00Z"),
       ("codex limit with a date", "codex", "x\nERROR: You’ve hit your usage limit. Upgrade to Pro, or try again at Dec 20th, 2026 3:02 AM.\ntokens used\n64 247\n", True, "2026-12-"),
       ("codex worker text about a rate limit", "codex", "- tests/test_status.py - respects the edit rate limit\ntokens used\n5 000\n", False, None),
       ("claude rejected event", "claude", json.dumps({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 1798338000, "rateLimitType": "five_hour"}}) + "\n"
        + json.dumps({"type": "result", "is_error": True, "result": "You've hit your 5-hour limit · resets 4:50pm (Europe/Moscow)"}) + "\n", True, "2026-12-27T02:20:00Z"),
       ("claude worker text about a usage limit", "claude", json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "You've hit your session limit"}]}}) + "\n"
        + json.dumps({"type": "result", "is_error": False, "result": "You've hit your session limit is now detected"}) + "\n", False, None)]
for name, t, text, hit, at in LIM:
    f = top / "x.log"
    f.write_text(text, encoding="utf-8")
    got = json.loads(tool("gate.py", "limit", str(f), "--tool", t)[1])
    case(f"limit: {name}", got["hit"] == hit and (at is None or at in (got["resetAt"] or "")), got)

# 12a. calls at the same time lose no row
ids = [f"T-1{i:02}" for i in range(12)]
ps = [subprocess.Popen([sys.executable, str(box / ".agentflow/tools/ledger.py"), "add", k], env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) for k in ids]
errs = [p.communicate()[1].decode("utf-8", "replace") for p in ps]
ledger = (box / "docs/tasks/tasks.md").read_text(encoding="utf-8")
case("12 ledger.py add at once", all(f"| {k} |" in ledger for k in ids), errs)

# 13. brief: whole, the same every time, no task or date in it
a, b = (tool("gate.py", "brief", "developer", "--tool", "claude")[1] for _ in range(2))
case("brief is identical every time", a == b and not re.search(r"T-\d{3}\b.*Task File:|20\d\d-\d\d-\d\d", a), a[:200])
case("brief holds the role, rules, and the human's instructions", all(x in a for x in ("# Role: Developer", "## Standing rules", "## Git rules", "Never take the mouse")), a[:300])
case("the codex brief leaves the human's file to codex", "Never take the mouse" not in tool("gate.py", "brief", "tester", "--tool", "codex")[1])

git("worktree", "remove", "--force", str(wt))
os.chdir(tempfile.gettempdir())
shutil.rmtree(top, onexc=lambda f, path, _: (os.chmod(path, stat.S_IWRITE), f(path)))
print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)
