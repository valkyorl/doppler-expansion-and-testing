# Variants

Proposed changes to Doppler that a study compares against the current
version, for example `sparsification_fix.py`. Variants are **ephemeral**:
when the comparison is done, a variant is either promoted into the real
modules or deleted. Keeping one longer is the user's decision, case by case,
and is noted in `CHANGES.md`. Older variants are found in git history, not
here.

A variant changes behaviour, so whether to try it, and whether to promote
it, are scientific decisions for the user (`CLAUDE.md`, "Research
ownership").

## Writing a variant

One module per proposal, `variants/<name>.py`. Its docstring states:

- the problem it addresses (e.g. a driver in `docs/decisions.md`,
  "What drives the sparsification");
- what it changes, and every new assumption or departure from the paper;
- the study that tests it.

The module defines replacement functions and a `REPLACEMENTS` dict
`{module: {name: replacement}}`. A study runs the current and the variant
version side by side:

```python
from doppler2026.variants import applied
from doppler2026.variants import sparsification_fix as fix

baseline = run(config)
with applied(fix.REPLACEMENTS):
    proposed = run(config)
```

`applied` swaps the functions in for the duration of the `with` block and
restores them afterwards, so the real modules are never edited and other
runs are unaffected. Replace the function where it is looked up: if
`controller.py` does `from .filters import operational_check`, replace
`controller.operational_check`, not `filters.operational_check`. The
study's `config.json` should record which variant ran.

If the change is only a setting, the variant is a `defender_config()` that
returns the current settings with that setting changed, and the study passes
it to the controller. The real defaults stay as they are.

## Promoting or deleting

- **Promote:** move the change into the real module, normally as an option
  whose default the user chooses; record the decision in
  `docs/decisions.md`, update the docs it affects, and delete the variant.
- **Delete:** remove the module; the study's results and `CHANGES.md` say
  what was tried and why it was dropped.

## Current variants

| Variant | Proposal | Tested by |
|---|---|---|
| `no_link_loss` | Candidates may rewire links but may not reduce how many are active | `studies/no_link_loss_original.py` (earlier on the synthetic BN1 layouts, git history) |
| `overlap_objective` | The MILP minimizes edge overlap, with no security filter and selection by least overlap | No study now; on the synthetic BN1 layouts no candidate passed the stretch limit |
| `one_spare` | One spare transponder at every PoP; removals still allowed | `studies/one_spare_original.py`, and with `no_link_loss` `studies/one_spare_no_link_loss_original.py` |
| `stretch_slack` | Stretch limit with an additive allowance: l(P') <= S_max x l(P⁰) + slack (km) | With `one_spare` and `no_link_loss`, 1,000 km: `studies/stretch_slack_one_spare_no_link_loss_original.py` |

Promoted 2026-12-16 (user): `oracle_history`. τ is computed between the
benign-aware oracle's old and fresh plans in `security.py` itself (D35), and
traceroute τ is removed. The variant module is in git history up to commit
`52f6085`.
