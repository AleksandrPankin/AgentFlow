# T-NNN: <short title>

<!-- Task File template. Only the Orchestrator copies and fills it: docs/tasks/T-NNN-slug.md.
     Fields, states, gates: .agentflow/protocol.md. Task state lives in docs/tasks/tasks.md. -->

Role: developer | tester | deployer
Tool: claude | codex | agy | antigravity      <!-- .agentflow/roles/tool-routing.md -->
Model: default                                <!-- small | standard | strong | <id from .agentflow/tools/models.json>; .agentflow/roles/tool-routing.md, Choosing the model -->
Effort: default                               <!-- low | medium | high | xhigh | max (per tool in .agentflow/tools/models.json) -->
Kind: feature                                 <!-- mechanical | feature | integration | data | research | check (tester) | deploy: what the statistics compare -->
Needs: none                                   <!-- only what the task cannot do without: browser | web | mcp:<server> | skill:<name>; the worker gets nothing else -->
Stage: <Stage number from docs/plan.md>
Spec: <FR-###, AC-###, ADR-###> | none - <reason> | spike - <Q-ID>   <!-- with docs/product/ only; developer: required; items PROPOSED or APPROVED -->
Depends on: T-xxx | none
Branch: t-NNN-slug                            <!-- developer -->
Worktree: <worktrees>\<repo>-t-NNN-slug       <!-- developer; <worktrees> from Project rules -->
Risk: low | risky | critical                  <!-- developer; what a failure costs: .agentflow/protocol.md, Task lifecycle, Flow 1 -->
Independent check: tester | none - <reason>   <!-- developer; risky, critical: tester -->
Acceptance test: T-xxx                        <!-- developer, Risk critical: the done task (another tool or model) that wrote the test; its files go to Do not touch -->
Resume: none                                  <!-- after a failed attempt: <commit SHA> | start fresh (the draft is saved, then dropped) -->
Verifies: T-xxx @ <SHA>                       <!-- tester: checked task and commit -->
Deploys: <SHA>                                <!-- deployer -->
On failure: rollback                          <!-- deployer: rollback | fix-forward (no active user depends on the service) -->
Rollback: <runbook section or command>        <!-- deployer with On failure: rollback -->
Target: staging | prod                        <!-- deployer; tester after a deploy. Pre-merge tester: delete the line -->

## Goal

One or two sentences: what must be different.

## Read first

<!-- A product entry names its sections: `docs/product/03_PRD.md - FR-012, AC-012`; the worker reads only those. -->

- files to read

## Allowed files

<!-- One pattern per bullet. Tests that check the changed behaviour belong here too: an old test that contradicts the task, left in Do not touch, guarantees `blocked`. -->

- what may change (tester, deployer: nothing)

## Do not touch

- what must not change

## Setup

<!-- Prepared by the launcher before the start, not by the worker: `- link: node_modules`, `- copy: dist`, `- env: FOO=bar`. "nothing" is an answer too. -->

## Port

<!-- Developer or tester that starts a server or tests: PORT=<unique in this batch>. Tests read it from the environment. -->

## Rebuild together

<!-- Deployer, and developers of shared parts: what is rebuilt or deployed with this task, in dependency order. "nothing" is an answer too. -->

## Acceptance criteria

<!-- With docs/product/: a criterion cites the AC it refines, "AC-012: ...", and adds no new obligation. -->

- [ ] checkable criterion 1
- [ ] checkable criterion 2

## Checks

<!-- Exact commands that prove the criteria; the worker and acceptance run them verbatim (PowerShell on Windows, sh elsewhere).
     Narrow: one spec file or filter; local only (AGENTFLOW_TARGET=local).
     A check without a command (screenshot, manual step): its own line without backticks, and give the task a Tester.
     The launcher tries each command once on the main branch: it may fail there, but not by a wrong path or option; costly or
     unsafe to try: end the line with (no dry-run). `- expect-fail: `<command>` - until T-xxx`: red on purpose until that task. -->

- `<command>` - which criterion it proves

## Result

<!-- Filled by the worker. Format: its role file. -->
