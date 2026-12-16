# Studies

Small experiments for active research: each answers one question on a
subset of the networks, settings, or results, and runs in minutes. The
paper's full evaluation lives in `experiments/` instead.

Conventions:

- **One script per study**, `studies/<study>.py`, run as
  `python -m doppler2026.studies.<study>`. Its docstring states the
  question, the setup (with who decided it), and what is recorded. Settings
  are constants at the top of the script, so the script itself is the
  record of the study; a JSON config is used only when the same study is
  run with several settings.
- **Results** go to `data/results/doppler2026/studies/<study>/<run_id>/`,
  with `config.json` (every setting, git commit, package versions) and the
  usual CSV files (`docs/results_schema.md`).
- **Shared code** (running the controller in several modes, printing,
  writing results) is in `studies/common.py`; a study script is mostly its
  docstring and settings.
- **Changing a study's setup**: edit the script in place and use a new run
  id. Each run's `config.json` records every setting and the git commit, so
  older results stay explainable from git history.
- **Comparing a proposed change to Doppler** against the current version:
  put the change in `variants/` and switch it on from the study.
- **Add a row below** for each study.

| Study | Question | Added | Runs |
|---|---|---|---|
| `baseline_original` | **The reference on the original networks.** What do Doppler, static, and churn do on sprint, ANS, CRL, bellCanada, and surfNet under the current code (lag 2, Eq. 19 history, ECMP without a path limit)? 10 epochs, as in v0 | 2026-11-24 | `baseline-2026-11-24` |
| `no_link_loss_original` | Does forbidding link loss stop Doppler sparsifying on the original networks, and at what cost? Compared with `baseline_original` | 2026-11-24 | `with-churn-2026-11-24` (Doppler and constrained churn); `first-2026-11-24` (Doppler only) |
| `one_spare_original` | Does one spare transponder per PoP stop Doppler sparsifying on the original networks? | 2026-11-24 | `with-churn-2026-11-24` (Doppler and constrained churn); `first-2026-11-24` (Doppler only) |
| `one_spare_no_link_loss_original` | One spare per PoP plus no net link loss, on the original networks | 2026-11-24 | `with-churn-2026-11-24` (Doppler and constrained churn) |
| `stretch_slack_one_spare_no_link_loss_original` | One spare per PoP, no net link loss, and 1,000 km of stretch slack, on the original networks | 2026-11-24 | `first-2026-11-24` (Doppler and constrained churn) |
| `exhaustive_candidates_synthetic10` (script `exhaustive_candidates.py`) | Is Doppler stuck because no candidate is safe, or because the MILP's 50 miss the safe ones? Every candidate of epoch 1 on `synthetic10` (`one_spare` + `no_link_loss`, local link set), with T under traceroute τ and oracle-against-oracle τ, absolute and real-attacker damage, and which ones the MILP sampled | 2026-12-09 | `first-2026-12-09` (all sizes; one L for both τ, so its oracle columns cover the wrong space); `by-tau-L-2026-12-09` (each τ's own L, at most 4 changes, T also for candidates the stretch limit rejects) |
| `exhaustive_candidates_bellCanada`, `exhaustive_candidates_CRL` (script `exhaustive_candidates.py --network`) | Within the MILP's reach (at most 2 links changed), are there oracle-safe candidates the 50-candidate pool misses on the networks where Doppler is stuck? Epoch 1, each τ's own link set | 2026-12-09 | `two-changes-2026-12-09` |
| `candidate_methods_surfNet` (script `candidate_methods.py`) | How do T(G'), stretch, and the disruption to benign traffic depend on the number of links changed and on how the pool is generated? Epoch-1 pools on surfNet from Doppler's MILP, a random method (random-sign MILP, since the `draw-*` runs uniform random draws), and the random-sign MILP bucketed at exactly 1, 2, 4, 8, 16 changes; the random methods over the local L or all of E* (`--space`, one run each). `one_spare` + `no_link_loss`, oracle τ (D35), 4 pools per method (and bucket) | 2026-12-16 | `first-2026-12-16` (before buckets and `--space`; random-sign on both spaces; also holds the retired traceroute τ); `local-2026-12-16`, `expanded-2026-12-16` (4 pools per method and bucket; random-sign unlimited); `limited-local-2026-12-16`, `limited-expanded-2026-12-16` (1 pool, so 50 per method and bucket; random-sign at most 16 changes); `draw-local-2026-12-16`, `draw-expanded-2026-12-16` (4 pools; random draw, size uniform on 1-16, replaces random-sign) |
| `base_synthetic10` | Does the current code run end to end and reconfigure as expected on a small network? A check of basic behaviour, not a research result | 2026-11-24 | `check-2026-11-24` (identical to layout 6 of the BN1 baseline run, all three modes) |

Removed 2026-11-24 (user: the synthetic networks lack the details of the real
networks, and the work moves back to those): `sparsification_synthetic4`,
`sparsification_synthetic15`, `sparsification_synthetic10` (baseline BN1),
`no_link_loss_synthetic10`, and `overlap_objective_synthetic10`. The scripts
are in git history up to commit `54a1ead`; their results stay in
`data/results/doppler2026/studies/`.

Removed 2026-12-16 (user, D35: τ is oracle against oracle, and traceroute τ is
no longer computed): `oracle_tau_original` (compared τ's fresh plan from the
traceroute attacker and the oracles) and
`oracle_history_one_spare_no_link_loss_original` (now the same as
`one_spare_no_link_loss_original`). The scripts are in git history up to
commit `52f6085`; their results stay in `data/results/doppler2026/studies/`.
Studies still listed above that ran before 2026-12-16 used traceroute τ; rerun
them for oracle-τ results. `exhaustive_candidates` and `candidate_methods`
runs from before then hold both τ, and their figures now draw oracle τ only.
