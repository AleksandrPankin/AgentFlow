# Session Handoff

## As of

2026-12-27. `main` = 3.1.1, on GitHub with tags `v3.0.1`, `v3.1.0`, `v3.1.1`. The repository is public.

## Goal

Keep AgentFlow small while its rules are enforced by the tools. 3.0.0 splits every project into `.agentflow/` (the machine, replaced as a whole on update) and `docs/` (the project's knowledge, never touched by an update), and installs by an LLM procedure instead of copying.

## Verified state

- `python dev/test_gate_spec.py`, `test_gate_rules.py`, `test_launcher.py`, `test_stats.py`, `test_requests.py`, `test_page.py`: all pass (2026-12-27); about a minute when run at the same time.
- Real workers of Claude (Haiku 5.5, Sonnet 5.6) and Codex (Luna, Sol 6.2) as developers and testers, `-Wait`, `-Accept`, `-Cleanup` in a throwaway project.
- The statistics page of 3.1.1 and its collector on the owner's computer: every control clicked in a headless browser, figures, verdicts, and focus equal to a separate count, both themes, widths 320 to 1360. Installed there and checked again. The tab «Запросы» only with made-up requests: no project has 3.1.0 yet; the Task Scheduler entry `AI_statistics daily` ran once with exit code 0.
- 3.1.0: the project dashboard on copies of two live projects, both themes and phone width; the collector on the real session files: same sums as 3.0.1, and work done for other projects is now counted there.
- 3.1.0 live, before the review fixes: a Sonnet 5.6 Orchestrator with Haiku workers in a throwaway project took two wishes and a question from one message, delivered, and led one request into round 2 after the feedback. The fixes after it changed refusals and the reading of the file, checked by `dev/test_requests.py` only.
- Links of 42 Markdown files.
- Not verified: agy, non-Windows, `install.md` and the skill `integrate-agentflow` on a real project, a real production deploy under a standing approval.

## Changed since the last handoff

- The statistics page has norms, a focus, causes, and actions, and the owner's colours; it no longer reloads itself. Norms are in use as proposed: D25 in `plan-next.md`.
- `dev/test_page.py` checks that page on made-up data; it noticed 12 of 12 faults put into copies of the page.
- The commits of 3.0.1 to 3.1.1 were rebuilt without data of the owner's projects before the push. The old ones are in the local branch `backup/private-3.1.1`; it and `backup/old-history` are never pushed. Push by name (`git push origin main v3.1.1`), never `--all` or `--tags`.
- Rule from now on: no names, paths, figures, or permissions of the owner's projects in commits (`decisions.md`, 2026-12-27). They go to `docs/state/private/` (git-ignored).

## Files in flight

- `worklog_for_anaysis/` in the main folder is the owner's, git-ignored.
- `docs/state/plan-next.md`: R1 and R2 are done, R3 is next; all decisions up to D25 are answered or in use.
- `stats/` is the source; the installed copy is the folder in `AGENTFLOW_STATS`: after a change copy `app\`, `README.md`, `Обновить.cmd` there. The two files of the ChatGPT mockup in that folder are the owner's.

## False leads

- Price of a task before 27 November 2026: too low, Claude Code had already deleted a part of the sessions. Do not quote older figures.
- "Fewer refusals for the form = as much less redoing": not so, most of those refusals had another reason too.

## Assumptions

- Projects run on Windows with PowerShell 7 and Python 3; the `dev/` scripts need Python 3.12+.

## Open problems

- `docs/state/known-issues.md` and `docs/state/plan-next.md` (carried: the fork `vcherstar/AgentFlow`).
- Live projects run 2.x or no AgentFlow; check `AgentFlow version` before judging feedback.

## Files to read first

1. `.agentflow/protocol.md`
2. `docs/state/current-step.md`
3. `docs/state/plan-next.md`
4. `docs/state/design-statistics.md`
5. `docs/state/private/README.md` (local: which project is "project A", evidence, figures)
6. `requests/` (local inbox from other projects' agents, git-ignored)
