"""Checks of owner requests (.agentflow/tools/owner_requests.py) and of the ledger column Origin, in a throwaway folder: python dev/test_requests.py"""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SRC, box, fails = Path(__file__).resolve().parent.parent, Path(tempfile.mkdtemp(prefix="af-req-")), 0
for part in ("tools", "templates"):
    shutil.copytree(SRC / ".agentflow" / part, box / ".agentflow" / part, ignore=shutil.ignore_patterns("__pycache__"))
(box / "docs/tasks/.runtime").mkdir(parents=True)
REG, LED = box / "docs/tasks/owner-requests.md", box / "docs/tasks/tasks.md"
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("AGENTFLOW_")}, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def led(*a, **env):
    r = subprocess.run([sys.executable, str(box / ".agentflow/tools/ledger.py"), *a], capture_output=True, encoding="utf-8", errors="replace", env={**ENV, **env})
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def req(*a, **env):
    return led("request", *a, **env)


def case(name, ok, text=""):
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f": {str(text).strip()[:900]}"))


def refuses(name, needle, *a, call=led):
    before = [f.read_text(encoding="utf-8") if f.exists() else "" for f in (REG, LED)]
    code, out = call(*a)
    case(name, code != 0 and needle in out and before == [f.read_text(encoding="utf-8") if f.exists() else "" for f in (REG, LED)], out)


def origin(t):
    return led("show", t, "--field", "origin")[1].strip()


def close(t, status="done"):  # past the acceptance check, which has its own tests
    LED.write_text(re.sub(rf"(\| {t} .*?\| )(ready|in progress|blocked)( \|)", rf"\g<1>{status}\g<3>", LED.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")


def reg():
    return REG.read_text(encoding="utf-8")


def fill(rid, line, text):  # the owner types into the file
    i = reg().index("Твой отзыв:", reg().index(f"## {rid}"))
    REG.write_text(reg()[:i] + reg()[i:].replace(f"- **{line}:**\n", f"- **{line}:** {text}\n", 1), encoding="utf-8", newline="\n")


# 1. a project without the register, an older ledger
LED.write_text("# Task Ledger\n\n| ID | Title | Stage | Role | Tool | Status | Depends on | Commit / artifact | Notes | Updated |\n|---|---|---|---|---|---|---|---|---|---|\n"
               "| T-001 | old | 1 | developer | codex | done |  | abc | n | 2026-12-01 |\n", encoding="utf-8")
code, out = led("add", "T-002", "--role", "developer")
case("no register: a task needs no origin, the old row keeps its cells", code == 0 and "| T-001 | old | 1 | developer | codex | done |  | abc | n | 2026-12-01 |  |" in LED.read_text(encoding="utf-8"), LED.read_text(encoding="utf-8"))
case("no requests yet", req("show") == (0, "no owner requests\n"), req("show"))

# 2. add
refuses("a request without words", "verbatim", "add", "--title", "x", call=req)
refuses("a bad time", "--at", "add", "--title", "x", "--quote", "y", "--at", "утром", call=req)
code, out = req("add", "--title", "Выгрузка в Excel", "--quote", "Хочу выгрузку\n## и фильтр по дате", "--at", "2026-12-27 10:15")
t = reg()
case("REQ-001 with the words verbatim", code == 0 and "REQ-001 registered" in out and "  > Хочу выгрузку\n  > ## и фильтр по дате\n" in t and "Status: open\nВид: пожелание\n" in t and "- **Получен:** 2026-12-27 10:15+" in t, t)
case("the explanation for the owner is kept on top", t.startswith("# Запросы владельца") and "Понравилось" in t.split("## REQ-")[0], t)
(box / "words.txt").write_text("из файла\nвторая строка", encoding="utf-8")
case("words from a file", req("add", "--title", "Второй", "--kind", "problem", "--file", str(box / "words.txt"))[0] == 0 and "  > из файла\n  > вторая строка\n" in reg() and "Вид: проблема" in reg(), reg())

# 3. origin
refuses("a task without an origin", "needs --origin", "add", "T-003", "--role", "developer")
refuses("an unknown request", "REQ-009 is not in", "add", "T-003", "--origin", "REQ-009")
refuses("a round that does not exist", "has 1 round(s), not 2", "add", "T-003", "--origin", "REQ-001.2")
refuses("none without a reason", "none - <why", "add", "T-003", "--origin", "none")
refuses("free text", "expected REQ-003", "add", "T-003", "--origin", "for the owner")
led("add", "T-003", "--role", "developer", "--origin", "REQ-001")
case("the round is added", origin("T-003") == "REQ-001.1", origin("T-003"))
led("add", "T-004", "--role", "developer", "--origin", "none - broken CI")
case("none with a reason", origin("T-004") == "none - broken CI", origin("T-004"))
(box / "docs/tasks/T-005-check.md").write_text("# T-005: x\n\nRole: tester\nVerifies: T-003 @ abcdef1\n", encoding="utf-8")
led("add", "T-005", "--role", "tester")
case("a tester has the origin of the task it checks", origin("T-005") == "REQ-001.1", origin("T-005"))
led("set", "T-004", "--status", "cancelled", "--notes", "-> T-006: other way")
led("add", "T-006", "--role", "developer")
case("a successor has the origin of the task it replaces", origin("T-006") == "none - broken CI", origin("T-006"))
led("set", "T-006", "--origin", "REQ-002")
led("add", "T-007", "--role", "deployer", "--depends", "T-003, T-006")
case("a deploy has the origins of what it delivers", origin("T-007") == "REQ-001.1, REQ-002.1", origin("T-007"))
led("set", "T-007", "--status", "blocked", "--notes", "waits")
case("another change of the row keeps the origin", origin("T-007") == "REQ-001.1, REQ-002.1", origin("T-007"))

LED.write_text(re.sub(r"(\| T-007 .*\| )\d{4}-\d\d-\d\d \d\d:\d\d( \| REQ)", r"\g<1>2026-01-01 00:00\2", LED.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
led("set", "T-007", "--origin", "REQ-002, REQ-001")
case("an origin given later leaves the date of the last state", "| 2026-01-01 00:00 | REQ-002.1, REQ-001.1 |" in LED.read_text(encoding="utf-8"), LED.read_text(encoding="utf-8"))

# 4. ready
refuses("ready with open tasks", "open tasks: T-003 ready, T-005 ready", "ready", "REQ-001", "--done", "a", "--check", "b", call=req)
close("T-003"), close("T-005"), close("T-006", "cancelled"), close("T-007", "cancelled")
code, out = req("ready", "REQ-001", "--done", "Кнопка «Excel»", "--check", "Открой отчёт")
case("ready, with three lines for the owner", code == 0 and "Status: ready" in reg() and "Твой отзыв:\n\n- **Понравилось:**\n- **Добавить:**\n- **Убрать:**\n" in reg(), reg())
refuses("ready twice", "waits for the owner", "ready", "REQ-001", "--done", "a", "--check", "b", call=req)
refuses("new work on a request that waits for feedback", "record the owner's feedback (request feedback)", "add", "T-008", "--role", "developer", "--origin", "REQ-001")
refuses("ready without a done task", "has no done task", "ready", "REQ-002", "--done", "a", "--check", "b", call=req)
case("ready without tasks, with a reason", req("ready", "REQ-002", "--done", "Ответил", "--check", "Прочитай", "--no-tasks", "ответ в чате", "--broke", "none - так задумано")[0] == 0 and "- **Без задач:** ответ в чате" in reg(), reg())

# 5. feedback in chat: a new round of the same request
refuses("nothing said", "has not written feedback", "feedback", "REQ-001", call=req)
refuses("words that nobody sorted", "sort it with --quote", "feedback", "REQ-001", "--quote", "добавь CSV", call=req)
refuses("sorted without the words", "verbatim", "feedback", "REQ-001", "--add", "CSV", call=req)
code, out = req("feedback", "REQ-001", "--quote", "Кнопка хорошая, добавь CSV и убери рамку", "--good", "кнопка вверху", "--add", "CSV", "--add", "итоги", "--remove", "рамка")
t = reg()
case("round 2: what to add, to remove, to keep", code == 0 and "round 2" in out and "Status: open" in t and "### Круг 2" in t and "- **Нужно добавить:**\n  - CSV\n  - итоги\n- **Нужно убрать:** рамка\n- **Сохранить:** кнопка вверху\n" in t, t)
case("round 1 keeps the feedback and loses the empty lines", "- **Отзыв:** 20" in t and "  > Кнопка хорошая, добавь CSV и убери рамку\n" in t and "- **Убрать:** рамка\n" in t and t.count("Твой отзыв:") == 1, t)
case("the request that waits for the owner is on top", t.index("## REQ-002") < t.index("## REQ-001"), t)
case("words while the work is running join the round", req("feedback", "REQ-001", "--quote", "и ещё PDF")[0] == 0 and "- **Дополнено:**" in reg() and "### Круг 3" not in reg(), reg())
led("add", "T-008", "--role", "developer", "--origin", "REQ-001")
case("a task of round 2", origin("T-008") == "REQ-001.2", origin("T-008"))
refuses("round 2 has no done task yet", "open tasks: T-008", "ready", "REQ-001", "--done", "a", "--check", "b", call=req)
close("T-008")
req("ready", "REQ-001", "--done", "CSV", "--check", "Открой")

# 6. feedback in the file
fill("REQ-001", "Понравилось", "всё\nкроме одного:\n1. шрифт мелкий")
fill("REQ-001", "Добавить", "ничего")
refuses("one line of three left empty is not a yes", "do not say that there is nothing", "feedback", "REQ-001", call=req)
fill("REQ-001", "Убрать", "Нечего убрать.")
case("show tells that the owner wrote into the file", [("wrote into the file" in l) for l in req("show")[1].splitlines()] == [True, False], req("show"))
code, out = req("feedback", "REQ-001")
t = reg()
case("the owner wrote into the file, nothing to add: confirmed, no line lost", code == 0 and "Status: confirmed" in t and ", file\n  > - **Понравилось:** всё\n  > кроме одного:\n  > 1. шрифт мелкий\n" in t and "- **Понравилось:**\n  - всё\n  - кроме одного:\n  - шрифт мелкий\n" in t and "\n- **Добавить:** ничего" not in t, t)
case("closed requests are at the end", t.index("## REQ-002") < t.index("## REQ-001"), t)
refuses("work on a closed request", "a new wish is a new request", "add", "T-009", "--role", "developer", "--origin", "REQ-001")
case("the deploy after the owner's yes belongs to the request", led("add", "T-009", "--role", "deployer", "--depends", "T-008")[0] == 0 and origin("T-009") == "REQ-001.2", origin("T-009"))
REG.write_text(reg().replace("Твой отзыв:\n", "Твой отзыв:\nв целом норм\n", 1), encoding="utf-8", newline="\n")
refuses("text outside the three lines is not lost", "Their text: в целом норм", "feedback", "REQ-002", call=req)
fill("REQ-002", "Добавить", "нет кнопки печати")
code, out = req("feedback", "REQ-002", "--quote", "сойдёт", "--good", "скорость")
t = reg()
case("chat and file together, «нет кнопки» is not «нечего»", code == 0 and "  > сойдёт\n  > в целом норм\n" in t and "- **Нужно добавить:** нет кнопки печати\n- **Сохранить:** скорость\n" in t, t)

# 7. withdraw, show, cost
req("add", "--title", "Третий", "--quote", "то же самое")
refuses("withdraw without a reason", "either the owner's words", "withdraw", "REQ-003", call=req)
refuses("the same as an unknown one", "REQ-044 not in", "withdraw", "REQ-003", "--same-as", "REQ-044", call=req)
led("add", "T-010", "--role", "developer", "--origin", "REQ-003")
refuses("withdraw with open tasks", "T-010 ready", "withdraw", "REQ-003", "--same-as", "REQ-002", call=req)
close("T-010", "cancelled")
req("ready", "REQ-003", "--done", "a", "--check", "b", "--no-tasks", "c")
case("withdrawn as a duplicate", req("withdraw", "REQ-003", "--same-as", "REQ-002")[0] == 0 and "то же, что REQ-002" in reg() and "Твой отзыв:" not in reg(), reg())
refuses("feedback on a closed request", "a new wish is a new request", "feedback", "REQ-003", "--quote", "x", "--good", "y", call=req)
(box / "st/store").mkdir(parents=True)
(box / "st/store/requests.PC.jsonl").write_text('{"root": "%s", "id": "REQ-001", "round": 1, "tok": [1000, 200, 34], "usd": [1, 0.5, 0]}' % box.as_posix(), encoding="utf-8")
code, out = req("show", "REQ-001", AGENTFLOW_STATS=str(box / "st"))
case("show: tasks by round and the cost from the statistics", "T-003 done (r1)" in out and "T-008 done (r2)" in out and "exactly at least 1,000, with distribution 1,234 weighted tokens ($1.50" in out, out)
case("show of all requests", req("show")[1].count("\n") == 3 and "REQ-002 | open | round 2" in req("show")[1], req("show"))

# 8. what the project dashboard gets
shutil.copytree(SRC / ".agentflow" / "dashboard", box / ".agentflow/dashboard", ignore=shutil.ignore_patterns("__pycache__", "out", "versions"))
(box / "docs/state").mkdir()
(box / "docs/state/owner-tasks.md").write_text("""# Задачи на владельца
## Блокируют работу
<!--
- [ ] **OWN-900 · пример**
-->
- [ ] **OWN-014 · Ключ API.** Создать ключ
  в консоли X.
  - **Вернуть:** «ключ в `.env`»
  - **Разблокирует:** T-011
- [~] **OWN-15 · Без точки**
## Позже
- [x] **OWN-016 · Готово**
- [-] OWN-017 · Снята
- [?] **OWN-018 · Непонятная метка**
## Журнал ответов владельца
- [ ] **OWN-999 · строка журнала**
""", encoding="utf-8")
for k, n in (("T-011", "waits OWN-014"), ("T-012", "waits OWN-016"), ("T-013", "ждёт владельца"), ("T-014", "-> T-001")):
    led("add", k, "--role", "developer", "--status", "blocked", "--notes", n, "--origin", "none - x")
r = subprocess.run([sys.executable, str(box / ".agentflow/dashboard/build.py")], capture_output=True, encoding="utf-8", env=ENV)
case("the dashboard is built", r.returncode == 0, r.stderr)
t = (box / ".agentflow/dashboard/out/index.html").read_text(encoding="utf-8")
d = json.loads(t[t.index("const DATA = ") + 13:].split("\n", 1)[0].rstrip(";").replace("<\\/", "</"))
by = {x["id"]: x for x in d["tasks"]}
own = {o["id"]: o for o in d["ownerTasks"]}
case("owner tasks: marks, sections; no example, no journal", {k: (o["mark"], o["section"]) for k, o in own.items()} == {"OWN-014": (" ", "Блокируют работу"), "OWN-15": ("~", "Блокируют работу"),
     "OWN-016": ("x", "Позже"), "OWN-017": ("-", "Позже"), "OWN-018": (" ", "Позже")}, own)
case("owner tasks: title and every line", own["OWN-014"]["title"] == "Ключ API" and own["OWN-014"]["fields"] == {"Сделать": "Создать ключ\nв консоли X.", "Вернуть": "«ключ в `.env`»", "Разблокирует": "T-011"}, own["OWN-014"])
case("a task waits for an open owner task only", [by[k]["waitsOwner"] for k in ("T-011", "T-012", "T-013", "T-014")] == [True, False, True, False], [by[k]["waitsOwner"] for k in ("T-011", "T-012", "T-013", "T-014")])
case("who set the task: from Origin", by["T-008"]["origin"] == "Владелец" and by["T-008"]["originWhy"] == "REQ-001, круг 2" and by["T-011"]["origin"] == "Оркестратор" and by["T-011"]["originWhy"] == "без запроса: x", by["T-008"]["originWhy"])
case("without Origin: an estimate, marked as one", "(оценка)" in by["T-001"]["originWhy"], by["T-001"]["originWhy"])
case("requests with their rounds", [(q["id"], q["status"], len(q["rounds"])) for q in d["requests"]] == [("REQ-002", "open", 2), ("REQ-003", "withdrawn", 1), ("REQ-001", "confirmed", 2)] and d["requests"][2]["rounds"][0]["Слова владельца"].startswith("> Хочу"), d["requests"])

# 9. what people really type, and damage (independent review of 3.1.0): a clean register
sys.path.insert(0, str(box / ".agentflow/tools"))
sys.dont_write_bytecode = True
import owner_requests as lib


def clean(n=1, title="x"):
    REG.unlink(missing_ok=True)
    LED.write_text("\n".join(LED.read_text(encoding="utf-8").split("\n")[:4]) + "\n", encoding="utf-8", newline="\n")
    for i in range(n):
        req("add", "--title", title, "--quote", f"слова {i + 1}")
        req("ready", f"REQ-{i + 1:03}", "--done", "a", "--check", "b", "--no-tasks", "c")


yes = ["", "-", "—", "Нет", "ничего", "Нечего добавить.", "нет, спасибо", "пока ничего", "больше ничего не нужно", "всё отлично, ничего", "Всё хорошо", "Нечего убирать, спасибо!"]
no = ["нет кнопки", "не надо рамку", "нечего смотреть в отчёте", "ничего не понятно", "хорошо бы печать", "добавить", "больше цвета"]
case("«ничего» in other words, and wishes that begin like it", [s for s in yes if not lib.nothing(s)] + [s for s in no if lib.nothing(s)] == [], [s for s in yes if not lib.nothing(s)] + [s for s in no if lib.nothing(s)])
case("a minus, a decimal, and emphasis are not list marks", lib.points("-5% к цене\n1.5 см\n*важно*\n- a\n  - b\n2) c") == ["-5% к цене", "1.5 см", "*важно*", "a", "b", "c"], lib.points("-5% к цене\n1.5 см\n*важно*\n- a\n  - b\n2) c"))

clean()
fill("REQ-001", "Добавить", "\n- **Кнопку:** печать\n- **Фильтр:** по дате\n\n- **Готов:** отдельный статус")
code, out = req("feedback", "REQ-001")
case("bold text inside an answer: every point is kept, the request goes on", code == 0 and "round 2: add 3" in out and "  - **Кнопку:** печать\n  - **Фильтр:** по дате\n  - **Готов:** отдельный статус\n" in reg() and lib.read(box)[0]["status"] == "open", reg()[-900:])

clean()
i = reg().index("- **Понравилось:**\n- **Добавить:**")
REG.write_text(reg()[:i] + "Понравилось: скорость\n* добавить: печать\n**Убрать**: рамку\n", encoding="utf-8", newline="\n")
code, out = req("feedback", "REQ-001")
case("names typed without bold or a list mark", code == 0 and "- **Нужно добавить:** печать\n- **Нужно убрать:** рамку\n- **Сохранить:** скорость\n" in reg(), out + reg()[-700:])

clean()
fill("REQ-001", "Убрать", "ничего\n## Хочу ещё\nпечать")
refuses("a heading of the owner's own", "Their text: ## Хочу ещё печать", "feedback", "REQ-001", call=req)
code, out = req("withdraw", "REQ-001", "--quote", "передумал")
case("withdrawn: what the owner had written stays", code == 0 and "  > ## Хочу ещё\n  > печать\n" in reg() and "Status: withdrawn" in reg(), reg()[-700:])

clean()
(box / "words.txt").write_text("-5% к цене\n1.5 см\n\n- a\n    - b\n```\n  код\n```\n*важно*", encoding="utf-8")
code, out = req("feedback", "REQ-001", "--file", str(box / "words.txt"), "--add", "скидка")
case("a long text is kept with its empty lines and indents", code == 0 and "  > -5% к цене\n  > 1.5 см\n  >\n  > - a\n  >     - b\n  > ```\n  >   код\n  > ```\n  > *важно*\n" in reg(), reg()[-700:])
(box / "words.txt").write_bytes("слова".encode("cp1251"))
refuses("words that are not UTF-8: one line, no traceback", "is not UTF-8", "add", "--title", "x", "--file", str(box / "words.txt"), call=req)
case("no traceback", "Traceback" not in req("add", "--title", "x", "--file", str(box / "words.txt"))[1])

clean(3)
REG.write_text(reg().replace("Status: ready\n", "", 1), encoding="utf-8", newline="\n")
bad = next(r["id"] for r in lib.read(box) if r["broken"])
good = next(r["id"] for r in lib.read(box) if not r["broken"])
case("one damaged request does not stop the others", req("feedback", good, "--quote", "всё хорошо", "--good", "всё")[0] == 0 and f"## {bad}" in reg() and "DAMAGED: no 'Status:" in req("show")[1], req("show"))
refuses("a damaged request is not changed", "is damaged", "feedback", bad, "--quote", "x", "--good", "y", call=req)
refuses("no task for a damaged request", "is damaged", "add", "T-020", "--role", "developer", "--origin", bad)
REG.write_text(reg().replace("### Круг 1", "### Первый", 1), encoding="utf-8", newline="\n")
r = subprocess.run([sys.executable, str(box / ".agentflow/dashboard/build.py")], capture_output=True, encoding="utf-8", env=ENV)
case("the dashboard is built with a damaged request", r.returncode == 0, r.stderr)

# work on a request that is ready or closed
clean(title="<!-- <script>")
refuses("a change while the owner judges", "request reopen --reason", "add", "T-020", "--role", "developer", "--origin", "REQ-001")
case("a check while the owner judges", led("add", "T-021", "--role", "tester", "--origin", "REQ-001")[0] == 0 and origin("T-021") == "REQ-001.1", origin("T-021"))
refuses("reopen without a reason", "--reason", "reopen", "REQ-001", call=req)
code, out = req("reopen", "REQ-001", "--reason", "T-021 нашла дефект")
case("reopened: the same round, no lines for the owner", code == 0 and "- **Возвращён в работу:** 20" in reg() and "T-021 нашла дефект" in reg() and "Твой отзыв:" not in reg() and "Status: open" in reg() and "Круг 2" not in reg(), reg()[-700:])
refuses("reopen what is open", "only a ready request", "reopen", "REQ-001", "--reason", "x", call=req)
case("then a developer may work", led("add", "T-020", "--role", "developer", "--origin", "REQ-001")[0] == 0 and origin("T-020") == "REQ-001.1", origin("T-020"))
close("T-020"), close("T-021", "rejected")
req("ready", "REQ-001", "--done", "a", "--check", "b")
fill("REQ-001", "Понравилось", "всё")
refuses("reopen would lose the owner's text", "record it first", "reopen", "REQ-001", "--reason", "x", call=req)
req("feedback", "REQ-001", "--quote", "принято", "--good", "всё")
led("set", "T-021", "--notes", "-> T-022: again")
case("a successor of a task of a closed request", led("add", "T-022", "--role", "tester")[0] == 0 and origin("T-022") == "REQ-001.1", origin("T-022"))
led("set", "T-020", "--notes", "-> T-023: rework")
case("and of a developer's task", led("add", "T-023", "--role", "developer")[0] == 0 and origin("T-023") == "REQ-001.1", origin("T-023"))
led("add", "T-024", "--role", "developer", "--origin", "none - found in T-020 of REQ-001")
case("none that names a request is still none", lib.origins(origin("T-024")) == [] and "T-024" not in req("show", "REQ-001")[1], req("show", "REQ-001"))
(box / "docs/tasks/T-025-check.md").write_text("# T-025: x\n\nRole: tester\nVerifies: T-xxx @ <commit>\n", encoding="utf-8")
led("add", "T-025", "--role", "tester", "--depends", "T-020")
case("a template line that nobody filled in: from Depends on", origin("T-025") == "REQ-001.1", origin("T-025"))
subprocess.run([sys.executable, str(box / ".agentflow/dashboard/build.py")], capture_output=True, encoding="utf-8", env=ENV)
t = (box / ".agentflow/dashboard/out/index.html").read_text(encoding="utf-8")
case("markup in the owner's words does not break the page", "<!-- <script>" not in t and "\\u003c!-- \\u003cscript>" in t, t[t.index("const DATA"):][:300])

# a problem names the accepted work that caused it
req("add", "--title", "Не открывается", "--kind", "problem", "--quote", "сломалась выгрузка")
bug = max(r["id"] for r in lib.read(box))
sure = ["ready", bug, "--done", "a", "--check", "b", "--no-tasks", "c"]
refuses("a problem is ready only with its cause", "is a problem: name the accepted work", *sure, call=req)
refuses("a cause that does not exist", "T-999 is not a task", *sure, "--broke", "T-020, T-999", call=req)
refuses("a request is not its own cause", f"{bug} is not a task or another request", *sure, "--broke", bug, call=req)
refuses("none without a reason", "none - <why", *sure, "--broke", "none", call=req)
code, out = req(*sure, "--broke", "T-020, REQ-001")
case("the cause is written", code == 0 and "- **Сломалось:** T-020, REQ-001\n" in reg(), out)
req("feedback", bug, "--quote", "ещё печать", "--add", "печать")
case("in the next round it is not asked again", req("ready", bug, "--done", "a", "--check", "b", "--no-tasks", "c")[0] == 0 and reg().count("Сломалось") == 1, reg()[-900:])

shutil.rmtree(box, ignore_errors=True)
print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(bool(fails))
