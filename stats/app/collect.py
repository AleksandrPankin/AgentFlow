"""AI statistics: read the session files of Claude Code and Codex and the .runtime of AgentFlow projects, update store/, build dashboard.html.

  python app/collect.py                        read what changed since the last pass, rebuild the page
  python app/collect.py --project D:\\my\\repo   the same, and register an AgentFlow project (the launcher does this after every attempt)
  python app/collect.py --full                 read every session again

Agents write nothing here: this program is the only writer, and one runs at a time. A second start leaves a mark and ends;
the running one repeats its pass. Stored: numbers, dates, model, project, and task names; no prompts, answers, or task texts. Stdlib only.
"""
import argparse, collections, datetime as dt, glob, hashlib, json, os, platform, re, statistics, tempfile, time
from concurrent.futures import ProcessPoolExecutor
try:
    from compression import zstd            # Python 3.14+; Codex packs older sessions to .jsonl.zst
except ImportError:
    try:
        import zstandard as zstd
    except ImportError:
        zstd = None
try:
    import msvcrt
except ImportError:
    import fcntl

APP = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(APP)
STORE = os.path.join(OUT, "store")
HOME = os.path.expanduser("~")
TMP = tempfile.gettempdir()
STATE = os.path.join(TMP, "ai_statistics.state.json")   # what the last pass read; safe to lose
PC = platform.node()
PROJECTS = os.path.join(STORE, f"projects.{PC}.json")
PRICES = json.load(open(os.path.join(APP, "prices.json"), encoding="utf-8"))
TASK = re.compile(r"\bT-(\d{3,})\b")
TYPES = ("inp", "cw5", "cw1h", "cr", "out")             # new input, cache write 5 min / 1 h, cache read, output
W = dict(inp=1, cw5=1.25, cw1h=2, cr=.1, out=5)         # weighted tokens when the model has no price


def price(model, long=False):
    m = re.sub(r"-\d{8}$", "", model or "")
    return PRICES["long"][m][1] if long and m in PRICES["long"] else PRICES["models"].get(m)


def limit_of(model):                                    # prompts above this size are priced higher
    return PRICES["long"].get(re.sub(r"-\d{8}$", "", model or ""), [float("inf")])[0]


def tokens(r):
    """weighted tokens: one token of new input of the same model = 1"""
    p = price(r["model"])
    return sum(r[k] * (p[i] / p[0] if p else W[k]) for i, k in enumerate(TYPES))


def dollars(r):
    p = price(r["model"], r.get("long"))
    return sum(r[k] * p[i] for i, k in enumerate(TYPES)) / 1e6 if p else 0


UNITS = {"tok": tokens, "usd": dollars}


def local(ts):
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()


# --- projects
def projects():
    try:
        return json.load(open(PROJECTS, encoding="utf-8"))
    except FileNotFoundError:
        return {}


def register(roots):
    reg = projects()
    known = {os.path.normcase(r) for r in reg.values()}
    for r in map(os.path.abspath, roots):
        if os.path.normcase(r) in known or not os.path.isdir(os.path.join(r, "docs", "tasks")):
            continue
        name = os.path.basename(r)
        reg[name if name not in reg else f"{os.path.basename(os.path.dirname(r))}/{name}"] = r
        known.add(os.path.normcase(r))
        write(PROJECTS, json.dumps(reg, ensure_ascii=False, indent=2) + "\n")


def place(cwd, reg):
    """cwd -> (project, own task or None). A worker runs in <repo>-t-NNN-slug or <repo>-t-NNN-slug.t-MMM (its checkout)"""
    c = os.path.normcase(cwd or "").replace("/", "\\")
    for k, r in reg.items():
        m = re.search(r"(?:^|\\)" + re.escape(os.path.basename(os.path.normcase(r))) + r"-t-(\d+)(?:-[^\\]*?)?(?:\.t-(\d+))?(?:\\|$)", c)
        if m:
            return k, "T-" + (m[2] or m[1]).zfill(3)
    for k, r in reg.items():
        r = os.path.normcase(r).replace("/", "\\")
        if c == r or c.startswith(r + "\\"):
            return k, None
    if "scratch-workspaces" in c or "\\temp\\" in c:
        return "черновики", None
    p = [x for x in (cwd or "").replace("/", "\\").split("\\") if x]
    low = [x.lower() for x in p]
    if "ai" in low[:-1]:
        i = low.index("ai") + 1
        return (p[i + 1] if p[i] in ("TelegramBot", "01_Templates", "05_App_Projects") and len(p) > i + 1 else p[i]), None
    return (p[-1] if p else "неизвестно"), None


# --- sessions
def claude(f, reg):
    calls, cwd = {}, None
    for l in open(f, encoding="utf-8", errors="replace"):
        if '"usage"' not in l and '"cwd"' not in l:
            continue
        try:
            o = json.loads(l)
        except ValueError:
            continue
        cwd = cwd or o.get("cwd")
        m = o.get("message")
        if o.get("type") != "assistant" or not isinstance(m, dict) or not m.get("usage") or str(m.get("model")).startswith("<"):
            continue
        u, names = m["usage"], set()
        for c in m.get("content") or []:
            if isinstance(c, dict) and c.get("type") in ("text", "tool_use"):
                names |= set(TASK.findall(c.get("text") or json.dumps(c.get("input"), ensure_ascii=False)))
        h = (u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
        new = dict(inp=u.get("input_tokens") or 0, cw5=max(0, (u.get("cache_creation_input_tokens") or 0) - h), cw1h=h,
                   cr=u.get("cache_read_input_tokens") or 0, out=u.get("output_tokens") or 0)
        r = calls.setdefault(m.get("id"), dict(ts=o["timestamp"], model=m["model"], tok=new, names=set()))
        for k, v in new.items():            # one message is written on several lines with the same id
            r["tok"][k] = max(r["tok"][k], v)
        r["names"] |= names
    return rows("claude", os.path.basename(f)[:-6], cwd, calls.values(), reg)


def codex(f, reg):
    cwd, model, prev, calls = None, None, None, []
    for l in (zstd.open if f.endswith(".zst") else open)(f, "rt", encoding="utf-8", errors="replace"):
        if not any(k in l for k in ('"token_count"', '"turn_context"', '"session_meta"')):
            continue
        try:
            o = json.loads(l)
        except ValueError:
            continue
        p = o.get("payload") or {}
        if o.get("type") == "session_meta":
            cwd = cwd or p.get("cwd")
        if o.get("type") == "turn_context":
            model = p.get("model") or model
        t = (p.get("info") or {}).get("total_token_usage") if p.get("type") == "token_count" else None
        if not t or t == prev:
            continue
        q = prev or {}
        i, c, w, out = (max(0, t.get(k, 0) - q.get(k, 0)) for k in ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens"))
        prev = t
        calls.append(dict(ts=o["timestamp"], model=model or "codex", names=set(), tok=dict(inp=max(0, i - c - w), cw5=w, cw1h=0, cr=c, out=out)))
    return rows("codex", os.path.basename(f).split(".jsonl")[0][-36:], cwd, calls, reg)


def rows(tool, sid, cwd, calls, reg):
    """calls -> rows: session x day x model x named tasks (x long prompt)"""
    project, own = place(cwd, reg)
    agg, first = {}, None
    for c in sorted(calls, key=lambda x: x["ts"]):
        t = c["tok"]
        ctx = t["inp"] + t["cw5"] + t["cw1h"] + t["cr"]
        first = first or dict(ts=c["ts"], ctx=ctx)
        k = (local(c["ts"]).strftime("%Y-%m-%d"), c["model"], "" if own else ",".join(sorted("T-" + n for n in c["names"])))
        a = agg.setdefault(k + (("long",) if ctx > limit_of(c["model"]) else ()), dict(calls=0, **dict.fromkeys(TYPES, 0)))
        a["calls"] += 1
        for x in TYPES:
            a[x] += t[x]
    return [dict(key="|".join((tool, sid) + k), tool=tool, session=sid, project=project, task=own, day=k[0], model=k[1],
                 names=k[2].split(",") if k[2] else [], start=first["ts"], startCtx=first["ctx"], pc=PC,
                 **({"long": True} if len(k) > 3 else {}), **a) for k, a in agg.items()]


def read_one(job):
    f, reg = job
    try:
        return f, (codex if os.path.basename(f).startswith("rollout-") else claude)(f, reg)
    except FileNotFoundError:               # deleted by its tool while we were reading the list
        return f, []


# --- store
def replace(tmp, dst):
    for i in range(60):                     # OneDrive, an editor, or a reader may hold the file for a moment
        try:
            return os.replace(tmp, dst)
        except PermissionError:
            time.sleep(.05)
    raise PermissionError(dst)


def write(dst, text):
    tmp = f"{dst}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    replace(tmp, dst)


def load(kind, pc="*"):
    out = {}
    for f in glob.glob(os.path.join(STORE, f"{kind}-*.{pc}.jsonl")):
        out.update((r["key"], r) for r in map(json.loads, open(f, encoding="utf-8")))
    return out


def save(kind, old, new, month):
    """one file per month and computer; only files that changed are written"""
    by, was = collections.defaultdict(dict), collections.defaultdict(dict)
    for src, dst in ((new, by), (old, was)):
        for k, r in src.items():
            dst[month(r)][k] = r
    for m in by.keys() | was.keys():
        if by[m] != was[m]:
            write(os.path.join(STORE, f"{kind}-{m}.{PC}.jsonl"), "".join(json.dumps(by[m][k], ensure_ascii=False) + "\n" for k in sorted(by[m])))


def update_usage(fresh):
    """A session read again replaces its rows; a session whose file is gone, or has become shorter, keeps them"""
    old = load("usage", PC)
    size = lambda rs: sum(r["calls"] for r in rs)
    had, got = collections.defaultdict(list), collections.defaultdict(list)
    for src, dst in ((old.values(), had), (fresh, got)):
        for r in src:
            dst[r["tool"], r["session"]].append(r)
    new = dict(old)
    for s, rs in got.items():
        if size(rs) < size(had[s]):
            continue
        for r in had[s]:
            new.pop(r["key"], None)
        new.update((r["key"], r) for r in rs)
    save("usage", old, new, lambda r: r["day"][:7])
    return {**load("usage"), **new}


# --- AgentFlow projects
def ledger(root):
    led = {}
    path = os.path.join(root, "docs", "tasks", "tasks.md")
    if not os.path.exists(path):
        return led
    for l in open(path, encoding="utf-8", errors="replace"):
        c = [x.strip() for x in l.split("|")]
        if len(c) > 9 and re.fullmatch(r"T-\d+", c[1]):
            led[c[1]] = dict(title=c[2], role=c[4], status=c[6], notes=c[9], attempts=[], link=None, kind=None, risk=None)
    for t, r in led.items():
        m = re.search(r"->\s*(T-\d+)", r["notes"])
        r["link"] = m[1] if m and r["status"] == "rejected" else None
        for f in glob.glob(os.path.join(root, "docs", "tasks", t + "-*.md")):
            head = open(f, encoding="utf-8", errors="replace").read(4000)
            get = lambda n: (re.search(rf"^{n}:[ \t]*([\w-]+)", head, re.M) or [None, None])[1]
            r["link"], r["kind"], r["risk"] = r["link"] or get("Verifies"), get("Kind"), get("Risk")
        f = os.path.join(root, "docs", "tasks", ".runtime", t + ".json")
        if os.path.exists(f):
            try:
                o = json.load(open(f, encoding="utf-8-sig"))
            except ValueError:              # being written right now: the next pass reads it
                continue
            r["attempts"] = o if isinstance(o, list) else o.get("attempts", [])
    return led


def update_attempts(led, use):
    """attempts of every registered project, each with its session and the model that ran"""
    ran, own = collections.defaultdict(collections.Counter), collections.defaultdict(dict)
    for r in use:
        ran[r["session"]][r["model"]] += r["out"] + 1
        if r["task"]:
            own[r["project"], r["task"], r["tool"]][r["session"]] = local(r["start"]).timestamp()
    old = load("attempts", PC)
    new = dict(old)
    for p, tasks in led.items():
        for t, r in tasks.items():
            free = {k: dict(v) for k, v in own.items() if k[:2] == (p, t)}
            for i, a in enumerate(r["attempts"], 1):
                if not a.get("startedAt"):
                    continue
                sid, mine = a.get("session"), free.get((p, t, a.get("tool")), {})
                if sid not in ran and mine:  # before 3.0.1: the session of this task that began with the attempt
                    x = local(a["startedAt"]).timestamp()
                    y = local(a["finishedAt"]).timestamp() if a.get("finishedAt") else x + 180
                    near = min(mine, key=lambda s: abs(mine[s] - x))
                    sid = near if x - 90 <= mine[near] <= y + 90 else None
                mine.pop(sid, None)
                last = i == len(r["attempts"])
                cause = a.get("cause") or ("limit" if a.get("limitHit") else None) or \
                    (last and r["status"] == "rejected" and (re.search(r"\bcause=([\w-]+)", r["notes"]) or [None, None])[1]) or None
                k = f"{p}|{t}|{a.get('n', i)}"
                new[k] = dict(key=k, project=p, task=t, n=a.get("n", i), role=a.get("role") or r["role"], kind=a.get("kind") or r["kind"], risk=r["risk"],
                              tool=a.get("tool"), model=a.get("model"), tier=a.get("tier"), effort=a.get("effort"),
                              ran=ran[sid].most_common(1)[0][0] if sid in ran else None, session=sid, start=a["startedAt"], end=a.get("finishedAt"),
                              status=a.get("status"), limit=bool(a.get("limitHit")), cause=cause, manual=bool(a.get("manual")),
                              decision=r["status"], last=last)
    save("attempts", old, new, lambda r: r["start"][:7])
    return new


# --- cost of tasks
def attribute(use, led, eq):
    """exact: own session; named: a call that names tasks, split equally; shared: the rest, by the day's exact+named spend"""
    cost = collections.defaultdict(lambda: [0, 0, 0])
    days = collections.defaultdict(lambda: collections.defaultdict(float))
    parts, pool = [], collections.Counter()
    for r in use:
        e, p, known = eq(r), r["project"], led.get(r["project"], {})
        names = [r["task"]] if r["task"] else [n for n in r["names"] if n in known]
        kind = 0 if r["task"] else 1 if names else 2 if known else 4
        for t in names:
            cost[p, t][kind] += e / len(names)
            days[p, r["day"]][t] += e / len(names)
        if kind == 2:
            pool[p, r["day"]] += e
        parts.append((r, kind, e))
    left = collections.Counter()
    for (p, d), e in pool.items():
        s = sum(days[p, d].values())
        for t, v in days[p, d].items():
            cost[p, t][2] += e * v / s if s else 0
        if not s:
            left[p, d] += e
    out = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for r, kind, e in parts:
        out[r["day"], r["project"], r["tool"], r["model"]][kind] += e
    for (p, d), e in left.items():          # a day with no task at all: its shared part cannot be attributed
        ks = [k for k in out if k[0] == d and k[1] == p]
        s = sum(out[k][2] for k in ks)
        for k in ks:
            m = out[k][2] * e / s if s else 0
            out[k][2] -= m
            out[k][3] += m
    return cost, out


def build(use, led, att):
    use = [r for r in use.values()]
    since = min((r["day"] for r in use if r["tool"] == "claude" and r["pc"] == PC), default="2000-01-01")
    since = max(since, (dt.date.today() - dt.timedelta(days=60)).isoformat())
    use = [r for r in use if r["day"] >= since]
    data = dict(built=dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"), since=since, pc=PC, prices={k: PRICES[k] for k in ("checked", "sources")}, units={})
    per = collections.defaultdict(lambda: dict(tok=0, usd=0, ctx=0))
    for r in use:
        for u, eq in UNITS.items():
            per[r["session"]][u] += eq(r)
        per[r["session"]]["ctx"] = r["startCtx"]
    by = collections.defaultdict(list)
    for a in sorted(att.values(), key=lambda a: a["n"]):
        by[a["project"], a["task"]].append(a)
    name = lambda a: a["ran"] or a["model"] or a["tool"] or "?"
    data["tasks"] = tasks = [dict(p=p, id=t, title=r["title"], role=r["role"], status=r["status"], link=r["link"], kind=r["kind"],
                                  att=[[name(a), a["status"], a["limit"], a["role"], a["cause"]] for a in by[p, t]],
                                  start=by[p, t][0]["start"][:10] if by[p, t] else "", blind=0) for p in led for t, r in led[p].items()]
    for u, eq in UNITS.items():
        cost, days = attribute(use, led, eq)
        dig = 0 if u == "tok" else 4
        med = collections.defaultdict(lambda: ([], []))
        for a in att.values():
            if a["session"] in per:
                med[name(a), a["role"]][0].append(per[a["session"]][u])
                med[name(a), a["role"]][1].append(per[a["session"]]["ctx"])
        d = data["units"][u] = dict(
            days=[[*k, *(round(x, dig) for x in v)] for k, v in sorted(days.items())],
            tasks=[[round(x, dig) for x in cost[t["p"], t["id"]]] for t in tasks],
            med=[[*k, len(a), round(statistics.median(a), dig), round(statistics.median(b))] for k, (a, b) in med.items()])
        d["check"] = [round(sum(map(eq, use)), 2), round(sum(sum(x[4:]) for x in d["days"]), 2)]
    # coverage: a finished launch of 30 s or more must have a session with tokens
    cover, at = collections.defaultdict(lambda: [0, 0]), {(t["p"], t["id"]): t for t in tasks}
    for a in att.values():
        if a["tool"] not in ("claude", "codex") or a["manual"] or not a["end"] or local(a["start"]).strftime("%Y-%m-%d") <= since:
            continue
        if (local(a["end"]) - local(a["start"])).total_seconds() < 30:
            continue
        ok = a["session"] in per
        cover[a["project"]][0 if ok else 1] += 1
        if not ok and (a["project"], a["task"]) in at:
            at[a["project"], a["task"]]["blind"] += 1
    data.update(cover=cover, sessions=len({r["session"] for r in use}), causes=collections.Counter(a["cause"] for a in att.values() if a["cause"]),
                noPrice=dict(collections.Counter(r["model"] for r in use if not price(r["model"]))))
    return data


def files():
    c = glob.glob(os.path.join(HOME, ".claude", "projects", "**", "*.jsonl"), recursive=True)
    x = glob.glob(os.path.join(HOME, ".codex", "sessions", "**", "rollout-*.jsonl*"), recursive=True) + \
        glob.glob(os.path.join(HOME, ".codex", "archived_sessions", "rollout-*.jsonl*"))
    out = {}
    for f in c + [f for f in x if zstd or not f.endswith(".zst")]:
        try:
            s = os.stat(f)
            out[f] = [s.st_mtime_ns, s.st_size]
        except FileNotFoundError:
            pass
    return out, 0 if zstd else sum(f.endswith(".zst") for f in x)


def one_pass(full):
    t0, reg = time.time(), projects()
    basis = hashlib.sha256((open(__file__, encoding="utf-8").read() + json.dumps([PRICES, reg])).encode()).hexdigest()
    try:
        st = json.load(open(STATE, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        st = {}
    now, packed = files()
    seen = {} if full or st.get("basis") != basis or not glob.glob(os.path.join(STORE, f"usage-*.{PC}.jsonl")) else st["files"]
    todo = sorted((f for f in now if seen.get(f) != now[f]), key=lambda f: -now[f][1])
    if len(todo) < 12:
        got = [read_one((f, reg)) for f in todo]
    else:
        with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as ex:
            got = list(ex.map(read_one, [(f, reg) for f in todo], chunksize=4))
    use = update_usage([r for _, rs in got for r in rs])
    led = {p: ledger(r) for p, r in reg.items()}
    data = build(use, led, update_attempts(led, use.values()))
    html = open(os.path.join(APP, "template.html"), encoding="utf-8").read()
    write(os.path.join(OUT, "dashboard.html"), html.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    write(os.path.join(OUT, "version.js"), f'window.onVersion&&onVersion("{data["built"]}")')
    write(STATE, json.dumps(dict(basis=basis, files=now)))
    c = data["units"]
    print(f"read {len(todo)} of {len(now)} session files, {len(use)} rows, {len(data['tasks'])} tasks; "
          f"{c['tok']['check'][0]:,.0f} weighted tokens, ${c['usd']['check'][0]:,.0f} at list prices; {time.time() - t0:.1f} s"
          + (f"; {packed} packed Codex sessions skipped: Python 3.14 or the zstandard package reads them" if packed else ""))


# --- one collector at a time
def marks():
    return glob.glob(os.path.join(TMP, "ai_statistics.again.*"))


def take():
    """marks left by starts, this one included -> project folders, or None when there is no mark"""
    got = None
    for f in marks():
        try:
            root = open(f, encoding="utf-8").read().strip()
            os.remove(f)
        except (FileNotFoundError, PermissionError):
            continue
        got = (got or []) + [root] if root else got or []
    return got


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project")
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    os.makedirs(STORE, exist_ok=True)
    with open(os.path.join(TMP, f"ai_statistics.again.{os.getpid()}"), "w", encoding="utf-8") as f:
        f.write(a.project or "")
    while marks():
        with open(os.path.join(TMP, "ai_statistics.lock"), "a+") as lock:   # the system frees it even if this process dies
            try:
                if os.name == "nt":
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                print("another collection is running: it repeats its pass for this start")
                return
            while (roots := take()) is not None:
                register(roots)
                one_pass(a.full)


if __name__ == "__main__":
    main()
