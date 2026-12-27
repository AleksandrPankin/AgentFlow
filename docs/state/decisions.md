# Decision Log

Decisions about the AgentFlow template itself: why, and what was rejected. What changed per version: `CHANGELOG.md`. Add new decisions below; do not delete old ones without a reason.

## 2026-05-21

### AI Project Memory

Decision: baseline memory files: protocol, handoff, current-step, decisions, known-issues, session-log.

Why: long AI sessions lose context, repeat old errors, and forget why decisions were made. A short handoff is the entry point; details live in specialized files.

## 2026-10-01

### Team roles and single memory writer

Decision: four roles, Task Files in `tasks/`, Task Ledger `state/tasks.md`. In Team Mode only the Orchestrator writes Canonical Memory; workers write only their Result.

Why: several sessions updating handoff and current-step in parallel create conflicting versions of project state. Workers need their role and task, not the whole history.

### One task = one branch + one worktree, mandatory cleanup

Decision: each developer task gets branch `t-NNN-slug` and a worktree outside the repository and cloud sync; the main folder stays on the main branch and belongs to the Orchestrator; after merge the Orchestrator removes the worktree and the branch.

Why: on an earlier project 36 of 37 task branches with worktrees merged; the real problem was 33 merged worktrees left behind. Rejected: a no-worktree rule (loses parallel work).

### Tool routing by fit and budget

Decision: the Orchestrator picks the tool per task from `roles/tool-routing.md` and the limits the human reports; the choice is written in the Task File and ledger.

Why: tools differ in strengths and token cost; spending the most capable tool on mechanical work wastes limits.

## 2026-10-03

Context: an audit against the First Principles Framework (FPF) found rules that the scripts did not enforce, overloaded status words, evidence that was overwritten, and template history mixed into project memory. FPF was used as a reference, not as a target: a principle was applied only where it fixed a concrete defect.

### Enforcement before prose

Decision: prefer code enforcement, then structured fields, then one canonical rule; no rule repeated across files.

Why: every audit defect of the form "the text says X, the tool does Y" came from a rule that existed only as prose. Rejected: more prompt instructions (more tokens, same gap).

### Review isolation instead of "read-only Tester"

Decision: the Tester works in a disposable checkout of the checked commit; the launcher compares the checked branch, worktree, and Task File before and after the attempt. Codex (sandboxed) is the first choice; Claude is a fallback guarded only by the end check.

Why: the Tester needs write access for test runs and its Result, so "read-only" could not be true; what matters is that it cannot change the artifact that is then accepted. Rejected: Tester only on Codex (no fallback when its limit ends).

### Production approval stays in the Deployer session

Decision: the Deployer asks the human in its own designated session and records `source=human target sha at`; the Orchestrator is not in the chain.

Why: an approval relayed by the Orchestrator was a record it could write itself. Rejected: an `approve.ps1` record file (an agent with a shell can write the file as well).

### Acceptance as an event, separate state families

Decision: one owner and one vocabulary per family (Task state, Process state, Outcome, role result, Stage state); acceptance is the ledger transition `review -> done`, allowed by `ledger.py` only after a passing `gate.py verify`. No separate "Decision" status.

Why: `done`, `failed`, `blocked` meant different things in five places. Rejected: a common `Claim` result for all roles (Developer, Tester, and Deployer produce different results).

### Pure logic in Python, side effects in PowerShell

Decision: `tools/gate.py` parses Task Files and runs preflight, end check, verify, and the Stage check; `tools/run-task.ps1` creates worktrees and checkouts and runs processes.

Why: with verify and attempt history the launcher would have become parser, verifier, state machine, and evidence store at once; Python logic is easier to test and is shared with `ledger.py`.

### Template-owned vs project-owned files

Decision: ownership list and install / update procedure in the protocol; `AgentFlow version` in `AGENTS.md`; the template's own `state/` and `docs/project-plan.md` are never copied; project tool notes live in Project rules.

Why: projects inherited template history as their own decisions, and updating `roles/` overwrote project edits in `tool-routing.md`.

### Language

Decision: machine-facing files in English; communication with the human in Russian, generated from the canonical rule, never stored as a second copy.

Why: Russian text costs about twice the tokens of English, and two copies of a rule drift apart.

## 2026-10-04

### Dashboard is template-owned, in `dashboard/` beside `tools/`

Decision: the human's read-only view (built from the ledger, Task Files, git) ships with the template as `dashboard/`, Russian interface (it is for the human; machine-facing files stay English), statuses mapped from the protocol's ledger words. Only sources are committed; `out/` and `versions/` are git-ignored. Local versioning (`snapshot.py`) stays so the dashboard can be changed and rolled back.

Why: it was crystallized on one real project and the entities and flow are the same in every AgentFlow project. `tools/` is for agents; this is for the human, so a separate folder. Rejected: shipping built pages (they are project data, not template).

## 2026-10-06

### Wake the Orchestrator with a blocking command, not a model loop

Decision: `run-task.ps1 -Wait` blocks in the shell and exits at the first finished task with one line; the Orchestrator runs it in the host's background mode (Claude Code `run_in_background`). Finished = process ended, or for interactive tools and manual attempts a valid `Outcome:` stable for a grace period. The launcher closes a finished interactive window as `exited`; a Developer only with a clean worktree at `Change`.

Why: an idle chat session never reacted to finished workers, and the human became the dispatcher (project B). Rejected: self-paced polling (a full model turn per tick), worker-to-Orchestrator messages (Claude-only), waiting for the human to type `/exit`.

### Result read by keyword for waking, strictly for acceptance

Decision: `gate.py result` reads `Outcome` and the role field tolerantly from the last `## Result` heading; `gate.py verify` stays strict. The difference is reported (`format=loose`).

Why: workers decorate fields (`**Outcome:** Completed.`) and quote the heading; a strict reader never woke (project B), a tolerant verify would weaken the evidence.

### The launcher owns Antigravity folder trust

Decision: add the worker folder to `trustedWorkspaces` before an `agy` launch, remove it with `-Cleanup` (testers: automatically), edit the JSON node-wise and atomically.

Why: the trust prompt for every new worktree blocked unattended runs, and the list grew forever. Rejected: trusting the parent `<worktrees>` folder (Antigravity matches exact paths only).

### Model per task as a tier, resolved by one table

Decision: Task Files name `Model: small | standard | strong` (or a listed id) and `Effort:`; `tools/models.json` maps them per tool, an env variable overrides per machine, preflight refuses what the table does not list, the attempt records what ran. No `Model:` line = no flag.

Why: workers ran on whatever the user-level settings said, unrecorded, and the Orchestrator had no cost lever (project B). A tier survives model releases; one table changes, not every Task File. Rejected: model ids in Task Files by default (stale on every release), ids in the script.

## 2026-10-07

### No classifier model in the template core

Decision: Result detection, preflight, and tier choice stay deterministic, free, and offline. A fast classifier with confidence scores (TypeSafe "Jeff", OpenRouter `typesafe/jev-router`, OpenAI Decisions API, from a video the human shared; claims not verified) is not taken. Possible later: an optional stall detector for `-Wait` on a silent worker's log tail, or an advisory guard on `## Checks` commands, never instead of the deny rules.

Why: the workers are CLI subscriptions, not OpenRouter; the router picks the cheapest adequate model, which conflicts with "strong" for risky code. Better fit: classification inside a product (for example message routing), decided in that project.

## 2026-10-09

Context: the human added a product definition layer (Vision, Brief, PRD, Architecture, gates, authority, document rules) drafted outside the template, plus field evidence from a live project (an owner task queue with an answer journal; the owner started a slice before its gates were approved). Checked against FPF (A.7, A.2.6, A.2.9, A.6.B, A.10, A.16, B.3.4, C.16, E.17, F.17) before integration; plan and findings: `state/plan-2.4.0.md` in git at `5f74ce3` (removed afterwards; open items in `state/plan-3.0.0.md`).

### Product definition is optional and lives in `docs/product/`

Decision: active only when `docs/product/00_INDEX.md` exists; skeletons in `templates/product/`, copied once, then project-owned. Process rules are stated once in the protocol; `05`-`08` are Russian explanations for the human, template-owned, updated in the same commit as the protocol section; agents read them only when asked.

Why: projects without product docs (brownfield, small tools) must keep working as before; per-project copies of process rules drift from the protocol. Rejected: copying `05`-`07` as project rules (two sources of one rule); merging Vision and Brief into one file (G0 and G1 are separate decisions).

### The human's word is final but non-blocking

Decision: agents run the gates, set items `PROPOSED` (implementable), and open an owner task; `APPROVED` only from the human's answer in the owner journal. The work waits for the human only on the blocking list.

Why: the human did not want to be the bottleneck; a late "not OK" costs rework, which the human accepted. Rejected: G0-G3 approval before any task (the live project skipped it in practice); owner tasks as Task Files with `Role: human` (launch, verify, `-Wait`, and the Stage check are worker machinery; a human act is not a worker's Work).

### One place per fact in the product layer

Decision: the gate register only in `00_INDEX.md`; the human's answers only in the owner journal; FR priority only in the FR block; AC points to its FR, not the reverse; no change-history tables (git); Architecture sections `AR01`-`AR10` (no clash with `T-NNN`); slice = Stage; a task links items through `Spec:`, never copies them.

Why: the draft stored approval in four places and status in two, which FPF A.10 / SSOT reading flagged as drift risk.

### Spec items are checked by code

Decision: `gate.py spec` lints items; preflight refuses a developer task without `Spec:` or with an item that is missing or not `PROPOSED` / `APPROVED`, and any `Allowed files` under `docs/product/`.

Why: enforcement before prose (2026-10-03). Rejected: deferring the check until after a pilot.

### Deploy through the platform project

Decision: the Deployer is an agent session of the platform project named in Project rules `## Deploy`; the Orchestrator requests; staging without the human when no server changes; production keeps the human's yes in that session (supersedes only the "session the human designated" part of the 2026-10-03 decision).

Why: the human's projects already deploy through one platform project with contract scripts. Considered and rejected by the human: production without a yes when a recomputed git-diff risk check is clean.

### Regression checks of the template's tools are committed in `dev/`

Decision: a sandbox matrix written for a release is kept as a script in `dev/` (template-only, never copied into projects), runnable without arguments; first one `dev/test_gate_spec.py`. If a `tests/` folder comes in with 3.0.0, the scripts move there.

Why: the 2.2.0 and 2.3.0 matrices lived only in a session's scratch folder and were lost; a later change to `gate.py` (the 3.0.0 path split) would have nothing to re-run. Rejected: waiting for the `tests/` decision (the script would be gone by then).

### FPF re-check: the product layer's rules held by code

Decision: an item is never implementable above the Vision / Brief front matter status (weakest link); `APPROVED (OWN-###)` names a done owner task; FR / NFR priority is a closed list; verify re-checks `Spec:` and stage fails on `STALE`; "main branch" is `main` / `master` and the main folder must be on it; verify records are committed; the owner journal records the channel of each answer.

Why: an FPF re-check of 2.4.0 (B.1 weakest link, A.2.9 speech act, A.10 evidence carrier, B.3.4 freshness) found rules that existed only as prose; a sandbox showed `APPROVED` without any journal row passing, an FR implementable under a `DRAFT` Brief, `main_branch()` returning the checked-out branch, and a mistyped `Must` read as "not Must". The code compares only IDs, Latin statuses, and the `[x]` mark. Rejected: reading what the human answered (Russian free text; it stays with the gate check and the human); a code check that the Orchestrator writes no product code (where product code starts is project-specific; accepted risk); failing verify when the Checks run tests the developer changed (the developer writes the test first by role, so it would fire on nearly every task; the Tester covers risky changes).

### One risk scale decides how a task is checked

Decision: a developer task names `Risk: low | risky | critical` by what its failure costs; the protocol (Task lifecycle, Flow 1) holds the only definition. `risky` and `critical` get a Tester who proves the tests fail without the change; `critical` (money, access, data, irreversible) also gets its acceptance test from a separate developer task on another tool or model, with the test files in `Do not touch`. Preflight and verify check the fields; the Orchestrator chooses the level, the human sees it in the plan.

Why: FPF defines no criticality levels; it asks for a declared characteristic with a scale (C.16; role characteristics such as `SafetyCriticality ∈ {SC0..SC3}` are only an example) and stronger evidence for higher levels (B.3.3: safety-critical needs validation as well). Industry standards grade by the cost of failure (IEC 61508 SIL, ISO 26262 ASIL, DO-178C DAL, IEC 62304 classes). AgentFlow had three overlapping lists (protocol, Orchestrator role, Tool routing). The human chose a Tester check for risky tasks and a separate acceptance test only for money, access, and data. Rejected: classifying risk from keywords in code (word forms; the judgement stays with the Orchestrator and the human); a separate acceptance test for every risky task (one more task per feature).

### Template working plans are deleted when their release is committed

Decision: one open plan file at a time (`state/plan-3.0.0.md`); a finished release's plan is removed after its commit, its result already in `CHANGELOG.md` and this file; the old plan stays in git history.

Why: two plans with finished sections next to open ones made it unclear what was still to do.

### 3.0.0 layout: the machine in `.agentflow/`, the project's knowledge in `docs/`

Decision: `.agentflow/` holds only what is the same in every project (protocol, install procedure, roles, tools, templates, guide, dashboard, changelog) and is replaced as a whole on update. `docs/` holds the project's knowledge in one flow: `product/` -> `plan.md` -> `tasks/` (Task Files, ledger, runtime) -> `state/` -> `runbook/`, plus `engineering-rules.md`; an update never touches it. In `AGENTS.md`, `CLAUDE.md`, and `.gitignore` AgentFlow owns only a block between `agentflow:start` and `agentflow:end`. The template repository mirrors a project; its own `docs/` is the template's memory. Supersedes the part of the 2026-10-06 decision that put project memory into `.agentflow/` as well.

Why: the human saw two `docs` folders at different levels and one flow cut in two (product in `docs/`, plan and tasks in `.agentflow/`). With memory inside `.agentflow/`, an update had to pick files inside one folder, the fragile copy the human had hit on a live project; with the split, an update replaces one folder and the blocks, and the project's requirements and state cannot break. The product explanations (`05`-`08`) left `docs/product/` for `.agentflow/guide/`, so no template-owned file lives in `docs/`. Rejected: all AgentFlow files including memory in `.agentflow/` (the 2026-10-06 plan); keeping 2.x paths and moving only the machine (data folders stay mixed with the code in the project root).

### Install by an LLM procedure, no script

Decision: install, update, migration, and repair are done by a session without a role following `.agentflow/install.md`, modelled on the human's skill `integrate-memory` (modes, reconnaissance, file classes, filling without inventing, placeholder check, report); Claude Code starts it with the new user-level skill `integrate-agentflow`, a thin pointer to `install.md`. The plan comes before any change, and the commit after the human's "ok" on the diff. `integrate-memory` stays unchanged as a separate function.

Why: the human does not trust scripts to merge a live project ("they can lose something by a mask"); the session must read both sides and merge. The procedure lives in the template so it changes with the version, and it is read only at install, so daily sessions pay no tokens for it. Rejected: an `install.py` with dry run and `--write` (proposed, declined by the human); the full procedure inside the skill (it would drift from the template version).

## 2026-12-27

### Only a real defect returns a task; the owner's word is needed for a total check

Decision: a task goes back on a `fail` criterion or on a blocking finding with a reason, an impact, and evidence; everything else is a follow-up. The Orchestrator may waive a blocking finding only for `Risk: low`, never a secret or data loss. `Check mode: strict` is the owner's order. After two returns in a chain the approach changes.

Why: in a field project a purely formal finding went round between Developer and Tester again and again. The owner: formal findings do not hold work; `risky` means high-risk and is not let through. Rejected: a limit on rounds that lowers `Risk`; a follow-up that covers a failed criterion (a tester could hide a defect in it).

### Workers get only what the task needs

Decision: no MCP server, plugin, skill, or web access of the human for a worker unless `Needs:` names it; the rules come as one brief, the same for every task of a role.

Why: the owner forbids passing what is not needed; the first call fell from 49k to 17-23k tokens (Claude) and from 23k to 10-12k (Codex), and it is read again on every call. Rejected: `plugin:<name>` as a whole (it brings unknown tools).

### Statistics are read from the tools' own session files, one folder per computer

Decision: `stats/` of the template is installed once per computer, never into a project; agents write nothing for it. Two units: weighted tokens and dollars at list prices. A daily run and a run after every attempt.

Why: agents' own reports cost tokens and are not evidence; Claude deletes its session files after about 30 days. Details: `docs/state/design-statistics.md`.

### A standing production approval for one day

Decision: the human may give the Deployer session one yes for the day; scope and limits are in the protocol, Standing production approval; verify checks the day, the words, and the time.

Why: the owner agreed on condition of a limited scope; one yes per deploy can hold a whole day of deploys. Rejected: an approval passed on by the Orchestrator or kept in a file (nobody could tell it from an invented one); server changes and production data under it.

### One register for owner requests; no owner task for the feedback

Decision: a request lives in `docs/tasks/owner-requests.md` from the words to the last feedback, in rounds. Four stored states (`open`, `ready`, `confirmed`, `withdrawn`); "in work" and "returned" follow from tasks and rounds. The feedback lines are in the register itself, not in an owner task `Подтвердить: REQ-NNN` as planned (`plan-next.md`, R2 item 3).

The feedback is stored twice on purpose: verbatim as a quote, and sorted into points. The file alone closes a request only when both «Добавить» and «Убрать» say that there is nothing; an empty line is not a yes.

Why: a second record of the same question would have to be opened, closed, and kept in step; the dashboard shows both kinds under one heading. No "not received" answer (the owner, D16). Words with nothing sorted into good, add, or remove are refused, so that a request is never closed by a guess. `declined` is dropped: only the owner ends a request.

### The origin of a task is one ledger column with the round

Decision: `Origin` = `REQ-003.2` or `none - <reason>`, the last column, because older readers take columns by position. The tool adds the round; testers, deploys, and successors inherit.

Why: the round makes the cost of each delivery visible; an origin in the Task File would be a second copy. Rejected: `T-NNN` as an origin (planned in I2): a finding fixed for a request belongs to that request, any other is `none - found by T-NNN`.

### Work of other projects is found by names in the order

Decision: in a Claude Code session of a project without AgentFlow, every call from the order (or the agent's own call) that names `<project>#REQ-NNN`, `<project>#T-NNN`, or a Task File of the project to the next order counts for that work, class "named". An order is a line of a person or a message of another session; skill texts, summaries, and task notifications are not. In a project with AgentFlow only the calls that name nothing, up to the first task notification: the rest is its own work. Two projects with the same folder name are told apart by the whole path or the registered name.

Why: no agent has to report anything. The sessions of an infrastructure project do much of their work for other projects. Rejected: `-MarkFinished -Session <id>` (planned): one more thing to forget.

### The statistics page shows quality and any dates (3.1.1)

Decision: six tabs around the questions "what was accepted", "what was redone and why", "what it cost"; every figure for any two dates. A defect found after acceptance is recorded once, on the owner's request of the kind `problem` (`request ready --broke`), not in a register of its own.

Why: the owner's mockup from ChatGPT (`AgentFlow_Operations_Dashboard.html`) asked for accepted work, repeats, failures, and lead time; most of them were already in the ledger, `.runtime`, and `verify.json`. Taken: those figures, facts kept apart from estimates, the formula table. Rejected: a synthetic-data mode, a block about one release, English names of the figures, a comparison of start context before and after.

A price is given only for tasks whose sessions are all there. Why: the first figures told to the owner were too low, because Claude Code had already deleted a part of the older sessions.

### Every figure of the statistics has a question and a norm (3.1.1)

Decision: a norm for now and a goal after it for each figure, a focus chosen by the page, a cause and an action from the data. Values, reasons, and the rule of the focus: `design-statistics.md`, Norms. The page never reloads under the reader.

Why: the owner could not tell from the numbers whether they were good or bad. Two steps, because one bar that nobody reaches today says nothing about progress.

Taken from the review the owner pasted (ChatGPT, 2026-12-27): the chain question, fact, target, deviation, cause, action; both steps, with nearly the same values as found here; cost of redoing by cause; "not measured" kept apart from zero. Not taken: that fewer refusals for the form would cut the cost of redoing by the same share: a refusal may cost one repeat or nothing, and most refusals that name the form had another reason too.

Rejected: norms in a settings file (one owner, one page; a line in `template.html` is enough); a statistical test for every verdict (a rule of five cases can be explained in one line).

### No data of the owner's projects in this repository

Decision: the repository is public. Names and paths of the owner's projects, their figures (spend, tokens, shares, times), and permissions given in them never go into a committed file, a commit message, or a tag. Such evidence lives in `docs/state/private/`, which git ignores; public texts say "project A" and what was learned. Before a push every new commit is searched, not only the last state.

Why: the owner's words on 2026-12-27: this must not happen. The commits of 3.0.1 to 3.1.1 were rebuilt without such data before the first push, so they differ from the ones the owner's computer had before.

Rejected: a second, private repository (two histories of one template to keep in step); a squash of everything into one commit (the versions would lose their tags).

## 2026-12-28

### The Orchestrator raises its own effort through a command

Decision: the Orchestrator runs on the strongest model. Its effort goes up to `xhigh` without the human in two cases: before the Task Files of a Stage are written, and after the second rejection in a chain with the cause `model`, `defect`, or `task-file`. The means is a command with `effort: xhigh` in its header that the Orchestrator calls itself; `ledger.py` counts the rejections and prints the order to call it. Planned: `plan-next.md`, 3.1.2, item 4.

Why: the owner's words: splitting needs the smartest model, and the effort is what is left to choose. A few points per level are measured by others, none of them for splitting, so the dear level goes only where an error costs most.

Rejected: Sonnet as Orchestrator (the owner, 2026-12-27); `xhigh` for the whole session (the price rises on every turn, the gain over `high` is uneven); a hook that sets the effort (Claude Code has none); the launcher raising the effort of workers after a failure (the owner, 2026-12-28).
