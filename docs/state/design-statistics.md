# Design: AI statistics store and dashboard

Part of `plan-next.md` (O3, O6, O7, O8; items M1, R2.4, R3.1-R3.3). Status: built 2026-12-27, requests added in 3.1.0, page rebuilt in 3.1.1. Source: `stats/` of the template; checks: `dev/test_stats.py` (collector), `dev/test_page.py` (page); how to use it: `stats/README.md`.

Folder: chosen by the owner, outside every project; its path is in the user variable `AGENTFLOW_STATS`.

## Owner requirements (2026-12-27)

- One folder on the computer for all projects.
- Agents of different projects with the same roles may work and write at the same time.
- A dashboard a person can read, refreshed without effort.
- The cost of a request may be inexact in places if the accuracy limit is shown. Tokens not counted directly are redistributed, and the whole is reconciled with everything seen. The method is monitored and refined regularly.

## Decision: agents do not write statistics

Claude Code and Codex already write exact usage into the session file of each run, and AgentFlow writes attempts into the project's `.runtime`. Each of these files has one writer, so parallel agents never meet. A collector reads them and is the only writer of the folder.

| Measured on this folder | Result |
|---|---|
| 8 processes appending to one shared file, 480 records, each written in two steps | 368 readable, 65 broken lines |
| the same, one file per record | 480 of 480, but reading them back took 4 s |
| 8 processes replacing one file (a page) | 13-22 of 60 replacements refused per process |
| 4 collectors started at once | one ran, three left at once; store intact |
| full pass over all sessions of the computer | 3-8 s |

Rejected: one shared append file (loses data); one file per event (slow to read, nothing gained once the collector is the only writer); SQLite in the folder (OneDrive syncs a database file in the middle of a write); reports written by the agents (cost tokens, not evidence).

## Storage

```text
AI_statistics\
  dashboard.html        the page, data inside, opens with a double click
  version.js            build time; an open page shows a button when it changes
  Обновить.cmd          manual refresh
  app\                  collector, page template, prices.json (list prices with source and date)
  store\                usage-<month>.<pc>.jsonl, attempts-<month>.<pc>.jsonl, projects.<pc>.json; requests.<pc>.jsonl; since.<pc>.txt
  live\                 reservations of quota (R3), one file each
```

- `usage`: one row per session, day, model, and set of named tasks: tokens by type, calls, start context, project, own task. A prompt above the size where the vendor charges more is a row of its own.
- `attempts`: project, task, base role, kind, risk, model asked and model that ran, times, outcome, decision, cause (M2), session. The project role joins in R4; the request comes from the ledger column `Origin`. Attempts before 3.0.1 have no session id: the session of that task that began with the attempt is taken.
- `requests`: one line per round: project, `REQ`, status, times (received, ready, feedback), cost by class in both units. Built anew on every pass from the project's register, ledger, and `usage`; read by `ledger.py request show`.
- `since`: the day of the first pass on that computer. Claude Code keeps a session 30 days after its last use, so the spend is complete from 30 days before that day. The page marks earlier spend as incomplete and gives a price only for tasks that began later and whose sessions are all there.
- To show the page on another computer, `dashboard.html` alone is enough (checked offline, 2026-12-27). It names every project of the computer, also those without AgentFlow. Projects, tasks, and requests are read from the project folders on every pass, so a build elsewhere would lose their names and states.
- Numbers and names only: no prompts, answers, task texts, or secrets.
- Key = tool + session + day + model + tasks. A session read again replaces all its rows; a session whose file is gone or has become shorter keeps them. Only files changed since the last pass are read: 1 s instead of 6-8 s.
- Each file belongs to one computer (`<pc>` in the name), so OneDrive has no conflict copies to make.
- A file is written beside the old one and swapped in, with retries while OneDrive holds it.
- The lock is a local file held by the process, so Windows frees it after a crash. A collector that finds the lock taken leaves a "run again" mark; the running one repeats its pass.
- `store\` is the only copy of old usage: Claude Code deletes session files after about 30 days. Codex packs old sessions to `.jsonl.zst`; reading them needs Python 3.14 or the `zstandard` package.
- Reservations are the only live exchange: check and reserve happen under the same lock. A reservation has an expiry time.

## Refresh

1. By itself: the launcher starts the collector at the end of each attempt and at acceptance; an open page shows the button «Есть новые данные, обновить» within 30 s. It reloads by itself only while nobody looks at it (a hidden tab): a reload closed tables and lost the place.
2. By hand: `Обновить.cmd`.
3. Daily by Windows Task Scheduler, so sessions of projects without AgentFlow are saved before they are deleted. Needs the owner's yes.

The page warns when its data is older than a day.

## Accuracy

The total is exact as far as the tools' own counters are; only the split between tasks is estimated. Every unit of usage falls into one class:

| Class | Rule |
|---|---|
| exact | the session belongs to one task: own folder of the worker |
| named | an orchestrator call names tasks, or a request and no task: split equally between them. An agent of another project: every call of the order that names our task or request |
| distributed | the call names none: the project's day is split between that day's tasks in proportion to their exact and named usage |
| not attributed | an AgentFlow project's day with no task |
| outside | projects without AgentFlow |

- Shown for each task, chain, and request: "exactly, at least X", "with distribution Y", share of exact.
- Reconciliation on every build: the sum of classes equals the sum over all sessions. A difference beyond rounding is shown as an error.
- Coverage: launches of 30 s or more that have no session are counted and shown.
- Not seen: claude.ai and ChatGPT chats, Antigravity (format not studied), other computers.

The share of each class per project is on the page, tab Данные и формулы.

How it gets more exact, in order of gain: the launcher records which task the Orchestrator is on from launch to acceptance; a message to another project carries `<project>#REQ-NNN` (3.1.0), Orchestrator work on a request names the `REQ` (3.1.0). Reviewed at the close of each Stage: the exact share per project must not fall, and the largest unattributed sessions are looked at.

Two units, switched on the page:

- Weighted token = one token of new input of the same model. Output 5 (older GPT 6), cache write 1.25 or 2, cache read 0.1, but 0.05 for Sonnet and Opus 5.5-5.6 and GPT-6.1-6.3, and 0.025 for Fable 5.1-5.2. It does not show the difference between models.
- Dollars at list prices, to compare models: `small` is 1/20 of `standard`. Subscriptions are not billed this way, and how they count a model or a cache read is not published.

Worker launches use the 5-minute cache: over past worker sessions it is cheaper than the 1-hour cache, because pauses longer than 5 minutes are rare.

## Dashboard

The collector gives rows (tasks with attempts and acceptance checks, requests, spend by day); the page counts every figure for the dates and the project the reader picks. So one build answers for any period.

Tabs: Обзор, Запросы, Качество, Расход, Модели, Данные и формулы (3.1.1; before: Обзор, Запросы, Задачи, Модели, Точность). What each answers: `stats/README.md`; every formula with its source and kind (fact, calculation, estimate): the last tab. Limits and reservations join in R3.

- Unit of work: a developer task with its checks, repeated launches, and the tasks that replaced it. It is finished when its last developer task is `done` or `rejected`, on the date of that change.
- At the first try = one developer task, one launch; a launch stopped by a limit or a tool error does not count against it.
- Spent on redoing = rejected tasks with their checks, and every launch of a task except the last. Not all of it is waste: a second launch may finish the first one's work.
- Acceptance refusals come from `T-NNN.verify.json`, sorted by the text of the problem into form, check, launch, scope, approval, other. "Independent check pending" is not a refusal. New wording in `gate.py` needs a look at `WHY` in `collect.py`.
- Defects after acceptance: requests of the kind `problem` with `--broke`. Before a project has 3.1.1 their absence means nothing, and the page says so.
- Models: a task counts for the model that took it first; no ranking, shares only from five tasks.
- Look: colours of the owner's design system (`:root` in `template.html`), blue for work and spend, red only for losses and figures worse than the norm, green only for "within the norm". A table under every chart, contrast 4.5:1 for text and 3:1 for fills, 44 px targets on a phone, 40 px on a desktop, nothing moves under the pointer. The eight cards of Обзор are the owner's order (2026-12-27); before, the page had no tiles.

### Norms

Each figure = question, fact, norm, deviation, cause, action (the owner, 2026-12-27: "I look at the figures and do not understand whether this is bad or good, what question they answer, where the focus is"). `NORM` in `template.html` holds question, norm now, goal, and reason; the tab Данные и формулы prints them. Proposed 2026-12-27, not yet confirmed by the owner. The owner's own figures behind them are kept locally (`docs/state/private/`).

| Figure | Norm | Goal | Reason |
|---|---|---|---|
| Requests closed at the first showing | 70% | 85% | provisional, the bar of the tasks |
| At the first try | 70% | 85% | a proposal; agents' pull requests in open projects: 66% of features and 82% of documentation accepted, a softer measure (Pinna et al., MSR 2026) |
| Spent on redoing | 20% | 10% | people spend 40-50% on avoidable rework (Boehm, Basili 2001); the norm is half of that |
| Acceptance refused | 15% | 10% | a proposal, no outside reference |
| Refusals that name the form | 10% | 0 | since 3.0.1 the form never returns a task |
| Limit stops | 2% | 1% | a proposal, no outside reference |
| Usual time | 30 min | 15 min | a proposal for a small task without redoing |
| Usual price | $2.50 | $2.00 | a proposal at list prices; to be replaced by a norm per kind of task |
| Defects after acceptance | 10% | 5% | provisional; most teams have 8-16% failed changes (DORA 2025, read in a secondary source) |
| Check at the first try | 85% | 95% | a proposal: a check is simpler than the work |
| Context at start | 25k | 15k | 10-23k since 3.0.1 |
| Launches with a session found | 95% | 100% | below that a price is not to be trusted |

- Accepted tasks and total spend have no norm: they depend on how much was asked for. The first is compared with the days before, the second is answered by the price of a task.
- Focus = the figure farthest from its norm, as a part of what the norm allows; for "more is better" the failures are compared (40% where 30% are allowed). Counted figures with fewer than five cases above the norm go last: a few limit stops cost next to nothing and must not outrank tasks being redone.
- Fewer than five cases: "few data", no verdict. No record: "no data", never zero.
- Causes are read from the data (refusal reasons, recorded causes of repeats, the dearest redone tasks), not guessed. Until projects have 3.0.1, the cause of a repeat is "not recorded".

## Open

- Norms by kind of task (`Kind:` is recorded since 3.0.1): price and time of a feature and of a document are not comparable. After a month of 3.1 data, with the owner; the same review confirms or changes the norms above.
- On the owner's computer since 2026-12-27: the Task Scheduler entry `AI_statistics daily` (09:00, D21) and the user variable `AGENTFLOW_STATS` (D24). Projects start using the variable with AgentFlow 3.0.1.
- Antigravity sessions: format not studied.
