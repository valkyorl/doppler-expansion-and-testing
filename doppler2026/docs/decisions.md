# Decisions

Choices that the paper does not settle, or project choices that shape the
implementation. Each entry says what was decided, by whom, and why. Proposed
entries are not used in code until confirmed.

## Decided

| # | Decision | Decided | Why |
|---|---|---|---|
| P1 | All experiment-specific files, including docs and tests, live in `doppler2026/` at the repository root, run as `python -m doppler2026.<module>` from the root | User, 2026-10-30; moved from `scripts/doppler2026/` on 2026-10-30 | Keeps the experiment, its documentation, and its tests together and separate from older campaigns. At `scripts/` the docs and tests would have sat among campaign scripts |
| P2 | Fix the preprocessing demand-direction and tunnel-cache bugs in shared code rather than working around them | User, 2026-10-30 | They are bugs; the experiment reuses this code. Side effect: results of existing `doppler`/`onset*` methods change |
| P3 | Compute Ollivier–Ricci curvature with the GraphRicciCurvature library | User, 2026-10-30 | Matches the tooling prior work likely used. How it is installed on Python 3.13: P8 |
| P4 | Reconnaissance data: only the precomputed regional Ricci reconstruction exists; start with simulated measurements | User, 2026-10-30 | No raw RTT or traceroute data is in hand |
| P5 | Start implementation before the known gaps are closed, with a plug-in point for each | User, 2026-10-30 | None of the gaps blocks Phases 0–3 (see `docs/gaps.md`) |
| P6 | The new controller has its own epoch loop and does not go through `Simulation.perform_sim` | Plan, 2026-10-30 | Adding attack-plan history and attackers to `perform_sim` would mean rewriting shared code the experiment does not otherwise need |
| P7 | The path-based formulations (`onset`, `onset_v2`) keep their own copy of the demand-direction bug | Phase 0, 2026-10-30 | The experiment uses only the edge-flow formulation; per the "change only what is needed" rule, the path-based data builder is left alone. Recorded so it is not mistaken for fixed |
| P8 | Install GraphRicciCurvature 0.6.1 with `--no-deps`, plus its real dependencies (networkit, POT, python-louvain) | User, 2026-10-30 (Phase 2) | The library pins `scipy<=1.13.1`, which exists only for Python ≤ 3.12; moving to 3.14 would not help, and 0.6.1 is the newest release. The library's code never imports SciPy, so the project keeps SciPy 1.18.1. Tests check its curvature against hand-computed values. Rejected: a separate Python 3.12 environment (an older Python was not acceptable); our own implementation (would not be the published tool) |
| P9 | The candidate MILP is built in `doppler2026/candidates.py`, with flow aggregated per source PoP, instead of reusing `open_doppler._build_edge_flow_milp` | Plan, 2026-11-03 (Phase 3) | The existing builder has one flow per source-destination pair. With every link usable (Eq. 12-14) it has 199k variables on CRL and found no solution in 60 s; per-source flow is an exact reformulation (any per-source flow splits into per-pair flows) and is about N times smaller: every pool of 50 then fills within T_opt on all five networks (3.5-49 s). Consequence: the planned shared-code change (PLAN §5 item 3, per-link capacity in `open_doppler`) is not needed and was not made; `open_doppler` is unchanged |
| P10 | Transitions take transponder counts from `candidates.transponders`, not from AlpWolf | Plan, 2026-11-03 (Phase 4) | PLAN §4 planned to reuse AlpWolf's circuit model. The transition only needs per-PoP transponder counts, which `candidates.transponders` already gives by the same rule as AlpWolf (one per original link, plus spares, D18), and AlpWolf loads its topology from files. AlpWolf is unchanged and unused |

## Baselines

| # | Baseline | Decided | Settings | Why |
|---|---|---|---|---|
| BL1 | **The sparsifying baseline (2026-11-10).** The defaults return to the Phase 4 settings: no spare transponders (D18), no link floor (`keep_link_count` off, O2), and a security filter with Eq. 22's τ condition only (stale-damage and vulnerability limits off, A6). Everything else stays as at v0 (O3 option e, D2 revised, S_max = 3, the O6 churn baseline) | User, 2026-11-10 | `CandidateConfig.spare_transponders = 0`, `spare_fraction = 0.1`, `keep_link_count = False`; `SecurityConfig.max_stale_damage_ratio = None`, `max_vulnerability_ratio = None` | Not permanent. The aim is to see the sparsification clearly, name the decisions that cause it, and study it on a small synthetic network (`studies/`) that makes a later fix easy to recognize. Check: the default ANS Doppler run reproduced `controller/phase4-ANS-doppler` exactly (with L = 1 and the history including G_t, the defaults until D10 and D30 were revised later on 2026-11-10). v0's settings are in the git tag `v0` (its `configs/v0/`) |
| BN1 | **The synthetic sparsification baseline (2026-11-18).** Eight layouts of a 10-PoP network, run under the current defaults; fixes for the sparsification are compared against it | User, 2026-11-18 | `studies/sparsification_synthetic10.py`: `synthetic10_s0` ... `_s7`, 10 PoPs, average degree 4 (20 links), layout seeds 0-7, the generator's other defaults; static, Doppler, churn; 30 epochs for the reference run, 15 (`--epochs 15`) for quick comparisons | Chosen from throwaway sweeps of Doppler: at average degree 6 and 15 PoPs it never moved; at degree 4, 15 PoPs (5 layouts) and 20 PoPs (8 layouts) few layouts lost many links; at 10 PoPs 7 of 8 layouts lost links within 15 epochs. All eight are kept and reported, including those that barely move, so the baseline is not a hand-picked layout. The result depends on the layout, so a single layout is not representative. The first runs showed that the order links are listed in could change results for the same network; the cause was the ECMP path limit, now removed (D34). The generator writes links in sorted order, so the files are reproducible  **Retired 2026-11-24 (user):** the synthetic layouts lack the details of the real networks; the sparsification is studied on the original networks again. Layout 6 is kept, renamed `synthetic10`, for checking basic behaviour |

### What drives the sparsification (analysis, 2026-11-10)

From the code and the Phase 4 pools (ANS: 468 of 500 candidates removed
links only; epoch 0 offered no addition at all). These are the decisions
that, together, make removals the default move; none is a bug.

1. **No spare transponders (D18).** Every transponder is in use, so an
   added link needs a removal at both endpoints first: a swap is at least 3
   changes, a removal 1.
2. **The MILP minimizes a weighted count of changes (D22, plus I17's MLU
   term).** A single removal is the cheapest candidate, then two. The
   paper's Eq. 25 minimizes T(G') and does not favour removals; the
   tendency comes from the generator (discrepancy A4).
3. **Every candidate must differ from the current topology (I14),** so each
   solve makes at least one change, usually a removal.
4. **No minimum number of links or degree.** Eq. 11 bounds links from above
   only.
5. **The operational limits are the only brake** (U_max 0.8, S_max 3,
   connectivity, D5, D20); in a well-connected network they rarely bind.
6. **The security filter rewards removing the attacked link,** the simplest
   way to lower τ.
7. **The churn baseline (A5) picks the least overlap,** so it prefers two
   removals over one.
8. **The local candidate set (D23) narrows which additions exist** (links
   that move one endpoint of a central or attacked link).
9. **Connectivity means connected, not bridgeless.** The operational filter
   accepts a topology where one link failure cuts a PoP off (the
   `two_edge_connected` column is recorded but not required). Observed on
   the 4-PoP synthetic network (`studies/sparsification_synthetic4`, since removed):
   Doppler ends on a triangle plus one PoP on a single link, which the
   attacker then floods. Whether the filter should require it is open for
   the user; nothing is changed.

## Accepted parameter choices

Every accepted choice is a named setting in the experiment config, never a
hard-coded assumption, and every run saves its full config. Changing one
later means editing a config value and re-running the affected experiments
(see "Changing a decision later" below).

| # | Question | Accepted | Config setting | Accepted |
|---|---|---|---|---|
| D1 | Which damage measure defines τ (paper §2.4 lists several) | Benign traffic lost because of the attack (reduction in delivered benign traffic, as a fraction of benign demand). The other §3.4 measures are computed and saved alongside | `DamageConfig.tau_measure = "benign_loss"` | User, 2026-10-30 |
| D2 | τ when the fresh plan does no damage (D(A*, G′) = 0) | **Revised 2026-11-03** (with O3 option e, where A* is a measured plan that can miss): if the stale plan does no damage either, τ = 0 and the result is flagged "attack-immune at this budget"; if the stale plan still does damage, τ = infinity (it fails the security filter) and it is not immune. The earlier rule (τ = 0 always, user 2026-10-30) stays available as `"zero"`. No Phase 2 result changes: none of its 986 zero-denominator rows had a damaging plan | `DamageConfig.zero_denominator = "zero_or_inf"` | User, 2026-11-03 |
| D4 | Attack budget R_A and number of pairs N_A | R_A swept as a multiple of link capacity; N_A = 10 | `AttackConfig.budget`, `AttackConfig.n_pairs` | User, 2026-10-30 |
| D8 | Attacker endpoints | Every PoP can send and receive attack traffic | `AttackConfig.endpoints = None` (None means all PoPs) | User, 2026-10-30 |
| D11 | How an overloaded link divides capacity when measuring damage | Proportional: every flow on an overloaded link loses the same fraction (tail drop). Under the alternative, max-min fairness, each attack flow is larger than each benign aggregate, so attacks absorb all loss: on ANS no oracle attack caused any benign loss at 0.5×, 1×, or 2× link capacity | `DamageConfig.sharing = "proportional"` | User, 2026-10-30 |
| D12 | How a silent traceroute hop enters Ĝ_tr (§3.1.2, Eq. 5) | It breaks the path: only two consecutive hops that both answered give an edge. No false links; some real links may be missed | `traceroute.observed_graph` (no setting; the alternatives would be new code) | User, 2026-10-30 |
| D13 | How ε is expressed in the sweep (§3.1.1, Eq. 3) | As a quantile of all measured minimum RTTs, so a sweep gives similar graph densities on networks of any size. ε in ms is saved alongside | `ReconEvalConfig.epsilon_quantiles` | User, 2026-10-30 |
| D14 | Disruption level for the fifth §3.4 measure (budget needed to disrupt) | "Any benign loss": the smallest budget at which benign loss exceeds a tiny level (one millionth of benign demand, above numerical noise), with the plan's pairs fixed. Matches §3.3: "measure when the attack begins to affect benign traffic" | `DamageConfig.disruption_level = 1e-6` | User, 2026-10-30 |
| D15 | What the oracle knows (§3.2), resolving open issue O1. **Flagged for review: see "Choices flagged for review" below** | Option (b): the oracle also knows the benign traffic matrix. It is the fresh plan A* in η (Eq. 10). (Until 2026-11-03 it was also τ's A*; under O3 option e τ uses a same-mechanism fresh plan, so D15 no longer affects τ.) How it chooses (approved by the user): each link in the paper oracle's ranking (I3) is a candidate, attacked with the up to N_A pairs that send the most traffic over it; each candidate is simulated against the benign traffic, and the one with the most damage under the τ measure (benign loss, D1) is the target; near-ties keep the ranking order. The paper's oracle (topology and routing only) stays available, and true critical links for P@k (Eq. 9) still come from its ranking (§3.4) | `AttackConfig.oracle_knowledge = "benign"` (`recon/oracle.benign_oracle_plan`); the paper's oracle is `"routing"`. The experiment's copy is `ReconEvalConfig.oracle_knowledge` | User, 2026-11-03 |
| E1 | The link-capacity bug in `onset.te.evaluate()` | **Fixed** (user, 2026-11-03; originally left unfixed on 2026-10-30). `evaluate()` now uses the same loss model as `deliver_flows`, keeping its max-min sharing: every link carries at most its capacity in total. See "Fixed bug in shared code" below | — | User, 2026-11-03 |
| D3 | History length h, threshold τ_max, pool size K | h = 3, τ_max = 0.5, K = 50 (defaults; all swept in experiments) | Named when built in Phase 3 | User, 2026-11-03 |
| D5 | U_max and S_max | U_max = 0.8; S_max = 3 (a ratio: a demand's path on the candidate may be at most 3x as long as on G_0, lengths in km). **Revised 2026-11-03** from 1.5 (O4): at 1.5 only 0-5 of 50 candidates passed per network. S_max is swept in experiments | `CandidateConfig.u_max`, `OperationalConfig.u_max`, `OperationalConfig.s_max` | User, 2026-11-03 |
| D6 | Optical reach | No km limit by default (configurable); D16's two-hop rule bounds E* | Named when built in Phase 3 | User, 2026-11-03 |
| D7 | Which attacker the defender assumes when building its history | **Superseded by D35 (2026-12-16): the history and τ use the benign-aware oracle.** Before: Traceroute, following §4.8 ("applying the reconnaissance-to-attack procedure from Section 3"); the oracles and RTT/Ricci are experiment axes. Replaces the earlier proposal (oracle) | Named when built in Phase 3 | User, 2026-11-03 |
| D9 | "Acceptable subset" for random selection (§4.11) | Candidates whose secondary score is within 10% of the best; uniform seeded choice among them | Named when built in Phase 3 | User, 2026-11-03 |
| D16 | Fiber graph G_F and feasible links E* (§4.4); no fiber data exists | Each link of the network's original topology is one fiber, as in the existing AlpWolf model. E* = original links plus PoP pairs exactly two fiber hops apart, which is the old Doppler's "max" candidate set (`preprocessing.compute_candidate_links`). An optional km limit (D6). ROADM and spectrum checks stay a pluggable "allowed" hook: no ROADM data exists, and `network_model.py` names ROADMs but never models them | Named when built in Phase 3 | User, 2026-11-03 |
| D17 | Capacity C_e of a newly created link (Eq. 15–16) | One circuit at the network's median link capacity; existing links keep their own capacity. (The old Doppler gave every circuit a fixed 100 Gb/s, which matches the default capacity of our topologies) | Named when built in Phase 3 | User, 2026-11-03 |
| D18 | Transponders txp(v) (§4.5, Eq. 11); no placement data exists | **Reverted 2026-11-10 (user, baseline BL1 above): no spares**, txp(v) = degree of v in the original topology (`spare_transponders = 0`). Before that, **revised 2026-11-03 (user, after O7, in effect for v0):** txp(v) = degree of v in the original topology plus **one spare transponder at every PoP** (`spare_transponders = 1`, `spare_fraction = 1.0`). Without spares almost every reconfiguration made the network more vulnerable (O7). Spares remain an experiment axis (`experiments/envelope.py`). Originally (2026-11-03): no spares, spares placed like the old Doppler's `dynamic_doppler` as an axis. The files in `data/txp/` come from the legacy `rank_transponder_alloc.py` and are not used | `CandidateConfig.spare_transponders`, `CandidateConfig.spare_fraction` | User, 2026-11-03 |
| D19 | Path stretch ℓ(P) (Eq. 17) | ℓ = great-circle km along the path; under ECMP the longest path a demand uses counts; reference P⁰ = the original topology G_0. Hop count as an alternative setting | Named when built in Phase 3 | User, 2026-11-03 |
| D20 | Connectivity and redundancy (§4.7) | Connected, every demand routable. 2-edge-connectivity is a setting, off by default, always reported | Named when built in Phase 3 | User, 2026-11-03 |
| D21 | Attack budget R_A inside the security filter (Eq. 21) | 2× median link capacity; budget sweeps as an experiment axis | Named when built in Phase 3 | User, 2026-11-03 |
| D22 | How the MILP produces K different candidates (§4.11, Eq. 31) | Existing HiGHS enumeration (no-good cuts) plus a new mode that randomizes objective weights per solve, used by default. The old Gurobi overlap objective (Eq. 18) is the structural-churn baseline | Named when built in Phase 3 | User, 2026-11-03 |
| D23 | Local candidate set (§4.10) | Old "conservative" set (top 10% of links by edge betweenness, one endpoint moved to a neighbour) plus links around the targets of plans in the history; "liberal" as a middle option; expanded set = all of E* | Named when built in Phase 3 | User, 2026-11-03 |
| D24 | Secondary objective for selection (§4.11) | MLU (benign demand, ECMP); stretch and number of changes are alternative settings. Works with D9 | Named when built in Phase 3 | User, 2026-11-03 |
| D25 | Solver and time budget T_opt (§4.12) | HiGHS (already used), T_opt = 60 s per epoch, the old simulator's default (old scripts swept 0.5, 1, and 5 minutes, and K from 10 to 100). A Gurobi backend is added only if HiGHS is too slow to fill the pool | Named when built in Phase 3 | User, 2026-11-03 |
| D26 | Measurement settings of the traceroute attacker whose plans fill the history (D7) | **Since D35 (2026-12-16) these settings apply only to the attack that runs each epoch, not to the history or τ.** The Phase 2 headline settings: every PoP a vantage point, 10% silent routers; measurement seed = epoch number, so each epoch's plan comes from fresh probes | Named when built in Phase 3 | User, 2026-11-03 |
| D27 | The defender's demand estimate D_t (§4.3 input 4) | D_t = the true benign demand (a perfect estimate), the same matrix every epoch. Estimation error is a later experiment axis | Named when built in Phase 3 | User, 2026-11-03 |
| D28 | Whether the security filter also compares each plan against both oracles | **Since D35, τ itself is against the benign-aware oracle; this option adds the paper's oracle (and the benign-aware one again) as extra columns.** **Off by default.** The comparisons do not affect which candidates pass (τ uses the attacker re-measuring, O3 option e) and took about 97% of the filter's time (bellCanada, one candidate: 26.6 s with them, 0.9 s without), because the benign-aware oracle simulates one attack per link. Turn on for analysis runs, which then save `oracle_benign_ratio` and `oracle_ratio`. Runs made before this change (`defender_epoch/phase3-o3e-2026-11-03`, `phase3-smax3-2026-11-03`) have them on | `SecurityConfig.oracle_comparisons = False` | User, 2026-11-03 |
| D10 | Recon lag L versus epoch length T_R (§4.14) | L counted in epochs: the attack during epoch t uses the plan learned on G_{t-L}, so stale-plan damage is D(A_{t-L}, G_t). **Default L = 2 since 2026-11-10** (was 1), the assumption behind the Eq. 19 history (D30); Doppler runs refuse L < 2. Static and churn accept any L >= 0, so the L = 0 no-defense reference (the attacker measures and attacks within one epoch) remains | `ControllerConfig.recon_lag` | User, 2026-11-03; default and Doppler minimum, user, 2026-11-10 |
| D29 | What the controller does when an epoch has no safe topology | Stay on the current topology, log the epoch as having no safe topology, and try again next epoch (§4.15: such networks are outside the useful envelope). The alternative, moving to the least-bad operational candidate, was rejected | `ControllerConfig` (no setting; the behavior is fixed) | User, 2026-11-03 |
| D30 | Which states the history holds (Eq. 19-20) | **Since 2026-11-10: as Eq. 19, G_{t-1} ... G_{t-h}, under the assumption that the recon lag L is at least 2 (D10).** At epoch t the defender chooses G_{t+1}, which is attacked with the plan learned on G_{t+1-L}; for L >= 2 that state is in the history. With L = 1 the attacker would be using A_t, learned on G_t, so the history would have to include G_t. From 2026-11-03 to 2026-11-10 the code did include it (G_t ... G_{t-h+1}, L = 1; former discrepancy A2) | `SecurityConfig.history_length` (h); `ControllerConfig.recon_lag` | User, 2026-11-03; revised by the user, 2026-11-10 |
| D32 | What Doppler does at epoch 0, when the Eq. 19 history is empty | Stay on G_0: there is nothing to check candidates against, and with L >= 2 no attack runs before epoch 2, whose plan (A_0) is in the history from epoch 1. The defender first chooses at epoch 1. Rejected: treating an empty history as safe (a random move with no check), and checking against G_0 at epoch 0 only (mixes two rules). The churn baseline has no security filter and still moves at epoch 0 | `controller.run` (no setting) | User, 2026-11-10 |
| D33 | What K counts (§4.11 Eq. 31 vs §4.12; discrepancy A3) | **Default unchanged:** K counts generated candidates, the filters run afterwards, and T_opt covers the solver only (`pool_counts = "generated"`). **Added as an option** for the solver-budget experiment (§4.12): `pool_counts = "accepted"`, Eq. 31 read verbatim, where each candidate is filtered as it is found and the loop stops after K accepted candidates. The option is a testing and comparison tool, not a candidate default; two known differences from the default mode are recorded rather than resolved (discrepancy A3): (1) T_opt covers solving and filtering together (wall clock), where the default's covers the solver only, so time budgets are not comparable across the modes; (2) for the churn baseline "accepted" means operationally feasible, since it has no security filter, so churn's K counts a different thing than Doppler's. Both need more thought only if the option is ever promoted to the default | `CandidateConfig.pool_counts`, `candidates.generate(accept=...)` | User, 2026-11-10 (option c) |
| D34 | How many equal-cost paths ECMP uses per PoP pair (the paper does not mention ECMP or a limit) | **No limit:** every shortest path (fewest hops) is used, with equal shares, and each pair's paths are kept in sorted order. The engine's limit of 3 had been inherited without a recorded decision. With it, which paths were kept depended on the order links are listed in, and that changed the benign traffic scale and the results (8.2% less traffic on synthetic layout 3). Checked: with no limit, all 8 synthetic layouts give identical results in Doppler and churn over 15 epochs for both link orders. **Performance:** this can get slower on large or highly meshed networks, because the number of equal-cost paths can grow very quickly and every traffic simulation follows each of them. On the current networks the route computation itself did not slow noticeably; the most paths for one pair were 8 on surfNet, 6 on bellCanada, and 24 on Comcast (149 PoPs), where 11% of pairs have more than 3. **A limit can be re-added as an explicit parameter:** `RoutingConfig.path_budget` still accepts a number, but a limit then needs a stated rule for which paths are kept, or the order dependence returns. The SMORE methods keep the engine's 3. Results from before this decision used the limit of 3, so they are not directly comparable | `RoutingConfig.path_budget = None`; `routing.route` | User, 2026-11-18 |
| D31 | Transition order when transponders prevent a strict make-before-break (§4.13) | Mixed order: (1) add every new link whose transponders are free; (2) remove only the old links whose transponders the remaining additions need; (3) add those; (4) remove the rest. Labelled make-before-break only if step 2 is empty. Every intermediate state is measured. The alternative (all-or-nothing break-before-make) was rejected | `transition.py` (no setting) | User, 2026-11-03 |
| D35 | Which attacker the defender assumes for its history and τ (Eq. 1, 19-22, 24) | **The benign-aware oracle (D15), oracle against oracle**: each history entry holds the oracle's plan on that past topology, and τ's fresh plan A*_{G'} is the oracle's plan on the candidate; the pool's pairwise τ (Eq. 24, I16) uses oracle plans too. τ between traceroute plans is no longer computed anywhere (the user: "this is the correct way to calculate tau, and using traceroute to calculate tau should no longer be considered"). The attack that runs each epoch, and the running τ logged for it (`stale_transferability`), stay the traceroute attacker's (D26). Replaces D7 and I18 (the defender models a stronger attacker than the one that attacks). Promoted from the `oracle_history` variant (2026-12-08 results: fewer T > 1 cases, from 386 to 34) | None (fixed; `SecurityConfig.history_mechanism` removed) | User, 2026-12-16 |

### Fixed bug in shared code (E1)

`onset.te.evaluate()` used to drop traffic hop by hop and group flows by
their hop number as well as the link. Flows that reached the same link at
different hop numbers never competed for its capacity, so a link could carry
more than its capacity with no loss. Minimal case: a 100-capacity link b→c
carrying flow a→b→c (second hop) and flow b→c (first hop), 100 each, carried
200 with zero loss.

Fixed 2026-11-03 at the user's request: `evaluate()` now uses the solver of
`deliver_flows` (`_capacity_constrained_delivery`) with max-min sharing, the
sharing rule it already used. Regression test:
`tests/te_engine_test.py::test_flows_at_different_hops_share_link_capacity`.

**Side effect:** loss and throughput of every existing method that uses
`evaluate()` (`doppler`, `onset*`, and the other `Simulation` methods) change
whenever links are overloaded, so results produced before the fix are not
comparable with results after it. On ANS with ECMP and the Phase 1 benign
traffic scaled 3× and 4×, reported loss rose from 3.9% to 8.0% and from 9.6%
to 13.7%, and the most loaded link went from carrying 1.26× and 1.34× its
capacity to 1.0×. Results without overload are unchanged.

### Choices flagged for review

Decisions the user expects may change. Each one lists what a change would
cost, so the cost stays known as the experiment grows.

- **D15, the oracle's knowledge (option b).** It departs from the paper's
  wording in §3.2 ("knows topology and routing"), so the paper text or the
  choice may need to change once results are in.
  - Code: the setting `AttackConfig.oracle_knowledge` (in the
    reconnaissance experiment, `ReconEvalConfig.oracle_knowledge`) keeps
    both oracles, so switching back means changing one value.
  - Phase 2 results: no re-run needed. Every row of `transferability.csv`
    has η against both oracles (`ratio` against the chosen one,
    `other_ratio` against the other, with `oracle_knowledge` naming which is
    which), and both oracles are attackers in their own right
    (`oracle_benign`, `oracle`). Switching means pointing the figure
    scripts at `other_ratio`, or re-running (about 19 minutes) to swap
    the columns. RQ1 and RQ2 do not
    change: they use the oracle's ranking only as ground truth for
    critical links (I3), which is set separately (see below).
  - Phase 3–4 results: **since D35 (2026-12-16) D15 does decide which
    topologies Doppler accepts**: the history plans and τ's fresh plan are
    the benign-aware oracle's. (From O3 option e, 2026-11-03, until then,
    τ's fresh plan was the attacker re-measuring, and D15 did not.) The security filter can save τ against
    both oracles (`oracle_benign_ratio`, `oracle_ratio`) when
    `SecurityConfig.oracle_comparisons` is on; it is off by default (D28).
  - Caveat: option (b) makes the oracle a much stronger baseline but not a
    proven upper bound. It searches over target links with a fixed rule for
    choosing pairs, so another plan can still, rarely, do more damage.
    η values are stored unclipped, and any η > 1 is reported.
    Observed in the 2026-11-03 run: 0.6% of measured plans at 1× and
    0.4% at 4× have η > 1 (largest 1.21), against 15% at 2× under the
    paper's oracle.
  - Critical links for P@k (Eq. 9) stay defined by topology and routing,
    as in §3.4, unless the user decides otherwise.

- **I3, how the paper's oracle ranks links** (accepted 2026-11-03; no change
  planned). It is in one function, `recon/oracle.rank_links`, but three
  things build on it: the paper's oracle, the true critical links of RQ2
  (P@k, path-level recovery), and the candidate targets the benign-aware
  oracle (D15) tries. A different ranking means rerunning Phase 2 and, from
  Phase 3 on, every Doppler run. The traceroute and RTT attackers share the
  same per-link scoring (I8), which would likely change with it.
- **I4, damage measured with the network's own routing** (accepted
  2026-11-03; no change planned). It sits in `damage.evaluate_damage` and
  `routing.py`. Alternatives (for example routing attack traffic separately,
  or a TE method that reacts to traffic) need new code there, invalidate the
  ECMP route cache's assumption that routes do not depend on traffic, and
  change every damage, η, and τ result, so all experiments would be rerun.

### Changing a decision later

- Code: change the config value. No logic is written around a specific value.
- Results: τ's numerator and denominator and every damage measure are saved
  per (plan, topology) pair, so τ under a different D1 or D2 can be
  recomputed from saved files. Multi-epoch Doppler runs must still be re-run,
  because τ decided which topologies were chosen.
- Exception: the fifth §3.4 measure (attack budget needed for a given level
  of disruption) needs a search over budgets. It is computed only in the
  reconnaissance experiments, so using it inside the security filter would
  need new code.

## Interpretations made in Phase 1 (provisional, accepted for v0)

**Status at version zero (user, 2026-11-04):** every interpretation I1-I21
is accepted provisionally for the v0 baseline. "Provisional" means the code
uses it and the v0 results depend on it, but none has been reviewed against
the paper one by one; each stays listed, can be changed in the place named,
and is a candidate for review after v0. I3, I4, and I13 were reviewed and
accepted individually (dates below).

I3 and I4 were accepted by the user on 2026-11-03 but remain
interpretations of the paper, not settled paper text: they stay listed here,
with what changing them would involve, so they can be revisited (see
"Choices flagged for review").

The paper's wording leaves these open. Each was implemented as described and
can be changed in one place.

| # | Paper text | Interpretation | Where |
|---|---|---|---|
| I1 | "the amount of physical-link capacity driven above its safe operating threshold" (§3.4) | Total capacity of links whose offered utilization exceeds the safe threshold (default 0.8, `DamageConfig.safe_threshold`) | `damage.py` |
| I2 | "the fraction of benign traffic traversing congested links" (§3.4) | Share of benign demand whose routes cross at least one link with offered utilization above 1, weighted by the share of its traffic on such routes | `damage.py` |
| I3 (accepted, 2026-11-03) | Oracle "ranks physical links according to the amount of traffic that can be concentrated on them using the available attacker endpoints" (§3.2) | For each directed link, take the N_A endpoint pairs that put the largest share of their traffic on it under the network's routing; the link's score is the attack traffic those pairs would place on it with the equal budget split (Eq. 8). Many links can absorb the whole budget, so ties go to the link the routing uses most (sum of all endpoint pairs' shares on it, its centrality), then more pairs, then lower capacity, then link name. Benign load is not used, because the paper's oracle knows topology and routing, not traffic. (The first version broke ties by name alone and picked a lightly used link; changed during Phase 1) | `recon/oracle.py` |
| I4 (accepted, 2026-11-03) | Damage is measured "against topology G" (§2.4) | Benign and attack traffic are routed together with the network's routing method (ECMP by default, which does not react to traffic). Every link then carries at most its capacity, shared between flows by D11 | `damage.py`, `routing.py` |
| I5 | Benign traffic (§4.3 input 4) | Gravity model with exponential PoP masses, scaled so the busiest link's offered utilization is a chosen value (an experiment setting). The repo's `*_base_tm_0.00e+00_gravity.txt` files are all zeros | `traffic.py` |
| I6 | Link capacities (§2.1, c_e) | The Topology Zoo files have no numeric capacity field. Some carry a text label: every link of sprint, ANS, and CRL is labelled "45 Mbps DS-3"; bellCanada's are labelled fiber routes with no speed; surfNet's have no label. The code ignores the labels and gives every link 100 Gbps (configurable), as elsewhere in the repo. This does not change results while all links of a network share one capacity, because benign traffic is scaled to a target utilization and attack budgets are multiples of link capacity (corrected 2026-11-24; this entry said the files give no capacity information) | `topology.py` |

## Interpretations made in Phase 2 (provisional, accepted for v0)

| # | Paper text | Interpretation | Where |
|---|---|---|---|
| I7 | Vantage points M (§3.1.1) and "the effect of measurement coverage" (§3.7) | By default every PoP is a vantage point; coverage is an experiment axis (share of PoPs, drawn at random with a recorded seed). With full coverage traceroute sees every link directly (the one-hop probe from a to b), so silent routers hide nothing; the coverage axis is what makes non-response matter | `TracerouteConfig.vantage_points`, `RttConfig.vantage_points`, `ReconEvalConfig.vantage_fractions` |
| I8 | "For a candidate target e, we identify source–destination pairs whose inferred paths traverse e. The attacker selects up to N_A such pairs" (§3.3) | The target is the top-ranked inferred edge that some endpoint pair crosses. Inferred paths are hop-count shortest paths in Ĝ; a pair's share is the fraction of its shortest paths crossing e (the term of Eq. 6). Each direction of e is scored like the oracle scores a link (I3) and the better direction is attacked. Endpoints are D8's endpoints that appear in Ĝ | `recon/inferred.plan_from_ranking` |
| I9 | Traceroute collection and alias resolution (§3.1.2, §3.5) | Simulated. Each probe follows one real forwarding path (drawn by its ECMP share, like Paris traceroute). Each router is silent with probability `non_response`, drawn once per router; destinations always answer. Hops are PoPs, which equals perfect alias resolution | `traceroute.simulate` |
| I10 | Ollivier–Ricci curvature of Ĝ_ε (§3.1.1) | Computed on Ĝ_ε without weights (every edge length 1), library defaults otherwise (α = 0.5, exact optimal transport). Eq. 3 defines Ĝ_ε by the threshold alone. Should be checked against the prior method [?] once it is identified | `rtt_ricci.ricci_curvature` |
| I11 | Repeated RTT measurements, minimum kept (Eq. 2) | Simulated. One probe = propagation delay of a forward and a return path (each drawn by its ECMP share; great-circle length × `route_factor` 1.0, at 200 km/ms in fiber) plus exponential queuing delay (mean 1 ms). 10 probes per pair. Each unordered pair is probed once from the smaller name | `rtt_ricci.simulate`, `RttConfig` |
| I12 | Topology recovery only against independently validated ground truth (§3.4) | In simulation the true network is the one the measurements were generated from, so it is ground truth by construction; rows say `ground_truth_source = simulation`. The regional "ground truth" is not validated (audit #8), so RQ1 is refused there; its RQ2 and RQ3 rows are computed but flagged `ground_truth_independent = False` | `recon/metrics.py`, `experiments/recon_eval.py` |
| I13 | Evaluating reconnaissance on operational networks (§3.5, §3.7) | On the regional network only the stored RTT/Ricci reconstruction is evaluated; no traceroute or RTT measurements are simulated there. No real traceroute data exists for it (P4), and its "ground truth" graph has unknown provenance (audit #8) and partly default capacities, so a simulated attacker on it would be one more simulated network, not a check of real measurements. Its RQ2 and RQ3 figures therefore show only the oracles, no-knowledge plans, and RTT/Ricci. **Confirmed by the user, 2026-11-03** | `experiments/recon_eval.attempts` |


## Interpretations made in Phase 3 (provisional, accepted for v0)

| # | Paper text | Interpretation | Where |
|---|---|---|---|
| I14 | "enumerates up to K candidate configurations" (§4.11) | Every candidate differs from the current topology (the current topology is excluded with a no-good cut, as PLAN §4 proposed): a moving target that may stay put is not reconfiguring. Each found candidate is excluded before the next solve | `candidates.generate` |
| I15 | "Configurations that violate any hard safety constraint are discarded" (§4.11) | The security filter runs only on candidates that pass the operational filter (it is the costly step); a candidate's T(G') is left empty in `candidates.csv` when it failed first | `experiments/defender_epoch.py` |
| I16 | "we construct the attack plan A_i associated with G_i" (§4.9, Eq. 24) | **Since D35, A_i is the benign-aware oracle's plan on G_i.** A_i is learned on G_i by the same attacker that fills the history (D7, D26), with the epoch's measurement seed | `experiments/defender_epoch.py`, `security.pairwise_transferability` |
| I17 | Utilization in the MILP (Eq. 16) | The MILP also minimizes its own max utilization (weight 1, next to change weights of about 2, as the existing open Doppler does), so among equally cheap changes it prefers the less loaded one. Its utilization is under multicommodity routing; the operational filter re-checks with the network's routing | `candidates.py` |


## Interpretations made in Phase 4 (provisional, accepted for v0)

| # | Paper text | Interpretation | Where |
|---|---|---|---|
| I18 | "These plans can be obtained by applying the reconnaissance-to-attack procedure from Section 3 to each network state" (§4.8) | **No longer holds since D35 (2026-12-16): the history holds the oracle's plans, while the traceroute attacker attacks.** The defender's history holds exactly the plans the simulated attacker learns (same mechanism, settings, and seeds): the defender's model of the attacker is correct. A mismatch (the attacker uses another mechanism than the defender assumes) is a later experiment axis | `controller.run` |
| I19 | τ of the attack running in epoch t | τ(A_{t-L}, G_t) uses the attacker's own plan learned on G_t in epoch t as the fresh plan (Eq. 1); with L = 0 it is 1 by construction | `controller.run` |
| I20 | Transition states (§4.13) | The network is measured after each step of D31's order (not after each single action), with benign traffic only and the network's routing. Actions are numbered, not timed: real durations are a gap (docs/gaps.md) | `transition.evaluate_transition` |
| I21 | Seeds over many epochs | The MILP weights of epoch t use `candidates.seed + t`; the attacker measures with seed t and re-measures candidates with t + 1; one generator, seeded once, drives every selection | `controller.run` |

## Open issues found in Phase 2

- **O1. The oracle is not an upper bound on damage.** The paper calls the
  oracle "an upper bound on the value of topology reconnaissance" (§3.2) and
  ranks links by the attack traffic it can concentrate on them. It does not
  know benign traffic, so on most networks every link can absorb the whole
  budget and the choice comes down to tie-breaks (I3). Measured attackers
  often pick a link with more benign traffic and cause more benign loss:
  η reached 10.7 on ANS in the Phase 2 smoke run. Values are stored
  unclipped. Options: (a) keep the paper's oracle and report η > 1 as a
  finding; (b) give the oracle benign-traffic knowledge (rank by expected
  benign loss), which makes it a true upper bound but departs from §3.2's
  wording; (c) keep both, using (b) as the denominator of η and τ. This
  affects τ in Phases 3–4 as well, so it needs a decision before Phase 3.
  **Resolved 2026-11-03: option (b), decision D15.**

## Open issues found in Phase 3

Found in the first full epoch (run `defender_epoch/phase3-check-2026-11-03`,
five networks). Each needs a decision before Phase 4; see `CHANGES.md` for
the numbers.

- **O2. With no spare transponders, the first epoch's candidates only remove
  links.** Under D18 every transponder is in use at G_0, so adding a link
  requires dropping one at both of its endpoints, while removing one link is
  a single change; both change-minimizing objectives (D22) return only
  removals in epoch 1 (ANS: 50 of 50). Transponder counts stay at the
  original degree, so a removal frees one transponder at each endpoint, and
  later epochs can add links there (user's observation, 2026-11-03).
  Checked with a second epoch from the selected topology: ANS's pool then
  has 1 addition and 7 swaps (drop one, add one) among 50, sprint's 3 swaps;
  of those passing the operational filter, ANS has 1 removal and 1 addition
  (which can only re-add the removed link, since only its endpoints have free
  transponders), sprint 5 removals. So additions do appear, but they are
  confined to PoPs freed earlier and the cheapest moves remain removals; on
  networks where epoch 1 has no safe candidate (CRL, surfNet) no transponder
  is ever freed. Proposed: measure the link count over many epochs in
  Phase 4 before choosing among (a) keep it, (b) default spare transponders,
  (c) no net loss of links, (d) weight removals more than additions.
  **Decided 2026-11-03 (user): option (a), keep it for now.** Phase 4 records
  the link count per epoch, so the choice can be revisited with data.
  **Revisited 2026-11-03 (user), after O7:** option (c), no net loss of links
  (`CandidateConfig.keep_link_count`, default on), with spare transponders
  compared as a variant.
  **Reverted 2026-11-10 (user): baseline BL1** (option a again, for the
  sparsification study).
- **O3. The security filter does not bind on most networks.** With the
  benign-aware oracle as the reference (D15), the history plan's τ on the
  unchanged topology it was learned on is already below τ_max = 0.5 on
  sprint (0.29), ANS (0.17), and bellCanada (0.45): keeping G_0 would pass.
  Under the paper's oracle it is 1.0 on four of five networks, as Eq. 1
  intends for a plan on its own topology. The absolute threshold mixes two
  things: how good the attacker's plan was on the topology it was learned
  on (its η, a property of the reconnaissance) and how much reconfiguration
  weakened it. Options: (a) keep the absolute τ_max and report it; (b) a
  lower τ_max; (c) a relative threshold that measures only the weakening,
  per history plan, in one of two forms: (c1) τ(A_i, G') / τ(A_i, G_i) <=
  τ_max, the share of the plan's own original effectiveness that survives
  on G' (a static network scores exactly 1, so it is Doppler against the
  static baseline of §4.2 G1), or (c2) τ(A_i, G') / τ(A_i, G_t), the
  improvement over keeping the current topology. Both depart from Eq. 22's
  absolute threshold and need a rule when the denominator is zero; (d)
  revisit D15 for τ only, using the paper's oracle as its denominator.
  **Root cause found 2026-11-03 (under discussion with the user).** Eq. 1
  defines A*_j as "an attack plan constructed with current knowledge of
  topology G_j", and §2 reads τ near 1 as "the old reconnaissance remains
  almost as useful as fresh reconnaissance". The paper does not say A*_j is
  an oracle plan; only η (Eq. 10) uses the oracle. PLAN §4 mapped τ's A* to
  a fresh oracle plan when the plan was written, and the implementation
  followed it, so τ compares a traceroute plan against an oracle (on an
  unchanged topology it equals the attacker's η). New option (e): A*_j is
  built by the same mechanism, with the same measurement settings, from fresh
  measurements of G_j, so a plan on its own topology has τ = 1. D2's zero
  rule would then need revisiting: a fresh measured plan can do no damage
  while the stale one still does.
  **Decided 2026-11-03 (user): option (e), with the revised D2 rule** (both
  plans harmless: τ = 0, immune; only the stale plan harmful: τ = infinity).
  The fresh plan is measured with the next epoch's seed (the attacker
  re-measures after the change). Implemented in `security.py`; τ against both
  oracles is saved as extra columns. Effect on the five-network epoch: τ of
  the operational candidates is 1.0 on CRL and on all five bellCanada
  candidates (each removes a link the stale plan does not need), so the
  filter now rejects them; ANS keeps the candidate at τ = 0.37 and rejects
  the one at 1.0.
- **O4. The stretch limit rejects almost every candidate.** The MILP does not
  model stretch (Eq. 17 is applied by the filter), and removing a link
  between two nearby PoPs sends their traffic on a long detour: with
  S_max = 1.5 in km, 47-50 of 50 candidates fail on every network; CRL and
  surfNet end the epoch with no safe topology. In hops, removing any link
  at least doubles its endpoints' path, so no removal-only candidate can
  pass S_max = 1.5. This follows largely from O2. Options: (a) resolve O2
  first and re-measure; (b) a larger S_max; (c) add a stretch bound to the
  MILP (a path-based constraint, a larger model).
  **Decided 2026-11-03 (user): change only the default S_max, to 3** (the
  ratio form, the every-demand rule, and km lengths stay as in Eq. 17 and
  D19; S_max is swept in experiments). Pass rates at S_max = 3 from the
  50-candidate epoch-1 pools: sprint 11, ANS 12, CRL 6, bellCanada 19,
  surfNet 17 (at 1.5: 3, 2, 1, 5, 0). Also noted for the authors: an
  additive latency allowance, l(P') <= S_max x l(P⁰) + slack, would model
  realistic latency budgets better (see "Possible paper changes").

## Open issues found in Phase 4

From the 10-epoch ANS runs (`controller/phase4-ANS-doppler`, `-static`,
`-churn`; the Doppler run reproduced exactly under another hash seed).

- **O5. Doppler stalls after two changes on ANS.** Epochs 0 and 1 each
  remove one link (25 -> 24 -> 23 links) and cut the stale plan's τ to 0.29
  and 0.16. From epoch 2 on, every operational candidate keeps τ >= 0.97
  against the plan learned on the current topology, so none is safe; the
  network stays put (D29), and from epoch 3 the stale attack has τ = 1.0, the
  same as the static network. Re-running epoch 2's decision with wider
  choices found no safe candidate either (best τ): pool of 150 (0.97),
  liberal set (0.98), expanded set (0.98), 1 spare transponder at every PoP
  (0.93), expanded set plus spares (0.93), and even with no stretch limit
  (0.89). The candidates that remove the attacked link fail the stretch
  limit (6.6-17.8x), and when it is removed anyway the attacker's pairs
  reroute over another bottleneck and keep about 89% of a fresh plan's
  damage. The MILP prefers the fewest changes, so its candidates stay close
  to G_t, and one or two changes do not move the attacked cut. Possible
  directions (not yet discussed): a generation objective that targets the
  attacked links or cut (§4.11 states the problem as minimizing T(G'); the
  generate-then-filter design approximates it), requiring larger changes, a
  higher τ_max, or reporting ANS as near the edge of the deployment envelope
  (§4.15).
  **Decided 2026-11-03 (user): steer candidate generation toward the attacked
  links** (a security-guided MILP objective standing in for Eq. 25's
  minimize T(G')). Its exact form is a new heuristic: built as a selectable
  objective and shown to the user before it becomes the default. The effect
  on the paper's claims is in `docs/code_paper_discrepancies.md`.
  **Result (2026-11-03): built as the `security_guided` objective; it does not
  fix the stall, so it is not the default.** At ANS epoch 2 (weights 2, 4, 8;
  local and expanded sets) no candidate is safe; with the stretch limit
  ignored the best τ is 0.94. The guidance (share of attack traffic moved off
  the target) does not predict τ (correlation -0.06): moving the stale plan's
  traffic also weakens the fresh attacker, so the ratio stays near 1. See O7.
- **O6. The structural-churn baseline never changes.** With the Eq. 18
  objective the MILP finds only 2-3 candidates per 60 s, all large rewirings
  (8 links added, 16 removed), and all fail the stretch limit, so the churn
  run equals the static one. A comparable baseline could instead pick, from
  the same pool Doppler uses, the operational candidate with the least
  overlap with E_t (structure instead of security as the selection rule).
  **Decided 2026-11-03 (user): that fix.** Churn applies Eq. 18 as the
  selection rule over the operationally feasible pool, with no security
  filter; the pool is generated without security guidance, so the baseline
  uses structure only.

- **O7. Reconfiguring makes the network more vulnerable.** Over 10 epochs on
  ANS, the mean benign loss caused by the stale attack is 2.6% on the static
  network, 13.3% under Doppler, and 14.8% under the churn baseline (O6 fix);
  the fresh attacker's damage grows the same way (Doppler: 2.6% on G_0, 6.7% on
  G_1, 16.4% on G_2). Both reconfiguring modes only remove links (25 -> 23 and
  25 -> 19; O2), so each move removes capacity and alternative paths. τ, a
  ratio against a fresh attacker on the same topology, cannot see this: a
  topology can have low τ while every attack on it does more damage. The
  stale plans also become stronger on later topologies (on ANS epoch 2's
  candidates, the worst history plan does 1.4-2x its original damage, median).
  Related: O2 (removal-only moves; deferred to Phase 4 data, which this
  is), G1's wording ("produce substantially less damage") against Eq. 1's
  ratio, and G2.
  **Decided 2026-11-03 (user): both directions.** (1) No net loss of links
  (O2 option c, `CandidateConfig.keep_link_count = True`). (2) A stale-damage
  limit in the security filter: every history plan must do at most the
  damage it did on its own topology, D(A_i, G') <= D(A_i, G_i)
  (`SecurityConfig.max_stale_damage_ratio = 1.0`). An optional vulnerability
  limit (the fresh attacker's damage on G' against its damage on G_0,
  `max_vulnerability_ratio`) is off by default. Spare transponders at the
  start and a recon lag of 2 are compared as variants.
  **Result (ANS, 10 epochs, runs `controller/o7-ANS-*`):** mean benign loss
  from the stale attack: static 2.6%; Doppler before 13.3%; no net loss, no
  spares 11.5% (1 move); with 1 spare transponder at every PoP 6.6% (4 moves,
  25 -> 28 links); with 2 spares at the top 25% PoPs 11.5% (2 moves). Still
  worse than static in every variant: a swap that keeps the link count, or
  even adds links, can create a weaker point that the attacker's *next*
  plan uses (fresh attacker's damage on Doppler's topologies: 3.1% -> 10.7%
  with 1 spare). The stale-damage limit only bounds old plans; the optional
  vulnerability limit bounds the fresh attacker.
  **Follow-up runs (`controller/o7b-ANS-*`):** with 1 spare transponder at
  every PoP and the vulnerability limit at 1.0 (no candidate may let a fresh
  attacker do more damage than on G_0), the stale attack's mean benign loss is
  2.4% (max 2.6%), at or below the static network's 2.6% in every epoch.
  Doppler moves only twice in 10 epochs (epochs 6 and 9; rejections: τ 167,
  vulnerability 153, stale damage 42, passed 5), and after the first move the
  stale plan's damage falls to 1.0% (τ 0.40) for one epoch. Recon lag 2
  (no spares) barely differs from lag 1 (10.8% against 11.5%): it only
  delays when the attacker catches up, and the network stays put either way.
  **Decided 2026-11-03 (user): both are defaults.** The vulnerability limit is
  on at 1.0 (`SecurityConfig.max_vulnerability_ratio = 1.0`; the reference is
  the attacker's damage on the original topology) and every PoP has one
  spare transponder (D18 revised). With the no-net-loss constraint and the
  stale-damage limit, the security filter now has three conditions: τ, stale
  damage, and vulnerability.
  **Reverted 2026-11-10 (user): baseline BL1.** The defaults return to no
  spares, no link floor, and τ only, to study the sparsification itself; the
  O7 settings remain available as options (the git tag `v0` has the
  per-network configs that pinned them).

## Open issues at version zero

- **O8. Under the v0 defaults Doppler rarely finds a safe topology, for
  different reasons on different networks** (found 2026-11-04; runs
  `defender_epoch/v0` and `controller/v0-*`; open, not decided). In the
  first epoch no network has a safe candidate. The operationally feasible
  candidates (14-43 of 50) are rejected as follows:
  - **CRL and surfNet: τ.** Over 10 epochs no operationally feasible
    candidate has τ <= 0.5 (lowest: CRL 0.70, surfNet 0.93). On CRL the
    stretch limit rejects most candidates (393 of 500, median stretch 7x)
    and the rest add a single link; on surfNet few fail stretch (62 of
    500), but the feasible changes still leave the attacked traffic where it
    was. Either way, small changes do not move the attack.
  - **sprint, ANS, bellCanada: vulnerability.** Candidates with τ <= 0.5
    exist (first epoch: sprint 19, ANS 9, bellCanada 2), but a fresh
    attacker would do more damage on them than on G_0, so the vulnerability
    limit (A6) rejects them. Under Eq. 22 alone they would be safe. Over 10
    epochs, every such candidate on bellCanada (28) and most on sprint (47
    of 63) and ANS (94 of 105) fail the vulnerability limit alone.

  Later epochs: sprint moves in 6 of 10 epochs, ANS in 2, the other three
  never. Directions to try after v0 (none chosen): the Eq. 17 latency
  allowance (see below) or a larger S_max on the larger networks; a
  vulnerability tolerance above 1.0 (for example 1.1); objectives that
  force larger changes; the envelope experiment to map where Doppler works.
  Measured under the v0 settings; under baseline BL1 (2026-11-10) the
  vulnerability limit is off, so the second cause does not apply.

## Possible paper changes (for the authors)

Places where the experiment suggests the draft's text could change. None is
implemented unless a decision above says so.

- **Eq. 17, path stretch as a pure ratio** (from O4, 2026-11-03). A ratio
  punishes short links hardest: removing a 50 km link whose traffic then
  takes a 600 km detour is a 12x stretch, although 600 km adds only about
  3 ms. Operators usually state latency budgets as an allowance on top of
  the original path: l(P') <= S_max x l(P⁰) + slack (for example 5 ms, about
  1,000 km of fiber), or a pure additive slack. This would admit more
  candidates for the same real latency cost. The experiment keeps Eq. 17's
  ratio form (S_max = 3, D5); adding the allowance would be a new
  `OperationalConfig` setting.
- **§3.2, what the oracle knows** (D15, 2026-11-03). The experiment's
  reference oracle for η also knows benign traffic, which §3.2's wording
  ("knows topology and routing") does not cover.

## Proposed (need confirmation)

None open at version zero (2026-11-04).
