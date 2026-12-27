# Changelog

What changed in each AgentFlow version. Why it changed: the template's `docs/state/decisions.md` (before 3.0.0: `state/decisions.md`). The version of an installed project: `AgentFlow version:` in its `AGENTS.md`. Entries before 3.0.0 name the 2.x paths of their time.

## 3.1.1 - 2026-12-27

The statistics page says how the work goes, whether that is good or bad, and what to put right first; any dates.

- Norms: every figure has its question, a norm for now, and a goal after it, each with its reason (tab Данные и формулы). They are proposals to start from, checked against published studies. Fewer than five cases: no verdict.
- Обзор starts with the focus: the figure farthest from its norm, with its cause from the data and what to do. Then eight cards, the list of what to put right in that order, the projects against the norms, and whether redoing goes down.
- Page rebuilt: Обзор, Запросы, Качество (redone and rejected work, its cost by cause, why acceptance refused, defects found after acceptance), Расход, Модели (developer and tester apart; shares only from five tasks), Данные и формулы (every formula, its source, fact, calculation, or estimate).
- Dates: 7, 30, 90 days, all time, or any two dates; every figure is counted for them. Dates, project, unit, and search are in the address of the page. Dollars are the default unit.
- Before: tasks and requests of the last 60 days only. Now from the first launch; days before the first complete one (30 days before the first pass, `store/since.<computer>.txt`) are marked, and a price is given only for tasks whose sessions are all there.
- An open page no longer reloads itself: a button «Есть новые данные, обновить» appears in a place kept for it. Several tasks can stay open, and nothing moves under the pointer. Colours of the owner's design system.
- `ledger.py request ready --broke "T-012 | REQ-002 | none - <why>"`: a request of the kind `problem` names the accepted work that caused it. Asked for once per request.
- Template checks: `dev/test_page.py`, the page in a headless browser on made-up data (needs Playwright).

Update from 3.1.0: replace `.agentflow/`; copy `stats/app/` and `stats/README.md` over the installed statistics and run `Обновить.cmd`. The stored data stays.

## 3.1.0 - 2026-12-27

Owner requests: from the human's words to their feedback, with time and cost.

- `docs/tasks/owner-requests.md` (Russian): each thing the human asks for is `REQ-NNN` with their words verbatim. Delivered = `ready`; the human answers what is good, what to add, what to remove, in chat or in the file. Nothing to add or remove, said in words, closes it; anything else starts the next round of the same request, and what the human liked is kept for it. No answer is not consent and holds nothing. Written by `ledger.py request add | ready | feedback | reopen | withdraw | show`; `ready` is refused while a task is open or without a done one, feedback that the tool cannot sort is refused and printed, never dropped. `reopen`: a defect the agents found before the human answered.
- Ledger column `Origin` (last): `REQ-003.2` (request and round; several for a shared deploy) or `none - <reason>`. `ledger.py add` refuses a task without it once the register exists; a Tester, a Deployer, and a successor inherit it. Developer work on a request that is `ready` or closed is refused. An origin given later does not change `Updated`.
- Dashboard: block «Ждут тебя» with requests that wait for feedback and open owner tasks; cards of a request by round and of an owner task; filter «Запрос»; «Поставил» is read from `Origin`, an estimate only for older tasks. A task "waits for the owner" when its notes name an open `OWN-###` (before: only the word «владелец»), and no longer when that owner task is closed. Links to a task, request, or owner task; on a phone what waits for the human comes first.
- Statistics: tab «Запросы» with state, rounds, tasks, time to readiness, and cost per request, "exactly, at least" and "with distribution"; work without a request apart, and a line that adds up to the whole project. Agents of other projects are counted from the order or the call that names `<project>#REQ-NNN`, `<project>#T-NNN`, or a Task File of the project, to the next order; Claude Code sessions only. `ledger.py request show REQ-NNN` prints the cost.
- Template checks: `dev/test_requests.py`.

Update from 3.0.1: replace `.agentflow/`, create `docs/tasks/owner-requests.md` from the template, register the wishes that are still open, set `--origin` for open tasks. The ledger gains the column by itself. Copy `stats/app/` over the installed statistics.

## 3.0.1 - 2026-12-27

Fixes from the field: four projects on 3.0.0. Most lost time came from usage limits, formal returns, Task File mistakes found too late, and workers started with the human's whole setup.

- Workers start lean and with a brief. No MCP server, plugin, skill, hook, or web access of the human unless `Needs:` names it (`browser | web | mcp:<server> | skill:<name>`). The rules a role needs come as one Worker brief (`gate.py brief`), the same for every task of a role, before anything task-specific, so the prompt cache matches; Claude workers use the 5-minute cache. First call with the brief: Claude 49k -> 17k (Haiku) to 23k (Sonnet) tokens, Codex 23k -> 10-12k. Switch off: `AGENTFLOW_LEAN=0`. Antigravity CLI has no such switches and starts as before.
- Claude workers show their work: `--output-format stream-json`, one readable line per action in the window, every event in the log. Windows are titled `T-NNN <tool> <role>` and open minimized (`AGENTFLOW_WINDOW`).
- Usage limits are read from the tool's own output, never from a worker's text (`gate.py limit`, patterns in `models.json`), with the reset time. Limits of Claude that were missed before are found, and false alarms are gone. `-Wait` also reports `limit`, `stuck`, and `quiet` for a worker that is still running.
- Cleanup keeps the work: `-Cleanup` removes worktree and branch, saves uncommitted changes as a draft and unmerged commits under `archive/<branch>`; `Resume: start fresh` saves the draft first; files a Tester left in its checkout are kept. File names in any language and the human's own git diff settings do not matter; a file that cannot be saved stops the removal. Git-ignored files are not kept: `-Cleanup` names them.
- `-Accept`: verify, merge, ledger `done`, full suite (`Full test command:` in Project rules), cleanup; one at a time. A merge conflict changes nothing and leaves the task open; a merge finished by hand is accepted on the repeat. A red suite stops further merges until its fix (`-Accept -Fix`); `gate.py stage` runs it too.
- Formal findings do not return a task. A Tester writes `Findings:`; only `blocking` with a reason (`criterion | secret | regression | data-loss`), `Impact:`, and evidence does. Follow-ups are listed for the Orchestrator. A `fail` criterion returns the task with or without a finding; a `partial` or `unverified` one unless a follow-up names its ID. `Check mode: strict` (owner's order) makes every finding blocking. Waiver: `ledger.py waive`, only `Risk: low`, never a secret or data loss. After two returns in a chain: `Changed approach:`.
- The form of the Result and blank lines above `## Result` never cost an attempt.
- Causes: `ledger.py set ... --status rejected --cause`, `run-task.ps1 ... -Cause` for a new attempt; `Kind:` in the Task File. The attempt records the tool's session id, tier, kind, and cause for the statistics.
- Owner's model limits in Project rules `## Tool routing` (`forbid`, `max`, `default`, `allow`), enforced by preflight; `strong` for a developer needs `Risk: critical` or a failure with cause `model`. Tool routing starts at `small`; the Tester of a `risky` task is `standard` with high effort. Tiers: Haiku 5.5, Sonnet 5.6, Opus 5.6; Luna, Sol 6.2, Astra 6.3.
- Preflight: exactly one `## Result` heading, the last; one pattern per bullet; files of the commit a task starts from inside `Allowed files`; `## Checks` tried once on the main branch (a wrong path or option is refused, `(no dry-run)` and `expect-fail:` marks); never a lower `Risk` for a replacement; a cap of workers per tool (`maxParallel`). `ledger.py new T-NNN slug` makes the Task File from the template. Prose under `## Preflight` is no longer an error.
- Deploys: `On failure: rollback | fix-forward`, `Rollback:`.
- Standing production approval: the human may give the Deployer session one yes for a day. Only Task File deploys of accepted commits to the named services; never a server change, production data, a first deploy, another project; a rollback ends it. Recorded `source=human-standing ... given=<time> scope="<words>"`, checked by verify.
- Workers never ask and never wait: role files reworded, git prompts and background `gc` off in their environment.
- Verify refuses an empty change and a file moved out of a folder that is not allowed. Several `ledger.py` calls at once lose no row. A `## Checks` command that the project forbids does not run in the dry run either.
- Dashboard: works on Windows with a non-UTF-8 console, on unknown statuses and outcomes, and on an empty project. The view "Конвейер по статусам" is renamed "Канбан по статусам".
- Statistics of all projects on a computer: `stats/` of the template (collector, dashboard, price list), installed once into a folder of the owner. It reads the session files the tools write anyway; agents spend no tokens on it. With `AGENTFLOW_STATS=<folder>` the launcher starts it after every attempt.
- Template checks: `dev/test_gate_rules.py`, `dev/test_launcher.py`, `dev/test_stats.py`.

Update from 3.0.0: replace `.agentflow/` with no attempt running; attempts recorded by 3.0.0 still verify. Open developer Task Files need `Kind:`, deployer ones `Rollback:` (preflight names what is missing). Add `Full test command:` and the owner's model limits to Project rules. A local lean-launch patch and `AGENTFLOW_CLAUDE_ARGS` are no longer needed.

## 3.0.0 - 2026-10-09

Breaking: new layout; a project moves to it once, by the procedure below.

- Two folders. `.agentflow/` is the AgentFlow machine, the same in every project, replaced as a whole on update: `protocol.md` (was `docs/ai-handoff-protocol.md`), `install.md`, `roles/`, `tools/`, `templates/` (now with `task.md`, was `tasks/_template.md`), `guide/` (`GUIDE.md` and the product explanations, were `docs/product/05`-`08`), `dashboard/`, `CHANGELOG.md`. `docs/` is the project's knowledge in one flow, never touched by an update: `product/`, `plan.md` (was `docs/project-plan.md`), `tasks/` (Task Files, the ledger `tasks.md` was `state/tasks.md`, runtime `.runtime/`), `state/`, `runbook/` (with `screenshots/`), `engineering-rules.md`.
- `AGENTS.md`, `CLAUDE.md`, `.gitignore`: AgentFlow owns only its block between `agentflow:start` and `agentflow:end`; the project's text outside it stays. Project rules: outside the block or in `docs/engineering-rules.md`.
- Install, update, and migration are done by an LLM session that reads and merges files (`.agentflow/install.md`; Claude Code: skill `integrate-agentflow`): modes greenfield, brownfield, migrate, update, repair; plan before changes, the human's "ok" before writing and before the commit; project text is moved, never rewritten. No install script.
- Scripts use two roots: `.agentflow/` for their own files, the project root for `docs/`, code, and git. The launcher prompt names `.agentflow/roles/<role>.md` and `.agentflow/protocol.md`.

Migration from 2.x: run the skill `integrate-agentflow` in the project (or follow `<AgentFlow>/.agentflow/install.md`, mode migrate). It needs no running attempt. It moves `state/`, `tasks/`, `docs/project-plan.md`, `runbook/`, `screenshots/` into `docs/`, replaces `docs/ai-handoff-protocol.md`, `roles/`, `tools/`, `dashboard/`, `tasks/_template.md` with `.agentflow/`, removes `docs/product/05_*`-`08_*`, turns the AgentFlow part of `AGENTS.md` and `CLAUDE.md` into the block, replaces the 2.x `.gitignore` lines with the block, fixes old paths in open Task Files and Project rules, and applies the 2.x migration notes below that the project has not yet applied. The dashboard timeline of a migrated project starts at the migration commit.

## 2.4.0 - 2026-10-09

- Product definition (optional, active when `docs/product/00_INDEX.md` exists): new `templates/product/` with Vision, Brief, PRD, Architecture (`AR01`-`AR10`, ADRs in `decisions/`), readiness review `09_REVIEW.md` (the agent's report for the human), and explanations for the human `05`-`08` (gates, authority, document rules, traceability example). Russian content, Latin IDs and statuses. Protocol: new section "Product definition" (files, item format, Spec status `DRAFT` / `PROPOSED` / `APPROVED` / `STALE` / `SUPERSEDED`, gates G0-G5 per Stage, Change Impact, reading by ID).
- Owner tasks: `state/owner-tasks.md` (skeleton `templates/owner-tasks.md`), `OWN-###`, one action per task, journal of the human's answers. The human's word does not block the work, except the blocking list (keys and accounts, production deploy, server change, money beyond budget, new external access or personal data, irreversible action, feature outside the MVP). Protocol: new section "Owner tasks"; States rows "Spec status" and "Owner task".
- Task File: `Spec: <IDs> | none - <reason> | spike - <Q-ID>`; `Read first` entries `<file> - <IDs>` (the worker reads only those sections); criteria cite their `AC-###`.
- `tools/gate.py spec`: duplicate IDs, invalid statuses, Must FR without AC, AC without FR, status counts; an FR / NFR priority other than `Must | Should | Could | Won't | Later` is an error (a mistyped `Must` is no longer read as "not Must"); `APPROVED` names the owner task that approved it, `APPROVED (OWN-###)`, and that task is `[x]` in `state/owner-tasks.md`; an implementable item while Vision or Brief is `DRAFT` / `STALE` is an error. Preflight with Product definition: a developer task needs `Spec:`; every item exists and is `PROPOSED` or `APPROVED`, never above the front matter status of Vision and Brief (weakest link); no `Allowed files` under `docs/product/`. Without `docs/product/` preflight is as in 2.3.0. Regression check: `python dev/test_gate_spec.py` (`dev/` is template-only).
- `gate.py verify` re-checks a developer task's `Spec:` items (a spec changed during the attempt fails acceptance); `gate.py stage` fails on a `STALE` item named by a Stage task. Preflight, verify, and stage need the main folder on `main` / `master`; "the main branch" is now that branch, not whatever is checked out (also for the merge checks of a live Tester and the Deployer).
- One risk scale: a developer task names `Risk: low | risky | critical` by what its failure costs (protocol, Task lifecycle, Flow 1); it replaces the separate "risky change" lists of the protocol and Tool routing. `risky` and `critical` need `Independent check: tester`, and the Tester proves the tests fail without the change (`Tests without the change: fail | pass | n/a - <reason>`; `pass` there is never `Verdict: pass`, checked by verify). `critical` needs `Acceptance test: T-xxx`: a done developer task on another tool or model wrote the test, and its files are in `Do not touch` (checked by preflight; verify already refuses changes outside `Allowed files`).
- Verify records `tasks/.runtime/T-NNN.verify.json` are committed with the ledger: an accepted task keeps its evidence after a clone; attempts and logs stay local. Owner journal: column `Канал` (`file`: the human wrote it; `chat`: moved by the Orchestrator, quoted verbatim).
- Deploy: the Deployer is an agent session of the platform project named in Project rules `## Deploy`; the Orchestrator requests the deploy; staging without the human when no server changes; production keeps the human's yes in that session.
- Roles: Results get `Proposed spec changes:` and `Needs owner:`; the Orchestrator runs the gates, opens owner tasks instead of waiting, records answers in the journal. `AGENTS.md`: a worker reads only the sections "Starting a role session" names. GUIDE: product before development, tasks for the human, deploy.

Migration from 2.3.x: in `.gitignore` replace the line `tasks/.runtime/` with `tasks/.runtime/*` and `!tasks/.runtime/*.verify.json` (a folder rule cannot be re-included), then commit the existing verify records; add the column `Канал` to the owner journal; replace `AGENTS.md` above `## Project rules`, `docs/ai-handoff-protocol.md`, `roles/`, `tasks/_template.md`, `tools/`, `GUIDE.md`; copy `templates/owner-tasks.md` to `state/owner-tasks.md` if absent (a project with its own owner queue keeps it and adopts the format). Add `## Deploy` to Project rules if the project is deployed. Product definition: copy `templates/product/` to `docs/product/` only when the human wants it; a project that already keeps such documents elsewhere moves them to `docs/product/`, renames Architecture sections `T01`-`T10` to `AR01`-`AR10`, adds `- **Статус:**` lines to FR, NFR, ADR and `- **Приоритет:**` to FR, NFR, writes `APPROVED (OWN-###)` with the owner task that holds the human's answer, and sets the Vision / Brief front matter `status` (items under a `DRAFT` Brief are not implementable). Open developer Task Files get a `Risk:` line before their next launch (preflight refuses one without it); new developer tasks in a project with `docs/product/` need `Spec:`. Dashboard unchanged.

## 2.3.0 - 2026-10-06

- Task File fields `Model: default | small | standard | strong | <id>` and `Effort: default | low | medium | high | xhigh | max`. New `tools/models.json` maps tiers to each tool's model and lists the accepted ids and efforts (`verifiedAt`); per-machine override `AGENTFLOW_MODEL_<TOOL>_<TIER>`. No model id in the scripts.
- Launcher passes the tool's own flags (claude `--model` / `--effort`, codex `-m` / `-c model_reasoning_effort=...` replacing the same keys in `AGENTFLOW_CODEX_ARGS`, agy `--model` / `--effort`); absent or `default` = no flag, the command line as in 2.2.0. The resolved model and effort are recorded per attempt and shown in the launch line and `-Status`.
- Preflight refuses an unknown tier, an id the table does not list for the launch tool, an unknown effort, or an effort on a model without one (Haiku 4.5), with the valid values.
- `run-task.ps1 -Limits`: the last usage-limit hit per tool with its log line (`limitText`, usually the reset time).
- Tool routing: section "Choosing the model" (tier table, task kinds, rules, sources). Protocol: Launching workers rule 6 (the model is part of the launch). Orchestrator fills `Model:` and `Effort:`. GUIDE: how tiers and overrides work.

Migration from 2.2.x: copy `tools/` (with `models.json`), `roles/`, `tasks/_template.md`, `docs/ai-handoff-protocol.md`, `GUIDE.md`. Existing Task Files need no change (no `Model:` line = as before).

## 2.2.0 - 2026-10-06

- `tools/run-task.ps1 -Wait [T-NNN,...] [-PollSec 30] [-TimeoutMin N] [-GraceSec 20]`: blocks until a task finishes and prints one line (`T-NNN finished: attempt=... result=... Change|Verdict|Deployment=...`); no model, no network. Exit 0 finished, 3 timeout, 4 nothing to wait for. The Orchestrator runs it in the host tool's background mode and is woken when it exits, instead of polling `-Status`.
- `tools/gate.py result T-NNN`: Result class by keyword from the last `## Result` heading at line start: `completed`, `incomplete` (no valid role field), `blocked`, `failed`, `none`. Tolerant of Markdown decoration; a pasted format line (`completed | blocked`) does not count; `formatOk` tells whether strict verify will read the same. `-Status` shows the class.
- Interactive tools (Antigravity CLI) keep their window after the work: `-Wait` closes it as `exited` once the Result has a stable Outcome (a Developer only with a clean worktree at `Change`), so `gate.py verify` passes without the human. `-Stop` records `exited` when a valid Outcome exists, `error` otherwise.
- Antigravity CLI folder trust: the launcher adds the worker folder to `trustedWorkspaces` before the start and removes it with the new `-Cleanup T-NNN` (automatic for tester checkouts); other entries and keys are kept. Override path: `AGENTFLOW_AGY_SETTINGS`.
- Protocol: Runtime state rule 3 (waiting, finished, classes, closing), Launching workers rule 4 (pre-approved folder), Git rules rule 6 (`-Cleanup`), lifecycle row `incomplete`. Roles: Orchestrator waits with `-Wait`; workers add the `Outcome:` line last. Tool routing: how each host waits. GUIDE: keep the Orchestrator session open while workers run.

Migration from 2.1.x: replace `tools/`, `docs/ai-handoff-protocol.md`, `roles/`, `GUIDE.md`. No Task File or ledger changes. Remove project-level interim watchers and manual trust steps (Calbot: `AGENTS.md`, Tool routing).

## 2.1.0 - 2026-10-04

- New template-owned `dashboard/`: a read-only view for the human built from the ledger, Task Files, and git (`python dashboard/build.py` -> `dashboard/out/index.html`, `out/graph.html`). Task table with filters over every axis, task card, Gantt, timeline, dependency, successor and check links. Interface in Russian (it is human-facing); ledger statuses are shown as Russian labels.
- `dashboard/serve.py`: local server with a Refresh button in the page header that rebuilds both pages; the dashboard is rebuilt on demand only.
- `dashboard/snapshot.py`: local versions of the dashboard sources with rollback; `dashboard/UI-RULES.md`: rules for changing the interface; `dashboard/README.md`: files and the data contract.
- Protocol: new section "Dashboard"; `dashboard/` added to the template-owned list. `.gitignore` gets `dashboard/out/` and `dashboard/versions/`.
- Orchestrator role: rebuild the dashboard when the human asks or a Stage closes.

Migration from 2.0.x: copy `dashboard/`, append the two `.gitignore` lines, replace `docs/ai-handoff-protocol.md` and `roles/orchestrator.md`. No Task File or ledger changes.

## 2.0.0 - 2026-10-03

- Tester review isolation: a disposable checkout of the `Verifies` commit; the launcher fails the attempt if the checked branch, worktree, or Task File changed. Codex is the first choice for Tester tasks.
- Every attempt goes through `tools/run-task.ps1`; `-Manual` gates and prepares sessions a human starts (Antigravity IDE, Deployer, live Tester on prod).
- Production approval: the human gives it in the Deployer session; the Deployer records `Approval: source=human target=prod sha=<SHA> at=<time>`.
- New `tools/gate.py`: preflight, end-of-attempt check, `verify` (acceptance evidence), `stage` (Stage check on the main branch).
- Attempt history in `tasks/.runtime/T-NNN.json`, one log per attempt; global launch lock.
- State families: Task state, Process state, Outcome, role result (Change / Verdict / Deployment), Stage state. Acceptance is the ledger transition `review -> done`, allowed only after a passing verify.
- `tools/ledger.py`: enforced transitions, `Updated` column, `done` needs a passing verify, `rejected` / `cancelled` need notes.
- Template and project separated: ownership list and install / update procedure in the protocol; the template's own `state/` and `docs/project-plan.md` are not copied; guide moved to `GUIDE.md`.
- Machine-facing instructions in English; human communication in Russian.

Migration from 1.x:

- Task File fields: `Checks: T-xxx, commit <SHA>` -> `Verifies: T-xxx @ <SHA>`; `Environment:` -> `Target:`; deployer `Deploys: <SHA>`; `Prod approved by human:` removed; section `## Environment setup` -> `## Setup`; section `## Review before merge` -> field `Independent check: tester | none - <reason>`.
- Result: `Status:` -> `Outcome: completed | blocked | failed` plus `Change:` (developer), `Verdict:` and `Criteria:` (tester), `Deployment:` (deployer).
- Ledger: `rework` -> `rejected` (successor in Notes); the `Updated` column is added automatically.
- Process states: `completed` -> `exited`, `failed` -> `error`.
- Stage status: `done` -> `closed`, `pending` -> `planned`; `Result:` -> `Exit criteria:`.
- Finish or re-issue open tasks after updating: a running 1.x attempt has no attempt history.

## 1.2.0 - 2026-10-02

- Launch preflight with project `## Preflight` deny / require rules, `## Checks` section, production opt-in through `AGENTFLOW_TARGET`.

## 1.1.0 - 2026-10-02

- Launcher and ledger defects found migrating a live project fixed.

## 1.0.0 - 2026-10-01

- Team layer: four roles, Task Files, Task Ledger, `/start-role`, tool routing, `tools/run-task.ps1`, `tools/ledger.py`, on top of the base AI Project Memory (2026-05-21).
