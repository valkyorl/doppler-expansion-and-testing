# Results, figures, and tables

The result schema every experiment writes and the figure scripts read
(rule 6 in `CLAUDE.md`). Moved here from §10 of the v0 plan
(`archive/v0/PLAN.md`) on 2026-11-10; keep it current.

**The result schema.** Every run writes into
`data/results/doppler2026/<experiment>/<run_id>/` (studies:
`data/results/doppler2026/studies/<study>/<run_id>/`, plus a `summary.csv`
of the study's chosen columns; studies over several layouts add `layouts.csv`,
one row per layout and mode, and `averages.csv`, their mean per mode;
variant studies add `comparison.csv` and `comparison_averages.csv`; multi-network
studies also write each finished run to `runs/<network>_<mode>/` (its
`epochs.csv`, `candidates.csv`, `transferability.csv`, `transitions.jsonl`,
`summary.csv`) and keep `status.json` (runs finished so far, and `complete`
once the combined files are written)):

- `config.json`: the full resolved config, seed, git commit, and package
  versions. This is enough to rerun the experiment exactly.
- `epochs.csv`: one row per epoch (topology ID, pool sizes after each filter,
  T(G′) of the selected topology, MLU, stretch, benign loss, solver time,
  transition type). Since 2026-11-10 also the steady-state cost of the
  topology in force: `current_mlu`, `current_max_stretch`,
  `current_mean_stretch` (stretch against G_0, as the operational filter
  measures it), and `history_states`, the number of states in the
  defender's history that epoch (0 at epoch 0, when Doppler stays on G_0,
  D32).
- `candidates.csv`: one row per candidate per epoch (filter outcomes and
  reasons, T(G′), secondary scores).
- `transferability.csv`: one row per (plan, topology) pair with every damage
  measure and τ. τ is given against both oracles: `ratio` and `fresh_*`
  against the reference chosen by D15 (named in `oracle_knowledge`),
  `other_ratio` and `other_fresh_*` against the other one.
- `recon.csv`: reconnaissance metrics per mechanism, network, and ε.
- The exhaustive candidate study (`studies/exhaustive_candidates.py`, into
  `studies/exhaustive_candidates_<network>/`) writes its own `candidates.csv`: one row per link set within the
  transponder limits and link count, with `links`, `added`, `dropped`,
  `changes`, `added_links`, `dropped_links`, `connected`, `in_<τ>_L` (inside
  that defender's local link set; since run `by-tau-L-2026-12-09`), `milp_feasible`;
  for MILP-feasible sets `topology_id`, `operational_passed`,
  `operational_reasons`, `mlu`, `max_stretch`; for those that pass the
  operational filter (since `by-tau-L-2026-12-09`: every MILP-feasible set),
  per τ (prefix `traceroute_` or `oracle_`): `T`, `safe`,
  `old_damage`, `fresh_damage`, `fresh_target`, `target_changed`,
  `near_target`; and `<τ>_milp_sampled` (in the real MILP pool of that
  epoch). `reference.json` holds each history plan's target and damage on
  G_0.
- The candidate-methods study (`studies/candidate_methods.py`, into
  `studies/candidate_methods_<network>/`) writes `pools.csv`, one row per
  generated pool (`method`, `space`: the link space of the random methods,
  `local` or `expanded`, and `local` for Doppler's MILP; `bucket`: the exact
  number of links changed, for `bucketed` pools; `max_changes`: the most links
  `random_sign` (`limited-*` runs) or `random_draw` (since the `draw-*` runs)
  may change; `solves` counts draws for `random_draw`; `tau`: the defender whose link
  set it used, or `both`, `repeat`, `status`, `solves`, `wall_time`, `variable_links`,
  `candidates`), and `candidates.csv`, one row per candidate per pool and τ:
  `method`, `space`, `bucket`, `tau`, `repeat`, `solve_index`, `proven_optimal`,
  `milp_objective`, `milp_mlu`, `topology_id`, `links`, `added`, `dropped`,
  `changes`, `added_links`, `dropped_links`; the operational filter's
  `operational_passed`, `operational_reasons`, `mlu`, `max_stretch`,
  `mean_stretch`, `two_edge_connected`; benign disruption with no attack
  against G_0 (`mean_km`, `extra_km`, `extra_km_ratio`, `longer_share`,
  `benign_loss`, `congested_share`); and under that τ `T`,
  `security_passed`, `safe` (both filters), `old_damage`, `fresh_damage`,
  `target_changed`, `near_target`. `reference.json` holds each history
  plan's target and damage on G_0, G_0's own benign values, τ_max and S_max.
  Runs before `local-2026-12-16` have no `space` or `bucket` columns.
- `transitions.jsonl`: the ordered action list per transition (the testbed
  hand-off from §9).

CSV in long ("tidy") form, so any figure can be produced by filtering and
grouping.

**Built early: structure diagrams** in `docs/diagrams/`, as Mermaid source
(renders on GitHub and in most Markdown viewers):

- The Doppler control loop (the paper's Fig. 1 placeholder).
- The module dependency map of `doppler2026/`.
- Data flow from configs to result files to figures.

**Paper figures** in `doppler2026/figures/`.
One script per figure or table, reading only result files and writing to
`figures/out/` as PDF (for the paper) and PNG (for review).

| Figure / table | Paper | From | Phase |
|---|---|---|---|
| Doppler control loop diagram | Fig. 1 | hand-drawn source in `docs/diagrams/` | 0 |
| Network summary table | Table 1 | configs + data inventory | 2 |
| Topology recovery (P/R/F1) and ε sensitivity | §3.7 RQ1 | `recon.csv` | 2 |
| Critical-link P@k | §3.7 RQ2 | `recon.csv` | 2 |
| Attack impact vs budget, per attacker | §3.7 RQ3 | `transferability.csv` | 2 |
| Stale-plan damage over epochs: Doppler vs static vs structural churn (built at v0 as `fig_controller_stale_damage.py`, damage and τ per epoch) | §4.2 G1 | `epochs.csv` | 4 |
| Pairwise τ heatmap of a safe pool (not built at v0) | §4.9 | `transferability.csv` | 3 → 5 |
| MLU / stretch / benign loss, steady state and transitions (not built at v0) | §4.7, §4.13 | `epochs.csv` | 4 → 5 |
| Solver budget trade-off | §4.12 | `epochs.csv`, `candidates.csv` | 5 |
| Deployment envelope | §2.5 | `epochs.csv` | 5 |
