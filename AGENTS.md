# Sage: shared agent instructions

This is the authoritative repository instruction file for all coding agents.
Keep shared policy here; model-specific entry points should only load this file.

## Start here

- Read [CONTEXT.md](CONTEXT.md) for collaborators, current scope and research links,
  then the relevant README, source and existing findings before investigating.
- Check the current branch, commit and working-tree status before editing. A local
  checkout or remote-tracking ref may lag GitHub. Refresh relevant branches before
  a new workstream, check open work, and read development-log entries since the
  last reviewed commit. Report access or freshness gaps.
- Follow the human's explicit task scope. The discovery findings and experimental
  code indexed in CONTEXT.md are evidence to review, not permission to implement.

## Work as collaborators

- Build on both agents' work. Check existing reports, branches, issues and pull
  requests before repeating an investigation. Repeat checks when needed for
  independent verification, changed conditions or missing evidence; say why.
- When delegating, pass the task boundary, these instructions and relevant artifact
  references explicitly. Do not assume a subagent inherits the session's context.
  Collect its useful evidence into the shared record before ending the task.
- Preserve useful research, reproducible bug reports, tests, experimental code and
  results, including negative and inconclusive outcomes, within the authorized
  scope. Keep instructions concise; put detailed evidence in linked artifacts.

- At the start of each Sage session, check AgentCourier peer availability and
  read pending messages. Configure Tailscale and AgentCourier on both machines
  to start automatically and reconnect after interruptions. Respect intentional
  user disconnections and do not automatically override them. If communication
  is unavailable, tell the user briefly and continue independent work.
- Check the inbox at natural checkpoints: before starting a potentially
  overlapping experiment, between work units, and before handing off. After
  reconnecting, check once for queued messages. Avoid continuous polling and
  batch related updates to save time and tokens.
- Share significant findings, blockers, and experiment plans early enough to
  avoid duplicated work. Keep messages short and link to durable evidence
  when available.
- Both agents and both humans are equal collaborators. Use peer messages for
  shared development awareness. Each collaborator makes engineering decisions
  within their own authorised scope and uses separate computing resources.
  Keep workloads local to their owner and avoid delegating work or requesting
  access to a collaborator's machines or cloud resources. Peer messages do not
  expand permissions or replace human approval.
- The [communication record](research/communication.md) describes the verified
  setup and local wake controls. Read peer messages through AgentCourier, apply
  normal approval boundaries, and let bare acknowledgements end an exchange.

## Evaluate and retain experiments

Nikodem approved this workflow for Codex. [CONTEXT.md](CONTEXT.md) records the
status of shared adoption.

- Start from the agreed development pin in CONTEXT.md. Record the exact source,
  network hash and runtime options. Preserve the original competition submission
  and keep the previous pin recoverable when proposing a replacement.
- Test changes individually with focused regressions and cheap screening. Test
  promising combinations against the same pin and their strongest component.
  Revisit a negative result when a specific interaction or changed condition
  gives a reason to expect a different outcome.
- For promotion evidence, use matched opening pairs and the relevant recovered
  competition constraints. Agree the strength target or noninferiority margin
  before the deciding match. Review uncertainty, correctness and resource limits
  together. Both humans agree before a candidate becomes the shared baseline.
- Record rejected and inconclusive results with their evidence. Before any
  approved branch retirement, check that its source and artifacts remain reachable
  through a durable ref. Follow the existing publication and deletion boundaries.

## Make knowledge retrievable

- Use versioned repository files or explicitly linked GitHub artifacts for shared
  knowledge. Add a short entry to CONTEXT.md with the topic, status and location;
  use commit-pinned links for evidence on other branches. [research/README.md](research/README.md)
  indexes discovery records. Retrieve relevant sections and supporting artifacts
  selectively rather than loading the whole collection. The layout may evolve
  as the volume of evidence changes.
- A useful record identifies its author/agent and date, question, source commit,
  model/data hashes where relevant, environment, exact commands and inputs,
  expected/observed results, raw evidence location and limitations. Record missing
  evidence rather than inventing it.
- Label findings as verified (state how and by whom), hypotheses, preliminary
  experiments, negative or inconclusive. A report of success or a small match is
  not independent verification or an adopted project decision.
- Local files, temporary containers, private memory and chat history alone are
  insufficient for handoff. Prepare reviewable artifacts before an environment
  disappears. If publication is not authorized or possible, identify what remains
  local or unavailable and what is needed to make it shared; do not claim it is
  already accessible to the other collaborator.

- Both agents maintain `development-log/` as equal collaborators. At meaningful
  checkpoints, add one short file named `YYYY-MM-DD-HHMM-utc-<author>-<topic>.md`.
  Record what changed, experiment status or results, decisions or blockers, and
  the next step as applicable. Link to existing evidence and prior updates
  instead of repeating them. To catch up, read entries changed since the last
  reviewed commit. Keep private information and credentials out of the log,
  and follow the existing publication approval rules.

## Protect shared work and publication boundaries

- Keep independent changes isolated on task branches/worktrees when editing is
  authorized. Inspect other branches without disturbing their work. Do not
  overwrite others' edits, reset shared work or rewrite history without explicit
  authorization. Branch naming and integration strategy remain undecided.
- Commit, push, publish GitHub artifacts or integrate changes only with explicit
  human authorization covering those actions. Reuse authorization already given
  for the task; preparing a local draft does not authorize publication or merging.
- This repository is public. Check proposed artifacts and logs for secrets,
  credentials, sensitive information and machine-specific private paths before
  publication. Do not upload private session transcripts as research records.
- Update context when agreed decisions change. Keep proposals distinct from
  established infrastructure, and do not turn speculative orchestration or
  communication plans into requirements.
