#!/usr/bin/env python3
"""Task gates: Task File parsing, launch preflight, acceptance verify, full suite, Stage check.

  python .agentflow/tools/gate.py verify T-007      acceptance evidence for one task; appends to docs/tasks/.runtime/T-007.verify.json
  python .agentflow/tools/gate.py suite             the project's "Full test command:" in the main folder, recorded for merges and Stages
  python .agentflow/tools/gate.py stage 2           every Stage 2 task done and its Checks pass on the main branch
  python .agentflow/tools/gate.py spec              Product definition items in docs/product/: IDs, statuses, priorities,
                                         Must FR without AC, APPROVED with a done owner task, Vision / Brief ceiling

Used by .agentflow/tools/run-task.ps1 (pure logic here, side effects there):
  python .agentflow/tools/gate.py task T-007 --out f.json
  python .agentflow/tools/gate.py preflight T-007 [--manual] [--live T-1,T-2] --out f.json
  python .agentflow/tools/gate.py endcheck T-007 --out f.json
  python .agentflow/tools/gate.py result T-007 --out f.json
  python .agentflow/tools/gate.py brief developer --tool claude --out brief.md    the rules a worker needs, in one file
  python .agentflow/tools/gate.py limit <log> --tool codex --out f.json           usage limit in the tool's own output

Rules: .agentflow/protocol.md. Exit code: 0 pass, 1 fail, 2 gate error.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

FLOW = Path(__file__).resolve().parent.parent  # .agentflow/: template-owned, replaced as a whole on update
ROOT = FLOW.parent  # project root: code and docs/
DOCS = ROOT / "docs"  # project knowledge: product, plan, tasks, state; an update never touches it
TASKS = DOCS / "tasks"
RUNTIME = TASKS / ".runtime"
PRODUCT = DOCS / "product"
SHA = r"[0-9a-fA-F]{7,40}"
VERDICTS = ["pass", "partial", "unverified", "fail"]  # worst last
RISKS = ("low", "risky", "critical")  # what a failure costs (protocol: Task lifecycle, Flow 1)
KINDS = ("mechanical", "feature", "integration", "data", "research", "check", "deploy")  # what the statistics compare
SPEC_STATUSES = ["APPROVED", "PROPOSED", "DRAFT", "STALE", "SUPERSEDED"]  # best first
IMPLEMENTABLE = ("APPROVED", "PROPOSED")


class TaskError(Exception):
    pass


# --- Task File parsing. HTML comments (template hints) are not content.
def section(text, name):
    m = re.search(rf"(?ms)^## {re.escape(name)}[ \t]*\r?\n(.*?)(?=^## |\Z)", text)
    return re.sub(r"(?s)<!--.*?-->", "", m.group(1)) if m else ""


def field(text, name):
    m = re.search(rf"(?m)^{re.escape(name)}[ \t]*:[ \t]*(.+?)[ \t]*(<!--.*)?$", text)
    return m.group(1).strip() if m else None


def header(text):  # everything above "## Result": the worker must not change it
    return re.sub(r"(?ms)^## Result[ \t]*$.*\Z", "", text.replace("\r\n", "\n"))


def header_text(text):  # what the end check compares: blank lines and trailing spaces are not a change
    return "\n".join(l.rstrip() for l in header(text).split("\n") if l.strip())


def heading_problems(text):
    """The worker writes below "## Result": exactly one such heading, and the last one."""
    heads = re.findall(r"(?m)^## [^\r\n]*", re.sub(r"(?s)<!--.*?-->", "", text))
    own = [h for h in heads if h.strip() == "## Result"]
    fix = "; end the file with one empty '## Result' heading (python .agentflow/tools/ledger.py new makes the file from the template)"
    if len(own) != 1:
        return [f"Task File has {len(own)} '## Result' headings, needs exactly one{fix}"]
    return [] if heads[-1].strip() == "## Result" else [f"'## Result' is not the last '## ' heading (after it: '{heads[-1].strip()}'){fix}"]


def sha256(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def bullets(body):
    return [m.group(1) for m in re.finditer(r"(?m)^[ \t]*-[ \t]+(.+?)[ \t]*$", body)]


def path_of(bullet):  # the path a bullet names: "- `src/a.ts` - why", "- Dockerfile"; None: it is prose
    m = re.match(r"^`([^`]+)`", bullet)
    tok = m.group(1) if m else bullet.split()[0]
    if tok.lower() in ("nothing", "none") or not (m or re.search(r"[\\/.*]", tok) or (ROOT / tok).exists()):
        return None
    return re.sub(r"^\./", "", tok.replace("\\", "/")).rstrip("/").lower()


def paths(body):
    return [p for b in bullets(body) if (p := path_of(b))]


def several_paths(body):  # bullets that name more than one pattern: only the first would count
    out = []
    for b in bullets(body):
        head = re.split(r"[ \t]+[-–—][ \t]+", b, maxsplit=1)[0]
        toks = re.findall(r"`([^`]+)`", head) or re.split(r"[,;\s]+", head)
        if len([x for x in toks if re.search(r"[\\/.*]", x)]) > 1:
            out.append(b)
    return out


def commands(body):
    return [m.group(1) for b in bullets(body) if (m := re.search(r"`([^`]+)`", b))]


def glob_match(pattern, path):  # * and ** both match across '/': conservative
    if not re.search(r"[*?]", pattern):
        return False
    rx = "^" + re.sub(r"(\\\*)+", ".*", re.escape(pattern)).replace(r"\?", ".") + "(/.*)?$"
    return re.match(rx, path) is not None


def overlap(a, b):  # same file, one folder contains the other, or a glob matches
    return a == b or a.startswith(b + "/") or b.startswith(a + "/") or glob_match(a, b) or glob_match(b, a)


def task_file(tid):
    hits = sorted(TASKS.glob(f"{tid}-*.md"))
    if not hits:
        raise TaskError(f"Task File docs/tasks/{tid}-*.md not found")
    return hits[0]


def needs(value):  # "Needs: mcp:playwright | skill:pdf | web" -> what the worker gets on top of the minimal set
    return [x for x in re.split(r"[|,\s]+", (value or "").strip()) if x and x != "none"]


def git(*args, cwd=ROOT):
    r = subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(cwd), *args], capture_output=True, encoding="utf-8", errors="replace")
    return (r.stdout or "").strip() if r.returncode == 0 else None


def git_ok(*args, cwd=ROOT):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True).returncode == 0


def main_branch():  # protocol: Git rules 2, the main folder stays on main or master
    return next((b for b in ("main", "master") if git_ok("show-ref", "--verify", "--quiet", f"refs/heads/{b}")), "main")


def main_folder_problems():
    head, main = git("rev-parse", "--abbrev-ref", "HEAD"), main_branch()
    return [] if head == main else [f"main folder is on '{head}', needs '{main}' (protocol: Git rules 2)"]


def parse(tid):
    """Fields of one Task File. Raises TaskError when a role-required field is missing or malformed."""
    f = task_file(tid)
    raw = f.read_text(encoding="utf-8-sig")
    text = header(raw)  # a field quoted in the Result is not a field of the task
    t = {"id": tid, "file": str(f), "rel": f"docs/tasks/{f.name}", "role": field(text, "Role"),
         "branch": field(text, "Branch"), "worktree": field(text, "Worktree"),
         "depends": re.findall(r"T-\d+", field(text, "Depends on") or ""),
         "allowed": paths(section(text, "Allowed files")), "denied": paths(section(text, "Do not touch")),
         "rebuild": [w for b in bullets(section(text, "Rebuild together")) if re.search(r"[a-z0-9]", w := b.replace("`", "").split()[0].lower())],
         "checks": commands(section(text, "Checks")),
         "expectFail": [c for b in bullets(section(text, "Checks")) if re.match(r"^expect-fail\b", b) for c in commands("- " + b)],
         "expectUntil": {c: re.findall(r"\bT-\d+", b) for b in bullets(section(text, "Checks")) if re.match(r"^expect-fail\b", b) for c in commands("- " + b)},
         "noDryRun": [c for b in bullets(section(text, "Checks")) if "(no dry-run)" in b for c in commands("- " + b)],
         "acceptance": bullets(section(text, "Acceptance criteria")),
         "independent": field(text, "Independent check"), "target": "local", "env": {}, "setup": [],
         "headerHash": sha256(header_text(raw)), "headerHash300": sha256(text),  # 3.0.0 attempts hashed every blank line
         "result": read_result(raw),
         "kind": field(text, "Kind"), "needs": needs(field(text, "Needs")), "strict": (field(text, "Check mode") or "") == "strict",
         "resume": field(text, "Resume"), "onFailure": field(text, "On failure") or "rollback", "rollback": field(text, "Rollback"),
         "changedApproach": field(text, "Changed approach"),
         "modelSpec": field(text, "Model"), "effortSpec": field(text, "Effort"), "spec": field(text, "Spec"),
         "tool": field(text, "Tool"), "risk": field(text, "Risk"), "acceptanceTest": field(text, "Acceptance test")}
    t["prompt"] = (f"Your role: .agentflow/roles/{t['role']}.md. Your task: {f}. "
                   "Follow .agentflow/protocol.md, section 'Starting a role session'.")  # -Manual and tools without a brief
    setup = section(text, "Setup") + "\n" + section(text, "Port")
    for m in re.finditer(r"(?m)^[ \t]*-[ \t]*(link|copy|env)[ \t]*:[ \t]*(.+?)[ \t]*$", setup):
        if m.group(1) == "env":
            k, _, v = m.group(2).partition("=")
            t["env"][k.strip()] = v.strip()
        else:
            t["setup"].append({"kind": m.group(1), "path": m.group(2)})
    if m := re.search(r"(?m)^[ \t]*PORT[ \t]*=[ \t]*(\d+)", setup):
        t["env"]["PORT"] = m.group(1)

    role = t["role"]
    if role in ("tester", "deployer") and (tg := field(text, "Target")):
        if tg not in ("staging", "prod"):
            raise TaskError(f"Target '{tg}': expected staging or prod")
        t["target"] = tg
    if role == "developer":
        t["workdir"] = t["worktree"]
    elif role == "tester":
        m = re.match(rf"^(T-\d+)\s*@\s*({SHA})$", field(text, "Verifies") or "")
        if not m:
            raise TaskError('tester task needs "Verifies: T-xxx @ <SHA>"')
        t["sha"] = m.group(2).lower()
        cf = task_file(m.group(1))
        cr = cf.read_text(encoding="utf-8-sig")
        ct = header(cr)
        t["checked"] = {"id": m.group(1), "file": str(cf), "branch": field(ct, "Branch"),
                        "worktree": field(ct, "Worktree"), "result": read_result(cr), "risk": field(ct, "Risk"),
                        "strict": (field(ct, "Check mode") or "") == "strict"}
        if not t["checked"]["worktree"]:
            raise TaskError(f"checked task {cf.name} has no Worktree")
        t["workdir"] = f"{t['checked']['worktree']}.{tid.lower()}"  # disposable checkout of the checked commit
    elif role == "deployer":
        m = re.match(rf"^({SHA})", field(text, "Deploys") or "")
        if not m:
            raise TaskError('deployer task needs "Deploys: <SHA>"')
        t["sha"] = m.group(1).lower()
        if t["target"] == "local":
            raise TaskError('deployer task needs "Target: staging | prod"')
        t["workdir"] = str(ROOT)
    else:
        raise TaskError(f"Role '{role}': expected developer, tester or deployer")
    return t


def models_table():
    return json.loads((FLOW / "tools" / "models.json").read_text(encoding="utf-8"))


def rule_bullets(name):  # bullets of a "## <name>" section in Project rules
    return [b for src in (DOCS / "engineering-rules.md", ROOT / "AGENTS.md") if src.exists()
            for b in bullets(section(src.read_text(encoding="utf-8-sig"), name))]


def model_policy(tool):
    """Owner's limits from Project rules "## Tool routing": "- forbid | max | default | allow: [<tool>] <tier or model id>".
    Any other bullet there is a note for people."""
    out = {"forbid": [], "max": None, "default": None, "allow": []}
    for b in rule_bullets("Tool routing"):
        m = re.match(r"^`?(forbid|max|default|allow)\s*:\s*(?:(claude|codex|agy)\s+)?([\w.-]+)`?(?:\s+-.*)?$", b)
        if m and m.group(2) in (None, tool):
            out[m.group(1)] = out[m.group(1)] + [m.group(3)] if isinstance(out[m.group(1)], list) else m.group(3)
    return out


def tier_of(conf, model):
    return next((k for k, v in conf["tiers"].items() if v == model), None) or conf.get("tierOf", {}).get(model)


def resolve_model(t, tool):
    """Task File Model / Effort and the owner's policy -> {"model", "effort", "tier"} for the launch tool, plus problems.
    Table: .agentflow/tools/models.json."""
    spec, eff = t.get("modelSpec"), t.get("effortSpec")
    out, bad = {"model": None, "effort": None, "tier": None}, []
    table = models_table()
    conf = table["tools"].get(tool or "")
    if not conf:
        return out, bad  # manual or an unknown tool: the field is informational
    pol = model_policy(tool)
    if spec in (None, "default") and pol["default"] and t["role"] == "developer":
        spec = pol["default"]
    if spec in (None, "default") and (pol["forbid"] or pol["max"]):
        bad.append(f"Model: default leaves the choice to {tool}'s own setting, but the owner limits the models (Project rules, ## Tool routing): "
                   "name a tier" + (", or add '- default: <tier>' there" if t["role"] == "developer" else ""))
    if spec in (None, "default") and eff in (None, "default"):
        return out, bad  # no flag: the tool's own setting
    tiers = conf["tiers"]
    if spec not in (None, "default"):
        env = os.environ.get(f"AGENTFLOW_MODEL_{tool.upper()}_{spec.upper()}") if spec in tiers else None
        if spec in tiers:
            out["model"] = env or tiers[spec]
        elif spec in conf["models"]:
            out["model"] = spec
        else:
            bad.append(f"Model '{spec}' is not valid for {tool}: tiers {', '.join(['default'] + list(tiers))}; "
                       f"ids {', '.join(conf['models'])} (.agentflow/tools/models.json)")
    if eff not in (None, "default"):
        if eff not in conf["efforts"]:
            bad.append(f"Effort '{eff}' is not valid for {tool}: {', '.join(['default'] + conf['efforts'])}")
        elif out["model"] in conf.get("noEffort", []):
            bad.append(f"Effort: {out['model']} takes no effort setting; use Effort: default or another model")
        else:
            out["effort"] = eff
    tier = out["tier"] = spec if spec in tiers else tier_of(conf, out["model"])
    if out["model"] and (hit := {tier, spec, out["model"]} & set(pol["forbid"])):
        bad.append(f"Model '{spec}' on {tool} is forbidden by the owner (Project rules, ## Tool routing: forbid {hit.pop()})")
    if out["model"] and not tier and (pol["max"] or pol["forbid"]):
        bad.append(f"Model '{spec}' on {tool} has no tier in .agentflow/tools/models.json (tierOf), so the owner's limits cannot be checked")
    if tier and pol["max"] in table["tiers"] and table["tiers"].index(tier) > table["tiers"].index(pol["max"]):
        bad.append(f"Model '{spec}' on {tool} is above the owner's limit (Project rules, ## Tool routing: max {pol['max']})")
    if tier == "strong" and t["role"] == "developer" and t["risk"] != "critical" and "strong" not in pol["allow"] \
            and not any("model" in causes(x) for x in [t["id"], *predecessors(t["id"])]):
        bad.append("Model strong: a developer gets it for Risk: critical or after an attempt that failed with cause 'model' "
                   "(start lower; the owner can lift this with '- allow: strong' in Project rules, ## Tool routing)")
    return out, bad


# --- history of a task: why its attempts failed and which rejected tasks it replaces
def causes(tid):
    rt, row = runtime(tid), ledger_rows().get(tid, {})
    return {a.get("cause") for a in (rt or {}).get("attempts", []) if a.get("cause")} | set(re.findall(r"\bcause=([\w-]+)", row.get("Notes", "")))


def predecessors(tid, seen=()):
    """Rejected tasks this one replaces ("Notes: ... -> T-007: why"), the nearest first."""
    out = []
    for k, r in ledger_rows().items():
        if k != tid and k not in seen and r.get("Status") == "rejected" and re.search(rf"->\s*{tid}\b", r.get("Notes", "")):
            out += [k, *predecessors(k, (*seen, tid, *out))]
    return list(dict.fromkeys(out))


# --- what a worker gets on top of the minimal set (Needs:)
def user_file(*parts):
    return Path.home().joinpath(*parts)


def mcp_servers(tool):  # name -> config, from the human's own setup of that tool and the project's
    if tool == "codex":
        out = {}
        for f in (Path(os.environ.get("CODEX_HOME") or user_file(".codex")) / "config.toml", ROOT / ".codex" / "config.toml"):
            if f.exists():
                text = f.read_text(encoding="utf-8-sig")
                try:
                    import tomllib
                    out |= tomllib.loads(text).get("mcp_servers", {})
                except ImportError:  # Python 3.10: only the names are needed
                    out |= {a or b: {} for a, b in re.findall(r"(?m)^[ \t]*\[mcp_servers\.(?:\"([^\"]+)\"|([\w-]+))", text)}
        return out
    if tool == "claude":
        out, f = {}, user_file(".claude.json")
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8-sig"))
            out |= d.get("mcpServers", {})
            out |= next((v.get("mcpServers", {}) for k, v in d.get("projects", {}).items() if Path(k) == ROOT), {})
        if (ROOT / ".mcp.json").exists():
            out |= json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8-sig")).get("mcpServers", {})
        return out
    return {}


def skill_file(name):
    for d in (ROOT / ".claude" / "skills", ROOT / ".agents" / "skills", user_file(".claude", "skills"), user_file(".codex", "skills"), user_file(".agents", "skills")):
        if (d / name / "SKILL.md").exists():
            return d / name / "SKILL.md"
    return next(iter(sorted(user_file(".claude", "plugins").glob(f"**/skills/{glob.escape(name)}/SKILL.md"))), None)


def resolve_needs(t, tool):
    """-> {"mcp": [names], "off": [other codex servers], "skills": [paths], "web": bool}, problems."""
    out, bad, have = {"mcp": [], "off": [], "skills": [], "web": False}, [], mcp_servers(tool)
    for n in t["needs"]:
        kind, _, name = n.partition(":")
        if n == "browser":
            kind, name = "mcp", "playwright"
        if n == "web":
            out["web"] = True
        elif kind == "mcp" and name:
            if tool and name not in have:
                bad.append(f"Needs {n}: {tool} has no MCP server '{name}' (known: {', '.join(sorted(have)) or 'none'})")
            out["mcp"].append(name)
        elif kind == "skill" and name:
            f = skill_file(name)
            bad += [] if f else [f"Needs {n}: SKILL.md of '{name}' not found"]
            out["skills"] += [str(f)] if f else []
        else:
            bad.append(f"Needs '{n}': expected none | browser | web | mcp:<server> | skill:<name> (a plugin: name the server or skill in it)")
    out["off"] = [k for k in have if k not in out["mcp"]]
    return out, bad


def baseline(t):
    """What the worker must not change during an attempt (protocol: Review isolation)."""
    b = {"taskHash": t["headerHash"]}
    if t["role"] == "tester":
        c = t["checked"]
        b["checkedRef"] = git("rev-parse", "--verify", "--quiet", f"{c['branch']}^{{commit}}") if c["branch"] else None
        wt = Path(c["worktree"])
        b["checkedTree"] = sha256((git("rev-parse", "HEAD", cwd=wt) or "") + (git("status", "--porcelain", cwd=wt) or "")) if wt.exists() else None
        b["checkedFileHash"] = sha256(Path(c["file"]).read_text(encoding="utf-8-sig"))
    return b


def result_field(t, name):
    return field(t["result"], name)


def ledger_rows():
    path = ledger.ledger_path()
    if not path.exists():
        return {}
    _, cols, rows, _, _ = ledger.load(path)
    return {r[0]: dict(zip(cols, r)) for r in rows}


def runtime(tid):
    p = RUNTIME / f"{tid}.json"
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else None


def last_attempt(tid):
    rt = runtime(tid)
    return rt["attempts"][-1] if rt and rt.get("attempts") else None


# --- Product definition: spec items in docs/product/ (protocol: Product definition). 05-09 explain or report: no items there.
ITEM_HEAD = re.compile(r"^#{1,4}[ \t]+([A-Z]{1,4}-\d+)\b")  # "### FR-012 — title"
ITEM_STATUS = re.compile(r"^[ \t]*[-*][ \t]+\*\*(?:Статус|Status)[ \t]*:?[ \t]*\*\*[ \t]*:?[ \t]*`?([^\s`*.,;]+)")
ITEM_SOURCE = re.compile(r"^[ \t]*[-*][ \t]+\*\*Source[ \t]*:?[ \t]*\*\*[ \t]*:?(.*)$")
ITEM_PRIORITY = re.compile(r"^[ \t]*[-*][ \t]+\*\*(?:Приоритет|Priority)[ \t]*:?[ \t]*\*\*[ \t]*:?[ \t]*`?([^\s`*.,;:—–-]+)")
PRIORITIES = ("must", "should", "could", "won't", "won’t", "later")  # an unknown word is an error, never a silent non-Must
STATUS_KINDS = ("FR", "NFR", "ADR")  # carry their own Статус; an AC takes the worst of its FR / NFR sources
CEILING = ("01_VISION.md", "02_BRIEF.md")  # one status in front matter: a ceiling for every item (weakest link)
SPEC_REF = r"\b(?:[A-Z]{1,4}-\d+|[A-Z]{1,2}\d{2})\b"  # FR-012, ADR-006, B04, AR05
OWN = r"\bOWN-\d+\b"  # owner task: "APPROVED (OWN-012)" names the human's answer


def spec_files():
    return [f for f in sorted(PRODUCT.rglob("*.md")) if not re.match(r"0[5-9]_", f.name)]


def spec_items():
    """{id: {file, line, status, own, sources, priority}} of docs/product/, and problems for IDs defined twice."""
    items, dups = {}, []
    for f in spec_files():
        rel, cur = f.relative_to(ROOT).as_posix(), None
        for n, line in enumerate(f.read_text(encoding="utf-8-sig").splitlines(), 1):
            if re.match(r"^#{1,6}[ \t]", line):
                cur = None
                if m := ITEM_HEAD.match(line):
                    if m.group(1) in items:
                        it = items[m.group(1)]
                        dups.append(f"{m.group(1)} defined twice: {it['file']}:{it['line']} and {rel}:{n}")
                    else:
                        cur = items[m.group(1)] = {"file": rel, "line": n, "status": None, "own": [], "sources": [], "priority": None}
            elif cur is not None:
                if (m := ITEM_STATUS.match(line)) and cur["status"] is None:
                    cur["status"], cur["own"] = m.group(1).upper(), re.findall(OWN, line)
                elif m := ITEM_SOURCE.match(line):
                    cur["sources"] += re.findall(r"\b(?:FR|NFR)-\d+\b", m.group(1))
                elif (m := ITEM_PRIORITY.match(line)) and cur["priority"] is None:
                    cur["priority"] = m.group(1).lower()
    return items, dups


def doc_statuses():
    """{file: {file, line, status, own}} from the front matter of Vision and Brief; a missing file sets no ceiling."""
    docs = {}
    for name in CEILING:
        f = PRODUCT / name
        if not f.exists():
            continue
        lines = f.read_text(encoding="utf-8-sig").splitlines()
        end = lines.index("---", 1) if lines[:1] == ["---"] and "---" in lines[1:] else 0
        n, line = next(((n, l) for n, l in enumerate(lines[1:end], 2) if re.match(r"status[ \t]*:", l)), (1, ""))
        m = re.match(r"status[ \t]*:[ \t]*['\"]?([^\s'\"#]+)", line)
        docs[name] = {"file": f"docs/product/{name}", "line": n, "status": m.group(1).upper() if m else None, "own": re.findall(OWN, line)}
    return docs


def item_status(items, iid, docs):
    """(status, where) deciding whether an item is implementable: its own (FR, NFR, ADR) or the worst of its FR / NFR
    sources (AC), never better than Vision and Brief (weakest link). An invalid status wins and is returned as is."""
    it = items[iid]
    if iid.split("-")[0] in STATUS_KINDS:
        cands = [(it["status"], f"{it['file']}:{it['line']}")]
    else:
        cands = [(items[s]["status"], f"{items[s]['file']}:{items[s]['line']}") for s in it["sources"] if s in items]
    if not cands:
        return None, f"{it['file']}:{it['line']}"
    cands += [(d["status"], f"{d['file']}:{d['line']}") for d in docs.values()]
    invalid = [c for c in cands if c[0] not in SPEC_STATUSES]
    return invalid[0] if invalid else max(cands, key=lambda c: SPEC_STATUSES.index(c[0]))


def spec_status_problems(spec, stale_only=False):
    """Items named by a "Spec:" line that are missing or not implementable; stale_only: STALE ones (Stage check)."""
    if not spec or re.match(r"^(none|spike)\b", spec):
        return []
    items, _ = spec_items()
    docs, bad, text = doc_statuses(), [], None
    for i in re.findall(SPEC_REF, spec):
        if i in items and (i.split("-")[0] in STATUS_KINDS or i.startswith("AC-")):
            st, where = item_status(items, i, docs)
            if (st == "STALE") if stale_only else (st not in IMPLEMENTABLE):
                bad.append(f"Spec {i} is {st if st in SPEC_STATUSES else 'without a valid status'} ({where}), needs PROPOSED or APPROVED")
        elif i not in items and not stale_only:
            text = text if text is not None else "\n".join(f.read_text(encoding="utf-8-sig") for f in spec_files())
            if i.split("-")[0] in STATUS_KINDS + ("AC",) or not re.search(rf"\b{re.escape(i)}\b", text):
                bad.append(f"Spec {i} not found in docs/product/")
    return bad


def spec_problems(t):
    """Preflight with Product definition: Spec items exist and are implementable; no worker changes docs/product/."""
    bad = [f"Allowed files '{a}' is in docs/product/: workers propose spec changes in the Result"
           for a in t["allowed"] if overlap(a, "docs/product")]
    spec = t.get("spec")
    if not spec:
        if t["role"] == "developer":
            bad.append('developer task needs "Spec: <IDs> | none - <reason> | spike - <Q-ID>" (docs/product/ exists)')
        return bad
    if m := re.match(r"^(none|spike)\b", spec):
        if not re.match(r"^(none|spike)[ \t]*-[ \t]*[^<\s]", spec):
            bad.append(f'Spec "{spec}": write "{m.group(1)} - <reason or Q-ID>"')
        return bad
    if not re.findall(SPEC_REF, spec):
        return bad + [f'Spec "{spec}": no item IDs (FR-012, AC-012, ADR-006)']
    return bad + spec_status_problems(spec)


def owner_done():
    """IDs of owner tasks marked done ("- [x] **OWN-012 · ...") in docs/state/owner-tasks.md."""
    f = DOCS / "state" / "owner-tasks.md"
    return set(re.findall(rf"(?m)^[ \t]*[-*][ \t]+\[[xX]\][^\n]*?({OWN})", f.read_text(encoding="utf-8-sig"))) if f.exists() else set()


def spec_lint():
    if not (PRODUCT / "00_INDEX.md").exists():
        print("spec: no docs/product/00_INDEX.md, Product definition is not active")
        return True
    items, bad = spec_items()
    docs, done = doc_statuses(), owner_done()
    bad += [f"{d['file']}:{d['line']}: front matter status '{d['status'] or ''}', expected {' | '.join(SPEC_STATUSES)}"
            for d in docs.values() if d["status"] not in SPEC_STATUSES]
    ceiling = [d for d in docs.values() if d["status"] not in IMPLEMENTABLE]
    for iid, it in items.items():
        at, kind = f"{it['file']}:{it['line']}", iid.split("-")[0]
        if kind in STATUS_KINDS and it["status"] not in SPEC_STATUSES:
            bad.append(f"{iid} ({at}): status '{it['status'] or ''}', expected {' | '.join(SPEC_STATUSES)}")
        if kind in STATUS_KINDS and it["status"] in IMPLEMENTABLE:
            bad += [f"{iid} ({at}) is {it['status']}, but {d['file']} is {d['status'] or 'without a status'}: "
                    "an item is never ahead of Vision and Brief" for d in ceiling]
        if kind in ("FR", "NFR") and it["status"] != "SUPERSEDED" and it["priority"] not in PRIORITIES:
            bad.append(f"{iid} ({at}): priority '{it['priority'] or ''}', expected Must | Should | Could | Won't | Later")
        if iid.startswith("AC-") and not [s for s in it["sources"] if s in items]:
            bad.append(f"{iid} ({at}): Source names no FR / NFR of docs/product/")
    for key, it in list(items.items()) + list(docs.items()):
        if it["status"] == "APPROVED":
            at = f"{it['file']}:{it['line']}"
            if not it["own"]:
                bad.append(f"{key} ({at}): APPROVED needs the owner task that approved it: APPROVED (OWN-###)")
            bad += [f"{key} ({at}): APPROVED by {o}, which is not done ([x]) in docs/state/owner-tasks.md" for o in it["own"] if o not in done]
    covered = {s for i, it in items.items() if i.startswith("AC-") for s in it["sources"]}
    bad += [f"{i} ({it['file']}:{it['line']}): Must without an AC (no AC has Source: {i})" for i, it in items.items()
            if i.startswith("FR-") and it["priority"] == "must" and it["status"] != "SUPERSEDED" and i not in covered]
    count = {s: sum(1 for i, it in items.items() if i.split("-")[0] in STATUS_KINDS and it["status"] == s) for s in SPEC_STATUSES}
    print(f"spec: {'PASS' if not bad else 'FAIL'} ({len(items)} items; " + ", ".join(f"{s} {n}" for s, n in count.items())
          + "".join(f"; {n} {d['status']}" for n, d in docs.items()) + ")")
    for b in bad:
        print(f"  - {b}")
    return not bad


def acceptance_test_problems(t, status, tool):
    """Risk critical: the acceptance test comes from a done developer task on another tool or model, and this task
    cannot change it (its files are in Do not touch; verify refuses a diff outside Allowed files)."""
    if not re.fullmatch(r"T-\d+", t["acceptanceTest"] or ""):
        return ['Risk: critical needs "Acceptance test: T-xxx" (the done developer task that wrote the test)']
    aid = t["acceptanceTest"]
    if status.get(aid) != "done":
        return [f"Acceptance test {aid} is '{status.get(aid, '')}' in the ledger, needs 'done'"]
    try:
        a = parse(aid)
    except TaskError as e:
        return [f"Acceptance test {aid}: {e}"]
    bad = [] if a["role"] == "developer" else [f"Acceptance test {aid} is a {a['role']} task, needs developer"]
    bad += [f"Acceptance test {aid} file '{p}' is not in Do not touch" for p in a["allowed"] if not any(overlap(p, d) for d in t["denied"])]
    if (a["tool"], a["modelSpec"] or "default") == (tool or t["tool"], t["modelSpec"] or "default"):
        bad.append(f"Acceptance test {aid} ran on the same tool and model ({a['tool']}, {a['modelSpec'] or 'default'}): use another")
    return bad


def chain_problems(t):
    """A replacement of rejected tasks: never a lower Risk, and after two returns something must change."""
    prev, bad = predecessors(t["id"]), []
    for p in prev:
        try:
            pr = parse(p)["risk"]
        except TaskError:
            continue
        if pr in RISKS and t["risk"] in RISKS and RISKS.index(t["risk"]) < RISKS.index(pr):
            bad.append(f"Risk: {t['risk']} is lower than the rejected {p} it replaces ({pr}): a limit on fix rounds never lowers Risk")
    if len(prev) >= 2 and not t["changedApproach"]:
        bad.append(f"{len(prev)} returns in this chain ({', '.join(prev)}): stop returning. Accept with a waiver (Risk: low only), open an owner task, "
                   'or name what is different now: "Changed approach: <what and why>"')
    return bad


def base_commit_problems(t, raw):
    """A commit the task starts from ("Resume: <SHA>", "cherry-pick <SHA>"): all its files must be allowed."""
    bad = []
    for sha, picked in [(m, False) for m in re.findall(rf"^`?({SHA})\b", t["resume"] or "")] + [(m, True) for m in re.findall(rf"cherry-pick[ \t]+(?:-\S+[ \t]+)*`?({SHA})\b", header(raw))]:
        names = git("show", "--name-only", "--no-renames", "--format=", sha) if picked else git("diff", "--name-only", "--no-renames", f"{main_branch()}...{sha}")
        if names is None:
            bad.append(f"commit {sha} named in the Task File not found")
            continue
        miss = [n for n in names.splitlines() if n and not any(overlap(a, n.lower()) for a in t["allowed"])]
        if miss:
            bad.append(f"commit {sha} the task starts from changes files outside Allowed files: {', '.join(miss)}")
    return bad


# --- Checks once on the main branch before the first launch: they may fail there (the behaviour is missing), but not by a mistake in the command
# (pattern, exit codes that mean "never started properly"; None: any code, but only as the last thing printed)
USAGE = ((r"(?m)^(?:zsh: )?command not found: (\S+)", (127,)), (r"(?m)^\S*sh: (?:line )?(?:\d+: )?(\S+): (?:command )?not found", (127,)),
         (r"can't open file '([^']+)'", (2,)), (r"file or directory not found: (\S+)", (4,)),
         (r"unrecognized arguments?: .*", None), (r"(?:unknown|no such) option.*", None))
# PowerShell says "not recognized" in the language of Windows: the error id is the same everywhere
PROBE = """
$ok = $?; $code = $LASTEXITCODE
$miss = @($Error | Where-Object FullyQualifiedErrorId -like 'CommandNotFoundException*')
if ($miss) { "command not found: $($miss[-1].TargetObject)"; exit 127 }
exit $(if ($null -ne $code) { $code } else { [int](-not $ok) })
"""


def usage_error(cmd, out, code, allowed):
    """The line that says the command itself is wrong, or None. A file the task will create is not a mistake."""
    if not code:
        return None
    out = re.sub(r"\x1b\[[0-9;]*m", "", out)  # PowerShell colours its errors
    own = [a for a in allowed if a.split("*")[0].rstrip("/") and a.split("*")[0].rstrip("/") in cmd.replace("\\", "/").lower()]
    if m := re.search(r"No module named '?([\w.]+)", out):
        if re.search(rf"-m[ \t]+{re.escape(m.group(1))}\b", cmd) and not any(m.group(1).replace(".", "/").lower() in a for a in allowed):
            return m.group(0)
    lines = [l for l in out.splitlines() if l.strip()]
    for i, (rx, codes) in enumerate(USAGE):
        if codes is not None and code not in codes or codes is None and code == 1 and len(lines) > 6:
            continue  # a failing test may print the same words: that is its normal state before the change
        if m := re.search(rx, out):
            what = re.sub(r"[\\/]+", "/", m.group(1) if m.groups() else "").lower().removeprefix(ROOT.as_posix().lower() + "/").removeprefix("./")
            if what and any(overlap(a, what) for a in allowed) or i >= 4 and own:
                continue
            return m.group(0).strip()[:200]
    return None


def dryrun(tid, limit=60):
    t = parse(tid)
    cmds = [c for c in t["checks"] if c not in t["noDryRun"]]
    if t["role"] != "developer" or not cmds or os.environ.get("AGENTFLOW_DRYRUN") == "0":
        return []
    if denied := project_rule_problems(t):  # never run what the project forbids
        return denied
    key, cache = sha256(json.dumps([cmds, t["allowed"]])), RUNTIME / f"{tid}.dryrun.json"
    if cache.exists() and json.loads(cache.read_text(encoding="utf-8")).get("key") == key:
        return []
    env, bad = {**os.environ, **t["env"], "AGENTFLOW_TARGET": "local"}, []
    for c in cmds:
        p = subprocess.Popen(shell(c + PROBE if os.name == "nt" else c), cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            out, code = p.communicate(timeout=limit)[0], p.returncode
        except subprocess.TimeoutExpired:  # it runs: the command is fine
            kill_tree(p)
            continue
        if e := usage_error(c, (out or b"").decode("utf-8", "replace"), code, t["allowed"]):
            bad.append(f"Check '{c}' is wrong as a command (tried on {main_branch()}): {e}")
    if not bad:
        RUNTIME.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"key": key}), encoding="utf-8")
    return bad


def kill_tree(p):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    p.kill()
    p.communicate()


def project_rule_problems(t):
    """Project rules "## Preflight" in docs/engineering-rules.md and/or AGENTS.md, for commands that run against local:
      - deny: <regex>                  no Checks command or Setup line may match
      - require: <regex> => <regex>    a Checks command matching the first must match the second"""
    bad = []
    if t["target"] != "local":
        return bad
    run = t["checks"] + bullets(section(header(Path(t["file"]).read_text(encoding="utf-8-sig")), "Setup"))
    for r in rule_bullets("Preflight"):
        try:
            if m := re.match(r"^deny\s*:\s*`?(.+?)`?$", r):
                bad += [f"'{c}' matches project deny rule '{m.group(1)}'" for c in run if re.search(m.group(1), c)]
            elif m := re.match(r"^require\s*:\s*`?(.+?)`?\s*=>\s*`?(.+?)`?$", r):
                bad += [f"'{c}' must match '{m.group(2)}' (project rule for '{m.group(1)}')"
                        for c in t["checks"] if re.search(m.group(1), c) and not re.search(m.group(2), c)]
            elif re.match(r"^(deny|require)\b", r):
                bad.append(f"project Preflight: rule not understood '{r}'")
        except re.error as e:
            bad.append(f"project Preflight: bad rule '{r}': {e}")
    return bad


# --- preflight: all problems at once, before anything is created (protocol: Launching workers, rule 9)
def preflight(tid, manual, live, tool=None):
    bad = []
    try:
        t = parse(tid)
    except TaskError as e:
        return None, [str(e)]
    tool = tool or t["tool"]  # called by hand before the launch: the tool the Task File names
    t["launch"], more = resolve_model(t, None if manual else tool)
    bad += more
    t["launch"]["needs"], more = resolve_needs(t, None if manual else tool)
    bad += more
    raw = Path(t["file"]).read_text(encoding="utf-8-sig")
    bad += heading_problems(raw)
    bad += [f"{s}: one pattern per bullet, only the first would count: '{b}'"
            for s in ("Allowed files", "Do not touch") for b in several_paths(section(raw, s))]
    if t["role"] == "developer":
        bad += [f"Allowed files: no path in '{b}': write it as `path`" for b in bullets(section(raw, "Allowed files")) if not path_of(b)]
        if not t["allowed"]:
            bad.append("Allowed files names no file: a developer could not commit anything")
    tpl = (FLOW / "templates" / "task.md").read_text(encoding="utf-8-sig")
    led = ledger_rows()
    status = {k: v.get("Status", "") for k, v in led.items()}
    if status.get(tid) in ("blocked", "done", "rejected", "cancelled"):
        bad.append(f"{tid} is '{status[tid]}' in the ledger: " + ("set it to ready or in progress first" if status[tid] == "blocked" else "final, make a new task"))
    if not manual and tool:
        cap = int(os.environ.get(f"AGENTFLOW_MAX_PARALLEL_{tool.upper()}") or models_table()["maxParallel"].get(tool, 3))
        busy = sorted(x for x in live if x != tid and (last_attempt(x) or {}).get("tool") == tool)
        if len(busy) >= cap:
            bad.append(f"{len(busy)} workers already run on {tool} ({', '.join(busy)}), max {cap}: wait for one, use another tool, or set AGENTFLOW_MAX_PARALLEL_{tool.upper()}")
    role, pre_merge = t["role"], t["role"] == "tester" and t["target"] == "local"

    bad += main_folder_problems()  # worktrees and checkouts branch from it
    if not manual and role == "deployer":
        bad.append("a Deployer runs in the platform project session (Project rules ## Deploy) or one the human designated: use -Manual")
    if not manual and role == "tester" and t["target"] == "prod":
        bad.append("a live Tester on prod runs only in the session the human designated: use -Manual")
    if role == "developer":
        if not t["branch"] or not t["worktree"]:
            bad.append("developer task needs Branch and Worktree")
        elif not t["branch"].startswith(tid.lower() + "-"):
            bad.append(f"Branch '{t['branch']}' is not named after the task ({tid.lower()}-slug)")
        if not re.match(r"^(tester|none\b.*\S.*)$", t["independent"] or ""):
            bad.append('developer task needs "Independent check: tester | none - <reason>"')
        if t["risk"] not in RISKS:
            bad.append(f"developer task needs \"Risk: {' | '.join(RISKS)}\" (got '{t['risk'] or ''}')")
        elif t["risk"] != "low" and not (t["independent"] or "").startswith("tester"):
            bad.append(f"Risk: {t['risk']} needs Independent check: tester")
        if t["risk"] == "critical":
            bad += acceptance_test_problems(t, status, tool)
        bad += chain_problems(t)
        bad += base_commit_problems(t, raw)
    if role == "deployer":
        if t["onFailure"] not in ("fix-forward", "rollback"):
            bad.append(f"On failure '{t['onFailure']}': expected fix-forward | rollback")
        elif t["onFailure"] == "rollback" and (t["rollback"] or "<").startswith("<"):
            bad.append('deployer task needs "Rollback: <runbook section or command>", or "On failure: fix-forward" when no active user depends on the service')
    if role == "developer" and t["kind"] not in KINDS or t["kind"] and t["kind"] not in KINDS:
        bad.append(f"Kind '{t['kind'] or ''}': expected {' | '.join(KINDS)}")
    for s, own in (("Acceptance criteria", t["acceptance"]), ("Checks", bullets(section(Path(t["file"]).read_text(encoding="utf-8-sig"), "Checks")))):
        if not [b for b in own if b not in bullets(section(tpl, s))]:
            bad.append(f"## {s} is empty or still the template text")
    bad += [f"env: {k} is set by the launcher, not by a Task File" for k in t["env"] if k.startswith("AGENTFLOW_")]
    bad += [f"Allowed files '{a}' overlaps Do not touch '{d}'" for a in t["allowed"] for d in t["denied"] if overlap(a, d)]
    for s in t["setup"]:
        if not (ROOT / s["path"]).exists():
            bad.append(f"Setup {s['kind']}: {s['path']} is not in the main folder; build it there first")
    if (PRODUCT / "00_INDEX.md").exists():
        bad += spec_problems(t)

    checked = t.get("checked", {}).get("id")
    for d in t["depends"]:
        if d == checked and pre_merge:
            continue  # pre-merge tester: the checked task is in review, not done
        if status.get(d) != "done":
            bad.append(f"Depends on {d} is '{status.get(d, '')}' in the ledger, needs 'done'")
    if role == "tester":
        c = t["checked"]
        if pre_merge:
            head = git("rev-parse", "--verify", "--quiet", f"{c['branch']}^{{commit}}") if c["branch"] else None
            if not head or not head.startswith(t["sha"]):
                bad.append(f"branch '{c['branch']}' is at '{head}', task verifies {t['sha']}")
            if field(c["result"], "Outcome") != "completed":
                bad.append(f"checked task {checked} has no Result with Outcome: completed")
            elif not (field(c["result"], "Change") or "").lower().startswith(t["sha"][:7]):
                bad.append(f"checked task {checked} Result Change is not {t['sha']}")
        elif not git_ok("merge-base", "--is-ancestor", t["sha"], main_branch()):
            bad.append(f"commit {t['sha']} is not merged into the main branch")
        if checked in live:
            bad.append(f"checked task {checked} still has a live worker")
    if role == "deployer" and not git_ok("merge-base", "--is-ancestor", t["sha"], main_branch()):
        bad.append(f"commit {t['sha']} is not merged into the main branch")

    # other tasks: issued and not accepted (ledger) or with a worker process (runtime, also mid-launch or manual)
    open_ids = sorted({k for k, v in status.items() if v in ("in progress", "review")} | set(live))
    for oid in open_ids:
        if oid in (tid, checked):
            continue
        try:
            o = parse(oid)
        except TaskError as e:  # unknown never passes
            bad.append(f"open task {oid}: {e}")
            continue
        bad += [f"Allowed files '{a}' overlaps {oid} '{b}' (not merged yet)" for a in t["allowed"] for b in o["allowed"] if overlap(a, b)]
        bad += [f"Rebuild together '{r}' is shared with {oid}" for r in t["rebuild"] if r in o["rebuild"]]
        if oid in live and t["env"].get("PORT") and t["env"].get("PORT") == o["env"].get("PORT"):
            bad.append(f"PORT={t['env']['PORT']} is used by running {oid}")

    bad += project_rule_problems(t)
    return t, bad


def endcheck(tid):
    """Compare the end of an attempt with its baseline. Returns the violations."""
    att = last_attempt(tid)
    if not att or "baseline" not in att:
        return ["no attempt baseline in runtime state"]
    t, then = parse(tid), att["baseline"]
    now = baseline(t)
    bad = []
    if then.get("taskHash") not in (t["headerHash"], t["headerHash300"]):
        bad.append("Task File changed above ## Result")
    if t["role"] == "tester":
        c = t["checked"]
        if now["checkedRef"] != then.get("checkedRef"):
            bad.append(f"review isolation: branch {c['branch']} moved")
        if now["checkedTree"] != then.get("checkedTree"):
            bad.append(f"review isolation: worktree {c['worktree']} changed")
        if now["checkedFileHash"] != then.get("checkedFileHash"):
            bad.append(f"review isolation: Task File of {c['id']} changed")
    return bad


def shell(cmd):
    if os.name == "nt":
        return [shutil.which("pwsh") or "powershell", "-NoProfile", "-Command", cmd]
    return ["sh", "-c", cmd]


def run_checks(t, cwd, log):
    env = {**os.environ, **t["env"], "AGENTFLOW_TARGET": "local"}
    out = []
    with open(log, "a", encoding="utf-8") as fh:
        for c in t["checks"]:
            fh.write(f"\n$ {c}\n")
            fh.flush()
            r = subprocess.run(shell(c), cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT)
            out.append({"cmd": c, "exit": r.returncode})
    return out


# --- findings: what of a Tester's Result returns the checked task (roles/tester.md, Findings)
REASONS = ("criterion", "secret", "regression", "data-loss")
NEVER_WAIVED = ("secret", "data-loss")


BLOCKS = ("Outcome|Verdict|Change|Files|Checks|(?:Acceptance )?Criteria(?: without a command)?|Findings|Tests without the change|New defects|Cannot verify|"
          "Proposed [\\w ]+|Question or reason|Needs owner|Found, not fixed|Evidence folder")
VERDICT = r"(pass(?:e[ds])?|partial|unverified|fail(?:ed|s)?)\b"


def result_items(result):
    """[(block, item)]: every top-level bullet, numbered line, or table row, with the lines that belong to it, under its "Name:" line."""
    out, block, top = [], "", 0
    for line in result.split("\n"):
        if m := re.match(rf"(?i)^(?:#+[ \t]*)?[*_]*({BLOCKS})\b[^:|]*:?", line):
            block, top = m.group(1).lower(), None
        elif m := re.match(r"^([ \t]*)(?:[-*+]|\d+[.)])[ \t]+(\S.*)$", line):
            depth = len(m.group(1).expandtabs(4))
            if top is None or depth <= top or not out:
                top = depth
                out.append([block, m.group(2)])
            else:
                out[-1][1] += "\n" + line.strip()
        elif line.startswith("|") and not re.fullmatch(r"[|\s:-]+", line):
            out.append([block, line.strip()])
        elif line.strip() and out and out[-1][0] == block:
            out[-1][1] += "\n" + line.strip()
    return [(b, x) for b, x in out]


def criterion(item):
    """"<name> - fail - ...", "<name>: fail", "| <name> | fail |" -> (name, verdict, rest); verdict None: not readable."""
    text = " ".join(item.split())
    end = r"(?=[*_`\])]*[ ]*(?:$|[-–—.,;:(|]))"  # the verdict word stands alone: "fail - ...", not "fail safe"
    sep = r"(?:[ ][-–—]+[ ]*|:[ ]*|->[ ]*|\|[ ]*|[ ][(\[])[*_`(\[]*"
    m = re.search(sep + VERDICT + end, text, re.I) or re.search(sep + VERDICT, text, re.I)
    if not m:
        return text, None, ""
    word = m.group(1).lower()
    return text[:m.start()].strip(" *_`|"), next(v for v in VERDICTS if word.startswith(v)), text[m.end():]


def same_criterion(name, text):  # a finding names a criterion by its whole ID, or by its words when it has none
    if ids := re.findall(r"\b[A-Z]{1,5}-\d+\b", name):
        return any(re.search(rf"(?<![\w-]){i}(?![\w-]*\d)", text) for i in ids)
    norm = lambda s: " ".join(re.findall(r"\w+", s.lower()))
    words = " ".join(norm(name).split()[:6])
    return len(words) >= 8 and f" {words} " in f" {norm(text)} "


def judge(result, strict=False):
    """-> {"verdict", "blocking": [(reason, text)], "followups": [text], "notes": [text], "problem"}.
    A finding blocks with a reason, an Impact, and evidence; without them it is a follow-up. A secret or data loss blocks in any form.
    A failed criterion always blocks; a partial or unverified one does unless a follow-up names it.
    strict (the owner's order): every finding blocks. A Verdict that is not pass and shows no reason is a problem, never a pass."""
    out = {"verdict": loose_field(result, "Verdict", "|".join(VERDICTS)), "blocking": [], "followups": [], "notes": [], "problem": None}
    items = result_items(result)
    named = any(b.endswith("criteria") for b, _ in items)
    crit, named_ok = [], []
    for block, item in items:
        flat = " ".join(item.split())
        m = re.match(r"(?i)^[*_`\[(]*(blocking|follow-?up)\b[*_`\])]*[ ]*[:–—-]*[ ]*[*_`]*(.*)$", flat)
        if not m and block != "findings":
            if (block.endswith("criteria") if named else block in ("", "verdict", "outcome")) and not re.match(r"(?i)[*_]*tests without the change", flat):
                crit.append(criterion(item))
            continue
        kind, text = ("blocking" if m.group(1).lower() == "blocking" else "follow-up", m.group(2)) if m else ("", flat)
        if re.fullmatch(r"(?i)[*_`]*(none|nothing|no|n/a|-)?[*_`.]*", text):
            continue
        first = re.match(r"(?i)^[*_`(\[]*(criterion|secret|regression|data[ -]loss)\b", text)
        reason = re.sub(r"[ ]", "-", first.group(1).lower()) if first else None
        if reason is None and kind != "follow-up" and (hard := re.search(r"(?i)\b(secret|data[ -]loss)\b", text)):
            reason = hard.group(1).lower().replace(" ", "-")
        lacks = [n for n, ok in (("reason", reason), ("Impact", re.search(r"(?i)\bimpact\b[*_]*:[*_]*\s*\S", text)), ("evidence", re.search(r"(?i)\b(evidence|steps)\b[*_]*:?\s*\S", text))) if not ok]
        if strict or reason in NEVER_WAIVED or kind == "blocking" and not lacks:
            out["blocking"].append((reason or "strict", text[:300]))
            continue
        out["followups"].append(text[:300])
        if kind == "follow-up":
            named_ok.append(text)
        else:
            out["notes"].append(f"read as a follow-up, no {', '.join(lacks) if kind else 'blocking / follow-up mark'}: {text[:120]}")
    if not out["verdict"]:
        read = [v for _, v, _ in crit if v]
        if not read:
            return {**out, "problem": f"Result Verdict '{field(result, 'Verdict')}': expected {' | '.join(VERDICTS)}"}
        out["verdict"] = max(read, key=VERDICTS.index)
        out["notes"].append(f"no valid Verdict line, read from the criteria: {out['verdict']}")
    for name, v, tail in crit:
        if v is None:
            out["notes"].append(f"criterion without a readable verdict: {name[:120]}")
        elif v == "fail" or v != "pass" and not any(same_criterion(name, x) for x in named_ok):
            if not any(r == "criterion" and same_criterion(name, x) for r, x in out["blocking"]):
                out["blocking"].append(("criterion", f"{name} is {v}{tail}"[:300]))
    if out["verdict"] != "pass" and not out["blocking"] and not out["followups"] and all(v in ("pass", None) for _, v, _ in crit):
        return {**out, "problem": f"Verdict {out['verdict']}, but no failed criterion and no finding says why: read the Result, then a new Tester attempt"}
    said, out["verdict"] = out["verdict"], ("pass" if not out["blocking"] else out["verdict"] if out["verdict"] != "pass" else "fail")
    if said != out["verdict"]:
        out["notes"].append(f"Verdict {said} is read as {out['verdict']}: {len(out['blocking'])} blocking, {len(out['followups'])} follow-ups")
    return out


def never_waived(reason, text):
    return reason in NEVER_WAIVED or bool(re.search(r"(?i)\b(secret|data[ -]loss)\b", text))


# --- result: what the worker's "## Result" says, for the launcher's -Wait (protocol: Runtime state)
OUTCOMES = ["completed", "blocked", "failed"]
DEPLOYMENTS = ["deployed", "rolled-back", "not-started"]


def last_result(text):
    """Body of the last "## Result" heading at line start. A worker may quote the heading inside its text."""
    text = text.replace("\r\n", "\n")
    ms = list(re.finditer(r"(?m)^## Result[ \t]*$", text))
    if not ms:
        return ""
    body = re.split(r"(?m)^## ", text[ms[-1].end():], maxsplit=1)[0]
    return re.sub(r"(?s)<!--.*?-->", "", body)


def loose_field(body, name, pattern):
    """Tolerant keyword read: `- **Outcome:** Completed.` counts; a pasted format line ("completed | blocked") does not."""
    for m in re.finditer(rf"(?mi)^[ \t>*_-]*{name}[ \t*_]*:[ \t*_`]*({pattern})\b(.*)$", body):
        if "|" not in m.group(2):
            return m.group(1).lower()
    return None


def read_result(text):
    """The Result with its fields readable as strict "Field: value" lines: list marks, bold, a trailing dot and a pasted
    format line never cost an attempt."""
    out = []
    for line in last_result(text).split("\n"):
        m = re.match(r"^[ \t>*_-]*(Outcome|Change|Verdict|Deployment|Smoke|Approval|Tests without the change|Needs owner|Question or reason)[ \t*_]*:[ \t*_]*(.*)$", line, re.I)
        if not m:
            out.append(line)
        elif m.group(1).lower() in ("outcome", "verdict", "deployment"):
            v = re.match(r"^[`*]*([a-z-]+)[`*.]*[ \t]*(.*)$", m.group(2), re.I)
            if v and "|" not in m.group(2):
                out.append(f"{m.group(1).capitalize()}: {v.group(1).lower()}")
        else:
            out.append(f"{m.group(1)[0].upper()}{m.group(1)[1:].lower()}: {m.group(2).replace('`', '') if m.group(1).lower() == 'change' else m.group(2)}")
    return "\n".join(out)


ROLE_FIELDS = {"developer": ("Change", SHA), "tester": ("Verdict", "|".join(VERDICTS)),
               "deployer": ("Deployment", "|".join(DEPLOYMENTS))}


def result_state(tid):
    """Class of the Result: completed | incomplete | blocked | failed | none, plus the role field (Change / Verdict / Deployment)."""
    text = task_file(tid).read_text(encoding="utf-8-sig")
    role = field(header(text), "Role")
    body = last_result(text)
    name, pattern = ROLE_FIELDS.get(role, (None, None))
    outcome = loose_field(body, "Outcome", "|".join(OUTCOMES))
    value = loose_field(body, name, pattern) if name else None
    out = {"taskId": tid, "role": role, "outcome": outcome, "roleField": name, "roleValue": value,
           "class": outcome or "none", "problem": None, "hash": sha256(body.strip())}
    if outcome == "completed" and name and not value:
        out["class"], out["problem"] = "incomplete", f"Outcome completed but no valid {name}"
    elif outcome in ("blocked", "failed") and not loose_field(body, "(?:Question or reason|Question|Reason)", r"\S+"):
        out["problem"] = f"Outcome {outcome} without Question or reason"
    return out


# --- verify: acceptance evidence for one task (protocol: Acceptance)
def verify(tid):
    t = parse(tid)
    att = last_attempt(tid)
    bad, checks, flagged, notes, judged = [], [], [], [], None
    RUNTIME.mkdir(parents=True, exist_ok=True)
    vpath = RUNTIME / f"{tid}.verify.json"
    records = json.loads(vpath.read_text(encoding="utf-8")) if vpath.exists() else []
    n = len(records) + 1
    log = RUNTIME / f"{tid}.verify.{n}.log"

    if not att:
        bad.append("no attempt in runtime state (every attempt starts through .agentflow/tools/run-task.ps1)")
    elif att.get("status") != "exited":
        bad.append(f"last attempt {att.get('n')} is '{att.get('status')}', needs 'exited'" + (f" ({att['note']})" if att.get("note") else ""))
    if att and att.get("baseline", {}).get("taskHash") not in (t["headerHash"], t["headerHash300"]):
        bad.append("Task File changed above ## Result since the attempt started")
    outcome = result_field(t, "Outcome")
    if outcome != "completed":
        bad.append(f"Result Outcome is '{outcome}', needs 'completed'")
    bad += main_folder_problems()
    sha = t.get("sha")

    if t["role"] == "developer":
        m = re.match(rf"^({SHA})", result_field(t, "Change") or "")
        sha = m.group(1).lower() if m else None
        wt = Path(t["worktree"] or "")
        if not sha:
            bad.append('Result needs "Change: <commit SHA>"')
        elif (head := git("rev-parse", "--verify", "--quiet", f"{t['branch']}^{{commit}}")) is None or not head.startswith(sha):
            bad.append(f"branch {t['branch']} is at '{head}', Result Change is {sha}")
        elif not wt.exists() or not (git("rev-parse", "HEAD", cwd=wt) or "").startswith(sha) or git("status", "--porcelain", cwd=wt):
            bad.append(f"worktree {wt} must exist, be clean and at {sha}")
        else:
            changed = [p.lower() for p in (git("diff", "--name-only", "--no-renames", f"{main_branch()}...{sha}") or "").splitlines() if p]
            if not changed:
                bad.append(f"Change {sha} changes nothing against {main_branch()}")
            bad += [f"changed file outside Allowed files: {p}" for p in changed if not any(overlap(a, p) for a in t["allowed"])]
            flagged = [p for p in changed if any(p in c.replace("\\", "/").lower() for c in t["checks"])]
            checks = run_checks(t, wt, log)
            bad += [f"check failed (exit {c['exit']}): {c['cmd']}" for c in checks if c["exit"] and c["cmd"] not in t["expectFail"]]
            notes += [f"expect-fail Check passes now: {c['cmd']}" for c in checks if not c["exit"] and c["cmd"] in t["expectFail"]]
            ind = t["independent"] or ""
            if ind.startswith("tester"):
                seen = tester_verdicts(tid, sha)
                ok_testers = [k for k, j in seen.items() if j["verdict"] == "pass" and not j["problem"] and ledger_rows()[k].get("Status") == "done"]
                against = {k: j["blocking"] for k, j in seen.items() if j["blocking"]}
                waived = re.search(rf"waived @{sha[:7]}: (.+)", ledger_rows().get(tid, {}).get("Notes", ""))
                covers = waived and all(re.search(rf"\b{k}\b", waived.group(1)) and not any(never_waived(*b) for b in found) for k, found in against.items())
                if ok_testers and against:
                    notes.append(f"another Tester returned this commit: {', '.join(against)}; accepted by {', '.join(ok_testers)}")
                if not ok_testers and covers and t["risk"] == "low":
                    notes.append(f"accepted with a waiver: {waived.group(1)}")
                elif not ok_testers and waived and t["risk"] == "low":
                    bad.append(f"the waiver does not cover what {', '.join(against)} found later, or it is a secret or data loss")
                elif not ok_testers:
                    bad.append(f"independent check pending: no done tester task with Verdict pass for {tid} @ {sha[:7]}")
            elif not ind.startswith("none"):
                bad.append('Task File needs "Independent check: tester | none - <reason>"')
        if (PRODUCT / "00_INDEX.md").exists():  # the spec may have changed during the attempt (Change Impact)
            bad += spec_status_problems(t.get("spec"))
    elif t["role"] == "tester":
        judged = judge(t["result"], t["strict"] or t["checked"]["strict"])
        v = judged["verdict"]
        bad += [judged["problem"]] if judged["problem"] else []
        notes += judged["notes"]
        if t["target"] == "local" and t["checked"]["risk"] in ("risky", "critical"):  # tests that pass without the change check nothing
            w = (result_field(t, "Tests without the change") or "").lower()
            if not re.match(r"^(fail|pass|n/a[ \t]*-[ \t]*\S)", w):
                bad.append('checked task is risky / critical: Result needs "Tests without the change: fail | pass | n/a - <reason>"')
            elif w.startswith("pass") and v == "pass":
                bad.append("tests pass without the change, so they do not check it: the Verdict cannot be pass")
    elif t["role"] == "deployer":
        if result_field(t, "Deployment") != "deployed":
            bad.append(f"Result Deployment is '{result_field(t, 'Deployment')}', needs 'deployed'")
        smoke = result_field(t, "Smoke") or ""
        if not re.search(r"(?i)\bpass\b", smoke) or re.search(r"(?i)\bfail\b|(?:->|[-–—:])[ \t]*failed\b", smoke):
            bad.append(f"Result Smoke is not pass: {smoke[:200]}")
        if t["target"] == "prod":
            bad += approval_problems(result_field(t, "Approval") or "", sha)

    rec = {"n": n, "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "attempt": att.get("n") if att else None,
           "role": t["role"], "sha": sha, "target": t["target"], "ok": not bad, "problems": bad, "checks": checks,
           "checksTouchedByTask": flagged, "log": str(log) if checks else None}
    if judged:
        rec |= {"verdict": judged["verdict"], "blocking": [list(b) for b in judged["blocking"]], "followups": judged["followups"]}
    if notes:
        rec["notes"] = notes
    records.append(rec)
    vpath.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"{tid} verify #{n}: {'PASS' if not bad else 'FAIL'} (sha {sha}, attempt {rec['attempt']})")
    for b in bad:
        print(f"  - {b}")
    for c in checks:
        print(f"  check exit {c['exit']}: {c['cmd']}")
    for n in notes:
        print(f"  note: {n}")
    if judged and judged["blocking"]:
        print(f"  returns {t['checked']['id']}: " + "; ".join(f"[{r}] {x}" for r, x in judged["blocking"]))
    if judged and judged["followups"]:
        print("  follow-ups, decide each (new task, known issue, or drop with a reason); none holds the checked task:")
        print("\n".join(f"    - {x}" for x in judged["followups"]))
    if flagged:
        print(f"  note: Checks use files changed by this task ({', '.join(flagged)}): read that diff before accepting")
    return not bad


def approval_problems(line, sha):
    """The human's yes for production: for this deploy, or a standing one of the same day (protocol: Standing production approval)."""
    if not re.search(rf"source=human(?:[- ]standing)?[ ].*target=prod\b.*sha={sha[:7]}.*[ ]at=\S+", line):
        return [f'prod needs "Approval: source=human target=prod sha={sha[:7]}... at=<time>" from the human in the Deployer session']
    if not re.search(r"(?i)\bstanding\b", line):
        return []
    bad = [] if re.search(r"scope=(?:\"[^\"]*\w[^\"]*\"|[^\s\"]+)", line) else ['a standing approval needs scope="<the human\'s words>"']
    try:
        at, given = (datetime.fromisoformat(re.search(rf"[ ]{k}=(\S+)", line).group(1)) for k in ("at", "given"))
    except (AttributeError, ValueError):
        return bad + ["a standing approval needs at= and given= as ISO times"]
    if at.tzinfo and given.tzinfo:
        at = at.astimezone(given.tzinfo)  # the day is the human's
    at, given = at.replace(tzinfo=None), given.replace(tzinfo=None)
    if at.date() != given.date() or at < given:
        bad.append(f"a standing approval holds until the end of the day it was given: given {given:%Y-%m-%d %H:%M}, deploy {at:%Y-%m-%d %H:%M}")
    return bad


def tester_verdicts(tid, sha):
    """{tester task: judge()} of every Tester task in the ledger that checked this commit."""
    out = {}
    for k, row in ledger_rows().items():
        if row.get("Role") != "tester" or row.get("Status") in ("cancelled", "rejected"):
            continue
        try:
            t = parse(k)
        except TaskError:
            continue
        if t["role"] == "tester" and t["checked"]["id"] == tid and t["sha"][:7] == sha[:7] and field(t["result"], "Outcome") == "completed":
            out[k] = judge(t["result"], t["strict"] or t["checked"]["strict"])
    return out


def suite_command():  # "Full test command: `...`" in Project rules; "none - <reason>" is an answer too
    for src in (DOCS / "engineering-rules.md", ROOT / "AGENTS.md"):
        if src.exists() and (m := re.search(r"(?m)^[ \t]*(?:-[ \t]+)?[*]*Full test command[*]*[ \t]*:[ \t*]*(.+?)[ \t]*$", src.read_text(encoding="utf-8-sig"))):
            if m.group(1).startswith(("none", "<")):
                return None
            quoted = re.search(r"`([^`]+)`", m.group(1))  # an explanation may follow the command
            return quoted.group(1) if quoted else m.group(1)
    return None


def last_suite():
    p = RUNTIME / "suite.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def suite():
    """Runs the project's whole test suite in the main folder and records it: tasks that pass alone can break each other."""
    cmd = suite_command()
    if not cmd:
        print("suite: no 'Full test command:' in Project rules, nothing to run")
        return True
    if off := main_folder_problems():
        print(f"suite: FAIL\n  - {off[0]}")
        return False
    RUNTIME.mkdir(parents=True, exist_ok=True)
    log, sha = RUNTIME / "suite.log", git("rev-parse", "HEAD")  # before the run: a commit made meanwhile is not tested
    with open(log, "w", encoding="utf-8") as fh:
        code = subprocess.run(shell(cmd), cwd=ROOT, env={**os.environ, "AGENTFLOW_TARGET": "local"}, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT).returncode
    (RUNTIME / "suite.json").write_text(json.dumps({"sha": sha, "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                    "exit": code, "cmd": cmd, "log": str(log)}, indent=2), encoding="utf-8")
    print(f"suite: {'PASS' if not code else 'FAIL'} on {main_branch()} (exit {code}): {cmd}, log {log}")
    return not code


def stage(n):
    rows = [r for r in ledger_rows().values() if r.get("Stage") == str(n) and r.get("Status") not in ("rejected", "cancelled")]
    bad = [f"{r['ID']} is '{r['Status']}', needs 'done'" for r in rows if r["Status"] != "done"]
    if not rows:
        bad.append(f"no tasks for Stage {n} in the ledger")
    log = RUNTIME / f"stage-{n}.log"
    RUNTIME.mkdir(parents=True, exist_ok=True)
    log.write_text("", encoding="utf-8")
    off_main = main_folder_problems()  # the Checks run in the main folder: on another branch they prove nothing
    bad += off_main
    for r in rows:
        try:
            t = parse(r["ID"])
        except TaskError as e:
            bad.append(f"{r['ID']}: {e}")
            continue
        if t["role"] == "developer":
            if (PRODUCT / "00_INDEX.md").exists():
                bad += [f"{r['ID']}: {p}" for p in spec_status_problems(t.get("spec"), stale_only=True)]
            if not off_main:
                bad += [f"{r['ID']} check failed on {main_branch()} (exit {c['exit']}): {c['cmd']}" for c in run_checks(t, ROOT, log)
                        if c["exit"] and not any(ledger_rows().get(x, {}).get("Status") != "done" for x in t["expectUntil"].get(c["cmd"], []))]
    if suite_command() and not off_main:  # the last recorded run counts only for this commit
        last = last_suite()
        if not (last and last["exit"] == 0 and last["sha"] == git("rev-parse", "HEAD")) and not suite():
            bad.append(f"the full suite is red on {main_branch()} (docs/tasks/.runtime/suite.log)")
    print(f"Stage {n}: {'PASS' if not bad else 'FAIL'} ({len(rows)} tasks, log {log})")
    for b in bad:
        print(f"  - {b}")
    return not bad


# --- usage limit: read from the tool's own output only, never from what the worker wrote or quoted
def reset_time(text, now):
    """"resets 4:20pm (Europe/Moscow)", "try again at 6:11 PM", "try again at Dec 20th, 2026 3:02 AM" -> UTC ISO time or None."""
    m = re.search(r"(?:resets|try again at)\s+(?:([A-Z][a-z]{2})\w*\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(?:(\d{4})\s+)?(?:at\s+)?)?(\d{1,2})(?::(\d{2}))?\s*([ap])m(?:\s*\(([^)]+)\))?", text, re.I)
    if not m:
        return None
    mon, day, year, h, mi, ap, zone = m.groups()
    tz = None  # this computer's zone, which is what the tools print
    if zone:
        try:
            from zoneinfo import ZoneInfo
            tz = ZoneInfo(zone)
        except Exception:  # Windows without the tzdata package
            pass
    now = now.astimezone(tz)
    at = now.replace(hour=int(h) % 12 + (12 if ap.lower() == "p" else 0), minute=int(mi or 0), second=0, microsecond=0)
    if mon:
        at = at.replace(year=int(year or now.year), month="janfebmaraprmayjunjulaugsepoctnovdec".index(mon.lower()) // 3 + 1, day=int(day))
        if not year and at < now - timedelta(days=1):
            at = at.replace(year=at.year + 1)
    elif at <= now:
        at += timedelta(days=1)
    return at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def limit(log, tool):
    """-> {"hit", "text", "resetAt"} for one attempt log. Patterns per tool: .agentflow/tools/models.json, limitPatterns."""
    out, p = {"hit": False, "text": None, "resetAt": None}, Path(log)
    if not p.exists():
        return out
    rx = re.compile("|".join(models_table()["limitPatterns"].get(tool, ["usage limit"])), re.I)
    lines = [l for l in p.read_bytes()[-400_000:].decode("utf-8", "replace").splitlines() if l.strip()]
    plain = []
    for line in lines:
        ev = None
        if line.startswith("{"):
            try:
                ev = json.loads(line)
            except ValueError:
                pass
        if not isinstance(ev, dict):
            plain.append(line.strip())
        elif ev.get("type") == "rate_limit_event" and (i := ev.get("rate_limit_info") or {}).get("status") == "rejected" and not (i.get("isUsingOverage") or i.get("overageStatus") in ("allowed", "allowed_warning")):
            at = i.get("resetsAt")
            out = {"hit": True, "text": f"{i.get('rateLimitType')} limit", "resetAt": datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if at else None}
        elif ev.get("type") == "assistant" and not str((ev.get("message") or {}).get("model", "<")).startswith("<"):
            out = {"hit": False, "text": None, "resetAt": None}  # a real model answered after it
        elif ev.get("type") == "result":
            if ev.get("is_error") and rx.search(str(ev.get("result") or "")):
                out = {**out, "hit": True, "text": str(ev["result"])[:200]}
            elif not ev.get("is_error"):
                out = {"hit": False, "text": None, "resetAt": None}  # the run went on and ended well
    if hit := next((l for l in reversed(plain[-8:]) if rx.search(l)), None):
        out = {**out, "hit": True, "text": hit[:200]}
    if out["hit"] and not out["resetAt"]:
        out["resetAt"] = reset_time(out["text"], datetime.fromtimestamp(p.stat().st_mtime, timezone.utc))
    return out


# --- brief: the rules a worker needs, built from the role file and the protocol, the same bytes for every task of a role
# (a prompt cache matches only an identical beginning, so nothing here names a task, a date, or a path)
BRIEF_SECTIONS = {"developer": ("Standing rules", "Section: Roles and memory ownership", "Section: Git rules")}


def brief(role, tool):
    proto = (FLOW / "protocol.md").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    parts = ["# Worker brief\n\nYour rules, complete: your role, then the protocol sections it needs. Do not open `.agentflow/protocol.md` or the role file again. "
             "Project rules: `AGENTS.md` outside the AgentFlow block, `docs/engineering-rules.md` if it exists. Your task is in the Task File named in the prompt; read it completely, "
             "with its `Read first` and the related entries of `docs/state/known-issues.md`. Work to the end without asking: nobody reads your window. "
             "A question, a missing decision, access, or login goes into the Result (`Outcome: blocked`), and you stop.",
             (FLOW / "roles" / f"{role}.md").read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()]
    for name in BRIEF_SECTIONS.get(role, ("Standing rules", "Section: Roles and memory ownership")):
        parts.append(f"## {name.removeprefix('Section: ')}\n\n{section(proto, name).strip()}")
    own = user_file(".claude", "CLAUDE.md")
    if tool == "claude" and own.exists():  # the lean launch skips the human's settings; their standing instructions still hold
        parts.append(f"## The human's instructions for all projects\n\n{own.read_text(encoding='utf-8-sig').replace(chr(13), '').strip()}")
    return "\n\n".join(parts) + "\n"


def worker_prompt(t, need, brief_path=None):
    """The part of the prompt that differs per task; it comes after the brief."""
    out = [f"Read {brief_path} first: it holds all your rules." if brief_path else "Your rules are the Worker brief you already have.",
           f"Role: {t['role']}. Your Task File: {t['file']}. Fill its '## Result' at exactly this path."]
    if t["role"] == "tester":
        out.append(f"Evidence folder: {RUNTIME / (t['id'] + '.evidence')} (also in AGENTFLOW_EVIDENCE). Your checkout is deleted after the attempt: save reports and screenshots only there.")
    return "\n".join(out + [f"This task needs the skill {f}: read it and follow it." for f in need["skills"]])


def mcp_config(t, tool, out):
    """The MCP servers named in Needs:, for claude --mcp-config. It can hold the human's keys: the launcher keeps it outside the project and deletes it."""
    have = mcp_servers(tool)
    Path(out).write_text(json.dumps({"mcpServers": {n: have[n] for n in resolve_needs(t, tool)[0]["mcp"] if n in have}}), encoding="utf-8")


def orchestrator_context():
    """Tokens in the newest Claude Code session of the main folder at its last call: the Orchestrator's own context. None: not known."""
    d = user_file(".claude", "projects", re.sub(r"[^A-Za-z0-9]", "-", str(ROOT)))
    files = sorted(d.glob("*.jsonl"), key=lambda f: f.stat().st_mtime) if d.exists() else []
    if not files or datetime.now().timestamp() - files[-1].stat().st_mtime > 6 * 3600:
        return None
    with open(files[-1], "rb") as fh:
        fh.seek(max(0, files[-1].stat().st_size - 3_000_000))
        lines = fh.read().decode("utf-8", "replace").splitlines()
    for line in reversed(lines):
        if '"usage"' in line and '"assistant"' in line:
            try:
                u = json.loads(line)["message"]["usage"]
                return u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
            except (ValueError, KeyError, TypeError):
                continue
    return None


def write(out, obj):
    data = json.dumps(obj, indent=2)
    if out:
        Path(out).write_text(data, encoding="utf-8")
    else:
        print(data)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("task", "preflight", "endcheck", "verify", "result", "dryrun", "brief", "limit", "context", "mcp"):
        p = sub.add_parser(name)
        p.add_argument("id", **({"nargs": "?"} if name == "context" else {}))
        p.add_argument("--out")
        if name == "preflight":
            p.add_argument("--manual", action="store_true")
            p.add_argument("--live", default="")
        if name in ("task", "preflight", "brief", "limit", "mcp"):
            p.add_argument("--tool")
    sub.add_parser("stage").add_argument("n")
    sub.add_parser("spec")
    sub.add_parser("suite")
    a = ap.parse_args()
    try:
        if a.cmd == "task":
            t = parse(a.id)
            t["baseline"] = baseline(t)
            t["launch"] = resolve_model(t, a.tool)[0]  # problems are refused by preflight before any launch
            t["launch"]["needs"] = need = resolve_needs(t, a.tool)[0]
            t["workerPrompt"] = worker_prompt(t, need)
            row = ledger_rows().get(a.id, {})
            t["ledgerStatus"], t["title"], t["mainBranch"] = row.get("Status", ""), row.get("Title", ""), main_branch()
            write(a.out, t)
        elif a.cmd == "preflight":
            t, bad = preflight(a.id, a.manual, {x for x in a.live.split(",") if x}, a.tool)
            write(a.out, {"ok": not bad, "problems": bad, "task": t})
            return 0 if not bad else 1
        elif a.cmd == "endcheck":
            write(a.out, {"violations": endcheck(a.id)})
        elif a.cmd == "result":
            write(a.out, result_state(a.id))
        elif a.cmd == "dryrun":
            write(a.out, {"problems": dryrun(a.id)})
        elif a.cmd == "limit":
            write(a.out, limit(a.id, a.tool))
        elif a.cmd == "context":
            n, top = orchestrator_context(), models_table()["contextCeiling"]
            write(a.out, {"tokens": n, "over": bool(n and n > top), "ceiling": top})
        elif a.cmd == "mcp":
            mcp_config(parse(a.id), a.tool, a.out)
        elif a.cmd == "brief":
            text = brief(a.id, a.tool)
            Path(a.out).write_text(text, encoding="utf-8", newline="\n") if a.out else print(text)
        elif a.cmd == "suite":
            return 0 if suite() else 1
        elif a.cmd == "verify":
            return 0 if verify(a.id) else 1
        elif a.cmd == "stage":
            return 0 if stage(a.n) else 1
        elif a.cmd == "spec":
            return 0 if spec_lint() else 1
    except TaskError as e:
        print(f"gate: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
