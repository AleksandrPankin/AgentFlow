# Session Log

Chronological log of work on the AgentFlow template.

## 2026-05-21

- Base AI Project Memory: protocol, handoff, current-step, decisions, known-issues, session-log.

## 2026-10-01

- Team layer: roles, Task Files, Task Ledger, `/start-role`, protocol sections "Roles and memory ownership", "Starting a role session", "Task lifecycle", "Planning levels", "Git rules", `AGENTS.md`, `roles/tool-routing.md`.

## 2026-10-02

- Launcher and ledger defects from migrating a live project fixed; preflight, `## Checks`, production opt-in added.

## 2026-10-03

- FPF audit of all files; refactor to 2.0.0 in five commits: P0 enforcement, P1 state and evidence, P2 rule order and contradictions, P3 template vs project, P4 English machine-facing text. Details: `CHANGELOG.md`, `state/decisions.md`.

## 2026-10-04

- 2.1.0: template-owned read-only dashboard (`dashboard/`), Russian interface, local server with Refresh; merged into `main`.

## 2026-10-06

- `requests/` (proposals from other projects' agents) git-ignored. Two requests of project B, the human's messages, and a colleague's `.agentflow/` layout merged into `state/plan-2.2-3.0.md` (2.2.0 wake-up, 2.3.0 model per task, 3.0.0 one folder). Stage 2 closed; Stage 3 is now 2.2.0 and its pilot.
- 2.2.0: `-Wait`, `gate.py result`, auto-close of agy windows, agy folder trust, `-Cleanup`; sandbox matrix 30x stable. 2.3.0: `Model:` / `Effort:`, `tools/models.json` (verified against installed CLI help and vendor catalogs), `-Limits`. Both on `release/2.3.0`.

## 2026-10-07

- Discussed a fast classifier with confidence scores (TypeSafe "Jeff", OpenRouter jev-router, from a video the human shared): not for the template core; possible optional stall detector for `-Wait`, decided after the pilot on project B. Note in `state/plan-2.2-3.0.md`, section 9.

## 2026-10-09

- The human's product-definition pack (9 files, local), research notes, an integration review, and a live project's `09_GAPS_REVIEW.md` / `state/owner-tasks.md` checked against FPF; findings and decisions in `state/plan-2.4.0.md`. The human decided: Russian docs with Latin IDs, non-blocking final word with owner tasks, Vision and Brief separate, `gate.py` check now, `templates/product/`, deploy through the platform project with the human's yes for production.
- 2.4.0 on `release/2.4.0` (from `release/2.3.0`, not committed yet): `templates/product/` (00-09), `templates/owner-tasks.md`, protocol sections "Owner tasks" and "Product definition", `Spec:` in Task Files, `gate.py spec` and preflight checks (sandbox matrix 28 cases pass), roles, GUIDE, README, CHANGELOG, decisions; Stage 5 added, 3.0.0 moved to Stage 6. Committed `5f74ce3`.
- Plans folded: `state/plan-2.2-3.0.md` and `state/plan-2.4.0.md` removed (in git at `5f74ce3`); 3.0.0, open questions, and later items in `state/plan-3.0.0.md`; the classifier decision of 2026-10-07 moved to `state/decisions.md`; Stage exit criteria written out in `docs/project-plan.md`. Committed `5ad3392`.
- The 2.4.0 sandbox matrix kept as `dev/test_gate_spec.py` (template-only folder `dev/`, 28 cases, passes from the repository). Committed `b6a8857`.
- FPF re-check of the whole template at `f8d7cd1` (local `FPF-Spec/`); eleven findings beyond P0-P4 and S1-S18, three confirmed in a sandbox. The human took 1-7, 10, 11: Vision / Brief ceiling, `APPROVED (OWN-###)`, priority list (`5ab2946`); Spec re-check in verify and stage, explicit main branch (`4f16568`); verify records committed, journal channel, trust-boundary known issue (`b055fe9`); label rule, decisions in date order (`02bd5d5`); merged branches deleted; Stage 4 marked current. Not taken: 8 (code check of the Orchestrator's commits), 9 (verify fails on self-written tests). `dev/test_gate_spec.py`: 46 cases pass, sandboxes now removed on Windows.
- One risk scale `Risk: low | risky | critical` (FPF has no criticality levels, only the demand to declare a scale): Tester proves tests fail without the change for risky / critical; critical needs an acceptance test task on another tool or model; preflight and verify check it. `dev/test_gate_spec.py`: 58 cases pass.
- A scratch check of the `.gitignore` rule created and then deleted `tasks/.runtime/` in the template folder; whether it existed before (it would be local, never committed) was not checked.
- `main` fast-forwarded to `53a7f01` (2.4.0) on disk, tag `v2.4.0`; nothing pushed. Found on GitHub: one fork, `vcherstar/AgentFlow`, 23 commits ahead with its own `.agentflow/` layout and tests (`docs/state/plan-next.md`).
- 3.0.0 on `release/3.0.0`: the human rejected two `docs` folders and an install script; the layout became `.agentflow/` (machine) and `docs/` (project knowledge), install by `.agentflow/install.md` modelled on the skill `integrate-memory`, new skill `integrate-agentflow` (user level, `~/.claude/skills/`). Files moved with `git mv` by a scratch script (one mapping for moves, relative links, and textual paths), two roots in `gate.py`, `ledger.py`, `run-task.ps1`, dashboard; blocks with markers in `AGENTS.md`, `CLAUDE.md`, `.gitignore`. Checks: `dev/test_gate_spec.py` 58 cases, launcher and dashboard smoke run in a throwaway project, links in 38 Markdown files.

## 2026-10-18

- Checked the human's ChatGPT analysis of project A (document analysis on 3.0.0) and its two requests against FPF and the project's own files: most incidents confirmed, some with a wrong cause, several machinery incidents missed. Quota sources probed without model calls (Claude `~/.claude.json` cache, Codex rollouts, agy `/usage`). Result: `docs/state/plan-next.md` rewritten as the plan (Phase 0 spikes, 3.0.1 fixes, quota gate, project roles; decisions D1-D8 for the human), reviewed by a fresh FPF session and a reference check. Nothing implemented.
- Added to the plan at the human's request: owner request lead time in the dashboard, direct traceability of every task to its origin (`Origin: REQ-NNN | T-NNN | none`), and terms checked against FPF (owner = the human's role; request kinds wish / problem report / question; requirement and defect as separate terms; "user" only for product end users).

## 2026-10-25 - 2026-10-26

- The human's answers added to `docs/state/plan-next.md` (owner requests, tokens T1-T4, D10-D12): request marks t0-t4 with time to readiness and time to confirmation counted apart, owner waits and inactivity apart, calendar hours; no event journal (times from the register and attempt summaries copied into the committed `T-NNN.verify.json`); origin only as a ledger column; tokens read free from the tools' machine output and session files, cross-checked; `Size: S/M/L` with a token forecast per model and effort; bureaucracy cost of workers and the Orchestrator. Nothing implemented.

## 2026-12-20

- Field analysis of a second project on 3.0.0: why its work took so long. Sources: the Orchestrator transcript, `.runtime/*.json`, git, Claude and Codex session files, and the `requests/` inbox. Found: most of the time was vendor limits; a part of the rework came from Orchestrator Task File errors and template defects; testers caught real defects; a formal finding took several rounds; a committed result was deleted by the cleanup.
  - The owner chose Phase A as the first fixes, in order (D13). Nothing implemented.

## 2026-12-27

- Read the `requests/` inbox against the 3.0.0 code; two new requests (fix-forward instead of rollback, Ponytail). The owner stated requirements O1-O8. First cross-project statistics of models and start context taken from `.runtime`, Codex logs, and Claude session files of four projects. `plan-next.md` §3 "Order of work" written: baseline, releases R1-R4, decisions D15-D19. Nothing implemented.
- The owner answered D18-D20: waiver allowed except `critical`, secrets, data loss; one statistics folder for all projects; request cost with a shown accuracy limit. Storage tested for parallel writes on that folder, `design-statistics.md` written, a working prototype of the collector and dashboard built. Found: Codex packs old sessions to `.jsonl.zst`; Claude session files older than about 30 days are gone.
- R1 = 3.0.1 implemented in a separate worktree, tag `v3.0.1`. The owner answered D15-D24. Details of what changed: `.agentflow/CHANGELOG.md`; why: `docs/state/decisions.md`.
  - Checks: `dev/test_gate_spec.py` 58, `dev/test_gate_rules.py` 140, `dev/test_launcher.py` nine scenarios, `dev/test_stats.py` 11, all pass; links in 39 Markdown files.
  - Real workers in a throwaway project: eight developer and tester runs of Haiku 5.5, Sonnet 5.6, Luna, Sol 6.2, all accepted with `-Accept`; the first version of the launcher and the final one.
  - The new reading of findings over the old Tester Results of four projects: no verdict became softer; two contradictory ones are now reported.
  - An independent review (fresh Opus session) found 25 defects, all fixed. The last real run found one more: `-Accept` twice in one PowerShell session.
  - On the owner's computer: statistics installed, daily Task Scheduler entry, `AGENTFLOW_STATS`.
  - Seven requests in `requests/` got their `## Result`.
- R2 = 3.1.0 implemented on `release/3.1.0`: owner requests with feedback in rounds (`ledger.py request`, ledger column `Origin`), dashboard block «Ждут тебя», statistics tab «Запросы» with agents of other projects. What changed: `.agentflow/CHANGELOG.md`; why: `docs/state/decisions.md`. An independent review of 3.1.0 found 14 defects, the worst: bold text inside the owner's answer was dropped and the request closed; all are fixed, each with a case in `dev/test_requests.py` or `dev/test_stats.py`. The lists of R1 and R2, Phase A, and Phase 1 left `plan-next.md`; what remains of them is listed there.
- 3.1.0 merged into `main` (tag `v3.1.0`) on the owner's word. 3.1.1 on `release/3.1.1`: the statistics page rebuilt after the owner's mockup, any dates, `request ready --broke`. Checked in a headless browser: every control clicked, figures for five periods equal to a second count written apart, six tabs in four widths and both themes (contrast, overflow, target size), the single file offline on a later date. Found this way: typing a date by keyboard lost digits, and "to" before "from" mixed the period; both fixed.
- 3.1.1 reworked on the owner's word after an audit against their UX/UI requirements (seven violations: other rows closed, the button «Показать ещё» jumped onto a task link, self-reload, tabs shifted by 1-3 px, field heights, no norms, two chart tones under 3:1). Norms, focus, cards with a question, colours of the owner's design system. Checked: 125 page checks against a second count (verdicts, order, and focus included), 75 views (text and fill contrast, overflow, targets), 10 checks of requests on made-up data, positions before and after every click. Found this way: the tab «Качество» was wider than a tablet, and two scale fills were too pale.
  - The five suites in `dev/` pass, `test_stats.py` and `test_requests.py` on Python 3.10 too. Installed in the owner's statistics folder (the old copy there was unchanged 3.1.1) and checked again on the installed page.
  - Asked the owner: the norms, the merge of `release/3.1.1`, the push with tags.
- On the owner's word ("merge everything so that all is current, commit, push") `release/3.1.1` merged into `main`, versions tagged, worktree and merged branches removed, the page checks moved into `dev/test_page.py` on made-up data. The push was held: the repository is public, and the new commits named the owner's projects.
- On the owner's word the unpushed commits were rebuilt without names, paths, figures, and permissions of the owner's projects (`decisions.md`, No data of the owner's projects in this repository), the tags moved, and `main` pushed with `v3.0.1`, `v3.1.0`, `v3.1.1`. All six suites in `dev/` pass on the result.
- Moved from the handoff. `dev/test_page.py` noticed 12 of 12 faults put into copies of the page. 3.1.0: the project dashboard checked on copies of two live projects, both themes and phone width; the collector on the real session files gave the same sums as 3.0.1. Live, before the review fixes: a Sonnet 5.6 Orchestrator with Haiku workers took two wishes and a question from one message and led one request into round 2.
- Read seven reviews of the statistics page (Claude, ChatGPT, Grok, DeepSeek, Alice, Qwen, Kimi), checked each remark in the page's own functions and in `collect.py`, and wrote one list: 34 remarks taken, 10 not taken with the reason, 6 about AgentFlow itself. The worst: tasks without launch records counted as first-try successes, and returns by a Tester counted as passed checks. Planned as 3.1.2; nothing implemented.
- Checked that list a second time on the owner's word: figures recomputed with the page's own functions, verdicts of the Testers read from the Task Files. The figures hold except one share taken from another period. Corrected in the list and in 3.1.2: the update of a live project does not wait for the page, returns by a Tester are counted apart from refusals, price by model is the full price of the work, focus is not chosen by money lost, remarks that had been dropped without a reason are back. Nothing implemented.
- The owner refused Sonnet as Orchestrator (splitting needs the smartest model) and asked which effort it needs. Read the vendor's and independent measurements and the own session files: all Orchestrator sessions ran on one effort, so the field data cannot compare levels; thinking is a small part of the Orchestrator's cost, the length of its context a large one. Proposed `high` for the session and `xhigh` for splitting only; 3.1.2, item 4. Nothing implemented.
- 2026-12-28: tested how the effort can go up without the human: a command or skill with `effort: xhigh`, called by the model itself after a line from a script or a hook, raises it to the end of the turn; `ultrathink` in a hook does nothing. The owner accepted it for the Orchestrator (two rejections in a chain, splitting a Stage) and kept the effort of workers with the Orchestrator. Planned in 3.1.2, item 4; nothing implemented.
- 2026-12-28: the owner doubted that a worker needs a chosen effort at all. Read the task history of four projects (closed Developer tasks with a known effort): on the same model and risk no visible gain from more effort, the risk decides; more effort or a stronger model after a rejection seldom helped; Testers on `low` found less. Took back the advice "effort first, then the model". Proposed a fixed `medium` for Developers and `high` for Testers, no answer yet. Figures are local. Nothing implemented.
- 2026-12-28: replaced the names of two of the owner's projects (now "project B", "project C") and a local path in seven current files, on the owner's word (3.1.2, item 1). Committed together with the state texts since 3.1.1, not pushed.
