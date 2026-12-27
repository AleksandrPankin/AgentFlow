# Dashboard

A read-only view of the project for the human (Russian interface): what waits for the human, task table and filters (`out/index.html`), Gantt, Kanban by status (read-only, no dragging), timeline and links (`out/graph.html`). It never changes the project; it reads `docs/tasks/tasks.md` (Task Ledger), `docs/tasks/T-*.md` (Task Files), `docs/tasks/owner-requests.md` and `docs/state/owner-tasks.md` (if they exist) and git history. Template-owned: see `.agentflow/protocol.md`, section "Dashboard".

## Use

```
python .agentflow/dashboard/build.py                          # build out/index.html and out/graph.html, open either in a browser
python .agentflow/dashboard/serve.py [port]                   # local server http://127.0.0.1:8765 with the Refresh button
python .agentflow/dashboard/snapshot.py save "what changed"   # keep the current dashboard sources as version vN
python .agentflow/dashboard/snapshot.py list
python .agentflow/dashboard/snapshot.py restore vN            # roll the sources back (the current state is saved first)
```

Needs Python 3 and git. `out/` and `versions/` are local and git-ignored; everything else here is part of the template.

## Freshness

The dashboard is rebuilt on demand only, so without a request it can lag behind the ledger: by a whole Stage if nobody rebuilds it. This is deliberate. A page weighs about 2 MB (full task texts are embedded), and rewriting it after every ledger change is wasted work, more so in a cloud-synced folder.

- Button: with `serve.py` running, the refresh icon in the page header rebuilds both pages in full and reloads the current one. Opened as a plain file (double click) the page works but the button is disabled, because a static page cannot start Python.
- Command: `python .agentflow/dashboard/build.py`.
- Orchestrator: rebuilds when the human asks or a Stage closes (`.agentflow/roles/orchestrator.md`).
- Periodic (optional, not installed by default): a daily Windows Task Scheduler job running `python <project>\dashboard\build.py`.
- History: the timeline and Gantt come from git history of `docs/tasks/tasks.md` (in a project migrated from 2.x, history starts at the migration commit); until the Orchestrator commits the ledger, the current status is shown but the history lags.

`serve.py` listens on 127.0.0.1 only; its single action besides serving `out/` is `POST /rebuild`, which runs `build.py` with no parameters from the request; foreign Host/Origin is refused.

## Files

| File | Role |
|---|---|
| `build.py` | reads ledger, Task Files, owner requests (parser: `.agentflow/tools/owner_requests.py`), owner tasks, git; writes `out/*.html`; owns the data contract below |
| `serve.py` | local server for `out/` with the page's Refresh button |
| `template.html`, `graph_template.html` | the two pages; `__DATA__` and `__PROJECT__` are replaced by `build.py` |
| `common.css`, `common.js` | header, task card, shared helpers (inlined into both pages) |
| `filterbar.css`, `filterbar.js` | the filter panel (inlined into both pages) |
| `snapshot.py` | local versions of the dashboard sources, rollback |
| `UI-RULES.md` | interface rules this dashboard follows (Russian); read before changing it |

## Data contract (`build.py` -> pages)

The pages compare against these exact strings; change both sides together. The source of every value is the protocol's state vocabulary.

| Field | Source | Values shown |
|---|---|---|
| `status` | ledger `Status` | `ready` В очереди, `in progress` В работе, `review` На приёмке, `done` Принята, `rejected` Отклонена, `blocked` Заблокирована, `cancelled` Отменена (1.x words are mapped); an unknown word is shown as is, an empty one as «Не задано» |
| `role` | ledger `Role` | Разработчик, Тестер, Деплоер |
| `tool` | ledger `Tool` | agent that did the work: Claude Code, Codex, Antigravity, or the raw value / «Не указан» |
| `result` | Result `Outcome` (1.x: `Status`) | Завершено исполнителем, Частично завершено, Исполнитель заблокирован, Провал исполнителя, Откат выкладки, the raw text of an unknown value, «Нет отчёта». This is the worker's report, not acceptance |
| `check` | `Independent check` and tester `Verdict` | Тестер: pass / частично / fail, Тестер назначен, Нужен тестер, нет отчёта, Без независимой проверки, Не задано (старая задача), `—` for non-developer tasks |
| `origin`, `originWhy` | ledger `Origin`: `REQ-NNN.<round>` Владелец, `none - <reason>` Оркестратор; empty (older tasks): estimated from text, Владелец, Оркестратор, Тестер, Деплоер, with «(оценка)» in `originWhy` | who set the task, and the request with its round or the reason |
| `reqs`, `own` | ledger `Origin`; `OWN-###` in ledger `Notes` | requests of the task `[[id, round]]`; owner tasks it names |
| `waitsOwner` | a waiting task whose `Notes` name an owner task that is not closed, or (without an ID) `владел` / `owner` | boolean |
| top-level `requests` | `docs/tasks/owner-requests.md` | `id`, `title`, `status` (`ready` Ждёт твоего отзыва, `open` В работе, `confirmed` Закрыт, `withdrawn` Снят), `kind`, `rounds`: number `n` and the fields of the file by their Russian names |
| top-level `ownerTasks` | `docs/state/owner-tasks.md`, without comments and the journal | `id`, `title`, `mark` (space Ждёт тебя, `~` В процессе, `x` Выполнена, `-` Снята; an unknown mark counts as open), `section`, `fields` |
| `sizeCls` | commits `[T-NNN] ...` | док., S, M, L, XL, `—` |

Three different questions, three different fields: ledger `status` (is it accepted), `result` (what the worker reported), `check` (what the independent review found). «Завершено исполнителем» is not «Принята».

Links: `out/index.html#T-012`, `#REQ-003`, `#OWN-014` open the card of that task, request, or owner task.

The page header shows the project name: the name of the project root folder (the one that holds `.agentflow/`).
