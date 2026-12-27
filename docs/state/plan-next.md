# Plan after 3.0.0

Template-owned working document (not copied into projects). The one open plan (decisions 2026-10-09). Status: R1 = 3.0.1, R2 = 3.1.0, and the statistics page of 3.1.1 shipped 2026-12-27; R3 is next.

Sections 0-2 (reading of the request, validation of each proposal against FPF, field incidents with evidence) name the owner's projects and are kept locally: `docs/state/private/original-3.1.1/plan-next.md`. In short: the plan was checked against FPF, a change enters only with an observed defect, and the defects came from "project A" (document analysis with project roles), later from three software projects.

## 3. Plan

### Order of work (the owner, 2026-12-27) - read this first

This section sets the order and replaces D4, D9, and D14. The sections below it keep the details; where they differ, this one wins. R1 (3.0.1) and R2 (3.1.0, page of the statistics rebuilt in 3.1.1) are shipped; R3 is next, R4 is not started.

#### Owner requirements and where they come from

| ID | Requirement (the owner, 2026-12-27) | Requests and earlier items | Release |
|---|---|---|---|
| O1 | Formal findings do not hold work, unless a total check is ordered | Phase A 3; mutations export 2026-12-18; `2026-12-16-task-file-without-result-heading.md` | R1 |
| O2 | Owner request as an entity; every task knows its request; the owner gives feedback on what was delivered | Audit 2026-12-11 P1; I1-I3, E3 | R2 |
| O3 | Model grades and statistics of what each model copes with | `2026-12-11-cheapest-model-by-default.md`; T3 | R1 records, R3 decides |
| O4 | Use token caching on purpose | new | R1 |
| O5 | A worker gets only the MCP, skills, tools, and instructions its task needs | `2026-12-11-token-usage-per-attempt.md` part 2; Phase A 2 | R1 |
| O6 | Tokens of all participants, other projects included, from the request's creation to its confirmation | `2026-12-11-token-usage-per-attempt.md` part 1; T1, T2, T4 | R1 records, R2 sums |
| O7 | Check the remaining quota before every launch; one task at a time when short; no launch when it will not fit | `2026-12-12-token-budget-reservation.md`; Q1, Q2 | R3 |
| O8 | A timer starts the task after the quota reset, with a margin | Q3, L6, D5 | R3 |

#### Baseline (measured 2026-12-27)

Taken from `.runtime/T-*.json`, ledgers, Codex logs, and Claude session files of four projects; the table is kept locally (`docs/state/private/`). What it showed:

- It does not rank models: tasks differ in difficulty, a task is counted under its first attempt's model, and the cause of a rejection was not recorded. Without the cause no ranking is possible (M2).
- The start context of a worker is read again on every call and is a large part of all cache reads; a lean launch cuts it to about a third.

#### R1 = 3.0.1 and R2 = 3.1.0: shipped 2026-12-27

What they contain: `.agentflow/CHANGELOG.md`; why: `docs/state/decisions.md` 2026-12-27; the original lists: local, `docs/state/private/`. Left over from them, not lost:

- Time to readiness split into queue, work, waiting for the owner, and inactivity; median and 85th percentile per week (time from the first launch to acceptance is on the page since 3.1.1); counts of rejected tasks per request (E3). Reopen when requests of several weeks exist.
- Terms sweep over all texts: "owner" for role acts, no unqualified "request" (I4).
- Worker start context: 17k Haiku, 23k Sonnet, 10-12k Codex with the brief; the goals of 15k and 8k are not met, Sonnet's own prompt and tools take about 18k.
- Bureaucracy share of a task (T2 below).

#### 3.1.2: the statistics page after seven reviews (2026-12-27)

Seven agents reviewed the page; every remark was checked against the data and the code. Full list with figures, authors, and what was not taken and why: local, `worklog_for_anaysis/00_Сводка замечаний к дашборду.md`. Not started. Corrected on the same day after a second check: the update of a live project does not wait for the page. The page is counted anew from the source records on every build, so a later fix also corrects the past.

1. Done 2026-12-28: names of two of the owner's projects and a local path replaced in the current files (`decisions.md`, 2026-12-27, No data of the owner's projects in this repository). The published history stays as it is (the owner, 2026-12-28): what it names is acceptable, no other project may appear. Checked on 2026-12-28 against the full list of the owner's folders: no other project in the history or in the new commits.
2. Update one live project to 3.1.1 (`current-step.md`), beside item 3.
3. Counting errors:
   - a finished task without any launch record counts as accepted at the first try (`CH` in `template.html`): leave it out and say how many;
   - a task returned by its Tester is counted as a passed check: `read_checks` in `collect.py` does not read `verdict` and `blocking` of `verify.json`. Records before 3.0.1 do not have these fields: for them read `Verdict` from the Tester's Task File. Show returns by a Tester apart from acceptance refusals: added together, the share of refusals would jump after an update with no worse work;
   - tab «Модели»: open and cancelled tasks are in the denominator, and the heading and the table use two thresholds (10 and 5 tasks);
   - price by model: the full price of an accepted piece of work (checks, repeats, replacements, share of the Orchestrator), not the Developer's launches alone, which make a cheap model look several times cheaper than it is;
   - sums that cover a part only (price known for some tasks, projects with AgentFlow only) do not say so; launches that ended in an error other than a limit are shown nowhere, and a launch that ended normally can count as a limit stop; an empty task link `T-`;
   - weighted tokens of different models are added up: no total across models;
   - `dev/test_page.py` needs `locale="ru-RU"`: it fails on a computer with other settings.
4. Orchestrator: show its share (sessions in the project folder without a task of their own; an estimate, ordinary chats fall in too) and its effort (Claude Code writes `effort` and `thinking_tokens` on every call). The model stays the strongest one: the owner refused a trial of `standard` on 2026-12-27, because splitting needs the smartest model. Session level: `high` is proposed, not yet accepted. Vendor and independent measurements give a few points per level, and `xhigh` over `high` is uneven; none of them measures splitting. A replay of past goals on `medium`, `high`, and `xhigh` would, and waits for the owner's yes. The length of the context costs the Orchestrator far more than its thinking, so the ceiling of 3.0.1 in the live projects (item 2) comes first. Figures: `docs/state/private/orchestrator-effort.md` (local).
   Raising the effort without the human (accepted by the owner on 2026-12-28, not started):
   - a sixth command `.claude/commands/deep-split.md` with `effort: xhigh` in its header, called by the Orchestrator itself: find the cause, split or rewrite the task, run preflight and the Checks. Tested in Claude Code 2.1.358: `xhigh` from the next call to the end of the turn, then the session level again. `ultrathink` in a hook's text does nothing, and the docs name no hook that sets the effort;
   - after errors: `ledger.py set ... --status rejected` counts the rejections in the chain (`Notes: -> T-xxx`) with the causes `model`, `defect`, and `task-file`; on the second in a row it prints a direct order to call the command. The causes `limit`, `environment`, `owner`, and `template` do not count: more thinking does not cure them;
   - splitting a Stage: `roles/orchestrator.md` tells to call the same command before the Task Files of a Stage are written;
   - in a tool other than Claude Code the printed line names the file to read; its effort is not raised (not tested in Codex);
   - `CLAUDE_CODE_EFFORT_LEVEL` beats the command by the docs: it must not be set. The lists of "five commands" change (`install.md`, `GUIDE.md`, `CLAUDE.md`, `README.md`);
   - accepted when a `dev/` test shows the line on the second counted rejection and not on the first or after `limit`, and a live session record shows the level going up and back;
   - workers stay as they are (the owner, 2026-12-28): the Orchestrator sets their effort by the rule, the launcher raises nothing. That rule has to be single first: `tool-routing.md`, "Choosing the model", rule 3 says more effort before a stronger model, rule 4 says one tier up at once. The task history of four projects shows no gain from more effort for a Developer: the risk of the task decides. Proposed, not yet accepted: `medium` for every Developer, passed by the launcher (with `default` a tool takes the human's own setting, which can be `xhigh`), `high` for Testers, rule 3 goes. Figures: `docs/state/private/worker-effort.md` (local).
5. After 30-40 finished tasks on the new version, because all data so far is from 3.0.0:
   - first screen: spend by model (the data is in the page already), share of exact cost beside a price, less red, no card without data, one scale for the bars, colours of the tab «Расход», two links that lead to the wrong tab, "API list price" on «Обзор». The eight cards are the owner's order: fewer only with their word;
   - focus: "at the first try" and "spent on redoing" are one problem; a small lead names both; the unit does not change the result. Not by money lost: limits cost next to nothing and time and refusals have no price, so it would always say "redoing";
   - norms again: the price norm was taken from the data it judges. Another mark for norms without an outside reference, no verdict on differences that chance explains;
   - the time of 9 in 10 tasks by project, risk and kind, change by month, CSV, sorting, print.
6. A page to show others, without the names of projects and folders: earlier if the page has to be sent to someone.

Found by the same reviews outside the page, to be decided with R3:

- R3 is not built before the effect of 3.0.1 on returns is measured (below, "How we know it worked"); 3.1.0 shipped before that measurement.
- The model of the Orchestrator is named nowhere (`tool-routing.md` names only the tool): see item 4.
- Protocol, decision table, "verify fails": a replacement is not told to start from the code of the rejected task (`Resume: <SHA>`) when the approach was right.
- "The cheaper model goes first" compares only the prices of the models, not the cost of a return (Tester, Orchestrator, new Task File). Put it into the formula before R3 item 4 automates the choice.
- Two rules for the Tester contradict each other when the Developer ran on Codex: "Codex first" and "a different tool than the Developer" (`tool-routing.md`, rule 4). In the field the second one wins, so most checks run on Claude, which has no sandbox on Windows.

#### R3 = 3.2.0: quota, timer, model choice by statistics

1. **O7 Quota gate** (Q1, Q2) before every launch, for every window of the tool. Forecast = 80th percentile of past spend for the same model, role, and kind; under 5 records, the tier reserve. Free = remaining - open reservations - the Orchestrator's own reserve when it shares the account.

   | Condition | Mode |
   |---|---|
   | the whole ready batch fits, testers included | parallel, up to `maxParallel` |
   | the batch does not fit, one task does | one at a time, highest priority first |
   | one task does not fit | another allowed tool or model that fits; none: not launched, timer |
   | quota unknown | one at a time, with a warning |

2. **Reservations** in `live\` of the statistics folder, checked and written under one lock, so two projects cannot take the same remainder. Released at the end of the attempt or by timeout.
3. **O8 Timer** (Q3 plus L6). A held task gets `notBefore` = the reset time + 5 min. A one-shot Windows Task Scheduler entry runs `run-task.ps1 -Due`, so it works with no Orchestrator open. At that time the quota and preflight are checked again; still short means a new time. Never for the Deployer. One entry per task, removed after the run. Switched on per machine at install.
   - A worker finished with no Orchestrator open waits for acceptance; the next session starts from the list of finished tasks.
4. **O3 Model choice by expected cost.** For a kind of task, the cheaper model goes first when `P(cheap) > cost(cheap) / cost(next)`, where P is its first-try rate counted by M2 causes and cost is weighted tokens. Otherwise the next model goes first. Under 5 records, the Tool Routing table decides.
   - A failure with cause `model` goes one tier up and starts from the commit and findings of the first attempt, so its tokens are not all lost.
   - Preflight prints the choice and its basis (`luna: 7 of 9, 49k`). `models.py report` shows the table; the Orchestrator overrides it only with a reason.

#### R4 = 3.3.0: project roles

Phase 3 as written.

#### Deferred

Ponytail (`developer.md:7` already asks for the smallest change; no field loss from extra code seen); agent personas and Orca from the 2026-12-20 talk; carrying lessons between projects (worth a design, `requests/` does it by hand now); FPF terms sweep; `Size` (replaced by `Kind` plus statistics).

#### How we know it worked

Same measurement after R1 on the next project against the baseline above: start context 15k or less; no attempt lost to form; no chain with more than two returns; every rejection has a cause; no worker waits for the human. If R1 does not cut returns, R2 and R3 are reviewed before they are built.

### Phase 0 - now, read-only, no model calls

- S1 Quota sources, saved as redacted fixtures in `dev/fixtures/quota/` (first look of 2026-10-18 to confirm):
  - Claude Code: `~/.claude.json` `cachedUsageUtilization` (undocumented: five_hour, seven_day, per-model weekly slots, `fetchedAtMs`). Documented alternative: status line `rate_limits` (live only inside a session; needs a wrapper in the user's settings).
  - Codex: newest `~/.codex/sessions/**/rollout-*.jsonl` `token_count.rate_limits` (primary 300 min, secondary 10080 min, absolute `resets_at`; undocumented, present in all recent files; a second bucket can have null windows). Live alternative: `codex app-server` `account/rateLimits/read` (experimental).
  - Antigravity CLI: `agy -p "/usage" --output-format json` (changelog: no agent turn, no quota spent); field names and per-model entries confirmed by one run.
- S2 Per tool: which local file grows while a worker runs (basis for `-StallMin`: the longest silent interval of normal attempts in project A), where the model that ran is recorded, and whether tokens per attempt are recorded (Claude `~/.claude/projects/<worker folder>/*.jsonl`, Codex rollout `token_count.info`, agy `~/.gemini/antigravity-cli/brain`).

### Phase 2 - quota gate and deferred launch (3.1.0 if D4 keeps this order)

- Q1 `quota.py` reads files only: the Claude cache, the newest Codex rollout, and an agy snapshot that `run-task.ps1` writes from `agy -p "/usage" --output-format json`. Per tool a list of windows `{window, models, usedPct, resetsAt, source, asOf}`. `unknown` when the source is missing, unreadable, older than its freshness limit (per source in `models.json`, default 30 min, practice), or changed format. A window whose `resetsAt` has passed is read as 0% used (derived, marked so). Never reads credential files, never prints account names.
- Q2 Launch gate in preflight (A.21), per window of the launch tool (weakest link):
  - `pass`: every window keeps at least the reserve for the task's tier after the launch, counting attempts already running on that tool. Reserve per tier as a percent of each window in `models.json` (default `small` 5, `standard` 10, `strong` 25; practice, the rough forecast the human asked for, revised from Q5 data).
  - `block`: any window below its reserve, or the requested model absent from a known quota source (entitlement). The refusal names the window, used %, reset time, and the Tool Routing fallback.
  - `degrade` (unknown or stale): the launch goes on only while no other attempt runs on that tool, never from a deferral, and a fallback tool with `pass` is preferred; the attempt and the `-Wait` line say `quota=unknown`.
  - `abstain`: `-Manual` attempts and the Deployer.
  - Every decision with its windows is appended to `docs/tasks/.runtime/gate.log`. The Orchestrator's own tool windows are shown as a warning, never a block. `-Limits` prints the live table; protocol Launching workers 7: the human states limits only for a tool whose quota is unknown.
  - Checks (fixtures): "5h 100% free, weekly 1% left" -> block with the weekly reset; seven launches on one tool stop at the reserve or the cap; unknown never passes as free; agy Pro absent from the quota source -> block.
- Q3 Deferred launch, only when no allowed tool passes (Recovery 5 and `tool-routing.md:45`: fallback first). The Orchestrator sets the ledger `in progress` with `Notes: deferred until <t>` and runs `run-task.ps1 T-NNN <tool> -Defer`, which appends a plan entry to `docs/tasks/.runtime/deferred.jsonl` (append-only: `queued`, `launched`, `dropped`), not an attempt; `notBefore` = the latest reset among the blocking windows. `-Wait` also wakes at the earliest `notBefore` and re-runs preflight with the gate: `pass` -> a new attempt marked `fromDeferral`, line `T-NNN launched from deferral`; quota `block` -> a new `notBefore`; any other refusal -> `dropped` with the reason in the line. One open entry per task; never for the Deployer or `-Manual`. Protocol: the States table and Recovery 5 name the entry; the `-Wait` sentence "no model and no network" becomes "no model; network only for a tool's documented quota read". Check: placeholder fixtures launch the task once after the reset, never twice, reschedule while a window stays blocked, and drop the entry for a cancelled task.
- Q4 Activity and actual model (after S2). `-Status` and `-Wait` show `idle=<min>` since the last write to the log, the worktree, or the tool's session file; past `-StallMin` (default from S2) `-Wait` returns `T-NNN stalled idle=<min>`, a report, never a kill. At the end the launcher records `modelActual`; a mismatch goes into the `-Wait` line. Check: a fixture with Flash in the session file and Pro requested -> `model-mismatch`.
- Q5 Tokens per attempt: T1-T4 below ("Tokens").

Release: `CHANGELOG.md`.

### Phase 3 - project roles (3.2.0 if D4 keeps this order)

- R1 Role = one file. A project role is `docs/roles/<name>.md` with header lines `Base: developer | tester | deployer` and `Label: <Russian label>`; the built-in role files get the same lines (then `ROLE_RU` goes). No separate registry. The role file also states its losses against the base: which Result fields of the base it fills and which take `n/a - <reason>` (for example `Tests without the change` for a document auditor). Lookup `docs/roles/` then `.agentflow/roles/`; all mechanics through the base; `Independent check:` may name any role whose base is tester. No capabilities, no aliases. Checks: a `dev/` sandbox with researcher (developer), auditor (tester), analyst (developer) runs preflight, the prompt names `docs/roles/auditor.md`, verify finds the done auditor; a project without `docs/roles/` behaves as before.
- R2 Dashboard. Label and base from the role files; `build.py` emits `role` = label and `kind` = base label; Python and JS compare `kind`; role, status, and origin lists come from the data, unknown values appended with a default colour. Snapshot first. Check: the changed `build.py` on a copy of the `docs/` of project A with its roles shows the labels Исследователь, Аудитор, Аналитик in the filter and both pages load without JS errors (Playwright); the template sandbox page is unchanged.
- R3 One check function, run by preflight and as `gate.py roles` (the check after replacing roles that the human asked for): `Base:` in the closed list, `Label:` set, the loss line present, a ledger role without a file -> warning.
- R4 Ownership and update. Protocol "What goes where": `docs/roles/` is project-owned; project scripts live in the project (for example `tools/` at its root), never in `.agentflow/`. `install.md`: `docs/roles/` in the keep class; the update plan names a target for each foreign file in `.agentflow/` and lists the Task Files whose Checks call moved scripts (edited template files already go to Project rules by `install.md:51,57`). Check: the pilot on project A (D7).
- R5 Rules where agents read them: a Terms line and a short protocol section "Project roles" (the base follows what the role delivers: a commit -> developer, a check without changing the artefact -> tester, a deploy -> deployer; the role file names inputs, output, Result fields and losses; author and checker are different roles; after a change: `gate.py roles`, a dashboard build, one task cycle). `GUIDE.md`: a Russian how-to that points to the section. README: one line.
- P1 Profile. `.agentflow/templates/profiles/document-analysis/`: `researcher.md`, `auditor.md`, `analyst.md`, task skeletons, taken from project A without its subject matter, copied into `docs/roles/` once at install when the human picks it. Its README maps the cycle: statement, decomposition, assignment, acceptance - Orchestrator; execution - researcher; check - auditor; consolidation and conclusions - analyst, with an auditor check of the conclusions. Scope note: derived from one project (project A, 2026-10); revise after the second.
- P2 Lineage in the profile. Task skeleton `## Sources` (allowed sources, version or date, scope of each); Result `Sources used:`; auditor criteria: each source's scope covers the claim it supports (A.2.6 CC-USM-4), every critical conclusion cites a source, the conclusions match the audited data, the result is checked the way the human will use it.

Release: `CHANGELOG.md`; project A as the pilot of the update (D7).

### Tokens: spend, forecast, bureaucracy (with the quota release, by D4)

The human's requirements (2026-10-25): tokens of every task and request; a forecast in tokens before launch, tied to the model and effort (models and efforts cost differently, within and across vendors); the cost of handing over and accepting work, for the Orchestrator and for the workers (task, instructions, skills, files read); measured free or nearly free, accurate, undistorted.

Sources, read after the attempt by `gate.py` (Python over files, no model call, no network):

| Source | Claude | Codex | agy | Documented | Gives | Verdict |
|---|---|---|---|---|---|---|
| A. The tool's machine output | `claude -p --output-format json` (`stream-json` for per-call) | `codex exec --json` (`turn.completed` usage) | unknown, S2 | yes | totals by token type, model | primary for totals |
| B. Session files | `~/.claude/projects/<folder>/<session>.jsonl`: `message.usage`, `message.model` per call (dedupe by message id) | rollout: `token_count.info` (total, last, `model_context_window`), `turn_context` (model, effort) | `~/.gemini/antigravity-cli/brain`, S2 | no: format check, `unknown` on change (D3) | per call: phases, peak context, the model that ran | primary for phases and peak; cross-check of A |
| C. OpenTelemetry (Claude Code metrics, Codex `[otel]`) | | | | yes | per model and type | rejected now: a collector on every machine |
| D. The agent's own report (`/context`, `/cost`, `/status`) | | | | | | rejected: absent in headless runs; not evidence |
| E. Quota deltas | | | | | | rejected (§5): account-wide, confounded |

The field names of A and B are confirmed in S2 by one throwaway run per tool, saved as fixtures.

- T1 Spend record: done in 3.0.1 by the collector (`design-statistics.md`), which reads source B; the forecast (T3) and phases (T2) are to be added to its `attempts`.
- T2 Bureaucracy, by deterministic path rules over B:
  - Workers: start (the fixed prompt: system prompt, `AGENTS.md` / `CLAUDE.md`, skill list; the first call's input), instructions (calls whose tool results come from `.agentflow/`, the Task File, `docs/state/`, skill files), work (product files, checks), report (after the last product change: writing `## Result`). Per phase: tokens brought into the context (input growth between calls) and tokens spent (sum of calls).
  - The Orchestrator: its own session file, calls attributed to the `T-NNN` or `REQ-NNN` they name: writing the Task File, launch, acceptance (verify, reading the Result, review), memory; the rest "общее"; labelled estimate.
  - Bureaucracy share per task = worker start + instructions + report + the Orchestrator's calls for the task, of the task total.
- T3 Size and forecast.
  - Task File line `Size: S | M | L`, set by the Orchestrator from what is known when planning. S: 1-2 Allowed files, 1-2 acceptance criteria, up to about 5 files to read (a rename, a text fix, a one-function fix, a check of an S task). M: 3-6 files, 3-5 criteria (one feature piece with its tests). L: more than 6 files or several modules, bulk reading (tens of documents, extraction), or research; split when possible. Thresholds are practice, revised from data; preflight warns when the Allowed files or criteria count contradict `Size`.
  - At launch the forecast in tokens = median and 85th percentile of past spend, by token type, for the key tool + model that ran + effort + role + Size, with N; with N < 5 the key widens (effort, then role) and says so; no history -> "нет данных", Q2 tier reserves decide. Written into the attempt record, compared with the fact at the end.
  - Comparing models: tokens of different models are never summed raw (different scales). A weight per model in `models.json`: the vendor's list API price per 1M tokens by type, with source and date, shown as «условная стоимость»; we pay subscriptions (AF-Q02), and that subscription limits follow list prices is not documented.
- T4 Dashboard: tokens per model and weighted cost per task (all attempts), per request (the whole cascade: testers, successors, rejected tasks), per role, per model and effort; bureaucracy share for workers and the Orchestrator; forecast vs fact with the error per Size; peak context per attempt and per Orchestrator session (the rule "past about 150k, a fresh session").
- Checks (`dev/` fixtures): a Claude JSON output and its session file give the same totals; a repeated message id is counted once; a Codex rollout gives totals and the model and effort that ran; an unknown format gives `unknown`, never zero; a task with two attempts and a rejection shows both in its verify record; the forecast widens the key with N < 5 and says so; preflight warns on `Size: S` with 8 Allowed files.

### Later, with reopen triggers

- L2 The launcher sets ledger `in progress` when it launches a `ready` task: if the refusals repeat in the next project.
- L3 Other KPIs (Recovery Rate, Escaped Critical Defects, Waste Ratio), each with a C.16 card; owner request lead time and its counter-indicators come first (E3, E4).
- L9 Lead time split further: waiting for the owner (`blocked` with `OWN-###`) and waiting for quota (deferral entries): when the two-part split in E3 is not enough to see where time goes.
- L4 Q2 tier reserves replaced by T3 forecasts: after about 20 attempts per tool and tier.
- L5 Cherry-picked successors and the verify diff base: needs a design.
- L6 Windows Task Scheduler trigger for deferrals with no Orchestrator open (D5); Orchestrator resume after its own limit (D6).
- L7 Dashboard: `EDGE_STYLE` default, config for tool families, document prefixes, ID shapes: when a project hits them.
- L8 Verify enforces the finding format (`evidence:` / `steps:`): when a presence check would have caught an observed case.

## 4. Decisions for the human (recommended first; work goes on with it unless the human says otherwise)

- D1 Project roles folder: `docs/roles/` (recommended) or `docs/agentflow/`.
- D2 Document Analysis profile in the roles release as an optional skeleton (recommended) or after a second project.
- D3 Undocumented quota sources (Claude cache, Codex rollouts) with a format check and `unknown` on change (recommended), or documented sources only (Claude then only through a status-line wrapper in the user's settings; Codex app-server is experimental).
- D4 Order: 3.0.1 fixes, then the quota release, then the roles release (recommended: the human called the quota check critical, project A already runs a working local roles patch, and 3.0.1 already removes the costliest limit failures); or roles before quota.
- D5 Scheduler for deferred launches with no Orchestrator open: later, opt-in per machine (recommended), or in the quota release.
- D6 Orchestrator out of its own Claude limit: start from the existing rule (`tool-routing.md:45`: hand the role to Codex through `docs/state/handoff.md`) and design the resume later (recommended).
- D7 Project A as the pilot of the roles update, moving its local patches out of `.agentflow/` (recommended).
- D8 Forecast: practice reserves per tier now, replaced by measured spend later (recommended), or no forecast until measured.
- D9 Owner requests, traceability, and efficiency (I1-I4, E3, E4) in the quota release, right after 3.0.1 (recommended: lead time can be measured only for requests registered after I1 ships, so the earlier the better; the view is a new page part and does not wait for R2), or with the roles release.
- D10 Answered 2026-10-25: calendar hours; time to readiness and time to confirmation counted apart; waiting for the owner and inactivity shown apart; requests without tasks counted apart; deployment not included.
- D11 Answered 2026-10-25: no event journal; origin only in the ledger column; `Size: S/M/L` with a forecast in tokens per model and effort; bureaucracy of the Orchestrator and of the workers.
- D12 Answered 2026-10-26: token sources A + B, cross-checked (the tool's machine output for totals, session files for phases and peak).
- D13 Answered 2026-12-20: Phase A first, in its order: limits and branch archive; Orchestrator context ceiling and lean workers; tester verdict rubric with follow-ups; preflight (`## Result` heading, cherry-pick Allowed files, Checks dry-run on main) and the full suite after every merge.
- D14 Withdrawn 2026-12-27: the owner wants owner requests, token accounting, and forecasts; they are O2, O3, O6, O7. What stays deferred is listed in §3 "Order of work".
- D15 Answered 2026-12-27: requirements O1-O8; order R1 (3.0.1), R2 (3.1.0), R3 (3.2.0), R4 (3.3.0). The owner told to start R1. It replaces D4 and D9.
- D16 Answered 2026-12-27: no "received / not received". The owner gives feedback: what is good, what is missing and must be added, what to remove. The same request goes on in rounds. Shipped in 3.1.0.
- D17 Answered 2026-12-27 in substance: a deferred task starts by itself after the reset; means recommended: a one-shot Windows Task Scheduler entry, switched on per machine (replaces D5).
- D18 Answered 2026-12-27: the Orchestrator may waive a blocking finding with a recorded reason only for `Risk: low`. `risky` means high-risk and is not let through; `critical`, secrets, and data loss never.
- D19 Answered 2026-12-27: one statistics folder for all projects, chosen by the owner (not `%LOCALAPPDATA%`), with a dashboard; architecture in `design-statistics.md`.
- D20 Answered 2026-12-27: an inexact request cost is acceptable when its accuracy limit is shown; uncounted usage is redistributed and reconciled with the total; the method is reviewed regularly.
- D21 Answered 2026-12-27: agreed. Windows Task Scheduler entry `AI_statistics daily`, 09:00, no window, a missed run is made up; created and run once (exit code 0).
- D22 Answered 2026-12-27: the wishes came as a mockup from ChatGPT and in chat (six tabs, any dates, anti-slop rules). Shipped in 3.1.1; what was not taken and why: `decisions.md`.
- D23 Answered 2026-12-27: agreed, with a limited scope. Protocol, Standing production approval: until the end of the day; Task File deploys of accepted commits to the named services; never a server change, production data, a first deploy, another project; a rollback ends it (this last limit is the template's, not the owner's word).
- D24 Answered 2026-12-27: agreed. `AGENTFLOW_STATS` is set for the owner's Windows user.
- D25 In use as proposed since 2026-12-27: norms and goals of the statistics (`design-statistics.md`, Norms). The owner told to merge and did not comment on single norms; the page calls them proposals. Look at them again with the owner after a month of projects on 3.1.

## 5. Rejected, with reasons

Tool probe command (spends quota; Q2 checks quota and entitlement for free); new state families (exist); role `capabilities` / `execution` / `verification` (no consumer); a separate `roles.json` registry (base and label belong to the role file, A.10); `validate.py` (composes into `gate.py`, name collision); role aliases and an "archived" label (not observed); a "different tool or model for every risky task" rule for project roles (no observed escape; `critical` already demands it); quota deltas per attempt (account-wide, confounded by parallel work); `min()` across windows as arithmetic (different scales); C1-C8 classes (one project); deleting optional template parts (breaks the next update); a classifier model for stalls (decision 2026-10-07 stands; idle time is deterministic); request kinds `feature` / `bug` / `change` at intake (a bug is known only after a reproduction; new vs change follows from the spec); a route field in the request register (shown by what follows; B.4.1 is Draft); registering internal findings as owner requests (wrong performer); merging owner requests into the owner journal (different act types, writer, readers); renaming every "the human" (it stays for the person, "the owner" for role acts); a separate event journal (a second history next to the ledger and git, the owner 2026-10-25); an origin line in the Task File (a second copy of the ledger column); the agent's own token report and `/context` / `/cost` (absent headless, not a carrier); OpenTelemetry for now (a collector per machine); raw token sums across models.

## 6. Checks of this plan

- Independent FPF review by a fresh session (Opus), 2026-10-18: 20 findings (1 blocker, 10 major, 9 minor). Taken: all, except keeping `gate.py roles` as a command (the human asked for a check after replacing roles). Main changes: `-Wait` returns on a running attempt's limit (F1), a parallel cap (F7), reserve per window and tier with a basis, a narrowed `degrade`, an entitlement block, the Orchestrator's tool as a warning (Q2), deferral within the protocol's ledger and fallback rules (Q3), measured tokens instead of quota deltas (Q5), role losses stated in the role file (R1), role rules in the protocol (R5), the finding-format enforcement moved to L8.
- Reference check by a second session (Sonnet), 2026-10-18: about 115 citations, 14 corrected.

## 7. Carried from "Open items after 3.0.0"

1. Pilot: project C with the skill `integrate-agentflow` (brownfield); project A already gives 3.0.0 field evidence (greenfield install).
2. The fork `vcherstar/AgentFlow`: talk to the author before reusing anything (MIT, attribution); if its `tests/` comes in, the `dev/` scripts move there.
3. Should `-Cleanup` also remove the worktree and branch (today Git rule 6)?
4. Stall detector: deterministic idle time in Q4; the classifier stays rejected.
5. On GitHub: 3.0.0 since 2026-10-09, 3.0.1 to 3.1.1 since 2026-12-27, a tag for each; the fork is not affected until its owner syncs.
6. `integrate-memory` stays separate; the old template `ai-project-memory-pankin` stays where it is (moving it to `_templates/old/` was offered and not answered).
7. Later: the platform project names the deploy session per product project; dashboard owner-tasks view and `Spec`, `Model`, `Risk` columns; optional independent spec review before G2 / G3.
