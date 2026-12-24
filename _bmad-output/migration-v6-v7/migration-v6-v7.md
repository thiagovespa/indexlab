---
type: migration
title: "IndexLab: BMad v6 to v7 migration"
status: done
created: 2026-12-24
---

# IndexLab: BMad v6 to v7 migration

Approved by the user and applied on 2026-12-24.

Backup: `.v6-v7-migration-backup-20261224-1510/` (`_bmad/` before cleanup, plus `_bmad-output/`, verified identical).

## Inventory

Matched signal: a dated brief folder. There is no PRD, UX, architecture, `epics.md`, `sprint-status.yaml`, story or spec folder.

| File | Contents |
|---|---|
| `planning-artifacts/briefs/brief-indexlab-2026-09-25/brief.md` | Product brief, draft |
| `planning-artifacts/briefs/brief-indexlab-2026-09-25/addendum.md` | Dataset and baseline survey |
| `planning-artifacts/briefs/brief-indexlab-2026-09-25/.memlog.md` | Decision log (git-ignored) |
| `test-artifacts/` | Empty |

## Questions

| Question | Proposed answer | Reason |
|---|---|---|
| Is all planning content in `planning-artifacts/`, with no implementation content? | Yes | No implementation folder exists. `indexlab-bmad-context/` is source material and stays where it is. |
| Does the work touch other repositories, or do planning files need their own git history? | No | Single repository, `repo_topology = "monorepo"`. |

Accepted by the user when approving this plan on 2026-12-24.

## Moves

Paths are relative to `_bmad-output/`.

| From | To |
|---|---|
| `planning-artifacts/` | `initiative-indexlab/` |
| `planning-artifacts/briefs/brief-indexlab-2026-09-25/` | `initiative-indexlab/brief-indexlab-2026-09-25/` |
| `brief.md` in that folder | `brief-indexlab-2026-09-25.md`, adding `type: brief` to its frontmatter |
| `addendum.md`, `.memlog.md` in that folder | Same folder, unchanged |

The emptied `briefs/` folder is removed. The files are not tracked by git yet, so these are plain moves.

## New files

- `initiative-indexlab/initiative-indexlab.md`: the initiative envelope. Description, Outcome and `Done when` come from the brief's existing text. Requirements stay open because there is no PRD.
- `initiative-indexlab/tickets/tickets.toml`: no epics yet.
- `backlog/.gitkeep` and `archive/.gitkeep`.

## Configuration

- Set `active_initiative = "initiative-indexlab"` under `[core]` in `_bmad/custom/config.user.toml`.
- No module path lies inside the planning folder.

## Left in place

- `test-artifacts/`: owned by TEA, outside the planning folder.

## Path rewrites

No relative links in the moved files, and no file in the project reads the old paths. `.memlog.md` mentions `brief.md` and `addendum.md` as history and stays unchanged.

## Repository

The repository has no commits. No commit is made unless the user asks. The backup ignores itself in git.

## Noticed, not changed

The brief has a second, empty "Who This Serves" section after the filled one.

## Verification

| Check | Result |
|---|---|
| Every v6 source file is in the initiative; `test-artifacts/` left in place | Pass |
| Document folder kept its name and all three files; main file matches the folder | Pass |
| Contents match the backup; the brief differs only by the added `type: brief` | Pass |
| `initiative-indexlab/`, `backlog/` and `archive/` exist | Pass |
| `tickets.py status` exits 0, with 0 tickets | Pass |
| `active_initiative` and `output_folder` resolve | Pass |
| No live reference to the old paths (only this record names them) | Pass |
| Backup holds every source file and is ignored by git | Pass |
| Stories, epics, build records, spec folders, coverage map, dated versions, moved module paths | Not applicable, none existed |

## TEA settings (separate migration, same day)

Removed `ci_platform`, `risk_threshold`, `test_design_output`, `test_review_output` and `trace_output`, all at their defaults. Booleans are now strings. Removed `_bmad/tea/config.yaml` and `_bmad/tea/module-help.csv`; both are in the backup. The merged table holds only the 13 supported keys.
