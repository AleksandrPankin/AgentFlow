"""Checks of the statistics page (stats/app/template.html) in a headless browser, on made-up data: python dev/test_page.py
Needs Playwright (pip install playwright; playwright install chromium). Its figures, verdicts, and focus are compared with a second count written here.
Three parts run at the same time: the controls and figures, and every tab in both themes and four widths."""
import datetime as dt, json, os, random, re, statistics as st, subprocess, sys, tempfile
from pathlib import Path

REPO, PARTS, fails = Path(__file__).resolve().parent.parent, ("click", "light", "dark"), 0
LAST, MIN, FULL = "2026-12-27", "2026-10-03", "2026-11-27"
back = lambda k: (dt.date.fromisoformat(LAST) - dt.timedelta(days=k - 1)).isoformat()


def ok(name, good, text=""):
    global fails
    fails += not good
    print(f"{'PASS' if good else 'FAIL'}  {name}" + ("" if good else f": {str(text)[:900]}"))


# ---- made-up data in the form collect.py writes

def made():
    R, tasks, tok = random.Random(7), [], []
    models = {"sol": 1e-6, "luna": 1e-7, "sonnet": 3e-6, "opus": 5e-6}

    def add(p, role, status, day, runs, link=None, title=""):
        n = 1 + sum(t["p"] == p for t in tasks); m = R.choice(list(models)); at = dt.datetime.fromisoformat(f"{day}T{R.randrange(8, 20):02}:{R.randrange(60):02}"); att = []
        for i in range(runs):
            limit = i < runs - 1 and R.random() < .2; w = R.randrange(40_000, 900_000)
            att.append([m, "exited", limit, role, "limit" if limit else R.choice([None, None, "model", "task-file"]) if i < runs - 1 or status == "rejected" else None, day, w, round(w * models[m], 4), R.randrange(12_000, 55_000), R.random() > .03])
        open_ = status not in ("done", "rejected"); refused = [[day, False, R.sample(["form", "check", "launch", "scope"], R.randrange(1, 3))] for _ in range(runs - 1) if R.random() < .5]
        tasks.append(dict(p=p, id=f"T-{n:03}", title=title or f"{R.choice(['Экспорт', 'Разбор', 'Страница', 'Import'])} {n}", role=role, base=role, status=status, link=link, kind=None, origin="", att=att, first=at.isoformat()[:16] if runs else "",
                          end="" if open_ else (at + dt.timedelta(minutes=R.randrange(5, 200))).isoformat()[:16], checks=refused + ([] if open_ else [[day, status == "done", [] if status == "done" else ["check"]]])))
        w = sum(a[6] for a in att); tok.append([w, round(w * R.random()), round(w * R.random() / 2)])
        return tasks[-1]

    days = [(dt.date.fromisoformat(MIN) + dt.timedelta(days=i)).isoformat() for i in range(86)]
    busy = [d for d in days if d not in ("2026-12-01", "2026-12-02")]
    for p, many in (("alpha", 70), ("beta", 34), ("gamma", 3)):
        for i in range(many):
            day = R.choice(busy[-32:] if R.random() < .7 else busy); x = R.random(); title = "Backup <b>command</b>" if i == 5 else ""
            if x < .5: d = add(p, "developer", "done", day, 1, title=title)
            elif x < .75: d = add(p, "developer", "done", day, R.randrange(2, 5), title=title)
            elif x < .93:
                old = add(p, "developer", "rejected", day, R.randrange(1, 3), title=title); add(p, "tester", "rejected", day, 1, old["id"]); d = add(p, "developer", "done", day, 1, old["id"])
            else: d = add(p, "developer", R.choice(["rejected", "review", "cancelled"]), day, 1, title=title)
            if R.random() < .6 and d["status"] == "done": add(p, "tester", "done", day, R.choice([1, 1, 1, 2]), d["id"])
    old = [t for t in tasks if t["end"]][3]; old["end"] = old["end"][:10]

    # the spend by day: what the tasks took, a part with no task, and projects without AgentFlow
    by = {}
    for t, v in zip(tasks, tok):
        r = by.setdefault((t["att"][0][5], t["p"]), [0, 0, 0, 0, 0])
        for i in range(3): r[i] += v[i]
    for d in days:
        for i in range(16):
            if R.random() < .15: by.setdefault((d, f"outside-{i}"), [0, 0, 0, 0, 0])[4] += R.randrange(100_000, 3_000_000)
        if R.random() < .4: by.setdefault((d, "beta"), [0, 0, 0, 0, 0])[3] += R.randrange(10_000, 400_000)
    price = 4e-6; units = {}
    q = [("REQ-001", "Выгрузка по датам", "confirmed", [["2026-12-10 09:00", "2026-12-10 15:30", "2026-12-11 10:00"], ["2026-12-11 10:00", "2026-12-11 13:00", "2026-12-12 09:00"]], False, []),
         ("REQ-002", "Файл <b>не</b> приходит", "confirmed", [["2026-12-15 12:00", "2026-12-15 12:40", "2026-12-15 13:00"]], True, ["T-012"]),
         ("REQ-003", "Кнопка периода", "ready", [["2026-12-26 18:00", "2026-12-26 21:00", ""]], False, []), ("REQ-004", "Поиск", "open", [["2026-12-27 00:10", "", ""]], False, []),
         ("REQ-005", "Отчёт в PDF", "withdrawn", [["2026-12-20 10:00", "", "2026-12-20 11:00"]], False, []), ("REQ-006", "Пропали подписи", "open", [["2026-12-27 01:00", "", ""]], True, [])]
    for t, o in zip([t for t in tasks if t["p"] == "alpha" and t["end"]][-7:], ["REQ-001.1", "REQ-001.2", "REQ-002.1", "REQ-003.1, REQ-004.1", "none - порядок", "none - порядок", "REQ-005.1"]): t["origin"] = o
    for u, f, nd in (("tok", 1, 0), ("usd", price, 4)):
        rows = [[d, p, "claude", "sol", *(round(x * f, nd) for x in v)] for (d, p), v in sorted(by.items())]; total = sum(sum(r[4:]) for r in rows)
        units[u] = dict(days=rows, tasks=[[round(x * f, nd) for x in v] for v in tok], requests=[[[1.2e6 * f * (n + 1), 4e5 * f, 2e5 * f] for _ in r[3]] for n, r in enumerate(q)], whole={"alpha": [3e7 * f, 4e6 * f, 9e7 * f, 1e6 * f]}, check=[total, total])
    for t, v in zip(tasks, units["usd"]["tasks"]):
        for a in t["att"]: a[7] = round(a[6] * price, 4)
    return dict(built=f"{LAST}T04:18:17", begin=MIN, full=FULL, projects=["alpha", "beta", "gamma"], prices=dict(checked=LAST, sources=[]), units=units, tasks=tasks, sessions=9, noPrice={},
                requests=[dict(p="alpha", id=i, title=t, status=s, rounds=r, problem=pr, broke=b) for i, t, s, r, pr, b in q])


# ---- the second count

def count(D, a, b, p="", unit="usd"):
    ids = {(t["p"], t["id"]): i for i, t in enumerate(D["tasks"])}; group = {k: {k} for k in ids}
    for (q, i), n in ids.items():
        o = (q, D["tasks"][n]["link"])
        if o in ids and group[q, i] is not group[o]:
            group[q, i] |= group[o]
            for x in group[o]: group[x] = group[q, i]
    r = dict(fin=0, done=0, first=0, prices=[], waste=0, paid=0, npaid=0, leads=[])
    for g in {id(s): s for s in group.values()}.values():
        g = [D["tasks"][ids[k]] for k in sorted(g, key=lambda k: int(k[1][2:]))]; dev = [t for t in g if t["base"] == "developer" and t["status"] != "cancelled"]
        if not dev or dev[-1]["status"] not in ("done", "rejected") or p and g[0]["p"] != p or not a <= dev[-1]["end"][:10] <= b: continue
        last, acc = dev[-1], dev[-1]["status"] == "done"; r["fin"] += 1; r["done"] += acc
        r["first"] += acc and len(dev) == 1 and len([x for x in last["att"] if not x[2] and x[1] != "error"]) <= 1
        starts = [t["first"] for t in g if t["first"]]
        if acc and starts and len(last["end"]) > 10:
            h = (dt.datetime.fromisoformat(last["end"]) - dt.datetime.fromisoformat(min(starts))).total_seconds() / 3600
            if h >= 0: r["leads"].append(h)
        if not starts or min(starts) < D["full"] or any(x[9] is False for t in g for x in t["att"]): continue
        cost = lambda t: sum(D["units"][unit]["tasks"][ids[t["p"], t["id"]]]); c = sum(map(cost, g))
        if c <= 0: continue
        r["paid"] += c; r["npaid"] += 1; r["prices"] += [c] * acc; gone = {t["id"] for t in g if t["base"] == "developer" and t["status"] == "rejected"}
        for t in g:
            if t["id"] in gone or t["base"] == "tester" and t["link"] in gone: r["waste"] += cost(t)
            elif t["base"] == "developer": r["waste"] += sum(x[7 if unit == "usd" else 6] or 0 for x in t["att"][:-1])
    mine = [t for t in D["tasks"] if not p or t["p"] == p]; days = [d for d in D["units"][unit]["days"] if a <= d[0] <= b and (not p or d[1] == p)]
    runs = [x for t in mine for x in t["att"] if a <= x[5] <= b]; checks = [c for t in mine for c in t["checks"] if a <= c[0] <= b]
    return r | dict(spend=sum(sum(d[4:]) for d in days), team=sum(sum(d[4:8]) for d in days), runs=len(runs), limit=sum(x[2] for x in runs), checks=len(checks), refused=sum(not c[1] for c in checks))


# (norm, more is better, counted in cases); a change of a norm on the page has to be made here too
NORM = {"Принято с первого раза": (.7, 1, 1), "Отказы приёмки": (.15, 0, 1), "Расход на переделки": (.2, 0, 0), "Остановки по лимиту": (.02, 0, 1), "Обычный срок задачи": (.5, 0, 0), "Обычная цена задачи": ({"usd": 2.5, "tok": 9e5}, 0, 0)}


def verdict(c, unit="usd"):
    rate = lambda x, n, m=None: (x / n if n else None, n if m is None else m); mid = lambda v: (st.median(v) if v else None, len(v)); say, order = {}, []
    for k, (x, m) in {"Принято с первого раза": rate(c["first"], c["fin"]), "Отказы приёмки": rate(c["refused"], c["checks"]), "Остановки по лимиту": rate(c["limit"], c["runs"]), "Расход на переделки": rate(c["waste"], c["paid"], c["npaid"]),
                      "Обычный срок задачи": mid(c["leads"]), "Обычная цена задачи": mid(c["prices"])}.items():
        lim, up, cases = NORM[k]; lim = lim[unit] if isinstance(lim, dict) else lim
        if x is None or m < 5: say[k] = "Нет данных" if x is None else "Мало данных"; continue
        s = x if k.startswith("Обычн") else int(x * 100 + .5) / 100; far = (lim - s) / (1 - lim) if up else (s - lim) / lim
        say[k] = "Хуже нормы" if far > 1e-9 else "В норме"
        if far > 1e-9: order.append((bool(cases and abs(x - lim) * m < 5), -far, k))
    return say, [k for *_, k in sorted(order)]


num = lambda s: float(re.sub(r"[^\d,]", "", s).replace(",", "."))
near = lambda text, v: abs(num(text) - v) <= (.5 if v >= 10 else .005 if v >= .1 else .0005) + 1e-9
clean = lambda s: re.sub(r"^хуже нормы:\s*", "", s.strip())


def click(b, D, U):
    pg = b.new_page(viewport=dict(width=1360, height=900)); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:300])); L, V = pg.locator, lambda: pg.locator("#view").inner_text()
    go = lambda h="": (pg.goto(U + h), pg.reload()); tab = lambda t: L("nav a", has_text=t).click(); here = lambda: L("nav [aria-current]").inner_text(); lead = lambda: L(".lead").inner_text()
    table = lambda h: L("section", has=L("h2", has_text=h)).locator("table").first; row = lambda h: [clean(x) for x in table(h).locator("tbody tr").first.locator("th,td").all_inner_texts()]
    box = lambda e: tuple(round(v, 1) for v in e.evaluate("e=>{const r=e.getBoundingClientRect();return [r.x,r.y]}")); focus = lambda: pg.evaluate("document.activeElement.dataset.f||document.activeElement.id")

    def norms(name, c, unit="usd"):
        say, order = verdict(c, unit); ref = L("#ref .pill"); rows = table("Что исправлять")
        got = {k: L(".card", has=L("h3", has_text=k)).locator(".pill").inner_text() if k != "Отказы приёмки" else ref.inner_text() if ref.count() else "Нет данных" for k in say}
        ok(f"{name}: verdicts", got == say, (got, say)); shown = [x.strip() for x in rows.locator("tbody th").all_inner_texts()] if rows.count() else []
        ok(f"{name}: order of the list, {len(order)} rows", shown == order, (shown, order))
        ok(f"{name}: focus and its button", ("Фокус" in lead()) == bool(order) and L(".act").count() == bool(order), lead())

    def compare(name, a, z, p=""):
        c = count(D, a, z, p); tab("Обзор"); norms(name, c); r = row("Как было раньше" if p else "В каких проектах"); want = f"{c['first']} из {c['fin']}"
        ok(f"{name}: accepted {c['done']}, first try {want}", r[1] == str(c["done"]) and r[2].endswith(want), r)
        ok(f"{name}: share of redoing, limits", r[3] == f"{int(c['waste'] / c['paid'] * 100 + .5)}%" and r[4] == f"{c['limit']} из {c['runs']}", (r, c["waste"], c["paid"]))
        ok(f"{name}: price, spend", near(r[6], st.median(c["prices"])) and (near(r[-1], c["team"]) if a >= D["full"] else r[-1] == "неполный"), (r, st.median(c["prices"]), c["team"]))
        tab("Качество"); r = row("В каких проектах"); ok(f"{name}: refusals, cost of redoing", r[6].endswith(f"{c['refused']} из {c['checks']}") and near(r[7].split("%, ")[1], c["waste"]), (r, c["refused"], c["waste"]))
        tab("Расход"); ok(f"{name}: whole spend", near(L(".lead b").first.inner_text(), c["spend"]), lead())

    go()
    for k in (7, 30, 90):
        L(f"#seg [data-d='{k}']").click(); ok(f"button {k} days", L("#from").input_value() == back(k) and L("#to").input_value() == LAST); compare(f"{k} days", max(back(k), "0"), LAST)
    L("#seg [data-d=all]").click(); tab("Расход"); ok("all time: the whole account, by weeks", near(L(".lead b").first.inner_text(), D["units"]["usd"]["check"][0]) and "По неделям" in V(), lead())

    # any two dates, by the picker and by the keyboard
    L("#from").fill("2026-12-08"); L("#to").fill("2026-12-19"); ok("own dates: address, buttons released, a bar a day", "from=2026-12-08" in pg.url and "to=2026-12-19" in pg.url and not L("#seg [aria-pressed=true]").count() and L(".plot").first.locator(":scope>div").count() == 12, pg.url)
    compare("own dates", "2026-12-08", "2026-12-19"); L("#p").select_option("alpha"); compare("own dates, a project", "2026-12-08", "2026-12-19", "alpha"); shared, text = pg.url, V()
    other = b.new_context().new_page(); other.goto(shared); ok("the address opens the same view elsewhere", other.locator("#view").inner_text() == text)
    for junk in ("#tab=zzz&d=5&from=2026-99-99&to=x&p=нет такого&open=q|w&u=eur&n=-4", "#%%%", "#from=2030-01-01", "#tab=req&q=<img src=x onerror=alert(1)>"): other.goto(U + junk); other.reload(); ok("junk address " + junk[:24], other.locator(".lead").count() == 1)
    L("#from").fill("2026-12-22"); ok("from later than to: to follows", L("#to").input_value() == "2026-12-22")
    go("#from=2026-12-10&to=2026-12-27"); L("#to").focus(); pg.keyboard.type("15122026"); ok("a date typed by keyboard keeps the other end", "from=2026-12-10&to=2026-12-15" in pg.url, pg.url)
    go("#from=2026-12-15&to=2026-12-11"); ok("dates the wrong way round in the address", L("#from").input_value() == "2026-12-11")
    go("#from=2026-12-01&to=2026-12-02"); ok("no finished work: says so, offers all time", "ни одной задачи" in lead() and L(".ln[data-d=all]").count() > 0, lead())
    go("#p=outside-1&d=all"); ok("a project without AgentFlow: spend only", "нет AgentFlow" in lead() and not L(".card").count())

    # history, links in the page, units
    go(); tab("Модели"); tab("Качество"); pg.go_back(); one = here(); pg.go_back(); ok("back twice", (one, here()) == ("Модели", "Обзор"))
    L(".ln[data-p]").first.click(); ok("a project picked in the table", L("#p").input_value() == row("Как было раньше")[0] != ""); pg.go_back(); ok("back to all projects", L("#p").input_value() == "")
    L(".card .ln", has_text="На что уходят").click(); ok("the question of a card opens its tab at the top", here() == "Расход" and pg.evaluate("scrollY") == 0)
    go("#u=tok"); norms("tokens", count(D, back(30), LAST, "", "tok"), "tok")
    for t in ("Обзор", "Запросы", "Качество", "Расход", "Модели"): tab(t); ok(f"tokens, {t}: no dollar", "$" not in V())

    # nothing moves under the pointer
    go(); at = lambda: [box(L("nav a").nth(i))[0] for i in range(6)] + [box(L("#seg button").nth(i))[0] for i in range(4)] + [box(L("#theme"))[0]]; a = at(); moved = []
    for i in range(6): L("nav a").nth(i).click(); moved += [i] * (at() != a)
    for i in range(4): L("#seg button").nth(i).click(); moved += [f"d{i}"] * (at() != a)
    ok("tabs, periods, and header stay in place", not moved, moved)
    go("#tab=spend&d=all"); T = L("table").last; rows = T.locator("tbody tr:not(.sep):not(.kid)"); more = L(".more"); more.scroll_into_view_if_needed(); q = more.bounding_box(); xy = [q["x"] + q["width"] / 2, q["y"] + q["height"] / 2]
    pg.mouse.click(*xy); under = pg.evaluate("([x,y])=>{const e=document.elementFromPoint(x,y);return !!e.closest('.sep')&&!e.closest('button,a')}", xy); ok("more rows: 50, focus kept, a dead line under the pointer", rows.count() == 50 and focus() == "more" and under, (rows.count(), focus(), under))
    pg.mouse.click(*xy); ok("a second click opens nothing", not T.locator("tr.kid").count())
    o = T.locator(".ln[aria-expanded]"); o.nth(0).click(); o.nth(6).scroll_into_view_if_needed(); y = box(o.nth(6)); o.nth(6).click(); ok("a second task opens, the first stays, the row keeps its place", T.locator("[aria-expanded=true]").count() == 2 and abs(box(o.nth(6))[1] - y[1]) < 1, (y, box(o.nth(6))))
    pg.reload(); ok("both are in the address", T.locator("[aria-expanded=true]").count() == 2, pg.url); o.nth(6).focus(); pg.keyboard.press("Enter"); ok("Enter closes one", T.locator("[aria-expanded=true]").count() == 1)
    while more.count(): more.click()
    ok("all rows", f"Показано {rows.count()} из {rows.count()}" in V())
    go(); w = L("#fresh").evaluate("e=>e.offsetWidth"); L("summary").first.click(); pg.evaluate("scrollTo(0,400)"); a = at(); pg.evaluate("onVersion('2027-02-02T00:00:00')"); pg.wait_for_timeout(150)
    ok("new data: a button in its place, nothing else changes", w > 100 and L("#fresh").is_visible() and pg.evaluate("scrollY") == 400 and L("details[open]").count() == 1 and at() == a); L("#fresh").click(); pg.wait_for_load_state(); ok("the button loads them", not L("#fresh").is_visible())

    # search, tooltip, table of a chart, theme, copy, keyboard
    tab("Модели"); ok("no search where it finds nothing", not L("#ql").is_visible()); pg.keyboard.press("/"); ok("/ opens the search", here() == "Расход" and focus() == "q")
    L("#seg [data-d=all]").click(); L("#q").fill("backup"); ok("search, title escaped", 0 < rows.count() < 9 and "<b>command</b>" in T.inner_text(), rows.count()); L("#q").fill("zzzz"); ok("search finds nothing", "не нашлось" in V()); pg.keyboard.press("Escape"); ok("Esc clears", L("#q").input_value() == "")
    go("#tab=spend"); L(".plot>div").nth(20).hover(); ok("tooltip", L("#tip").is_visible() and "Всего" in L("#tip").inner_text()); L("summary").first.click(); cells = L("details table tbody tr td:last-child").all_inner_texts(); ok("table under the chart", abs(sum(map(num, cells)) - count(D, back(30), LAST)["spend"]) < 16)
    bg = lambda: pg.evaluate("getComputedStyle(document.body).backgroundColor"); x = bg(); L("#theme").click(); y = bg(); pg.reload(); ok("theme changes and stays", x != y == bg())
    pg.evaluate("void(navigator.clipboard.writeText=()=>Promise.reject())"); L("#link").click(); pg.wait_for_timeout(50); ok("copy without a clipboard: a field with the address", L("#toast input").input_value() == pg.url)
    go(); seen = []
    for _ in range(22): pg.keyboard.press("Tab"); seen.append(pg.evaluate("getComputedStyle(document.activeElement).outlineStyle"))
    ok("Tab: the focus is seen everywhere", "none" not in seen, seen); ok("every control has a name", not pg.evaluate("[...document.querySelectorAll('button,a,select,input')].filter(e=>e.offsetParent&&!(e.textContent.trim()||e.getAttribute('aria-label')||e.labels?.length)).length"))

    # requests
    go("#tab=req"); R = lambda: [x.split()[0] for x in L("tbody tr:not(.kid) th").all_inner_texts()]; ok("requests: waiting, open, closed", R() == ["REQ-003", "REQ-006", "REQ-004", "REQ-005", "REQ-002", "REQ-001"], R())
    L("#q").fill("REQ-002"); L("tbody .ln").click(); ok("what broke", R() == ["REQ-002"] and "Сломалось: T-012" in L("tr.kid").inner_text()); L("#q").fill("")
    L("#from").fill("2026-12-14"); L("#to").fill("2026-12-18"); ok("a past period: only its request", R() == ["REQ-002"], R()); go("#tab=req&p=beta"); ok("a project without requests", "запросов не было" in V()); go(); ok("two closed requests: few data", "1 из 2" in L(".card").first.inner_text() and "Мало данных" in L(".card").first.inner_text())
    text = ""
    for t in ("over", "req", "quality", "spend", "models", "data"): go(f"#tab={t}&d=all"); text += L("body").inner_text()
    ok("no NaN, undefined, long dash", not re.search(r"NaN|undefined|null|Infinity|—", text), re.findall(r".{20}(?:—|NaN|undefined|null).{10}", text)[:4]); ok("no script errors", not errs, errs)


# text 4.5:1; fills that carry data 3:1 against what is under them; nothing wider than the screen; targets of 44 px on a phone
LOOK = r"""()=>{const P=c=>{const m=c.match(/[\d.]+/g).map(Number);return m.length<4?[...m,1]:m},L=c=>{const f=c.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*f[0]+.7152*f[1]+.0722*f[2]},
 bg=e=>{for(;e;e=e.parentElement){const c=P(getComputedStyle(e).backgroundColor);if(c[3]>0)return c}return[255,255,255,1]},K=(a,b)=>{a=L(a);b=L(b);return(Math.max(a,b)+.05)/(Math.min(a,b)+.05)},out=[];
 for(const e of document.querySelectorAll('body *')){if(![...e.childNodes].some(n=>n.nodeType==3&&n.data.trim())||!e.offsetParent||e.closest('script,style,option'))continue;const r=K(P(getComputedStyle(e).color),bg(e));if(r<4.5)out.push('text '+r.toFixed(2)+' '+e.textContent.trim().slice(0,30))}
 for(const e of document.querySelectorAll('.plot i,.hb i,.m i,.sg i,.sc i,.lg i,.sp i,.sc b')){const r=K(P(getComputedStyle(e).backgroundColor),bg(e.parentElement));if(r<3)out.push('fill '+r.toFixed(2)+' '+e.parentElement.className)}
 if(document.documentElement.scrollWidth>innerWidth)out.push('wide '+document.documentElement.scrollWidth);
 if(innerWidth<700)for(const e of document.querySelectorAll('button,a,select,input,summary'))if(e.offsetParent&&e.getBoundingClientRect().height<43.5)out.push('small '+e.textContent.slice(0,20));return[...new Set(out)].slice(0,6)}"""


def look(b, U, theme):
    for w in (1360, 768, 390, 320):
        pg = b.new_context(viewport=dict(width=w, height=800), color_scheme=theme).new_page(); bad = {}
        for t in ("over", "req", "quality", "spend", "models", "data"):
            pg.goto(U + f"#tab={t}&d=all"); pg.reload(); r = pg.evaluate(LOOK)
            if r: bad[t] = r
        ok(f"{theme}, {w} px: contrast, width, targets on six tabs", not bad, bad)


if len(sys.argv) < 2:
    try: import playwright  # noqa: F401
    except ImportError: sys.exit("NOT RUN: Playwright is not installed (pip install playwright; playwright install chromium)")
    ps = [subprocess.Popen([sys.executable, __file__, p], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"}) for p in PARTS]
    out = [p.communicate()[0] for p in ps]; sys.stdout.reconfigure(encoding="utf-8"); print("".join(out)); bad = any(p.returncode for p in ps)
    print("FAILED" if bad else "ALL PASS"); sys.exit(bad)

from playwright.sync_api import sync_playwright
with tempfile.TemporaryDirectory(prefix="af-page-") as d, sync_playwright() as pw:
    D, page = made(), Path(d) / "dashboard.html"
    page.write_text((REPO / "stats/app/template.html").read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(D, ensure_ascii=False).replace("<", "\\u003c")), encoding="utf-8")
    b = pw.chromium.launch(); click(b, D, page.as_uri()) if sys.argv[1] == "click" else look(b, page.as_uri(), sys.argv[1]); b.close()
sys.exit(fails > 0)
