# Project Plan

Project: AgentFlow template.

## Goal

A small, tool-agnostic template that lets one Orchestrator and fresh worker sessions run a software project without losing state, with rules enforced by the tools.

Tasks are not listed here: they live in `docs/tasks/tasks.md` with a `Stage` column. See `.agentflow/protocol.md`, "Planning levels".

## Roadmap

### Stage 1. Team layer and launcher

Status: closed.

Exit criteria: roles, Task Files, ledger, launcher with preflight work on a live project (1.2.0).

### Stage 2. 2.0.0: enforcement, states, template vs project

Status: closed.

Exit criteria: P0-P4 of the FPF audit committed; sandbox checks pass; the branch is merged by the human. (Merged; 2.1.0 dashboard on top.)

### Stage 3. Wake-up and pilot (2.2.0)

Status: current.

Exit criteria: 2.2.0 shipped (`.agentflow/CHANGELOG.md`) with its sandbox matrix passing; one real project updated with the "Update" procedure and a full task cycle run with the real tools and `-Wait`; findings in `docs/state/known-issues.md`.

### Stage 4. Model per task (2.3.0)

Status: current (implemented on `release/2.3.0`, `3e83936`; the agy path is not yet tested on a machine with agy).

Exit criteria: `Model: strong` launches claude and codex with the id from `.agentflow/tools/models.json` or the env override; the launch line, `T-NNN.json`, and `-Status` show the model; an unknown tier or id is refused with the valid list; no `Model:` line leaves the command line unchanged; the agy path is tested on a machine that has it; every statement in "Choosing the model" has a vendor source or is labelled practice.

### Stage 5. Product definition and owner tasks (2.4.0)

Status: current.

Exit criteria: 2.4.0 committed on `release/2.4.0` (`5f74ce3`, FPF re-check fixes on top); `python dev/test_gate_spec.py` passes; the human copies the layer into one live project and its feedback is in `docs/state/known-issues.md`.

Stages 3-6 are implemented and merged into `main`; one pilot on a live project (NelliRadar, skill `integrate-agentflow`) can close all four (`docs/state/current-step.md`).

### Stage 6. Two folders: `.agentflow/` and `docs/` (3.0.0)

Status: current.

Exit criteria: 3.0.0 committed (`.agentflow/CHANGELOG.md`); `python dev/test_gate_spec.py` passes on the new layout; a launcher smoke run (`-Manual`, `-Status`, `-MarkFinished`, dashboard build) passes in a throwaway project; the skill `integrate-agentflow` installs AgentFlow into one live project (brownfield or migrate) without rewriting project text, and the human's feedback is in `docs/state/known-issues.md`.

Project A (document analysis, greenfield install of 3.0.0) gave the first field feedback (`docs/state/known-issues.md`, 2026-10-18); a brownfield or migrate install is still open.

### Stage 7. Field fixes and the owner's requirements (3.0.1 to 3.3.0)

Status: current. R1 (`v3.0.1`), R2 (`v3.1.0`), and 3.1.1 (`v3.1.1`, statistics page with norms and a focus) shipped 2026-12-27; R3 and R4 planned.

Exit criteria: releases R1-R4 of `docs/state/plan-next.md` §3 "Order of work" shipped in that order (D15), each code fix with a `dev/` case that fails on 3.0.0; the scripts in `dev/` pass; project A updated as the pilot of the roles release, its local patches moved out of `.agentflow/`; the quota gate refuses the fixture "5h free, weekly 1% left".
