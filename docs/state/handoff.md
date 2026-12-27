# Session Handoff

## As of

2026-12-28. 3.1.1 = `b1cdbb3`, on GitHub with tags `v3.0.1`, `v3.1.0`, `v3.1.1`. The repository is public. After it one local commit, not pushed: state texts and names of the owner's projects removed; no code.

## Goal

Keep AgentFlow small while its rules are enforced by the tools. 3.0.0 splits every project into `.agentflow/` (the machine, replaced as a whole on update) and `docs/` (the project's knowledge, never touched by an update), and installs by an LLM procedure instead of copying.

## Verified state

- `python dev/test_gate_spec.py`, `test_gate_rules.py`, `test_launcher.py`, `test_stats.py`, `test_requests.py`, `test_page.py`: all pass (2026-12-27); about a minute when run at the same time.
- Real workers of Claude (Haiku 5.5, Sonnet 5.6) and Codex (Luna, Sol 6.2) as developers and testers, `-Wait`, `-Accept`, `-Cleanup` in a throwaway project.
- The statistics page of 3.1.1 and its collector on the owner's computer, in a headless browser and against a separate count; installed there. The tab «Запросы» only with made-up requests: no project has 3.1.0 yet.
- 3.1.0 live in a throwaway project before the review fixes; the fixes are checked by `dev/test_requests.py` only.
- A command or skill with `effort: xhigh`, called by the model itself after a line from a script or a hook, raises the effort to the end of the turn, then the session level is back (Claude Code 2.1.358, throwaway folders, 2026-12-28). Not tested in Codex.
- Not verified: agy, non-Windows, `install.md` and the skill `integrate-agentflow` on a real project, a real production deploy under a standing approval.

## Changed since the last handoff

- Local branches `backup/private-3.1.1` and `backup/old-history` are never pushed. Push by name (`git push origin main v3.1.1`), never `--all` or `--tags`.
- Seven reviews of the statistics page are consolidated and checked (local, `worklog_for_anaysis/00_Сводка замечаний к дашборду.md`); the work left from them is 3.1.2 in `plan-next.md`. No code changed yet.
- Effort (2026-12-28): the owner accepted that the Orchestrator goes up to `xhigh` by itself when it splits a Stage and after two rejections in a chain (`decisions.md`; the work is 3.1.2, item 4). Proposed, no answer yet: `high` for the rest of its session; `medium` for every Developer and `high` for Testers, set by the launcher instead of chosen per task.
- Rule from now on: no names, paths, figures, or permissions of the owner's projects in commits (`decisions.md`, 2026-12-27). They go to `docs/state/private/` (git-ignored).

## Files in flight

- `worklog_for_anaysis/` in the main folder is the owner's, git-ignored.
- `docs/state/plan-next.md`: 3.1.2 is next, then R3; D25 (norms) is in use as proposed.
- `stats/` is the source; the installed copy is the folder in `AGENTFLOW_STATS`: after a change copy `app\`, `README.md`, `Обновить.cmd` there. The two files of the ChatGPT mockup in that folder are the owner's.

## False leads

- Price of a task before 27 November 2026: too low, Claude Code had already deleted a part of the sessions. Do not quote older figures.
- "Fewer refusals for the form = as much less redoing": not so, most of those refusals had another reason too.
- "Correct the statistics page before a live project is updated, else before and after cannot be compared": not so, every build counts anew from the source records.
- "More effort before a stronger model" for a Developer: the task history of four projects shows no gain from it; the risk of the task decides the outcome.
- `ultrathink` in the text of a hook, or in a message sent through `claude -p`: the effort does not change.
- Reviews by DeepSeek and Qwen: they saw a cut file, so "no link from cost to task", "no rules for the norms", and "manual refresh only" are wrong.

## Assumptions

- Projects run on Windows with PowerShell 7 and Python 3; the `dev/` scripts need Python 3.12+.

## Open problems

- `docs/state/known-issues.md` and `docs/state/plan-next.md` (carried: the fork `vcherstar/AgentFlow`).
- The four registered live projects run 3.0.0, others 2.x or no AgentFlow; check `AgentFlow version` before judging feedback.

## Files to read first

1. `.agentflow/protocol.md`
2. `docs/state/current-step.md`
3. `docs/state/plan-next.md`
4. `docs/state/design-statistics.md`
5. `docs/state/private/README.md` (local: which project is "project A", evidence, figures)
6. `requests/` (local inbox from other projects' agents, git-ignored)
