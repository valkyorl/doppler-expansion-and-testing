# Doppler 2026 change log

Every file created or changed for the Doppler 2026 experiment, inside or
outside this folder, gets an entry here: what changed, why, and which issue it
addresses. Newest entries first. Changes up to version zero (2026-11-04) are
in the v0 change log, `doppler2026/archive/v0/CHANGES.md` in the git tag `v0`.

## 2026-12-16: Figure: T against links changed, all methods on one plot

Requested by the user: compare T(G') against the number of changes across
methods, with stretch excluded, ignored, and relaxed to 6.

- New `figures/fig_methods_tau.py`. One figure per run (link space) with
  three panels: S_max = 3 as Doppler runs, S_max = 6 (the user's choice), and
  stretch not considered. The filter is applied afterwards to the stored
  `max_stretch`, which is exact because the runs use no slack, and Doppler is
  unchanged.
  - Per method: candidates as faint points, plus the median T and the 25th
    to 75th percentile band at each size with at least 3 candidates. The
    median was my choice, since T is skewed.
  - Writes `out/methods_tau_<network>_<space>_<run_id>.{pdf,png,md}`. The
    `.md` lists candidates kept and safe per panel and method.
- Drawn from `draw-local-2026-12-16` and `draw-expanded-2026-12-16`. Safe
  counts (Doppler / random draw / bucketed):

  | Panel | Local L | E* |
  |---|---|---|
  | S_max = 3 | 3 / 5 / 10 | 3 / 1 / 20 |
  | S_max = 6 | 3 / 9 / 36 | 3 / 4 / 31 |
  | No stretch limit | 3 / 72 / 202 | 3 / 15 / 111 |

## 2026-12-16: Candidate methods: random draw, back to 4 repeats

Requested by the user: 4 repeats again (200 candidates per bucket), and a
random method with more real randomness than the random-sign MILP.

- `studies/candidate_methods.py`:
  - `REPEATS` 1 -> 4.
  - New `random_draw_pool` and method `random_draw`, replacing `random_sign`
    in the comparison. Per candidate it draws a size k uniformly from 1 to
    `--random-max-changes` (16), then k distinct changes uniformly from the
    space, and keeps the set only if it is new, connected, within the
    transponders and the link count, and flow-feasible (the MILP's LP with
    the links fixed). Otherwise it redraws at the same k, so sizes keep equal
    weight. K = 50 per pool, T_opt = 60 s; 200 in all over 4 repeats.
  - The user chose the draw rule, 200 in total, and to replace random-sign.
    The redraw at the same k and `DRAW_ATTEMPTS` are my implementation
    choices.
  - `random_sign_pool` stays: the bucketed method uses it.
- `figures/fig_candidate_methods.py`: random-draw column label. New test
  `test_random_draw_pool_is_distinct_feasible_and_bounded` (162 pass).
  `docs/results_schema.md`, `studies/README.md` updated.
- Runs `draw-local-2026-12-16` (12 min) and `draw-expanded-2026-12-16`
  (13 min). The bucketed pools are identical to `local-`/`expanded-2026-12-16`
  (same seeds).
  - Random draw, local L: 199 candidates; between 3,400 and 7,100 draws per
    pool of 50.
    - Within the stretch limit: 79% at 1-2 changes, 23% at 3-4, none above 4.
      Median T: 0.98, 0.87, 0.69, 0.50 over the sizes 1-2, 3-4, 5-8, 9-16.
    - 5 safe, all adding a link at PoP 19; the lowest fresh oracle damage is
      9.7%.
  - Random draw, E*: 125 candidates. Every pool stopped at the 60 s limit,
    because the LP on 222 links is slow under parallel load.
    - Within the stretch limit: 75%, 50%, 8%, 4% over the same sizes. Median
      T: 1.00, 0.98, 0.91, 0.78.
    - 1 safe candidate.
  - Only the bucketed E* candidates +37-8 -19-30 (8.2%) and the 8-addition
    candidate (8.9%) lower the fresh oracle damage clearly below G_0's 10.1%.

## 2026-12-16: Candidate methods: 50 per bucket, random-sign capped at 16

Requested by the user: 50 candidates per bucket, and the random-sign method
limited to the largest bucket size.

- `studies/candidate_methods.py`:
  - `REPEATS` 4 -> 1. Every method and bucket is one pool of K = 50 (distinct
    through its no-good cuts), and Doppler's pool is exactly its epoch-1
    pool. This is my reading of "50 per bucket"; four pools of about 13 was
    the alternative.
  - `random_sign_pool` takes `max_changes`. `random_sign` changes at most
    `--random-max-changes` links (default: the largest bucket, 16). New
    `max_changes` column in `pools.csv`.
- `figures/fig_candidate_methods.py`: the random-sign title shows the cap.
  Test extended (cap). `docs/results_schema.md`, `studies/README.md` updated.
- Runs `limited-local-2026-12-16` (200 s) and `limited-expanded-2026-12-16`
  (250 s) on surfNet:
  - Capped random-sign puts all 50 candidates at exactly 16 changes, so it is
    now another sample of bucket 16. Its median T is 0.37 on the local L and
    0.73 on E*, and none passes the stretch limit.
  - Safe: local L 3 (Doppler) and 6 (bucketed); E* 3 and 6.
  - Only one safe candidate lowers the fresh oracle damage below G_0's
    10.1%: +37-8 -19-30 on E* (8.2%, T 0.48). The local L's best is 9.7%.
  - The E* 1-change and 4-change buckets stopped at the 60 s limit with 28 and
    44 candidates.

## 2026-12-16: Candidate methods: bucketed method and link-space option

Requested by the user: a method that generates candidates in buckets of a
fixed number of changes, and separate comparisons for the local L and all of E*.

- `studies/candidate_methods.py`:
  - `random_sign_pool` takes `changes`, a constraint that exactly k links
    change.
  - New method `bucketed`: one random-sign pool per k in `BUCKETS` (1, 2, 4,
    8, 16; `--buckets`), each with K = 50 and T_opt = 60 s and seed
    `repeat seed + k`. The user chose these settings, the random-sign MILP with
    a fixed count, and exactly k (not a range).
  - `--space local|expanded` selects the link space of `random_sign` (renamed
    from `random_local` / `random_expanded`) and of `bucketed`. Doppler's MILP
    is unchanged on its local L in both, as the reference.
  - New `space` and `bucket` columns in `candidates.csv` and `pools.csv`.
- `figures/fig_candidate_methods.py`: column titles name the space, output
  names include it (`methods_<network>_<space>_<run_id>`), table rows per
  bucket, and a median fresh-damage column. Older runs still render.
- Test: `test_random_sign_pool_is_distinct_within_transponders` also checks a
  bucket with exactly 3 changes. 161 pass. `docs/results_schema.md` and
  `studies/README.md` updated.
- Runs on surfNet, epoch 1, oracle τ (G_0 fresh damage 10.1%):
  - `local-2026-12-16` (13 min):
    - The 1-change bucket ends with 48 candidates, so Doppler's pool is
      essentially the whole 1-change space of L.
    - Share of candidates within the stretch limit: 90% at k = 1, 36% at 2,
      6% at 4, 0 at 8 and 16. Median T: 0.98, 0.95, 0.85, 0.73, 0.51.
    - Safe: 3, 4, 3, 0, 0. Almost all add a link at PoP 19, and none has a
      fresh oracle damage below G_0's.
  - `expanded-2026-12-16`:
    - Share within the stretch limit: 96%, 57%, 39%, 6%, 1%. Safe: 3, 7, 8,
      2, 0 (20 in all; Doppler 3).
    - Two safe candidates lower the fresh oracle damage below G_0:
      +37-8 -19-30 (it removes the history target; T 0.48, 8.2%, 4.8 km
      shorter on average) and an 8-addition candidate (T 0.33, 8.9%).
    - Some bucketed pools hit the time limit while six ran in parallel. Each
      bucket has 81 to 200 distinct candidates over 4 pools.
  - No candidate of any method lost benign traffic or loaded a link above
    U_max.

## 2026-12-16: τ is oracle against oracle (D35); traceroute τ removed

Decided by the user: Doppler's candidate decisions use τ between the
benign-aware oracle's plans. τ between traceroute plans should no longer be
considered. The attackers that measure Doppler's effectiveness are unchanged:
the attack that runs each epoch is still the traceroute attacker's, and the
reconnaissance experiments still compare every attacker. Recorded as D35 in
`docs/decisions.md`. It replaces D7 and I18 (the defender now assumes a
stronger attacker than the one that attacks), restricts D26 to the running
attack, and changes I16 and D28. D15 (what the oracle knows) now decides which
topologies are accepted.

- `security.py`: the `oracle_history` variant promoted.
  - `defender_history_plan` always returns the benign-aware oracle's plan, and
    takes no config or seed.
  - `fresh_plan_like` builds the oracle's plan and refuses any other mechanism
    with a `ValueError` (it used to re-measure traceroute).
  - `SecurityConfig.history_mechanism` and `HISTORY_MECHANISMS` removed. The
    oracle measures nothing, so the unused measurement `seed` is removed from
    `fresh_plans`, `security_check`, and `pairwise_transferability`.
  - Docstrings updated.
- `controller.py`: the history is always filled with the oracle's plan. The
  pairwise τ of the safe pool (Eq. 24) uses oracle plans; it used traceroute
  plans before. Unchanged: the running attack (`history_plan`), and its logged
  stale/fresh damage and running τ.
- `experiments/defender_epoch.py`: the one-epoch check uses the oracle's plan
  as its history (it used traceroute).
- Deleted:
  - `variants/oracle_history.py` (promoted);
  - `studies/oracle_tau_original.py` and
    `studies/oracle_history_one_spare_no_link_loss_original.py` (their
    questions are settled, or they duplicate `one_spare_no_link_loss_original`).

  All three are in git history up to `52f6085`. `variants/README.md` and
  `studies/README.md` note the removal. Studies listed there that ran before
  today used traceroute τ.
- `studies/exhaustive_candidates.py`, `studies/candidate_methods.py`: one
  defender (oracle τ). The traceroute reference values are dropped from
  `reference.json`, and the per-τ pool plumbing from `candidate_methods`. New
  runs compute oracle τ only, with the same column names as before.
- `figures/fig_exhaustive_candidates.py`, `figures/fig_candidate_methods.py`:
  draw oracle τ only. The traceroute columns of older runs are ignored, and
  the "real attack" column is dropped from the exhaustive table.
  `figures/fig_candidate_graphs.py` uses oracle plans, redraws runs that used
  oracle τ, and refuses runs that used traceroute τ (it can no longer rebuild
  their plans). Regenerated from the existing runs, without rerunning, as the
  user chose: the synthetic10 `by-tau-L`, CRL and bellCanada `two-changes`,
  and surfNet `first-2026-12-16` outputs. The stale traceroute map images and
  the traceroute methods figure in `figures/out/` were deleted.
- Tests:
  - `test_d26_defender.py` builds its histories from oracle plans and checks
    that oracle and traceroute plans are refused.
  - `test_d26_studies.py`: the variant tests are replaced by
    `test_history_holds_oracle_plans_while_traceroute_attacks`.
  - 161 pass.
- Docs: `docs/decisions.md` (D35; D7, D26, D28, I16, I18, and the D15 review
  note annotated), `docs/paper_map.md`, `README.md` (run time).

## 2026-12-16: Study comparing candidate generation methods (skeleton)

Requested by the user: compare ways of generating the candidate pool, starting
with Doppler's own MILP and random candidates that do not minimize changes,
with T(G'), stretch, and benign disruption against the number of changes.
Doppler itself is unchanged.

- New `studies/candidate_methods.py`. Epoch-1 state of `exhaustive_candidates`
  (reused), `one_spare` + `no_link_loss`, both τ. Methods: `doppler`
  (`candidates.generate` as the controller calls it), `random_local` and
  `random_expanded` (the same MILP and constraints with random-sign change
  weights U(-1, 1) and no MLU term, over the local L or all of E*). Random-sign
  was the user's choice. It is not a uniform sample of the candidate space and
  favours large changes. 4 pools per method (K = 50, T_opt = 60 s each). Benign
  disruption with no attack against G_0 is a new measure, defined by the user's
  request: mean extra path length in km, share of traffic on a longer path,
  benign loss, and share of traffic over links above U_max.
- New `figures/fig_candidate_methods.py` (per τ, one column per method: fates,
  T, stretch, extra km, longer-path share against links changed) and a summary
  table as `.md`, `.tex`, and `.pdf`.
- `figures/common.py`: new `save_table_pdf` (additive), so tables can be
  delivered as PDF (the user's preferred format).
- Tests: `test_benign_disruption_measures_extra_distance_and_loss` and
  `test_random_sign_pool_is_distinct_within_transponders`. `docs/results_schema.md`,
  `studies/README.md`, and `docs/references.md` updated (HiGHS use; Matplotlib,
  which was missing, added).
- Run `first-2026-12-16` on surfNet (8 min):
  - Doppler: 1-2 changes; 49 distinct candidates for traceroute τ and 51
    for oracle τ over 4 pools. The four seeds find nearly the same candidates,
    and every pool stopped at the 60 s limit with 41-47 candidates while six
    ran in parallel; alone, one fills 50 in about 37 s.
  - Doppler under traceroute τ: no candidate is safe (lowest T 0.95).
  - Doppler under oracle τ: 3 are safe, all single additions at PoP 19 (+19-38,
    +19-31, +19-36; T 0.40-0.47). Their fresh oracle damage is 10.2-10.8%,
    against 10.1% on G_0.
  - Random-sign: 32-56 changes (local L) and 73-112 (E*), on 68 links. Not
    one candidate passes the operational filter: the largest stretch is 12 to
    133, and mean path length rises by about 45-50 km over G_0's 157 km. Under
    oracle τ, 134 of 168 (local) and 144 of 170 (E*) are τ-safe: the old plan's
    damage falls to about 1.5%, but a fresh oracle still does 9-11%. Under
    traceroute τ, only 4 and 18 are τ-safe. No candidate of any method lost
    benign traffic or loaded a link above U_max.

## 2026-12-09: Exhaustive study on bellCanada and CRL (at most 2 changes)

Requested by the user: within the MILP's reach, are there oracle-safe
candidates the 50-candidate pool misses on the networks where Doppler is stuck?

- `studies/exhaustive_candidates_synthetic10.py` renamed `studies/exhaustive_candidates.py`
  and given `--network` (synthetic10 by default; results in
  `studies/exhaustive_candidates_<network>/`, so synthetic10's stay where they
  were). T is now computed only for the τ whose link set contains the set.
  Smaller batches on large networks. `figures/fig_exhaustive_candidates.py`
  reads the network from the run. Test import, `docs/results_schema.md`,
  `docs/references.md`, `studies/README.md` updated.
- Runs `two-changes-2026-12-09` (epoch 1, at most 2 changes, the user's
  choice). CRL: 738 MILP-feasible, 114 pass the operational filter, 0 safe
  under either τ (lowest T: traceroute 0.61, oracle 0.67); the oracle's old
  plan keeps at least 90% of its damage on 72% of candidates. bellCanada:
  2,228 MILP-feasible, 798 pass; oracle τ 1 safe (+26-39 +29-45, T 0.38,
  fresh oracle damage 12.0% against 12.4% on G_0; not sampled by the MILP);
  traceroute τ 88 safe of which the MILP sampled 2, none with fresh damage
  below G_0. On CRL 63 of 114 and on bellCanada 407 of 798 candidates lower
  the oracle's fresh damage below G_0 but are not τ-safe.

## 2026-12-09: Exhaustive study corrected: each τ on its own link set

The first run built the local link set L from the traceroute history target
(1-5) and used it for both τ. The controller builds L around each defender's
own history targets, so under oracle_history L also moves the oracle's target
2-9, adding 0-2, 1-2, 2-4 (links at PoP 2). **Correction:** the earlier
statements that the local set adds no link at PoP 2 and that no candidate is
oracle-safe hold only for the traceroute L; only 33 of the oracle MILP pool's
50 lay in the first run's population. Its traceroute results stand.

- `studies/exhaustive_candidates_synthetic10.py`: L per τ (`State.local_links`),
  the union listed with `in_<τ>_L` flags; `--max-changes`; T under both τ for
  every MILP-feasible set, including those the operational filter rejects
  (requested by the user, to see whether stretch-rejected candidates would
  pass τ_max).
- `figures/fig_exhaustive_candidates.py`: each τ on its own space; second row
  now T against largest stretch; tables of τ-safe candidates the stretch
  limit rejects. `docs/results_schema.md`, `studies/README.md`; test extended
  to `max_changes`.
- Run `by-tau-L-2026-12-09` (at most 4 changes, the user's choice; 13,001 link
  sets, 2.5 minutes). Oracle τ: 5,474 pass the operational filter, 928 safe,
  all adding a link at PoP 2 (0-2, 1-2, or 2-4); without one the lowest T is
  0.72. Median fresh oracle damage of the safe ones 7.7-9.5% against 12.7% on
  G_0 (911 of 928 below it); the real MILP pool sampled 11 of them. Traceroute
  τ: 2,114 safe of 2,446, 26 of them with fresh damage below G_0's 0.7%.
  Stretch-rejected candidates are τ-safe at about the same rate as passing
  ones (traceroute 80% / 86%, oracle 16% / 17%); 160 oracle-safe ones have
  stretch at most 4.

## 2026-12-09: Exhaustive candidate study on synthetic10

Requested by the user: is Doppler stuck because no candidate is safe, or
because the MILP's 50 miss the safe ones; and what does a safe candidate look
like? Settings chosen by the user: `one_spare` + `no_link_loss`, local link set;
T under traceroute τ and oracle-against-oracle τ; absolute damage, real
attacker's damage, change size and location. Doppler itself is unchanged.

- `studies/exhaustive_candidates_synthetic10.py` (new): rebuilds the epoch-1
  state of a Doppler run on `synthetic10` as `controller.run` does, lists every
  subset of the MILP's link variables within the transponder limits and link
  count, keeps those the MILP's flow constraints allow (the MILP's own model
  with the link variables fixed), and runs the operational filter and the
  security filter (both τ) on them. Also runs the real 50-candidate pool of
  that epoch and marks what it sampled.
- `figures/fig_exhaustive_candidates.py` (new): T against fresh damage per τ,
  T by change size, tables (funnel, by change size, MILP sample against the
  population, lowest-damage safe candidates), and maps.
- `docs/results_schema.md`, `studies/README.md`, `docs/references.md` (HiGHS).
  Test in `test_d26_studies.py` (the listing matches brute force).
- Result (`first-2026-12-09`, 7 minutes): 266,793 link sets; 265,126
  MILP-feasible; 12,329 pass the operational filter (252,797 rejected for
  stretch). Safe: traceroute τ 10,939, oracle τ 0 (lowest oracle T 0.72). The
  traceroute attacker does 0.7% on G_0, and 11,592 candidates let it do more
  after re-measuring (median 4.0% among the safe ones). The oracle's plan sends
  all attack traffic from PoP 2 (degree 3); the local link set adds no link at
  PoP 2, and removing its target 2-9 leaves T about 0.99. The MILP's sample has
  1-2 changes (population median 6).

## 2026-12-09: Candidate maps for the oracle_history variant

Requested by the user, to compare surfNet's epoch-1 candidates under traceroute
τ and oracle-against-oracle τ.

- `figures/fig_candidate_graphs.py`: the old and fresh plans are rebuilt with
  the run's own defender attacker (`defender_history_plan`, following
  `SecurityConfig.history_mechanism`) instead of always the traceroute
  attacker; titles and `index.md` name it. Output for traceroute runs is
  unchanged. Removed an unused import.
- Generated `out/candidates_oracle_history_one_spare_no_link_loss_original_first-2026-12-08_surfNet_e1/`
  (40 candidates; every recomputed T matched the stored one).

## 2026-12-08: Result: oracle τ comparisons

Run `oracle_tau_original/first-2026-12-08` (one_spare + no_link_loss, Doppler
only, 10 epochs). Doppler's topology matched
`one_spare_no_link_loss_original/with-churn-2026-11-24` in all 50
network-epochs, and stored T equals traceroute T for all 976 candidates that
passed the operational filter. T recomputed with the same traceroute history
plans in the numerator and a different fresh plan in the denominator,
candidates with T <= 0.5 (traceroute / benign-aware oracle / paper's oracle):
sprint 66 / 149 / 67, ANS 42 / 83 / 42, CRL 0 / 3 / 0, bellCanada 7 / 51 / 7,
surfNet 0 / 82 / 0. Candidates with T > 1: 382 / 5 / 396. The paper's oracle
behaves like the traceroute attacker; the benign-aware oracle's fresh plans do
more damage than traceroute's on every candidate (median 8.6-15.8% against
2.4-9.6%), which lowers T.

## 2026-12-08: Result: oracle_history + one_spare + no_link_loss

Run `oracle_history_one_spare_no_link_loss_original/first-2026-12-08` (5
networks, 10 epochs, Doppler and churn; about 35 minutes with the faster
oracle). Mean damage, Doppler / churn: sprint 3.6% / 2.7% (9 moves), ANS 5.4% /
4.6% (5), CRL 9.8% / 6.1% (0), bellCanada 5.6% / 6.5% (0), surfNet 2.7% / 4.2%
(2); average 5.4% / 4.8%, static 5.3%. Against one_spare + no_link_loss with
traceroute τ (Doppler 5.9%, churn 4.9%): surfNet now moves and improves (6.0% to
2.7%), sprint gets worse (0.8% to 3.6%), bellCanada stops moving (best T 0.53
every epoch). Candidate generation hit the 60 s time limit in several epochs
(CRL, bellCanada, surfNet) with 10 runs in parallel, giving 40-49 candidates
where earlier runs had 50. `studies/README.md` updated.

## 2026-12-08: Faster benign-aware oracle and loss model

Requested by the user: one benign-aware oracle call (D15) took about 2 minutes
on surfNet, and the oracle τ and oracle_history studies call it for every
candidate, so surfNet alone would have needed 13+ hours. No change to any
scientific choice: the oracle chooses the same link by the same rule, and the
loss model is the same.

- `src/onset/te/engine.py` (outside `doppler2026/`, additive): new
  `_capacity_constrained_delivery_numpy`, the same fixed point as
  `_capacity_constrained_delivery` with numpy arrays; `deliver_flows` takes
  `engine="python" | "numpy"`, default `"python"`, so other callers of the
  engine behave as before.
- `model.py`: `DamageConfig.delivery`, default `"numpy"`; `"python"` restores
  the original loop. **Behaviour change:** results can differ from earlier runs
  in floating-point rounding (on random networks at most 4e-14; an ANS run of
  4 epochs with oracle_history gave identical decisions, damage, and T).
  `routing.deliver` takes the engine (default numpy); `transition.py` passes
  `DamageConfig.delivery`.
- `damage.py`: `benign_baseline` computes the attack-free delivery once per
  topology; `evaluate_damage` takes it as an optional argument (it was
  recomputed for every plan). `benign_loss_bound`: an upper bound on a plan's
  benign loss from the routes' offered loads alone (proportional sharing: per
  overloaded link, benign load x (1 - capacity / offered load); max-min: load
  beyond capacity), plus 1e-7 for the loss model's convergence tolerance.
- `recon/oracle.py`: `benign_oracle_plan` reuses the baseline and, when τ is
  measured by benign loss (D1), skips a link whose bound cannot beat the best
  so far by more than `zero_tolerance`. Links are still visited in ranking
  order, so ties are broken as before.
- Speed of one oracle call against the original: sprint 17x, ANS 18x, CRL 10x,
  bellCanada 12x, surfNet 17x (27.3 s to 1.6 s); same target on all five.
- `docs/references.md` (NumPy). Tests in `tests/test_d26_speedups.py`: numpy
  and Python delivery agree under both sharing rules; the bound is never below
  the real loss; the oracle's choice equals trying every link with the
  original loop.
- The oracle τ and oracle_history studies were stopped and restarted with this
  code (their earlier attempts wrote no results).

## 2026-12-08: Figures and tables read studies that are still running

Requested by the user, because one network (probably surfNet) of the oracle τ
study ran for hours: results should be viewable without waiting for every run.
No change to Doppler or to any result; output for finished runs is identical.

- `studies/common.py`: `run_files(run_dir, name)` returns the combined file
  when it exists, else the copies under `runs/*/`; `run_progress(run_dir)`
  gives a note such as "partial: 4 of 5 runs finished" from `status.json`.
  `_epoch_rows` (used by `compare_with_baseline` and the summary table) reads
  through `run_files`.
- `figures/common.py`: `read_run_csv(run_dir, name)` joins those files.
- `figures/fig_epoch_diagnostics.py`, `figures/fig_candidate_graphs.py`: read
  through `read_run_csv`; the diagnostics title notes a partial run.
- `figures/table_run_summary.py`: a mode that has not finished reads
  "(running)"; the average row covers only networks where every mode has
  finished, is labelled "Average (n finished)", and the caption says so.
- Test in `test_d26_studies.py`.
- Only studies run with per-run writing (below) can be read early; the oracle
  τ study started before it and still writes everything at the end.

## 2026-12-08: Multi-network studies write each run as it finishes

Requested by the user, so results of short runs are available before long ones
finish and survive an interrupted study.

- `studies/common.py`: `run_layout_study` writes each finished run to
  `runs/<network>_<mode>/` (`epochs.csv`, `candidates.csv`,
  `transferability.csv`, `transitions.jsonl`, `summary.csv`) and keeps
  `status.json` (number of runs, finished runs with times, `complete`). The
  combined files are still written at the end, in the configured order, so
  they are the same as before whatever order the runs finish in.
- `docs/results_schema.md`. Test in `test_d26_studies.py`.
- Studies already running when this changed keep the old behaviour.

## 2026-12-08: Oracle-against-oracle τ as a variant

Requested by the user: compute τ between the benign-aware oracle's old plan and
its fresh plan on the candidate, so the heuristic attacker's target choice no
longer drives T(G').

- `security.py`: `SecurityConfig.history_mechanism` (`"traceroute"`, default,
  or `"oracle_benign"`), `defender_history_plan`, and an oracle rule in
  `fresh_plan_like` (it now also receives the benign demand and damage
  settings). Additive: the default behaves as before.
- `controller.py`: the defender's history entry uses `defender_history_plan`
  when `history_mechanism` is not traceroute; the attack that runs each epoch
  is still the traceroute attacker's plan.
- `variants/oracle_history.py` and
  `studies/oracle_history_one_spare_no_link_loss_original.py` (with `one_spare`
  and `no_link_loss`, Doppler and churn, five networks, 10 epochs).
  `figures/table_run_summary.py`: its title.
- Departures for this variant: D7 (history plans from the oracle) and I18 (the
  defender models a different attacker from the one that attacks).
- Tests in `test_d26_studies.py`.

## 2026-12-08: τ against the oracles, recorded next to the traceroute τ

Requested by the user, to see how much of Doppler's stalling comes from the
attacker used in τ's denominator (O3 option e uses the traceroute attacker; the
benign-aware oracle, D15, was τ's reference before 2026-11-03).

- `studies/oracle_tau_original.py`: `one_spare` + `no_link_loss` in Doppler mode
  on the five networks, 10 epochs, with `SecurityConfig.oracle_comparisons` on.
  This only records `oracle_benign_ratio` and `oracle_ratio` in
  `transferability.csv`; Doppler's decisions are unchanged. Run
  `first-2026-12-08`.

## 2026-12-08: Candidate topologies drawn on the map

Requested by the user, to look at surfNet's epoch-1 candidates in detail.
Analysis only: no Doppler behaviour changed.

- `figures/fig_candidate_graphs.py`: for one network and epoch of a run, the
  topology in force and every candidate that reached the security filter, on
  the map: links colored by benign utilization, attack traffic as orange bands,
  the target link ringed, added links dashed, removed links dotted. Each
  candidate shows the old (history) plan and the fresh re-measured plan side by
  side, ranked by T(G'), with an `index.md`. Plans and damage are recomputed
  with the run's settings and seeds, and the script stops if a recomputed T
  differs from the stored one. Supported only for epochs before Doppler's
  first move (the history topologies are then the original one).
- Output for `one_spare_no_link_loss_original/with-churn-2026-11-24`, surfNet,
  epoch 1: `figures/out/candidates_..._surfNet_e1/` (46 candidates; every T
  matched).
- `README.md`: listed.

## 2026-12-08: Epoch-by-epoch diagnostics of Doppler's candidates

Requested by the user, as the first experiment on why Doppler gets stuck.
Analysis only: no Doppler behaviour changed, and no new assumption, paper
departure, or methodology change.

- `figures/fig_epoch_diagnostics.py`: for one study run (default: `one_spare` +
  `no_link_loss`, `with-churn-2026-11-24`), a figure with one column per
  network: what happened to each epoch's candidates (safe, failed τ, rejected
  for stretch, other), every T(G') that reached the security filter against
  τ_max with the selected candidate ringed, and the running and fresh attack's
  damage. A Markdown table per network adds, for the best candidate of each
  epoch, the history plan that set its T split into the old plan's damage and
  a fresh plan's damage. Writes `figures/out/epochs_<study>_<run_id>.pdf`,
  `.png`, `.md`. Colors: reference palette slots 1-4 (the palette validator
  could not run here: Node.js is not installed).
- `README.md`: listed.

## 2026-11-18: Hand-run walkthrough of the epoch loop and project flow diagram

At the user's request, documentation only; no code or results changed, and no
new assumption, paper departure, or methodology change.

- `docs/epoch_walkthrough.md`: the attacker => defender loop as pencil-and-paper
  steps, with equations, paper sections, code links, and a worked 4-PoP example
  (§2.4, §3.1.2-3.3, §4.3-4.14). Its hand-set toy demand exists only in this
  document.
- `docs/diagrams/full_project_flow.dot` and `.png`: the whole project, with the
  epoch loop in the middle; step numbers match the walkthrough.
- `docs/diagrams/full_project_flow_simple.py`, `.png`, and `.pdf` (the PDF is
  git-ignored; regenerate it with the script): a plain-language, per-epoch view
  with the attacker and Doppler side by side, following the user's layout, for
  explaining the process to other researchers and as a possible paper figure.
  Linked from the walkthrough.
- Checked against `controller.run` with a throwaway independent solver (results
  in the walkthrough, section 8). Observation, nothing changed: exact ties in
  B(e) can be reordered by floating-point rounding, so the code does not always
  apply its tie-break by link name (`recon/inferred.rank`).

## 2026-11-24: Stretch slack with spares and no link loss

Requested by the user: `stretch_slack` (1,000 km for every network) on top of
`one_spare` and `no_link_loss`.

- `studies/stretch_slack_one_spare_no_link_loss_original.py`: Doppler and
  constrained churn on the five networks, 10 epochs. Run `first-2026-11-24`.
  Result: Doppler moves 2.2 times on average (spares + no link loss without
  slack: 2.8), mean stale damage 6.0% (5.9%); CRL moves for the first time
  (2 moves, 7.9% against 9.8% static); surfNet passes the stretch filter with
  every candidate but still has no safe one; the largest stretch Doppler used
  rose to 11.3 on bellCanada (mean stretch at most 1.11). Took 26 minutes.
- `figures/table_run_summary.py`: its title, and the run in the default list.
- `studies/README.md`, `variants/README.md`.

## 2026-11-24: Stretch slack option and variant

Requested by the user (option B of the stretch discussion).

- `filters.py`: `OperationalConfig.s_slack` (default 0). A demand passes the
  stretch check when l(P') <= S_max x l(P⁰) + s_slack, in the stretch metric's
  unit. With 0 this is Eq. 17 as before; reported stretch is still the ratio.
  Additive: no behaviour change by default.
- `variants/stretch_slack.py`: the current settings with a slack
  (`SLACK_KM = 500` by default). A departure from Eq. 17's form when used.
- Analysis (throwaway, not a saved run): of the Doppler candidates rejected for
  stretch, the share a slack would admit depends on network size. With 500 km:
  surfNet 100%, ANS 16-40%, bellCanada 18-23%, CRL 2-15%, sprint 1-13% (ranges
  over the baseline and the spares + no-link-loss runs).
- Test in `test_d26_studies.py`; `variants/README.md`.

## 2026-11-24: One summary table per run

Requested by the user: the same table for the baseline and for each variant,
titled by variant, instead of a single comparison table.

- `figures/table_run_summary.py`: per network, static mean damage, Doppler
  links, moves, and mean damage, churn links and mean damage, plus an average
  row. Doppler and churn come from the run (constrained, for a variant); static
  comes from the baseline, cut to the run's epochs. Writes
  `figures/out/summary_<study>_<run_id>.md` and `.tex`. Checked: the baseline's
  table matches the numbers reported for `baseline-2026-11-24`. Test in
  `test_d26_studies.py`.

## 2026-11-24: Churn under each variant's constraints

Requested by the user: each variant run now also runs churn under the same
constraints, so Doppler and churn are compared on equal terms; the
unconstrained churn from the baseline stays as a reference row.

- `studies/common.py`: `compare_with_baseline` accepts a variant run in several
  modes; rows are `static`, `doppler_current`, `churn_current` (baseline), then
  `<mode>_<variant>` (for example `churn_no_link_loss`). Earlier comparisons
  labelled the baseline churn `churn` and the variant's Doppler by the variant
  name alone. Test in `test_d26_studies.py`.
- `studies/no_link_loss_original.py`, `one_spare_original.py`,
  `one_spare_no_link_loss_original.py`: run `doppler` and `churn`. Runs
  `with-churn-2026-11-24`. The Doppler-only `first-2026-11-24` runs of
  `no_link_loss` and `one_spare` are kept; the first combined run was stopped
  before it produced results and removed.
- Results (average over the five networks, 10 epochs; tables from
  `figures/table_run_summary.py`): Doppler moves / mean stale damage: current
  1.6 / 6.0%; `no_link_loss` 0.6 / 7.0%; `one_spare` 2.6 / 6.1%;
  `one_spare` + `no_link_loss` 2.8 / 5.9% (static 5.3%). Churn under the same
  constraints: 9.3% (current), 5.6%, 7.7%, 4.9%. `no_link_loss` hit the 60 s
  solver budget on CRL, bellCanada, and surfNet in every epoch; the combined
  variant only in 5 surfNet churn epochs; `one_spare` never.

## 2026-11-24: Variants on the original networks: no link loss, one spare

Requested by the user; the current Doppler and its defaults are unchanged.

- `studies/no_link_loss_original.py`: `no_link_loss` against
  `baseline-2026-11-24`. Run `first-2026-11-24`: sprint, CRL, and surfNet never
  move; ANS moves once (stale damage then 10.9% against 2.9% static);
  bellCanada twice (6.0% against 5.6%). On CRL, bellCanada, and surfNet the
  constrained MILP hit the 60 s budget in every epoch (14-38 candidates
  instead of 50), so those pools depend on machine load.
- `variants/one_spare.py`: one spare transponder at every PoP (v0's setting,
  removals allowed). Studies `one_spare_original.py` and
  `one_spare_no_link_loss_original.py` (with `no_link_loss`).
- Tests: `test_d26_studies.py`. Docs: `studies/README.md`,
  `variants/README.md`.

## 2026-11-24: Capacity labels in the Topology Zoo files recorded correctly

- `docs/decisions.md` I6 and the `topology.py` docstring said the Topology Zoo
  files give no capacity information. They have no numeric capacity, but sprint,
  ANS, and CRL label every link "45 Mbps DS-3", and bellCanada labels its links
  as fiber routes. The code ignores these labels (unchanged); the entry now
  says so and why it does not change results (one capacity per network). No
  behaviour change.

## 2026-11-24: New baselines on the original networks

Requested by the user: a reference run under the current code, since results
recorded earlier predate D10/D30 (lag 2, Eq. 19 history) and D34 (no ECMP path
limit).

- `studies/baseline_original.py`: sprint, ANS, CRL, bellCanada, surfNet;
  static, Doppler, churn; 10 epochs (the v0 setup); defaults otherwise. Run
  `baseline-2026-11-24`.
  Result: Doppler moves 4 times on sprint (18 -> 16 links) and ANS (25 -> 21),
  and never on CRL, bellCanada, or surfNet, where every candidate removes
  links only and none reaches T(G') <= 0.5 (best 1.00, 0.56, 0.87). One churn
  epoch (bellCanada, epoch 9) hit the 60 s solver budget with 43 of 50
  candidates; every other pool filled.
- `studies/common.py`: `run_layout_study` also takes Topology Zoo network
  names (loaded from `data/graphs/gml`); synthetic layouts work as before.
  Test in `test_d26_studies.py`.
- `studies/README.md`: index row.

## 2026-11-24: Back to the original networks; one synthetic network kept

Decided by the user: the synthetic networks lack the details of the real
networks, so the sparsification and other issues are studied on the original
networks again. Baseline BN1 is retired (`decisions.md`).

- `topologies/`: `synthetic10_s6.gml` renamed `synthetic10.gml` (its graph
  name updated; links unchanged). Layout 6 was chosen because Doppler moves on
  it throughout a run, so the move, transition, and history code is
  exercised. Removed: `synthetic4.gml`, `synthetic15.gml`, and the other seven
  `synthetic10_s*.gml`.
- `synthetic.py`: `SyntheticConfig` defaults now give `synthetic10` (10 PoPs,
  average degree 4, seed 6; was the 15-PoP network).
- `studies/`: removed `sparsification_synthetic4.py`,
  `sparsification_synthetic15.py`, `sparsification_synthetic10.py`,
  `no_link_loss_synthetic10.py`, `overlap_objective_synthetic10.py` (in git
  history up to `54a1ead`; results stay in `data/`). New
  `base_synthetic10.py`: static, Doppler, and churn for 30 epochs on
  `synthetic10`, a check of basic behaviour. `common.py` is unchanged; its
  multi-network runner and comparison helpers are kept for the original
  networks.
- `variants/`: both variants kept, with no study for now.
- Tests: the generator's default shape, a check that the stored
  `synthetic10.gml` matches its settings; the 8-layout and 4-PoP tests removed.
- Docs: `README.md`, `studies/README.md`, `variants/README.md`,
  `decisions.md` (BN1 retired), `references.md`.

## 2026-11-18: Variants for the sparsification: no link loss, edge overlap

Proposed by the user; the current Doppler and its defaults are unchanged.

- `variants/no_link_loss.py` and `studies/no_link_loss_synthetic10.py`:
  candidates may not have fewer links than the current topology
  (`keep_link_count`). First run `first-2026-11-18`, mean over the eight BN1
  layouts: 20 links kept (current Doppler 16.1); mean stale damage 1.5% (current
  Doppler 6.8%, static 2.2%). Four layouts never move and two move once or
  twice, so much of the result is the network staying as it is.
- `variants/overlap_objective.py` and `studies/overlap_objective_synthetic10.py`:
  the MILP minimizes |E_t ∩ E'| over the expanded links, no security filter,
  selection by least overlap, operational limits on. Exploratory check, not a
  saved run: on all eight layouts every first-epoch candidate drops all 20
  current links and has 9-15 links; none passes the stretch limit (largest
  stretch at least 13), and layout 0 did not move in 15 epochs. The 30-epoch
  study was not run, because it would only repeat the static network.
- `studies/common.py`: `run_layout_study` accepts defender settings and returns
  the run folder; `comparison_row` and `compare_with_baseline` write
  `comparison.csv` and `comparison_averages.csv`.
- Docs: `variants/README.md`, `studies/README.md`, `results_schema.md`. Tests:
  `test_d26_studies.py`.

## 2026-11-18: ECMP uses every equal-cost path (D34)

Decided by the user. **Changes existing behaviour:** results of every network
with more than 3 equal-hop paths for some pair differ from before.

- Cause found: ECMP kept the first 3 equal-hop paths of each pair, in an order
  that follows the order links are listed in. On synthetic layout 3 that
  changed the benign traffic scale by 8.2%, and so the results.
- `model.py`: `RoutingConfig.path_budget` defaults to `None` (no limit; was 3).
- `routing.py`: each pair's ECMP paths are kept sorted, because a simulated
  traceroute picks a path by its position in the list. The SMORE methods keep
  the engine's limit of 3 (`SMORE_PATH_BUDGET`).
- Check: all 8 layouts, Doppler and churn, 15 epochs, in both link orders give
  identical epochs, candidates, and transferability.
- Performance (D34): route computation did not slow noticeably on the current
  networks, but large or highly meshed networks may be slower. A limit can be
  set again through `path_budget`, with a stated rule for which paths are kept.
- Rerun: `studies/sparsification_synthetic10/baseline-2026-11-18`. Doppler,
  mean over the eight layouts: 20 -> 16.1 links; churn 20 -> 10.1.
- Docs and comments: `decisions.md` (D34, BN1), `studies/README.md`,
  `docs/epoch_walkthrough.md`, `candidates.py`, `synthetic.py`. Tests:
  `test_d26_recon.py`, the documented default. Results from before this change,
  including section C of `code_paper_discrepancies.md`, used the limit of 3.

## 2026-11-18: The 10-PoP sparsification baseline (BN1)

Decided by the user: eight layouts of a 10-PoP, average-degree-4 network are
the reference for comparing fixes to the sparsification.

- `studies/sparsification_synthetic10.py` and `topologies/synthetic10_s0.gml`
  ... `_s7.gml`: static, Doppler, and churn on all eight, 30 epochs
  (`--epochs 15` for quick comparisons).
- `studies/common.py`: `run_layout_study` (runs in parallel, one process per
  run), `layout_summary`, `layout_averages`; new outputs `layouts.csv` and
  `averages.csv`. `run_study` behaves as before.
- **Bug fix, `synthetic.py`:** links were added in the order of a Python set,
  which changes between processes, so a regenerated file could list the same
  links in a different order, and that order can change results. Links are
  now sorted. The stored `synthetic4.gml` and `synthetic15.gml` are not
  rewritten.
- Under the ECMP limit of 3, a 15-epoch run with another Python hash seed
  matched the first 15 epochs of the 30-epoch run exactly. Those runs are kept
  as `superseded-path-limit-3-2026-11-18` (sorted links) and
  `superseded-unsorted-links-2026-11-18`; layout 3 differs between them, which
  led to D34 below.
- Tests: `test_d26_studies.py`; link order in `test_d26_synthetic.py`.
- Docs: `decisions.md` (BN1), `studies/README.md`, `README.md`,
  `references.md`, `results_schema.md`.

## 2026-11-10: Paper lines in the discrepancies document checked against the draft

At the user's request, every **Paper** line in `docs/code_paper_discrepancies.md`
was checked against the draft. Quoted text was verbatim (equations written in
plain text); three paraphrases said more than the paper and were corrected:

- A5: the paper does not define a structural-churn baseline; Eq. 18 is only
  a contrast ("one could choose ..."). Now quoted, with the baseline marked
  as our methodology.
- A7: "nothing keeps the number of links" is now labelled as our
  observation, not the paper's statement.
- B6: deriving capacity from circuits is now quoted as the paper's extension
  case; the basic model does not say how a new link's capacity is set.

Added a note at the top: only quoted text is verbatim, everything else is
paraphrase, and our own observations are labelled. No code changed.

## 2026-11-10: What K counts, as an option (D33, discrepancy A3)

The user chose option (c): keep the default, and add Eq. 31 read verbatim
as an option for the solver-budget experiment (§4.12).

- `candidates.py`: `CandidateConfig.pool_counts`, `"generated"` (default,
  unchanged) or `"accepted"`; `generate()` takes an optional `accept`
  callback, called on each candidate as it is found, and in `"accepted"`
  mode stops after K accepted candidates. `CandidatePool.accepted` records
  the count. T_opt is measured on the wall clock from the start, so in
  that mode it covers filtering too.
- `controller.py`: `defender_step`'s per-candidate filtering moved into a
  local `evaluate()`, called after generation (default) or from inside it
  (`"accepted"`). The variable links' capacities are now computed before
  generation (the same values `generate()` computes). Default behaviour
  unchanged: a rerun of `sparsification_synthetic4` matched
  `lag2-2026-11-10` exactly in `summary.csv`, `epochs.csv`,
  `candidates.csv`, and `transferability.csv` (timings aside).
- Docs: `code_paper_discrepancies.md` A3 (the "Why" now says it is a
  choice and why; the option; the paper's own §4.11/§4.12 ambiguity),
  `decisions.md` D33, `paper_map.md` (§4.12). The option's two differences
  from the default mode (T_opt also covers filtering; churn counts
  operationally feasible candidates) are recorded in A3 and D33 as known
  differences of a comparison option, at the user's request, not changed.
- Tests: two pool tests (`test_d26_defender.py`), one controller test on a
  4-PoP network (`test_d26_controller.py`), the documented default.
  On `synthetic4` epoch 1, `"accepted"` with K = 1 stops after 13
  candidates (the first safe one) instead of exhausting all 37.

## 2026-11-10: History as Eq. 19, recon lag at least 2 (D10, D30, D32)

Decided by the user. **Changes existing behaviour:** results of every
Doppler and churn run differ from before.

- `controller.py`: the defender's history is now G_{t-1} ... G_{t-h} as in
  Eq. 19 (it was G_t ... G_{t-h+1}, former discrepancy A2). The new history
  entry is added after the epoch's decision. `recon_lag` defaults to 2 (was
  1), the assumption that makes Eq. 19 sufficient: the topology chosen at
  epoch t is attacked with the plan from G_{t+1-L}, which is then in the
  history. Doppler runs refuse L < 2 with an explanation; static and churn
  accept any L >= 0 (the L = 0 reference stays). At epoch 0 the history is
  empty and Doppler stays on G_0 (new D32); churn still moves. New
  `epochs.csv` column `history_states`; `no_safe_topology` is now false
  when the defender did not run.
- Churn uses the same history, so its candidate pool's attacked-link targets
  (D23) now lag one epoch too.
- `experiments/defender_epoch.py`: behaviour unchanged (still checks
  against the plan on G_0); its docstring now says so.
- Docs: `decisions.md` (D10, D30 revised; D32 new; BL1's reproduction check
  dated), `code_paper_discrepancies.md` (A2 withdrawn as a departure: now
  the lag assumption; sections B and C untouched), `paper_map.md`,
  `results_schema.md`, `studies/README.md`.
- Tests: the lag test rewritten for L = 2; new tests for the Eq. 19 history
  and epoch 0, and for refusing L < 2 in Doppler mode; the documented
  default of `recon_lag` is 2.
- Rerun: `studies/sparsification_synthetic4/lag2-2026-11-10`. Doppler
  behaves as before, one epoch later (moves at epochs 1 and 2, ends on the
  same 4-link topology, stale damage 47% from epoch 5). Churn alternates
  between two 3-link topologies; with L = 2 the stale plan was learned on
  the topology now running, so its τ is 1.0 and damage alternates between
  54.7% and 11.7%.

## 2026-11-10: Current version only; the 4-PoP study; variants

Working style (user, 2026-11-10): the tree holds the current version; older
versions live in git history and the `v0` tag/release. Rule added to
`CLAUDE.md` ("Versions and experiments").

Removed (all in the git tag `v0`):

- `configs/v0/` (15 per-network configs pinning the v0 settings) and
  `reproduce_v0.sh`.
- `configs/ANS_{doppler,static,churn}.json`: they only repeated the
  defaults. `configs/smoke.json` stays; README and `run.py` show a config
  inline instead.
- `archive/v0/CHANGES.md` (the v0 change log). `archive/v0/PLAN.md` stays,
  because code and docs cite it as "PLAN §n".
- `docs/v0_summary.md`. Its still-current content moved: the Phase 5
  figures and the defender-model mismatch (I18) are new rows in
  `docs/gaps.md`; run time, one seed, and the HiGHS quirk are "Practical
  notes" in `README.md`; the build table, issues, and departures were
  already in `README.md`, `decisions.md`, and
  `code_paper_discrepancies.md`. The v0 results table is in the tag.
- `figures/out/` is no longer tracked; `.gitignore` (outside this folder)
  gains `doppler2026/figures/out/`. The files stay on disk.

New:

- `variants/` (`README.md`, `__init__.py` with `applied`): ephemeral
  proposed changes to Doppler, swapped in for one `with` block so a study can
  compare them with the current version; each is promoted or deleted. No
  variants yet. Test: `tests/test_d26_variants.py`.
- `studies/common.py`: the runner shared by the studies (moved out of
  `sparsification_synthetic15.py`, whose behaviour and output are
  unchanged; its `config.json` now records the study name without the
  `studies/` prefix).
- `studies/sparsification_synthetic4.py` and `topologies/synthetic4.gml`
  (user's choice: 4 PoPs, all 6 pairs linked, defaults otherwise). First
  run `studies/sparsification_synthetic4/baseline-2026-11-10` (30 s):
  Doppler removes 2 links at epoch 0, swaps 2 at epoch 1, then has no safe
  candidate and stays on a triangle plus one PoP on a single link; the
  stale attack's damage rises from 5.8% (static) to 47%. Churn drops to 3
  links at epoch 0. Test: `test_four_pop_study_network_links_every_pair`.

Updated: `CLAUDE.md` (start reading `README.md`; the versions rule),
`README.md` (status, versions, run examples, studies), `archive/README.md`,
`__init__.py` and `run.py` docstrings, `studies/README.md` (edit in place,
`common.py`, variants, index row), `docs/decisions.md` (BL1 and O7 now
point to the tag; drivers list item 9, an observation: the operational
filter allows bridges; nothing changed), `docs/gaps.md`,
`docs/references.md` (dataset row).

## 2026-11-10: Synthetic network and the sparsification study

New (user's design, 2026-11-10):

- `synthetic.py`: generator for synthetic test networks. PoPs uniformly at
  random in a square (default 1,500 km, centered in the US Midwest), each
  linked to its 2 nearest PoPs, then the closest pairs up to
  nodes x mean degree / 2 links; layouts with a bridge are redrawn. Seeded
  and reproducible; `ensure()` refuses a stored file that differs from what
  the config generates.
- `topologies/synthetic15.gml`: the 15-PoP, 45-link network (seed 0, one
  draw; degrees 2-9; links 22-733 km).
- `studies/` with `README.md` (conventions and index) and
  `sparsification_synthetic15.py`: 30 epochs of static, Doppler, and churn on
  `synthetic15`, printing and saving per epoch the links, additions and
  removals, safe candidates, stale τ, selected T(G'), MLU, and stretch.
  First run: `studies/sparsification_synthetic15/baseline-2026-11-10`.
- `controller.py`: `ControllerConfig.topology_dir` (load a network from
  another folder; default unchanged), and three new `epochs.csv` columns,
  `current_mlu`, `current_max_stretch`, `current_mean_stretch`: the cost of
  the topology in force each epoch, measured as the operational filter does.
  Additive: existing columns and results are unchanged.
- Tests: `test_d26_synthetic.py` (shape, nearest-neighbour rule,
  reproducibility, GML round trip, refusal); a controller test on a
  synthetic network checking the new columns.
- Docs: `references.md` (random geometric and k-nearest-neighbour graphs,
  unverified; the synthetic dataset), `paper_map.md` (research tools),
  `results_schema.md` (studies, new columns), `README.md`.

## 2026-11-10: Baseline BL1: the sparsifying settings are the defaults again

**Behavior change** (user): the defaults return to the Phase 4 settings.

- `candidates.py`: `spare_transponders` 1 -> 0, `spare_fraction` 1.0 -> 0.1,
  `keep_link_count` True -> False.
- `security.py`: `max_stale_damage_ratio` and `max_vulnerability_ratio`
  1.0 -> None (the security filter is Eq. 22's τ condition only).
- Check: the default ANS Doppler config reproduces
  `controller/phase4-ANS-doppler` exactly (every column of `epochs.csv` and
  `candidates.csv` except timings; run `check-baseline-ANS-doppler`).
- v0 stays reproducible: the 15 per-network configs moved to `configs/v0/`
  with the v0 settings pinned; `reproduce_v0.sh` uses them. Check: the pinned
  sprint Doppler config reproduces `v0-sprint-doppler` exactly (run
  `check-v0pinned-sprint-doppler`). `configs/ANS_*.json` were re-created with
  the current defaults.
- Tests: the defaults test, the transponder test, and two tests that relied
  on the old defaults now state their settings.
- Docs: `decisions.md` (new "Baselines" section with BL1 and the analysis of
  what drives sparsification; D18, O2, O7, O8 notes),
  `code_paper_discrepancies.md` (A6, A7 now "available, off since BL1"; B5),
  `paper_map.md`, `README.md`, `v0_summary.md` (note at the top).

## 2026-11-10: Working agreements: research ownership

`CLAUDE.md` (repository root), at the user's request:

- New section "Research ownership": the user owns scientific decisions
  (objective function, threat model, assumptions, metrics, experimental
  methodology); Claude suggests but does not decide; the user's own
  human-written record of differences, assumptions, and results is not to be
  edited; every request gets a statement of any new assumption, departure
  from the paper, or methodology change it would introduce.
- Start-of-work reading is now `docs/v0_summary.md` and this change log; the
  archive is read only when history is needed.
- Rules 6 and 7 point to `docs/results_schema.md` and `docs/gaps.md`.

## 2026-11-10: v0 development documents archived

- Moved `PLAN.md` and `CHANGES.md` to `archive/v0/` (with `git mv`, so their
  history is kept) and added `archive/README.md`. They describe how v0 was
  reached and are no longer maintained.
- The two parts of the plan still in use became their own documents:
  `docs/gaps.md` (PLAN §9, known gaps) and `docs/results_schema.md` (PLAN
  §10, result schema and figures). References to PLAN §9 and §10 in code
  docstrings and docs now point to them; other "PLAN §n" references are
  historical and mean `archive/v0/PLAN.md` (stated in `__init__.py`,
  `README.md`, and `archive/README.md`).
- `README.md`, `__init__.py`, `docs/v0_summary.md`: updated pointers.
- `CLAUDE.md` (repository root): see the entry below.
