"""Owner requests (docs/tasks/owner-requests.md): the register and the rules of a request's life. Protocol: Owner requests.

Run through ledger.py:
  python .agentflow/tools/ledger.py request add --title "Excel export" --quote "<the owner's words>" [--kind wish|problem|question]
  python .agentflow/tools/ledger.py request ready REQ-003 --done "<what was done>" --check "<how the owner checks it>" [--no-tasks "<why>"] [--broke "T-012 | REQ-002 | none - <why>"]
  python .agentflow/tools/ledger.py request feedback REQ-003 --quote "<words>" [--good "..."] [--add "..."] [--remove "..."]
  python .agentflow/tools/ledger.py request feedback REQ-003              # the owner wrote it into the file
  python .agentflow/tools/ledger.py request reopen REQ-003 --reason "<defect the agents found themselves>"
  python .agentflow/tools/ledger.py request withdraw REQ-003 --quote "<words>" | --same-as REQ-005
  python .agentflow/tools/ledger.py request show [REQ-003]
Long or multi-line words: put them into a UTF-8 text file and give --file <path> instead of --quote.
"""
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

KINDS = {"wish": "пожелание", "problem": "проблема", "question": "вопрос"}
ORDER = {"ready": 0, "open": 1, "confirmed": 2, "withdrawn": 2}  # Status: what waits for the owner is on top
FINAL = {"done", "rejected", "cancelled"}  # task states
REQ = r"REQ-\d{3,}"
FEEDBACK = {"good": "Понравилось", "add": "Добавить", "remove": "Убрать"}
ASK = re.compile(r"(?m)^[*_ ]*Твой отзыв[*_ ]*:[*_ ]*")  # above the lines the owner may fill in; there only while the request is ready
NAMES = ("Получен", "Слова владельца", "Дополнено", "Нужно добавить", "Нужно убрать", "Сохранить", "Готов", "Сделано", "Как проверить",
         "Без задач", "Сломалось", "Возвращён в работу", "Отзыв", *FEEDBACK.values(), "Снят")  # this program writes them at the start of a line, the owner's text always indented
FIELD = re.compile(rf"^- \*\*({'|'.join(NAMES)}):\*\*[ \t]*(.*)$")
ANSWER = re.compile(rf"(?i)^(?:[-*+][ \t]+)?[*_]*({'|'.join(FEEDBACK.values())})[*_]*[ \t]*:[*_]*[ \t]*(.*)$")  # as a person may type it
FINE = r"(?:отлично|хорошо|нормально|устраивает|ок|супер)"
NO = rf"(?:ничего|нечего|нет|не нужно|не надо|вс[её] {FINE})"
POLITE = rf"(?:пока|больше|вроде|добавлять|добавить|убирать|убрать|лишнего|менять|спасибо|{FINE})"


def path_of(root):
    return Path(root) / "docs" / "tasks" / "owner-requests.md"


def text_of(p, errors="strict"):
    try:
        return Path(p).read_text(encoding="utf-8-sig", errors=errors)
    except OSError as e:
        sys.exit(f"{p}: {e.strerror}")
    except UnicodeDecodeError:
        sys.exit(f"{p} is not UTF-8: save it as UTF-8 and repeat")


def nothing(s):  # "нечего добавить", "нет, спасибо", "-"; "нет кнопки" is a wish
    s = " ".join(re.sub(r"[^\w]+", " ", s.lower()).split())
    return not s or bool(re.fullmatch(rf"(?:{POLITE} )*{NO}(?: (?:{NO}|{POLITE}))*", s))


def points(text):  # "- a\n- b", "a\nb", "a" -> [a, b]; "-5%" and "1.5 см" stay as they are
    return [p for l in text.split("\n") if (p := re.sub(r"^[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+)?", "", l).strip())]


def fields(body):
    """"- **Name:** value" and the lines under it -> {name: text}"""
    out, name = {}, None
    for l in ASK.split(body)[0].split("\n"):
        if m := FIELD.match(l):
            name = m[1]
            out[name] = (out.get(name, "") + "\n" + m[2]).strip("\n")  # a round may be added to twice
        elif name and l.strip():
            out[name] = (out[name] + "\n" + (l[2:] if l.startswith("  ") else l).rstrip()).strip("\n")
    return out


def answer(raw):
    """The owner's lines in the file -> ({good, add, remove: text}, text outside the three lines, all of it verbatim or "")"""
    said, loose, name = {k: "" for k in FEEDBACK}, [], None
    block = raw[list(ASK.finditer(raw))[-1].end():].strip("\n")
    for l in block.split("\n"):
        if m := ANSWER.match(l):
            name = next(k for k, v in FEEDBACK.items() if v.lower() == m[1].lower())
            said[name] += "\n" + m[2]
        elif l.startswith("#") or not name:  # a heading of the owner's own ends the three lines
            name = None
            loose += [l] if l.strip() else []
        else:
            said[name] += "\n" + l
    return said, "\n".join(loose), block if loose or any(v.strip() for v in said.values()) else ""


def parse(text):
    """-> head text, [{id, title, status, kind, rounds: [{n, <field>: text}], wrote, broken, raw}]; the raw text of every request is kept as it is"""
    parts = re.split(rf"(?m)^(?=## {REQ}\b)", text.replace("\r\n", "\n"))
    out = []
    for raw in parts[1:]:
        m = re.match(rf"## ({REQ})[ \t]*[·:—-]*[ \t]*(.*)", raw)
        get = lambda n: (re.search(rf"(?m)^{n}:[ \t]*(\S+)", raw) or [None, ""])[1]
        rounds = [{"n": int(n), **fields(body)} for n, body in re.findall(r"(?ms)^### Круг (\d+)[ \t]*\n(.*?)(?=^### Круг |\Z)", raw)]
        r = {"id": m[1], "title": m[2].strip(), "status": get("Status"), "kind": get("Вид"), "rounds": rounds, "raw": raw.rstrip() + "\n"}
        r["broken"] = "no 'Status: open | ready | confirmed | withdrawn'" if r["status"] not in ORDER else "no heading '### Круг 1'" if not rounds else \
            "no line 'Твой отзыв:' above the three feedback lines" if r["status"] == "ready" and not ASK.search(raw) else ""
        r["wrote"] = r["status"] == "ready" and not r["broken"] and bool(answer(raw)[2])
        out.append(r)
    return parts[0].rstrip() + "\n", out


def read(root, errors="strict"):
    p = path_of(root)
    return parse(text_of(p, errors))[1] if p.exists() else []


def stray(r):
    """Lines that neither this program nor the three feedback lines explain: the owner wrote somewhere else in the file."""
    text = r["raw"] if r["status"] != "ready" or r["broken"] else r["raw"][:list(ASK.finditer(r["raw"]))[-1].start()]
    return [l.strip() for l in text.split("\n")[1:] if l.strip() and l[0] not in " \t" and not FIELD.match(l) and not re.match(r"Status:|Вид:|### Круг \d+[ \t]*$", l)]


def stamp(at=None):
    try:
        return (datetime.fromisoformat(at) if at else datetime.now()).astimezone().isoformat(sep=" ", timespec="minutes")
    except ValueError:
        sys.exit(f"--at '{at}': expected 2026-12-27 10:15")


def quoted(words):  # verbatim, with its empty lines and indents
    return "".join(f"  > {l}".rstrip() + "\n" for l in words.replace("\r\n", "\n").strip("\n").split("\n"))


def listed(name, items):
    return f"- **{name}:**" + (f" {items[0]}\n" if len(items) == 1 else "\n" + "".join(f"  - {i}\n" for i in items))


def one_line(s):
    return " ".join(s.split())


def set_status(r, value):
    r["status"], r["raw"] = value, re.sub(r"(?m)^Status:.*$", f"Status: {value}", r["raw"], count=1).rstrip() + "\n"


def cut_answer(r):  # the feedback lines leave the file only after what the owner wrote there is recorded
    r["raw"] = r["raw"][:list(ASK.finditer(r["raw"]))[-1].start()].rstrip() + "\n"


def origins(value):  # "REQ-003.2, REQ-005.1" -> [("REQ-003", 2), ("REQ-005", 1)]; "none - found in T-004 of REQ-003" -> []
    return [] if (value or "").startswith("none") else [(i, int(n or 1)) for i, n in re.findall(rf"({REQ})(?:\.(\d+))?", value or "")]


def tasks_of(rid, rows, cols):  # [(task ID, status, round)]
    return [(r[0], r[cols.index("Status")], n) for r in rows for i, n in origins(r[cols.index("Origin")]) if i == rid]


def words_of(a):
    words = text_of(a.file) if getattr(a, "file", None) else a.quote or ""
    return words.strip("\r\n") if words.strip() else ""


def origin_for(tid, a, root, rows, cols, state):
    """The Origin cell of a task: "REQ-003.2" (request.round), several with commas, or "none - <reason>". Exits with the refusal."""
    if re.match(r"none\b", a.origin):
        why = re.sub(r"^none[ \t:—–-]*", "", a.origin).strip()
        return f"none - {why}" if why else sys.exit("--origin \"none - <why this work has no owner request>\"")
    if re.sub(rf"{REQ}(\.\d+)?|[,\s]", "", a.origin):
        sys.exit(f"--origin '{a.origin}': expected REQ-003, several with commas, or \"none - <reason>\"")
    by, out = {r["id"]: r for r in read(root)}, []
    role = a.role or next((r[cols.index("Role")] for r in rows if r[0] == tid), "")
    replaces = any(re.search(rf"->\s*{tid}\b", r[cols.index("Notes")]) for r in rows)
    for rid, n in re.findall(rf"({REQ})(?:\.(\d+))?", a.origin):
        r = by.get(rid) or sys.exit(f"{rid} is not in docs/tasks/owner-requests.md; the owner's words first: ledger.py request add")
        if r["broken"]:
            sys.exit(f"{rid} in docs/tasks/owner-requests.md is damaged: {r['broken']}")
        # a check or a deploy of what was delivered is fine; a change of it is not what the owner is judging, or already judged
        fine = r["status"] == "open" or role in ("tester", "deployer") and r["status"] != "withdrawn" or replaces and r["status"] == "confirmed"
        if state not in FINAL and not fine:
            sys.exit(f"{rid} is {r['status']}: " + ("record the owner's feedback (request feedback); for a defect the agents found themselves: request reopen --reason"
                                                    if r["status"] == "ready" else "a new wish is a new request"))
        if int(n or 1) > len(r["rounds"]):
            sys.exit(f"{rid} has {len(r['rounds'])} round(s), not {n}")
        out.append(f"{rid}.{int(n) if n else len(r['rounds'])}")
    return ", ".join(dict.fromkeys(out))


def broke_in(value, rid, rows, by):
    """What an accepted task or request of the past got wrong, for a request of the kind "problem": the statistics count defects found after acceptance"""
    if re.match(r"none\b", value):
        why = re.sub(r"^none[ \t:—–-]*", "", value).strip()
        return f"none - {why}" if why else sys.exit("--broke \"none - <why nothing that was accepted is the cause>\"")
    ids = re.findall(rf"T-\d+|{REQ}", value)
    if not ids or re.sub(rf"T-\d+|{REQ}|[,\s]", "", value):
        sys.exit(f"--broke '{value}': expected T-012 or REQ-002, several with commas, or \"none - <why>\"")
    if bad := [i for i in ids if i == rid or i not in by and i not in {r[0] for r in rows}]:
        sys.exit(f"--broke: {', '.join(bad)} is not a task or another request of this project")
    return ", ".join(dict.fromkeys(ids))


def cost_lines(root, rid):
    """What the machine-wide statistics know about the request (AGENTFLOW_STATS, stats/README.md)."""
    out = []
    for f in Path(os.environ.get("AGENTFLOW_STATS") or root / "nowhere").glob("store/requests.*.jsonl"):
        for r in map(json.loads, f.read_text(encoding="utf-8").splitlines()):
            if Path(r["root"]) == Path(root) and r["id"] == rid:
                out.append(f"cost, round {r['round']}: exactly at least {r['tok'][0]:,.0f}, with distribution {sum(r['tok']):,.0f} weighted tokens (${sum(r['usd']):,.2f} at list prices)")
    return out


def show(rid, root, reqs, rows, cols):
    out = []
    for r in reqs:
        if rid not in (None, r["id"]):
            continue
        mine = tasks_of(r["id"], rows, cols)
        line = [r["id"], r["status"], f"round {len(r['rounds'])}", r["title"], ", ".join(f"{t} {s} (r{n})" for t, s, n in mine) or "no tasks"]
        line += [f"DAMAGED: {r['broken']}; fix the line by hand"] if r["broken"] else []
        line += [f"the owner wrote into the file: ledger.py request feedback {r['id']}"] if r["wrote"] else []
        line += [f"text of the owner outside the form, read it: {'; '.join(s)}"] if (s := stray(r)) else []
        out.append(" | ".join(line))
        if rid:
            out += cost_lines(root, rid) + ["", r["raw"].rstrip()]
    return "\n".join(out) or ("no owner requests" if rid is None else sys.exit(f"{rid} not in owner-requests.md"))


def feedback(r, a):
    """Record what the owner said and move the request: to the next round, or to confirmed. Returns the line to print."""
    rid, cur, words = r["id"], r["rounds"][-1], words_of(a)
    said = {k: [one_line(x) for x in getattr(a, k) or [] if x.strip()] for k in FEEDBACK}
    if r["status"] == "open":  # nothing is ready yet: the words belong to the round that is running
        if not words:
            sys.exit(f"{rid} is still open: --quote the words that add to it")
        r["raw"] = r["raw"].rstrip() + f"\n- **Дополнено:** {stamp()}\n{quoted(words)}" + "".join(listed(f"Нужно {FEEDBACK[k].lower()}", said[k]) for k in ("add", "remove") if said[k])
        return f"{rid} is still open: the words joined round {cur['n']}; check its open Task Files against them"

    written, loose, verbatim = answer(r["raw"])  # joined with what they said in chat, never dropped
    sort = "sort it with --quote \"<their words>\" and --good, --add, --remove; accepted as a whole: --good \"всё\""
    if not words:
        if any(said.values()):
            sys.exit("--quote (or --file): the owner's words, verbatim; --good, --add, --remove sort them")
        if not verbatim:
            sys.exit(f"{rid}: the owner has not written feedback into the file; from chat: --quote \"<words>\" with --good, --add, --remove")
        if loose:
            sys.exit(f"{rid}: the owner wrote outside the three lines; {sort}. Their text: {one_line(loose)}")
    points_in = {k: points(v) for k, v in written.items()}
    said = {k: [x for x in said[k] + points_in[k] if not nothing(x)] for k in FEEDBACK}
    changes = said["add"] or said["remove"]
    # silence is not consent: a request ends when the owner said that there is nothing to add and to remove, or in words that were sorted so
    if not changes and not (said["good"] if words else points_in["add"] and points_in["remove"]):
        sys.exit(f"{rid}: these words do not say that there is nothing to add or remove. Ask the owner, or {sort}")
    cut_answer(r)
    r["raw"] += f"- **Отзыв:** {stamp()}, {'chat' if words else 'file'}\n" + (quoted(words) if words else "") + (quoted(verbatim) if verbatim else "")
    r["raw"] += "".join(listed(n, said[k]) for k, n in FEEDBACK.items() if said[k])
    if not changes:
        set_status(r, "confirmed")
        return f"{rid} confirmed: nothing to add or remove"
    n, keep = cur["n"] + 1, points(cur.get("Сохранить", "")) + said["good"]
    set_status(r, "open")
    r["raw"] += f"\n### Круг {n}\n\n- **Получен:** {stamp()}\n" + "".join(
        listed(name, x) for name, x in (("Нужно добавить", said["add"]), ("Нужно убрать", said["remove"]), ("Сохранить", keep)) if x)
    return f"{rid} goes on as round {n}: add {len(said['add'])}, remove {len(said['remove'])}" + (f"; keep, as Acceptance criteria of its tasks: {'; '.join(keep)}" if keep else "")


def run(a, root, rows, cols, save_text):
    """One `ledger.py request` call. rows, cols: the ledger. save_text(path, text): atomic write. Returns the line to print."""
    p, root = path_of(root), Path(root)
    head, reqs = parse(text_of(p if p.exists() else root / ".agentflow" / "templates" / "owner-requests.md"))
    by = {r["id"]: r for r in reqs}
    if a.act == "show":
        return show(a.id, root, reqs, rows, cols)

    if a.act == "add":
        words = words_of(a) or sys.exit("--quote (or --file): the owner's words, verbatim")
        rid = f"REQ-{max([int(i[4:]) for i in by] or [0]) + 1:03}"
        reqs.append({"id": rid, "status": "open", "raw": f"## {rid} · {one_line(a.title)}\n\nStatus: open\nВид: {KINDS[a.kind]}\n\n### Круг 1\n\n- **Получен:** {stamp(a.at)}\n- **Слова владельца:**\n{quoted(words)}"})
        msg = f"{rid} registered. Its tasks: ledger.py add T-NNN ... --origin {rid}"
    else:
        r = by.get(a.id) or sys.exit(f"{a.id} not in {p.name}")
        if r["broken"]:
            sys.exit(f"{a.id} in {p.name} is damaged: {r['broken']}. Fix that line by hand (git shows the last good text)")
        if r["status"] not in ("open", "ready"):
            sys.exit(f"{a.id} is {r['status']}: a new wish is a new request")
        n, mine = r["rounds"][-1]["n"], tasks_of(a.id, rows, cols)
        openly = [f"{t} {s}" for t, s, _ in mine if s not in FINAL]

        if a.act == "ready":
            if r["status"] == "ready":
                sys.exit(f"{a.id} is ready already and waits for the owner's feedback")
            if openly:
                sys.exit(f"{a.id} is not ready, open tasks: {', '.join(openly)}")
            if not any(s == "done" and i == n for _, s, i in mine) and not a.no_tasks:
                sys.exit(f"{a.id} round {n} has no done task; done or answered without one: --no-tasks \"<why>\"")
            broke = broke_in(a.broke, a.id, rows, by) if a.broke else ""
            if r["kind"] == KINDS["problem"] and not broke and not any("Сломалось" in x for x in r["rounds"]):
                sys.exit(f"{a.id} is a problem: name the accepted work that caused it, --broke \"T-012\" or \"REQ-002\"; nothing accepted is the cause: --broke \"none - <why>\"")
            set_status(r, "ready")
            r["raw"] += f"- **Готов:** {stamp()}\n- **Сделано:** {one_line(a.done)}\n- **Как проверить:** {one_line(a.check)}\n" \
                + (f"- **Без задач:** {one_line(a.no_tasks)}\n" if a.no_tasks else "") + (f"- **Сломалось:** {broke}\n" if broke else "") + "\nТвой отзыв:\n\n" + "".join(f"- **{x}:**\n" for x in FEEDBACK.values())
            msg = (f"{a.id} round {n} is ready. Now tell the owner in chat, in Russian: what they asked, what was done, how to check it, and ask what is good, what to add, "
                   "what to remove. Do not ask whether it arrived. Then: ledger.py request feedback")
        elif a.act == "feedback":
            msg = feedback(r, a)
        elif a.act == "reopen":
            if r["status"] != "ready" or not a.reason.strip():
                sys.exit(f"{a.id} is {r['status']}: only a ready request is reopened, with a --reason")
            if r["wrote"]:
                sys.exit(f"{a.id}: the owner wrote feedback into the file, record it first: ledger.py request feedback {a.id}")
            cut_answer(r)
            set_status(r, "open")
            r["raw"] += f"- **Возвращён в работу:** {stamp()}, {one_line(a.reason)}\n"
            msg = f"{a.id} round {n} is open again. Tell the owner that it is not ready, and why"
        else:  # withdraw
            words = words_of(a)
            if bool(words) == bool(a.same_as):
                sys.exit("withdraw needs either the owner's words (--quote) or the request that covers it (--same-as REQ-NNN)")
            if a.same_as and (a.same_as not in by or a.same_as == a.id):
                sys.exit(f"{a.same_as} not in {p.name}")
            if openly:
                sys.exit(f"{a.id} has open tasks, cancel them or give them another origin first: {', '.join(openly)}")
            wrote = quoted(answer(r["raw"])[2]) if r["wrote"] else ""
            if r["status"] == "ready":
                cut_answer(r)
            set_status(r, "withdrawn")
            r["raw"] += (f"- **Отзыв:** {stamp()}, file\n{wrote}" if wrote else "") + f"- **Снят:** {stamp()}" + (f", то же, что {a.same_as}\n" if a.same_as else f"\n{quoted(words)}")
            msg = f"{a.id} withdrawn"

    reqs.sort(key=lambda r: (ORDER.get(r["status"], 1), int(r["id"][4:]) * (-1 if ORDER.get(r["status"], 1) == 2 else 1)))
    save_text(p, head + "".join("\n" + r["raw"].rstrip() + "\n" for r in reqs))
    return msg
