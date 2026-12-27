# AgentFlow Protocol

Purpose: keep project context across long AI-assisted work, tools, and sessions: one session, or a team of role sessions.

This file is the single source of truth. Entry points (`AGENTS.md`, `CLAUDE.md`, `.claude/commands/`), role files, README, and the guide point here by section name instead of repeating rules. Scripts in `.agentflow/tools/` enforce it; a script that disagrees with it is a defect in the script. Change a rule here, once.

## Terms

- Canonical Memory - the official project state: `docs/state/`, `docs/plan.md`, `docs/runbook/`. One writer: [Roles and memory ownership](#section-roles-and-memory-ownership). Files: [What goes where](#what-goes-where).
- Single Mode - a session without a role; it works and writes Canonical Memory itself. Team Mode - sessions started with a role ([Starting a role session](#section-starting-a-role-session)).
- Role file - instructions for one role in `.agentflow/roles/`: [orchestrator](roles/orchestrator.md) (splits goals into tasks, decides on Results, the only writer of Canonical Memory in Team Mode) and the workers [developer](roles/developer.md) (changes code for one task), [tester](roles/tester.md) (checks one task), [deployer](roles/deployer.md) (deploys one accepted commit).
- Task File - one unit of work for one worker, `docs/tasks/T-NNN-slug.md`, written by the Orchestrator from [.agentflow/templates/task.md](templates/task.md). Its `## Checks` are the exact commands that prove its `Acceptance criteria`; the worker and acceptance run them verbatim.
- Result - the `## Result` section of a Task File, written by its worker: `Outcome` plus the role result ([Task lifecycle](#section-task-lifecycle)); format in the role file.
- Attempt - one launch of a worker for a task, recorded by the launcher ([Runtime state](#runtime-state)).
- Worker brief - all rules one role needs (its role file, Standing rules, Roles and memory ownership, for a Developer Git rules), built from these files by `gate.py brief` and given to the worker at launch, so that it does not read this file.
- Finding - one line of a Tester's `Findings:`: `blocking` (reason, Impact, evidence) returns the checked task, `follow-up` does not ([tester](roles/tester.md), Findings).
- Task Ledger - [docs/tasks/tasks.md](../docs/tasks/tasks.md), one row per task. Stage - one roadmap step in `docs/plan.md`; each task belongs to one.
- Tool Routing - [.agentflow/roles/tool-routing.md](roles/tool-routing.md): which tool takes which task; read by the Orchestrator only.
- Project rules - the project's own rules: `docs/engineering-rules.md` or `AGENTS.md` outside the AgentFlow block; never overwritten by a template update. They name the `<worktrees>` folder and the `Full test command:` (or `none - <reason>`), and may hold `## Preflight`, `## Tool routing` (the owner's model limits), and `## Deploy`.
- Owner task - `OWN-###` in `docs/state/owner-tasks.md`: an action or decision only the human can give; the work goes on around it except for the blocking list ([Owner tasks](#section-owner-tasks)).
- Owner request - `REQ-###` in `docs/tasks/owner-requests.md`: what the human asked for, in their words, with their feedback on what was delivered. A round = one delivery of it: from the words to the feedback. A request comes from the human; an owner task goes to the human ([Owner requests](#section-owner-requests)).
- Product definition - the product's own documents in `docs/product/` (Vision, Brief, PRD, Architecture, ADRs, readiness review); active when `docs/product/00_INDEX.md` exists ([Product definition](#section-product-definition)). Spec item - one ID block in it (`FR-012`, `AC-012`, `ADR-006`); a Task File names its items in `Spec:`. Product gate - G0-G5, a readiness check of one slice (a Stage) run by agents, with the human's word coming later through an owner task; not a `gate.py` check.
- Review isolation - a Tester cannot change the Developer artifact it checks: it works in a disposable checkout of the `Verifies` commit, and after the attempt the launcher checks that the checked branch, worktree, and Task File did not change. Codex enforces it with a sandbox; for Claude only that end check guards it.

## What goes where

Two folders. `.agentflow/` is the AgentFlow machine, the same in every project: this file, roles, tools, templates, the guide, the dashboard; template-owned, replaced as a whole on update ([Installing or updating AgentFlow](#section-installing-or-updating-agentflow)); change it only to fix the template itself. `docs/` is the project's knowledge in one flow, product -> plan -> tasks -> state -> runbook; project-owned, an update never touches it.

- `docs/state/handoff.md` - short transfer note for the next session.
- `docs/state/current-step.md` - only the next practical action.
- `docs/state/session-log.md` - chronological work history.
- `docs/state/known-issues.md` - failed attempts, dead ends, false hypotheses, constraints; dated, with when to look again.
- `docs/state/decisions.md` - important decisions: why, and what was rejected.
- `docs/tasks/tasks.md` - Task Ledger, edited only with `python .agentflow/tools/ledger.py`.
- `docs/state/owner-tasks.md` - owner tasks and the journal of the human's answers (human-facing).
- `docs/tasks/owner-requests.md` - owner requests, their rounds, and the human's feedback (human-facing), written only with `python .agentflow/tools/ledger.py request`; the human may fill in the three feedback lines.
- `docs/plan.md` - roadmap: stages with Exit criteria and state.
- `docs/product/` - Product definition (human-facing); `decisions/ADR-###.md` in it hold technical decisions of the product, `docs/state/decisions.md` decisions about process and plan; neither copies the other.
- `docs/runbook/` - verified steps only ([Updating the runbook](#section-updating-the-runbook)); `docs/runbook/screenshots/` - images linked from it.
- `docs/tasks/T-NNN-slug.md` - Task Files, from `.agentflow/templates/task.md`.
- `.agentflow/tools/` - launcher `run-task.ps1`, gates `gate.py`, ledger and owner requests `ledger.py`; `.agentflow/dashboard/` - the human's read-only view; `.agentflow/templates/` - skeletons copied into `docs/` once; `.agentflow/guide/` - explanations for the human (Russian).

### Planning levels

| File | Level | Horizon | Answers |
|---|---|---|---|
| `docs/plan.md` | Stage | weeks | where we are going, what closes the stage |
| `docs/tasks/tasks.md` | Task | hours | who does which piece, in which state |
| `docs/state/current-step.md` | Next action | now | what exactly to do next ("when T-104 is done, give T-105 to the tester") |
| `docs/state/handoff.md` | Snapshot | one session | where the last session stopped, what to read first |

Each level links to the others and never copies them: the plan lists no tasks (tasks name their Stage), current-step refers to task IDs, handoff links to the other three. Single Mode: the ledger is optional.

## Standing rules

Apply to every session and role (after the Karpathy guidelines: think first, simplicity, surgical changes, goal-driven work).

Rule order: this file > Project rules (including nested `AGENTS.md`) > role file > Task File. Lower levels add specifics and cannot cancel or weaken higher ones. Imperatives are mandatory; "prefer" is a default you may leave with a stated reason. An explicit instruction from the human overrides a rule for the current session only, noted by the Orchestrator in the ledger `Notes` or `docs/state/decisions.md`; it never covers secrets, review isolation, or production approval.

- Inspect relevant project files before assuming or asking.
- Unclear request or several readings: state your assumptions or ask; do not pick silently.
- Prefer the smallest change that does the job: no speculative features, abstractions, or settings.
- Change only the files and lines the task needs; keep existing style and unrelated work. Clean up only what your own change made unused.
- Before work, define how success will be checked (test, command, screenshot).
- Never write passwords, tokens, keys, recovery codes, cookies, or other secrets to Markdown.
- Do not invent screenshots or files; link a screenshot only if it exists in `docs/runbook/screenshots/`.
- Do not repeat failed attempts listed in `docs/state/known-issues.md`.
- Talk to the human in Russian unless Project rules name another language: an optional `Status: <LABEL>` line, then a short explanation that adds information; do not repeat the status in words or quote this file unless asked. Machine-facing files (rules, roles, Task Files, memory) stay in English; human-facing files (`docs/product/`, `docs/state/owner-tasks.md`, `docs/tasks/owner-requests.md`, `.agentflow/guide/GUIDE.md`, the dashboard) are Russian, with IDs, statuses, and field names in Latin. A human explanation is written from the rules when needed, never stored as a second copy; the one exception is `.agentflow/guide/product-*.md`, which explain [Product definition](#section-product-definition) and change in the same commit as it.

## Section: Roles and memory ownership

Single Mode: you follow every section yourself, including writing Canonical Memory. Team Mode:

| | Orchestrator | Developer | Tester | Deployer |
|---|---|---|---|---|
| Write Canonical Memory and Task Files | only writer | own `## Result` | own `## Result` | own `## Result` |
| Write `docs/product/`, owner tasks, owner requests | only writer (the human ticks owner tasks and writes feedback) | no | no | no |
| Change product code | no | within `Allowed files` | no | no |
| Commit | memory and `docs/tasks/` | one per task | no | no |
| Merge | after acceptance | no | no | no |
| Deploy, server, production | no | no | checks without changes | yes; production after the human's yes in the Deployer session, for one deploy or a [standing](#standing-production-approval) one |

1. Workers never run Updating memory, Handoff, or Updating the runbook; they propose in `Proposed memory updates` (and `Proposed spec changes`), and the Orchestrator decides. A worker that needs the human writes `Needs owner: <action>` in a `blocked` Result. The Orchestrator is the only session that talks to the human; a worker never asks in its window and never waits there: nobody reads it. (The Deployer gets the production yes in its own session: [Launching workers](#section-launching-workers), rule 3.)
2. One task = one fresh session.
3. Parallel tasks share no file in `Allowed files`; each developer task has its own worktree.
4. A worker that cannot continue writes `Outcome: blocked` with the question and stops: no guessing, no widening the task.
5. Workers start no sub-agents or parallel agents; only the Orchestrator decides what runs in parallel, as separate sessions.
6. Results are short and in the role file format; no reports on internal tools or token usage.

## Section: Git rules

Developer: branches and commits. Orchestrator: merges and cleanup. Tester and Deployer change no git state.

1. One task = one branch `t-NNN-slug` + one worktree `<worktrees>\<repo>-t-NNN-slug`, both in the Task File. `<worktrees>` is one folder outside the repository and outside cloud sync (for example `D:\tmp`), named in Project rules; not named: the Orchestrator asks the human before the first developer task. Several repositories: the same branch name in each.
2. The main folder stays on the main branch (`main` or `master`) and belongs to the Orchestrator: memory, `docs/tasks/`, merges. Developers change nothing there except their own `## Result`.
3. The launcher creates the worktree, also for `-Manual`. Check that the current folder is `Worktree` and the branch is `Branch`; anything else: `blocked`.
4. No mixing tasks in one branch; no carrying changes through stash or a shared branch.
5. One commit per task, `[T-NNN] <type>: <what>`; before finishing, the branch holds only this task and the worktree nothing uncommitted.
6. After acceptance the Orchestrator merges and cleans up with `.agentflow/tools/run-task.ps1 T-NNN -Accept` ([Acceptance](#acceptance)), unless the human forbids the merge. A rejected or abandoned task: `-Cleanup`. Worktrees and branches are removed only by these two, never by hand: they save uncommitted changes to `docs/tasks/.runtime/T-NNN.evidence/draft-*`, and commits that are not on the main branch under the tag `archive/<branch>`.
7. After every merge the project's full suite runs on the main branch (`-Accept` does it, `gate.py suite` alone repeats it): tasks that pass alone can break each other. While it is red, nothing else is merged except the fix (`-Accept -Fix`).
8. Nobody deletes other tasks' worktrees or branches without the Orchestrator or the human.

## Section: Starting a new AI session

For Single Mode and the Orchestrator.

1. Read this file, then `docs/state/handoff.md`, `docs/plan.md`, `docs/state/current-step.md`, `docs/tasks/tasks.md` if it has open tasks, the open tasks of `docs/state/owner-tasks.md` (not its journal), the owner requests (`python .agentflow/tools/ledger.py request show`: feedback the human wrote into the file is recorded first), and `docs/product/00_INDEX.md` if it exists.
2. Inspect the referenced files you need before asking.
3. Summarize: goal, state, open tasks, next step, blockers, files likely to change.
4. Do not repeat failed attempts from `docs/state/known-issues.md`; do not invent missing context; ask only what the files cannot answer.

## Section: Starting a role session

Input: a role and, for a worker, a Task File path (`/start-role developer docs/tasks/T-101-api.md`).

Orchestrator: read `.agentflow/roles/orchestrator.md`, then run Starting a new AI session.

Worker with a Worker brief (started by the launcher): the brief replaces step 1.

Worker:

1. Read `.agentflow/roles/<role>.md` and these sections: Terms, Standing rules, Roles and memory ownership (Developer: also Git rules).
2. Read the Task File completely, the files in its `Read first`, and related entries in `docs/state/known-issues.md`. An entry `<file> - <IDs>` means only those sections of the file, plus the constraints the entry names; the whole file only when a named section cannot be understood without it. Not handoff, plan, or current-step unless the Task File lists them.
3. State task, plan, and assumptions in 3-5 lines, then work to the end without asking for confirmation, except for your role's stop conditions.
4. Finish by filling `## Result`.

## Section: Owner tasks

The human is the final word, not a dispatcher or a bottleneck. What only the human can do or decide goes into `docs/state/owner-tasks.md` (skeleton `.agentflow/templates/owner-tasks.md`), and the work goes on around it.

1. Writer: the Orchestrator or Single Mode. The human ticks tasks and answers in the file or in chat; the Orchestrator moves chat answers into the file. For a worker's `Needs owner:` the Orchestrator opens the task and sets the ledger `blocked` with `Notes: OWN-###`.
2. One task = one action (one secret = one task), `OWN-###`, never reused: what to do (exact steps) -> what to return (form) -> what it unblocks (`ничего - финальное слово` allowed) -> when. Marks: `[ ]` open, `[~]` in progress, `[x]` done with date and short result, `[-]` withdrawn with reason. Secret values never go into the file, chat, or Markdown.
3. **Blocking list.** Agents wait for the human only here, and only the affected work: an action only the human can do (key, token, account, login, payment); a production deploy without a yes that covers it ([Launching workers](#section-launching-workers), rule 3); a server change (new service, port, proxy or firewall rule, DB role or grant, secret, volume, domain); money beyond the project budget; new external access or personal data; an irreversible action without rollback; a feature outside the agreed MVP (it waits and is not built meanwhile). Anything else: go on with the recommended option, mark it as proposed, and ask in an owner task. Silence is not consent: an unanswered recommendation stays proposed.
4. Journal at the end of the file: date, question or task, answer, channel (`file`: the human wrote it; `chat`: moved by the Orchestrator, quoted verbatim), where it landed. It is the only record of the human's answers on the product; an answer that changes how the project works also gets a `docs/state/decisions.md` entry citing the journal date. Search the journal before asking the human anything.

## Section: Owner requests

Every piece of work can be traced to the words that asked for it, and its cost and time to those words. Active when `docs/tasks/owner-requests.md` exists (install and update create it).

1. **Register first.** What the human wants done, changed, or found out becomes a request before its first task: `python .agentflow/tools/ledger.py request add --title "<short, Russian>" --quote "<their words, verbatim>"`, for other than a wish `--kind problem | question`, long text `--file <path>`. One result that the human can judge = one request; three wishes in one message = three requests. Not a request: an answer to your question, an order about work that runs ("commit", "go on"), a question you answer at once. A secret in the words is replaced by `<secret>`.
2. **Origin.** Every new task names its request, `ledger.py add T-NNN ... --origin REQ-003`; the tool adds the round (`REQ-003.2`). Work that nobody asked for (a defect found by the way, a broken CI): `--origin "none - <reason>"`, with the task that found it. A Tester, a Deployer, and the successor of a rejected task get the origin of the task they check, deliver (`--depends`), or replace.
3. **Ready.** When its tasks are final and the human can see the result where they use it: `ledger.py request ready REQ-003 --done "<what was done>" --check "<how to see it>"`, in Russian. In the same message to the human: what they asked, what was done, how to see it; ask what is good, what to add, what to remove. Never ask whether it arrived. Answered or done without a task: `--no-tasks "<why>"`. A request of the kind `problem` also names the accepted work that caused it, `--broke "T-012"` or `"REQ-002"`, or `--broke "none - <why>"`: these are the defects found after acceptance. While the human judges, only a check or a deploy starts on it; a defect that you or a Tester find: `request reopen REQ-003 --reason "<defect>"` (the round goes on), and tell the human.
4. **Feedback**, in chat or in the three lines of the file: `ledger.py request feedback REQ-003 --quote "<their words>"` with `--good`, `--add`, `--remove`, each repeated per point; without options it reads the file. Nothing to add or remove, said in words: `confirmed` (from the file: both «Добавить» and «Убрать» say so; accepted as a whole in chat: `--good "всё"`). The tool refuses what it cannot sort and prints it: sort it with the options, or ask. Anything else: the same request goes on as the next round, with its cost and time. Points under `Сохранить` are what the human liked: each one that the new work can break becomes an Acceptance criterion of its task. Words that come before `ready` join the running round.
5. No answer is not consent, and nothing waits for it: the request stays `ready`, the other work goes on.
6. The human drops it: `request withdraw REQ-003 --quote "<their words>"`; a duplicate: `--same-as REQ-NNN`. A wish after `confirmed` is a new request.
7. Work of another project's session counts in the request when the message to it names `<project>#REQ-NNN` or `<project>#T-NNN`. `request show REQ-003` prints the cost when the computer has the statistics (`AGENTFLOW_STATS`); it counts such work in Claude Code sessions, not in Codex ones. `request show` also names a damaged record and words of the human outside the three lines.

## Section: Product definition

Active when `docs/product/00_INDEX.md` exists; otherwise skip this section. The same rules for the human, in Russian: `.agentflow/guide/product-*.md`; agents read those only when asked.

1. Files (from `.agentflow/templates/product/`): `00_INDEX` navigation and the only gate register; `01_VISION` why; `02_BRIEF` for whom, MVP, limits, MVP metrics; `03_PRD` behaviour (`FR`), quality (`NFR`), acceptance (`AC`); `04_ARCHITECTURE` how, with decisions in `decisions/ADR-###.md`; `09_REVIEW` the Orchestrator's readiness report for the human, rewritten each round. One fact, one place: a lower document cites the upper ID and never restates it; a disagreement becomes a question `Q-*`, not a silent edit.
2. Writer: the Orchestrator or Single Mode, from the human's words and research. Workers never edit `docs/product/`; they write `Proposed spec changes:` in the Result.
3. Items: a heading `### <ID> — <title>`, then `- **Статус:** <status>` (FR, NFR, ADR) or `- **Source:** FR-###` (AC: the worst status of its FR / NFR sources); FR and NFR also `- **Приоритет:** Must | Should | Could | Won't | Later`. Vision and Brief carry one `status` in front matter, a ceiling for every item: an item is implementable only while both are. IDs are never reused.
4. Spec status: `DRAFT`; `PROPOSED` once the agent check passed and an owner task asks for the human's word - implementable; `APPROVED (OWN-###)` only from the human's answer in the owner journal, naming that owner task, done - implementable; `STALE` when an upstream item changed - not implementable until re-checked (`PROPOSED`) or kept by the human (`APPROVED`); `SUPERSEDED` when replaced.
5. Gates. Slice = one Stage of `docs/plan.md`. G0-G3: the Orchestrator checks the readiness lists of `01`-`04` for the slice, runs `python .agentflow/tools/gate.py spec` (no errors), writes `09_REVIEW.md`, sets the slice's items `PROPOSED`, opens one owner task "review the slice" and goes on. G4: `gate.py verify` per task and `gate.py stage N`. G5: an owner task to check the slice in live use against `B07` and `V03`. The human's word never holds a Stage open; a "not OK" becomes changed items and new tasks. Each gate goes into the register in `00_INDEX.md`, and only there.
6. Tasks come only from implementable items. A developer task names them: `Spec: FR-012, AC-012, ADR-006`, or `Spec: none - <reason>` (chore, tooling), or `Spec: spike - <Q-ID>` (research before G3: the result goes to an ADR, the spike code is not merged). `Read first` lists `docs/product/<file> - <IDs>`. Task `Acceptance criteria` cite the AC they refine (`AC-012: ...`) and add no new obligation. Preflight checks this ([Launching workers](#section-launching-workers), rule 9).
7. Change Impact, when an implementable item changes: write what and why (with the `REQ-###` that asked for it), bump `version`; find dependents with `git grep -n "<ID>" docs/product docs/tasks docs/state`; mark dependent items `STALE`; set open tasks that name them `blocked` with `Notes: spec changed <ID>`; leave `done` tasks, a needed rework is a new task; a change of meaning, scope, or anything on the blocking list is an owner task.
8. Reading: the Orchestrator reads `00_INDEX.md` and the sections it needs by ID, never all documents by default; workers read only their `Read first` sections; `09_REVIEW.md` and the guide are for the human.

## Section: Task lifecycle

### States

Each family has one owner, and within a family a label means one thing only; a word used in two families (`blocked`: Task state and Outcome) is named with its family.

| Family | Where; who writes | Values |
|---|---|---|
| Task state | ledger `Status`; Orchestrator via `.agentflow/tools/ledger.py` | `ready`; `in progress` (issued, not decided); `review`; `done` (accepted); `rejected` (successor in `Notes`); `blocked` (waits for a human or another task); `cancelled` (reason in `Notes`) |
| Process state | `docs/tasks/.runtime/T-NNN.json`; launcher | per attempt `running`, `exited` (exit 0, or a manual attempt marked finished), `error`; `-Status` derives `dead` (running, process gone) |
| Outcome | `## Result`, `Outcome:`; worker | `completed`; `blocked` (question in the Result); `failed` (why in the Result) |
| Role result | `## Result`; worker | Developer `Change: <SHA>`; Tester `Verdict:` `pass`, `partial`, `unverified`, `fail` = the worst criterion; Deployer `Deployment:` `deployed`, `rolled-back`, `not-started` |
| Stage state | `docs/plan.md`; Orchestrator | `planned`, `current`, `closed` |
| Spec status | `docs/product/` item `Статус:` (Vision, Brief: front matter); Orchestrator | `DRAFT`, `PROPOSED`, `APPROVED` (only from the owner journal), `STALE`, `SUPERSEDED` ([Product definition](#section-product-definition)) |
| Owner task | `docs/state/owner-tasks.md`; Orchestrator, the human ticks | `[ ]` open, `[~]` in progress, `[x]` done, `[-]` withdrawn |
| Owner request | `docs/tasks/owner-requests.md`, `Status:`; Orchestrator via `ledger.py request` | `open` (asked, or a new round), `ready` (delivered, waits for the human's feedback), `confirmed`, `withdrawn` |

`.agentflow/tools/ledger.py` enforces the transitions: `ready` -> `in progress` / `blocked` / `cancelled`; `in progress` -> `review` / `blocked` / `rejected` / `cancelled`; `review` -> `done` / `rejected` / `in progress` / `blocked`; `blocked` -> `ready` / `in progress` / `review` / `cancelled`. `done`, `rejected`, `cancelled` are final. Task IDs are never reused.

### Flow

1. The Orchestrator writes the Task File (with Product definition: `Spec:`) and adds the ledger row (`ready`, with its `--origin`: [Owner requests](#section-owner-requests)). A developer task gets `Risk:` by what its failure would cost; this is the one risk scale (unsure: the higher level):
   - `critical`: a failure loses or exposes money, access, or data (payments, auth and permissions, secrets, personal data, deleting or migrating data, writes to external systems), or cannot be undone. A separate developer task on another tool or model writes the acceptance test first; this task names it in `Acceptance test:` and its files in `Do not touch`.
   - `risky`: a failure is visible to users or silent (interface, shared config, deploy scripts, concurrency, probabilistic output such as routing or extraction).
   - `low`: anything else; a failure shows at once and is easy to undo.

   `risky` and `critical` get `Independent check: tester`, and the Tester proves that the task's tests fail without the change; `low` gets `none - <reason>` or a Tester. The human sees `Risk` in the plan. Whether to wait for the human is a different question: the blocking list ([Owner tasks](#section-owner-tasks)).
2. Launch ([Launching workers](#section-launching-workers)); ledger `in progress`.
3. The worker fills `## Result`.
4. The Orchestrator sets `review` and decides:

| Result | Decision | Task state |
|---|---|---|
| `completed` | accept: `run-task.ps1 T-NNN -Accept` (verify, merge, ledger `done`, full suite, cleanup) | `done` |
| `completed`, verify fails | reject with the cause; a new Task File with the findings links to the old one | `rejected`, `Notes: -> T-xxx: <why>` |
| `blocked` | answer, asking the human if needed | `blocked`, then `in progress` |
| `failed`, `incomplete`, empty Result, attempt `error` or `dead` | [Recovery](#recovery-stale-task) | `in progress` (new attempt) or `rejected` |
| Tester, verify says `returns T-xxx` (a blocking finding) | the Tester task is `done`; reject the checked task, or waive (below) | checked task `rejected` |
| Tester, only follow-ups | the Tester task is `done`, the checked task goes on; decide each follow-up: a new task, a known issue, or dropped with a reason in the ledger `Notes` | - |
| Deployer `rolled-back`, or `fix-forward` with a failed smoke check | reject the Deployer task; accepted code stays `done` (accepted is not deployed); the fix is a new developer task, then a new deploy | Deployer task `rejected` |

5. A Stage closes when its tasks are `done` (rejected or cancelled ones replaced by `done` successors) and `python .agentflow/tools/gate.py stage <N>` passes on the main branch (Checks and the full suite pass, no `Spec:` item of its tasks `STALE`); then update the plan.

### Returns

A return costs a full round of a Developer and a Tester, so it needs a real reason.

1. Two things return a task: a blocking finding ([tester](roles/tester.md), Findings), and a criterion that is `fail`, with or without a finding; a follow-up never covers a `fail`. A `partial` or `unverified` criterion returns it too, unless a follow-up names that criterion by its ID. A Verdict other than `pass` that shows no reason at all is neither: verify calls it unreadable, and the Tester task gets a new attempt. `Check mode: strict` in the Task File makes every finding blocking; only the owner orders it.
2. Waiver: the Orchestrator may accept a `Risk: low` task in spite of a blocking finding, `python .agentflow/tools/ledger.py waive T-NNN --reason "<why it does not matter here>"`. Never for `risky` or `critical`, never for a leaked secret or data loss (the script refuses). It covers the findings it names: what a Tester finds later closes the task again.
3. After the second return in one chain it stops returning: waive (`Risk: low`), open an owner task, or change the approach and say how in the next Task File, `Changed approach: <what and why>`. A limit on rounds never lowers `Risk`.

### Causes

Every reject (`ledger.py set ... --cause`) and every new attempt (`run-task.ps1 ... -Cause`) names why the last one failed, else no statistics can tell a weak model from a bad task: `model` (the model did not cope with a clear task), `defect` (its result was wrong), `task-file` (our Task File was wrong or incomplete), `template` (AgentFlow itself), `limit` (set by the launcher), `environment` (also set by the launcher when the process vanished: a closed window, a restart), `owner` (the human changed or stopped it). Only `model` and `defect` count against a model.

### Failure of a deploy

`On failure:` in the Task File of a Deployer: `rollback` (default; required when real users or data depend on the service now, for money, access, personal data, anything irreversible, or on the owner's word) or `fix-forward` (a service being built, with no active user: the new state stays, the fix is the next task, no tokens go into restoring the old one). The owner can set a project default in Project rules, for example "fix-forward until Stage 3 closes". Unsure: `rollback`.

### Standing production approval

The human may give the Deployer session one yes for all production deploys of a day instead of one per deploy ("deploy everything today without asking me").

1. Given only by the human, in the Deployer session, in their own words. Not passed on by the Orchestrator, not read from a file, not concluded from an earlier yes.
2. It covers only: deploys by a Task File of the project, of commits whose tasks are `done`, through the contract script, to the services the human named; none named: the services this project already runs in production. Until the end of that calendar day in the human's time, or until the human takes it back.
3. It never covers, each still needs its own yes: a server change (new service, port, proxy or firewall rule, DB role or grant, secret, volume, domain); a change or deletion of production data, a migration that cannot be undone; the first deploy of a service to production; another project.
4. A `rollback` ends it: the next production deploy needs a new yes.
5. Every deploy under it is recorded with the time and the human's words: `Approval: source=human-standing target=prod sha=<SHA> at=<ISO time of the deploy> given=<ISO time of the yes> scope="<the human's words>"`. Verify refuses it without `given` and `scope`, or on another day than `given`.

In doubt whether it covers a deploy: it does not, ask.

### Acceptance

`.agentflow/tools/run-task.ps1 T-NNN -Accept` does it in one command: verify, merge (`--no-ff`), ledger `done`, full suite, cleanup. It stops at the first failure and can be repeated; done steps are skipped. A Tester or Deployer task: verify and ledger only. One `-Accept` runs at a time.

A merge conflict changes nothing on the main branch, and the task is not `done`: merge the branch by hand and commit, then repeat `-Accept` (it uses the passing verify of that commit), or issue a fix task. An open merge in the main folder is never aborted for you.

Acceptance is the event `review` -> `done`; `.agentflow/tools/ledger.py` allows it only after `gate.py verify` passed on that SHA. The verify record (`docs/tasks/.runtime/T-NNN.verify.json`: attempt, SHA, target, check exit codes, log) is the evidence. Verify requires:

- the last attempt `exited`, the Task File above `## Result` unchanged (blank lines do not count), `Outcome: completed`, the main folder on the main branch. The form of the Result (list marks, bold, order) never fails it;
- Developer: branch, clean worktree, and `Change` at one SHA; `git diff <main>...<SHA>` not empty and inside `Allowed files`; every `## Checks` command passing there with `AGENTFLOW_TARGET=local` (one marked `expect-fail:` may fail); with `Independent check: tester`, a `done` Tester task without blocking findings for this SHA, or a waiver; with Product definition, its `Spec:` items still implementable (a spec changed during the attempt fails it);
- Tester: a readable `Verdict`; the record lists what returns the checked task and what is a follow-up; for a `risky` / `critical` checked task `Tests without the change: fail | pass | n/a - <reason>`, and `pass` there is never `Verdict: pass`;
- Deployer: `Deployment: deployed`, `Smoke` pass, and for production `Approval: source=human target=prod sha=<SHA> at=<time>`, or a [standing](#standing-production-approval) one.

Beyond verify the Orchestrator does not investigate: a new measurement is a Tester task. When verify notes that the Checks use files the task changed, read that diff first. A stage rule from the plan ("prototype first") is checked here too.

### Runtime state

An `exited` attempt says nothing about the task: only the Result and the ledger do.

1. `docs/tasks/.runtime/T-NNN.json` is written only by `.agentflow/tools/run-task.ps1`: one entry per attempt (tool and arguments, model, kind, times, exit code, `limitHit` with the reset time, `cause`, the tool's session id, target, folder, baseline), appended, never overwritten; log `T-NNN.<n>.log`. Not committed, except the verify records `T-NNN.verify.json`: the Orchestrator commits them with the ledger, so an acceptance keeps its evidence in git.
2. At the end of every attempt the launcher runs `gate.py endcheck`: the Task File above `## Result` unchanged and, for a Tester, review isolation held. A violation makes the attempt `error`.
3. The human is not a dispatcher. After each launch the Orchestrator starts `.agentflow/tools/run-task.ps1 -Wait` (no ids: every running task) in the host tool's background mode, which wakes the session when the command exits (Claude Code: `run_in_background`); without one, in the foreground with the tool's longest command timeout; with neither, it polls `-Status` every few minutes. `-Wait` uses no model and no network and works only while the Orchestrator session is open. It returns at the first finished task with one line: `T-NNN finished: attempt=<process state> result=<class> [Change|Verdict|Deployment=<value>] [problem=...] [limit resetsAt=<UTC>] [note=...]`, plus the size of your own context when it is over the ceiling; exit 0, 3 timeout (`-TimeoutMin`), 4 nothing to wait for. On waking: read the `## Result`, run verify, decide, refill, start `-Wait` again.
   - Finished: the process ended (`exited`, `error`, `dead`); or, for an interactive tool (it keeps its window after the work) and a `-Manual` attempt, the Result holds a valid `Outcome:` unchanged for `-GraceSec` (default 20 s). Non-interactive tools are awaited until they exit.
   - Result class, read by keyword from the last `## Result` heading at line start (`gate.py result`): `completed` (Outcome and the role field: Developer `Change: <SHA>`, Tester `Verdict`, Deployer `Deployment`), `incomplete` (completed without a valid role field), `blocked`, `failed`, `none` (no valid Outcome; a pasted format line like `completed | blocked` is not one).
   - Needs attention: instead of `finished` the line can say `limit` (the tool stopped on a usage limit but its process is alive), `stuck` (the Result is written, the process does not exit), or `quiet` (no output for `quietMin` minutes, `models.json`; said once per silence). Antigravity CLI shows none of the three: its log does not hold what its window shows. These are observations, not verdicts: look at the log tail, then `-Stop` or wait on.
   - Closing: an interactive window with a finished Result is closed by `-Wait` as `exited` after the end check, so verify can pass without the human; a Developer only when its worktree is clean at `Change`, otherwise the line says the window was left open. `-Stop` closes the same way when a valid Outcome exists and records `error` when none does (hung worker).
4. One task = one live worker. A `running` attempt is the task's lock; `docs/tasks/.runtime/launch.lock` serializes launches from preflight until the attempt is recorded; the launcher holds it only while it runs, so a leftover file locks nothing. Re-issue, Resume, and fallback happen only after the lock is released (the process ended, or `-Stop` on a hung worker). A worker is never declared dead by guess.

### Release order

Parts that depend on each other (a library, then the studio that embeds it, then the site) are listed in the Deployer's Task File in dependency order and deployed in that order. Before the first deploy of the train the Deployer runs the smoke check against the current production, to prove the check is not stale. Each Task File names what is rebuilt with it (`Rebuild together`).

### Recovery: stale task

A worker may vanish (limit, closed session, hang, broken context).

1. The Task File stays the assignment; uncommitted changes in the worktree are an unverified draft, not a Result.
2. The Orchestrator checks the branch and worktree: commits, uncommitted changes, any partial Result.
3. A useful commit exists: a new attempt continues from it on the same branch and worktree (`Resume: <commit>`; after a `-Cleanup` the commit is under the tag `archive/<branch>` and the launcher starts the new worktree from it). None: write `Resume: start fresh`; the launcher saves the draft, resets that worktree, and starts a new attempt on the same Task File. The new attempt gets the commit and the findings, not the old conversation. Name the cause (`-Cause`).
4. The Task ID stays while the scope is unchanged; a changed scope is a new task.
5. A usage limit (`limit` in the `-Wait` line; read from the tool's own output by the patterns in `models.json`) is not a task failure. A Tester that wrote a valid Result before it can be verified as usual. After the lock is released the Orchestrator moves the same Task File to the fallback tool from Tool Routing without asking, notes it in the ledger `Notes`, and follows steps 2-3. The ledger `Tool` column always shows the tool that holds the task.

## Section: Launching workers

Who: the Orchestrator (or the human). Per tool: Tool Routing.

1. Every attempt starts through `.agentflow/tools/run-task.ps1` and passes the same gate. `T-NNN <tool>` prepares the worktree or checkout and the environment and opens a visible window with a log. `T-NNN -Manual` runs the same gate and preparation for a session a human starts (Antigravity IDE, the Deployer, a live Tester on production), prints folder, environment, and prompt, and is closed with `-MarkFinished`. No hand-written launch scripts.
2. Every worker has a window titled `T-NNN <tool> <role>`: it is how the human can watch or stop a worker. It opens minimized, so it does not take the focus (`AGENTFLOW_WINDOW=Normal` opens it on top).
3. The Deployer is an agent session of the platform project named in Project rules `## Deploy` (its folder, the contract, the request file, the deploy script); without one, the session the human designates. The Orchestrator starts no deployer itself and gives no tool full access to production: it prepares the attempt with `-Manual`, adds the request to the request file, and messages that session where the host allows (Claude Code `SendMessage`); `-Wait` wakes it when the Result appears. The platform session writes only the deploy Task File's `## Result` and the request's status line. Staging: deployed on that request, through the contract script, with no server change. Production approval comes from the human in that session, never through the Orchestrator: for one deploy, or a [standing](#standing-production-approval) one. The Orchestrator opens an owner task for it, unless that session says it has a standing one, and other work goes on. A live Tester on production runs only in the session the human designated (`-Manual`).
4. Permissions come from the launcher's tool flags, not from prompts; a tool that asks to trust each new folder gets the worker folder pre-approved by the launcher (Antigravity CLI), and the entry is removed on cleanup. No tool may wait for an answer: git prompts and background `gc` are off in a worker's environment. Full access: only a Developer in its own worktree. A Tester gets review isolation; prefer Codex for Tester tasks.
5. The launcher prepares what the task needs before the start (`## Setup`: links, copies, env); a task `blocked` on a missing environment is an Orchestrator error. Parallel tasks get different `PORT`s (`## Port`); tests read it from the environment.
6. The model is part of the launch: the Task File's `Model:` (tier or listed id) and `Effort:` are resolved by `.agentflow/tools/models.json` (per-machine override `AGENTFLOW_MODEL_<TOOL>_<TIER>`), passed as the tool's own flags, and recorded per attempt; absent or `default` = the tool's setting, no flag. Preflight refuses a value the table does not list for the launch tool, and one the owner's limits in Project rules `## Tool routing` exclude: `- forbid: [<tool>] <tier or id>`, `- max: [<tool>] <tier>`, `- default: [<tool>] <tier>` (for `Model: default` of a developer), `- allow: strong`. `strong` for a developer needs `Risk: critical` or an earlier attempt that failed with cause `model`. Choice: Tool Routing, Choosing the model.
7. The human states the remaining limit per tool at session start (`.agentflow/tools/run-task.ps1 -Limits` shows the last limit hit per tool with its log line); the Orchestrator keeps it in the conversation, not in files, and picks fallbacks from it.
8. **Maximize safe parallelism.** A task is ready when it is `ready` and every `Depends on` task is `done`. Launch every ready task that shares no `Allowed files`, `Port`, or `Rebuild together` with an open one: parallelism = min(ready tasks, free tool capacity, environment capacity). Free tool capacity = `maxParallel` of the tool (`models.json`, per machine `AGENTFLOW_MAX_PARALLEL_<TOOL>`) minus its running attempts. Refill a free slot at once.
9. **Preflight** (`gate.py preflight`) refuses a launch with the full list of problems, before anything is created:
   - the main folder not on the main branch (worktrees branch from it); the task `blocked` or final in the ledger; no free slot on the tool (rule 8);
   - the Task File's shape: exactly one `## Result` heading, the last one; one pattern per bullet in `Allowed files` and `Do not touch`; a known `Kind:`; a commit it starts from (`Resume: <SHA>`, `cherry-pick <SHA>`) that changes files outside `Allowed files`;
   - `Needs:` naming a server or skill this machine does not have; a model the owner's limits exclude (rule 6);
   - a replacement of a rejected task with a lower `Risk`, or the third round of a chain without `Changed approach:` ([Returns](#returns));
   - a Deployer with `On failure: rollback` without `Rollback:`;
   - a `## Checks` command that is wrong as a command: before the first launch of a developer task each one runs once on the main branch, up to a minute. It may fail there (the behaviour is missing), but not by an unknown command, option, or path. The project patterns below are checked first: a forbidden command does not run even once;
   - a `Depends on` task not `done`;
   - Tester: pre-merge, the checked task lacks `Outcome: completed` with `Change` = the `Verifies` SHA, or its branch moved; live, the SHA is not merged. Deployer: the SHA is not merged;
   - a Deployer or a live Tester on production without `-Manual`;
   - with Product definition: a developer task without `Spec:`; a `Spec:` item that does not exist or is not `PROPOSED` / `APPROVED`; any `Allowed files` under `docs/product/`;
   - overlap with an open task (`in progress`, `review`, or a running attempt) in `Allowed files` or `Rebuild together`, or a `Port` of a running attempt; an open task whose Task File cannot be read;
   - the task itself: `Allowed files` inside `Do not touch`; empty or template `Acceptance criteria` or `## Checks`; a developer task without `Independent check` or with a `Branch` not starting with `t-NNN-`; a developer task without `Risk: low | risky | critical`, `risky` / `critical` without `Independent check: tester`, `critical` without a done `Acceptance test` task on another tool or model whose files are in `Do not touch`; a missing `## Setup` source; `env: AGENTFLOW_*`;
   - project patterns from `## Preflight` in Project rules, applied to the `## Checks` commands and `## Setup` lines of local tasks: `- deny: <regex>` (no command may match: production hosts, destructive commands) and `- require: <regex> => <regex>` (for example `playwright test => --project=local`).

   Other bullets under `## Preflight` are notes for people. A refused launch is fixed in the Task File, not worked around.
10. **Production is opt-in.** Every worker gets `AGENTFLOW_TARGET`: `local`, or the task's `Target` (`staging` / `prod`) for a live Tester or the Deployer; a Task File cannot override it. Project test and run configs default to local: unset or `local` never reaches staging or production. A config that can reach production by default is a defect: the Orchestrator issues a developer task to fix it before other work that runs those tests.

11. **A worker gets only what its task needs.** By default: the built-in file, search, and shell tools, the Worker brief, the project's rules, the Task File. No MCP server, plugin, skill, hook, or web access of the human, unless `Needs:` in the Task File names it; preflight shows an unknown name. Every extra tool is read again on every call of the worker and can reach things the task has no business with. `AGENTFLOW_LEAN=0` turns this off on a machine. Antigravity CLI has no such switches: it starts with the human's own setup.
12. **Prompt cache.** A cache matches only an identical beginning, so the launcher keeps the order tools, brief, project rules, Task File, and puts nothing task-specific earlier. For the Orchestrator every call reads its whole conversation again: past the ceiling (`contextCeiling` in `models.json`, shown by `-Wait`), or after a compaction, it runs Updating memory and Handoff and goes on in a fresh session.

## Section: Updating memory

Who: Single Mode or the Orchestrator, after meaningful work or before ending a long session.

1. `docs/state/handoff.md`: per Handoff below.
2. `docs/state/current-step.md` if the next step changed; `docs/tasks/tasks.md` through `ledger.py`.
3. `docs/state/session-log.md`: what was done or changed.
4. `docs/state/decisions.md`: a choice that changes future work, dated, with why and what was rejected.
5. `docs/state/known-issues.md`: a dead end, error, false lead, or constraint.
6. `docs/plan.md` if the roadmap changed.
7. Accepted `Proposed memory updates` go into these files; a rejected one gets a line with the reason in the session log.
8. `docs/state/owner-tasks.md`: new owner tasks, closed ones, and a journal row for every answer the human gave in chat. Owner requests: every wish of the session is registered, every feedback recorded.

## Section: Handoff (short transfer note)

Who: Single Mode or the Orchestrator. Update only `docs/state/handoff.md`:

- As of: date and `main@<SHA>`
- Goal
- Verified state (each fact with where it was checked)
- Files in flight; changed since the last handoff
- Failed attempts and false leads; assumptions; open problems
- Files to read first

Keep it, and `docs/state/current-step.md`, within 1-2 screens (about 4 KB); move finished history to the session log in the same update. Open tasks live in the ledger and the next action in current-step, not here. Rules that must survive a new session or another tool belong in `docs/state/decisions.md` or Project rules, never only in one tool's private memory.

## Section: Updating the runbook

Who: Single Mode or the Orchestrator, only after a step is confirmed to work; the Deployer proposes steps in its Result. Update the human-facing instruction in `docs/runbook/` (a project-specific file, or `docs/runbook/clean-instruction.md`; create it if missing) with only: the verified steps, exact commands or UI actions, the expected result of each step, links to existing screenshots, final verification. No failed attempts, diagnostics, hypotheses, or secrets. A missing screenshot: a TODO for the human, never an invented filename.

End of session (Single Mode or Orchestrator): Updating the runbook (if a verified step changed), Updating memory, Handoff. A worker session ends with its Result.

## Section: Dashboard

For the human, not for agents: a read-only view of the ledger, Task Files, owner requests, owner tasks, and git history. `python .agentflow/dashboard/build.py` writes `.agentflow/dashboard/out/index.html` (what waits for the human, task table, filters, cards) and `out/graph.html` (Gantt, Kanban by status, timeline, links). Any session or the human may run it; it changes nothing outside `.agentflow/dashboard/out/`. Its interface is in Russian (human-facing).

1. It is rebuilt on demand only (the Refresh button of `python .agentflow/dashboard/serve.py`, `python .agentflow/dashboard/build.py`, or the human's request), never after every ledger change: it can lag, and that is accepted. It shows what the files say and invents nothing. Statuses, roles, and outcomes are this protocol's states under Russian labels; the ledger `Status`, the worker's `Outcome`, and the tester's `Verdict` stay three separate fields. A field it cannot read is empty or "Not set", never a guess; a value it estimates (who set a task that has no `Origin`) is labeled as an estimate.
2. `.agentflow/dashboard/` is template-owned: change it only to fix the template or on the human's request. Rules for changing it: `.agentflow/dashboard/UI-RULES.md`; before a noticeable change `python .agentflow/dashboard/snapshot.py save "<what>"`, roll back with `restore vN`. `.agentflow/dashboard/out/` and `.agentflow/dashboard/versions/` are local and git-ignored.
3. Changing a state or field name in this protocol means updating the data contract in `.agentflow/dashboard/README.md` and `.agentflow/dashboard/build.py` in the same commit.
4. The Orchestrator does not read the dashboard to decide: the ledger and `gate.py verify` are the evidence.

## Section: Installing or updating AgentFlow

Who: a session without a role, on the human's request, by the procedure [install.md](install.md) (Claude Code: skill `integrate-agentflow`). An LLM reads and merges the files; no script copies them. Version: `AgentFlow version:` in the AgentFlow block of `AGENTS.md`.

Ownership, the boundary the procedure keeps:

- Template-owned: `.agentflow/` as a whole; the AgentFlow block between `agentflow:start` and `agentflow:end` in `AGENTS.md`, `CLAUDE.md`, and `.gitignore`; the AgentFlow commands in `.claude/commands/`. An update replaces exactly these.
- Project-owned: `docs/` (product, plan, tasks, state, runbook, Project rules) and everything outside the AgentFlow blocks. An update never touches them; project text is moved, never rewritten. Skeletons come from `.agentflow/templates/` once, at install.
- A project rule never goes into a template-owned file, only into Project rules.
