# Tool routing

Which tool takes which task. Read by the [Orchestrator](orchestrator.md) only. The choice goes to `Tool:` in the Task File and to the ledger `Tool` column.

This file is shared by all projects and replaced on template update: notes from one project go to its Project rules, `## Tool routing`. As of 2026-10; the strengths below are defaults, not measurements: confirm them on your own tasks.

## How to choose

1. Fit: the tables below.
2. Remaining limit: at session start the human says what is left per tool. Not said: the Orchestrator asks in one line. Do not write limits to memory.
3. Expensive tools only where a mistake is expensive: mechanical edits, renames, simple tests go to the cheapest fitting tool or a smaller model ([Choosing the model](#choosing-the-model)).
4. Tester on a different tool than the Developer when possible: another model has other blind spots. Codex first: only there [review isolation](../protocol.md#terms) is a sandbox.

## Tools

| Tool | Strong | Weak |
|---|---|---|
| Claude Code | complex multi-file work and architecture; long action chains; project memory (`CLAUDE.md`, commands) | more tokens per task; limits per time window |
| Codex CLI | fewer tokens per task; sandbox modes; small models for simple tasks; reads `AGENTS.md` | large multi-file changes |
| Antigravity (IDE) | built-in browser agent: sites, screen widths, screenshots | not automatable: `-Manual` only |
| Antigravity CLI | context up to 1M tokens: large code, logs, dumps; fast models; free quota | young; slows down when the quota ends; soft confirmations: never production |

## Routing

| Task | First choice | Fallback |
|---|---|---|
| Orchestrator: plan, split, accept | Claude Code | Codex |
| Developer: complex, several files, architecture | Claude Code | Codex (larger model) |
| Developer: small, isolated, clear criteria | Codex (smaller model) | Antigravity CLI |
| Tester: code review, test runs | Codex | Claude Code |
| Tester: interface in a browser, widths, screenshots | Antigravity (IDE) | Claude Code + Playwright |
| Reading large code, logs, data | Antigravity CLI | Claude Code |
| Deployer | the platform project's session (Project rules `## Deploy`), where server access and the deploy script are set up | never Antigravity CLI for production |

## Fallback by limit

Used when the `-Wait` line or `-Status` shows a limit, or the attempt is `dead` / `error` without a Result, after the lock is released ([Recovery](../protocol.md#recovery-stale-task), rule 5).

| Out of | Use instead |
|---|---|
| Claude Code | Codex (larger model) |
| Codex | Antigravity CLI (`-i`); for review: Claude Code |
| Antigravity CLI | Codex |

No tool left: the task is `blocked` and one line to the human. Orchestrator out of Claude limit: hand the role to Codex through `docs/state/handoff.md`; Claude stays for splitting and disputed acceptance.

## Choosing the model

The Task File names a tier, not a model: `Model: small | standard | strong` (or an id listed in [.agentflow/tools/models.json](../tools/models.json)), and `Effort: low | medium | high | xhigh | max`. `default` or no line = the owner's `- default:` tier for a developer if Project rules set one, else the tool's own setting. The launcher maps the tier to the tool's model, records it per attempt, and preflight refuses a value the table does not list or the owner's limits exclude. Tiers as of 2026-12-27 (`models.json`, `verifiedAt`):

| Tier | Claude Code | Codex | Antigravity CLI (2026-10-06) |
|---|---|---|---|
| small | Haiku 5.5 | GPT-6 Luna | Gemini 3.8 Flash low |
| standard | Sonnet 5.6 | GPT-6.2 Sol | Gemini 3.8 Flash medium |
| strong | Opus 5.6 | GPT-6.3 Astra | Gemini 3.8 Flash high |

Above `strong`, by explicit id only and with a reason in the ledger `Notes`: `claude-fable-5-2`. Older ids in `models.json` stay for comparison with recorded statistics; new tasks use tiers.

**Owner's limits** come first and live in Project rules, `## Tool routing`, one bullet each, read by preflight: `- forbid: codex strong`, `- max: standard`, `- default: small`, `- allow: strong` (also with a tool: `- max: codex standard`). The Orchestrator writes them from the owner's words with the journal date.

Start low, and let the tier follow the ability the task needs. `Risk` sets the checker, not the worker's model.

| Task kind (`Kind:`) | Model | Effort |
|---|---|---|
| `mechanical`: skeleton, config, renames, doc fixes, glue | small | default (Codex, agy: low) |
| `feature` with clear criteria and tests | small; standard with a named trigger: an external library or API, async or concurrency, data integrity (dedup, merge, migration), several modules | default (Codex: medium) |
| `integration`, `data` | standard | default (Codex: medium) |
| `research`; bulk extraction with a Tester | standard | default (Codex: medium) |
| developer, `Risk: critical`, or after a failure with cause `model` on `standard` | strong | high or xhigh |
| `check` of a `low` or `risky` task | standard | high |
| `check` of a `critical` task, or a second opinion on a disputed verdict | strong | high |
| large read-only reading of code, logs, data | the tool with the longest context, small | low |
| Deployer | not set by the Orchestrator: the platform project's session | - |

Rules:

1. Judge cost per accepted task, not per attempt. The cheaper model goes first when its share of first-try successes is above cost(cheap) / cost(next). At list prices of 2026-12-27 `small` costs 1/20 of `standard` per token (Haiku 5.5 and Luna $0.10 / $0.50 per million input / output, Sonnet 5.6 and Sol 6.2 $2 / $10), and `strong` 2 times (Opus 5.6) to 4 times (Astra 6.3) `standard`: an unclear case starts at `small`. What a failed attempt really costs is the Tester and your own context, so a named trigger still beats the ratio.
2. Name the effort for Codex: `default` there is the human's own `model_reasoning_effort`, often `high` or `xhigh`, and a small model at `xhigh` is no longer cheap.
3. Before a stronger model, try more effort on the same one; a newer model at lower effort often matches an older one at high effort.
4. Escalation is the rule: an attempt that failed with cause `model` is repeated one tier up, from the commit and findings of the first. Another cause: fix that cause, keep the model.
5. A choice above the table goes to the ledger `Notes` with the reason.

Basis. Field data of four projects on 3.0.0 (developer tasks without document analysis): the smallest model lost little in first-try successes and cost a small part of `standard` per launch (tasks differ, causes were not recorded: not a ranking). Subscriptions are not billed by list prices, and how they weigh a model is not published. Tester on `standard` with high effort: every planted defect found in one field test. Model lists: `models.json`, `sources`; prices: the vendors' price pages, also in the template's `stats/app/prices.json`. The rest is AgentFlow practice, to be replaced by the statistics that `Kind`, `Cause`, and the session ids now collect.

## Tool notes

| Way of working | Started by | What the human sees | Log | Own worktree and gate |
|---|---|---|---|---|
| Subagent of a session (`Agent`) | the session itself | a line in the session panel, no window | none | no: only for looking around and small reads |
| Codex worker | `run-task.ps1 T-NNN codex` | window with text as it works | the same text | yes; the Tester is sandboxed |
| Claude worker | `run-task.ps1 T-NNN claude` | window with one line per action | every event as JSON | yes; not sandboxed, the end check compares |
| Antigravity CLI worker | `run-task.ps1 T-NNN agy` | its interactive window, closed by `-Wait` | transcript | yes |
| `-Manual` | a human | the tool the human opened | none | yes |

- Closing a worker's window stops the worker. A window without new lines can be a long command: `-Status` shows the minutes since the last output.
- Never pipe the launcher into `select -First`: PowerShell stops it halfway.
- What a worker starts with (first call with the Worker brief, measured 2026-12-27 on a machine with several MCP servers and plugins): Haiku 17k tokens and Sonnet 23k, against 49k with the human's setup; Codex 10-12k against 23k.
- Claude workers have the Bash tool only (PowerShell too when Git Bash is missing); PowerShell commands go through `pwsh -NoProfile -Command`.
- `mcp_servers={}` no longer empties the list in Codex 0.180, so the launcher switches each server off by name.
- Launch: `.agentflow/tools/run-task.ps1 T-NNN <codex|claude|agy>`. Machine settings are environment variables, not script edits: `AGENTFLOW_CODEX` (codex path, `*` allowed, the newest match wins), `AGENTFLOW_CODEX_ARGS` (for example `-m <model>`).
- Antigravity CLI: interactive only (`-i`); `-p` prints nothing until the end, so work and a hang look the same.
- Antigravity CLI: the launcher adds the worker folder to its trusted folders (`trustedWorkspaces` in `%USERPROFILE%\.gemini\antigravity-cli\settings.json`, override `AGENTFLOW_AGY_SETTINGS`) and `-Cleanup` removes it; the first run on a machine passes the setup wizard by hand once. Its window stays open after the work: `-Wait` closes it once the Result is filled. Error 500: retry, not a task failure.
- Waiting for workers (`-Wait`, protocol Runtime state rule 3): Claude Code as Orchestrator runs it with `run_in_background` and is woken on exit; Codex runs it in the foreground with a timeout (`-TimeoutMin`); a host with neither polls `-Status`.
- Antigravity (IDE): `.agentflow/tools/run-task.ps1 T-NNN -Manual`, the human starts the task, then `-MarkFinished`.
- Prompt for tools without slash commands (they read `AGENTS.md` themselves): `Your role: .agentflow/roles/<role>.md. Your task: docs/tasks/T-NNN-slug.md. Follow .agentflow/protocol.md, section "Starting a role session".` Claude Code: `/start-role <role> docs/tasks/T-NNN-slug.md`.
