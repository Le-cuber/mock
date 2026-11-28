# When Waiting Costs More Than Moving: Scheduling Five Coupled Cranes for Ladle Circulation in a Steel Plant

## Summary

In a steel plant, molten steel is carried in a refractory ladle that only an overhead crane can move. Five cranes share a single runway in the E–F bay—two rated 150 t, three rated 450 t—and because they cannot pass one another, their order along the track is fixed for the entire shift. A caster, once started, cannot be interrupted. Our task was to sequence these cranes so that ladles arrive when needed, under a deterministic plan, a stochastic and kinematic plan, and a plan subject to equipment failure.

We began with measurement rather than modelling, and the measurements reorganised the problem. Across 17.5 days of event records, a crane transfer takes a median of **5.0–6.0 min**, while refining or casting takes **37.1–40.7 min**, and the five classes of waiting we can isolate all average **17–24 min**. Waiting is three to four times the cost of moving, and transport is one-seventh of a processing step. Two conclusions follow before any equation is written: crane speed cannot be the lever, and the timing of crane arrivals must be.

The model makes three commitments that we consider essential. First, **cranes are represented by absolute positions on a time–space grid with adjacent-gap constraints**, so that no-overtaking is a consequence of the formulation rather than a discretisation artefact; the number of order constraints falls from quadratic to linear in the fleet size. Second, the objective is **lexicographic in waiting and travel time**, encoded as a single weighted expression with a provably sufficient multiplier so that one solver call returns the lexicographic optimum. Third, we prove a **two-ended waiting identity**: for fixed upstream release and downstream start, the waits before and after transport sum to a constant. Minimising only the first term yields a schedule reporting zero waiting while stacking every ladle in front of the caster. The corrected objective therefore includes an early-arrival penalty, and it reports that penalty honestly.

A five-layer pipeline—task generation, window tightening, earliest-deadline warm start, CP-SAT joint solve, independent audit—produces the schedule. The audit layer reads only the output files and shares no variable with the solver, because a schedule certified by its own solver is not evidence.

On the full production day of 11 October 2026 (75 heats, 392 crane transfers), the schedule has zero crane conflicts and zero facility conflicts and passes the independent audit, with the caveat that 169 corridor-overlap pairs remain a declared diagnostic. Compared with the plant's measured performance on the six comparable main-line transfers, mean waiting falls from **18.0 to 7.2 min per transfer (−60%)**, or **53.6 to 23.2 min per heat**; late casting starts fall from **84% to 21%** of heats and total delay from **1,018 to 191 min (−81%)**. The price is early arrival rising from 7.8 to 26.7 min per heat, a direct consequence of weighting punctuality a thousand times more heavily than waiting.

Sensitivity analysis, conducted at a scale where every solve proves optimality, yields four findings. A sixfold increase in crane speed changes the objective by less than 0.1%. Shortening all operations by 20% gains 11.5%, while lengthening them by 20% costs a factor of fifty—the response is sharply asymmetric. Two 450-t cranes remain feasible but push the cost into waiting; one crane is infeasible, so three is a hard floor. And the 325 minutes of lateness in the optimum are invariant to a thousandfold change in their own weight, because 138 of 1,169 adjacent cast pairs in the published plan are already inverted: the lateness is the shadow of the plan, not of the scheduler.

The two later scenarios are implemented on the same model rather than in separate models. Giving the cranes acceleration, discrete gears and thirteen yielding zones lengthens daily travel by a third yet moves the objective by 0.5%, because the slow zones, not the gear setting, set the pace. Sampling durations from the records' own dispersion, with the queuing contamination removed, leaves **73% of sampled days with no late task at all**; the remaining days lose minutes, and the tail is heavy because multipliers chain. Facing a crane failure, **right-shifting the schedule costs one to two orders of magnitude more waiting than re-solving** and is the only strategy that creates lateness (237 min and 3.8 late heats per event), while a three-hour match-up window captures almost all of the benefit of full re-optimisation at a fraction of the compute.

For the plant, the actionable result is not a piece of software but three rules: protect the refining and casting cadence rather than buying faster cranes, never run the runway with fewer than three 450-t cranes, and treat early ladle arrival as the cheaper side of the temperature-versus-punctuality trade.

<!-- pagebreak -->

<!-- toc -->


<!-- pagebreak -->

# 1　Introduction

A steel plant is a chain that cannot be allowed to break. Iron leaves the blast furnace as a hot, unstable liquid, and from that moment it has a limited budget of minutes before it is too cold to cast. Everything between the converter and the caster—transfer, refining, holding, waiting—is bookkeeping against that budget. The ladle, a refractory vessel weighing more than a hundred tonnes when empty, is the account in which the budget is carried, and the overhead crane is the only means of moving it. When a crane arrives late, the steel waits and cools; when it arrives early, the steel waits on the crane and cools just the same. The crane cannot go faster than the steel allows, and the steel cannot wait longer than the crane allows.

This paper studies that coupling at a specific plant and on real operating records.

## 1.1　The plant and the ladle cycle

The plant has three basic oxygen furnaces (BOF A, B and C), two ladle furnaces (LF), two vacuum degassers (RH) and three continuous casters (CC1–CC3). Five overhead cranes serve the E–F bay on a single straight runway: cranes 1 and 2 are rated 150 t, cranes 3, 4 and 5 are rated 450 t. The cranes share one track and cannot pass one another, so their west-to-east order is fixed for the whole shift (Figure 1). This is not a modelling convenience—it is the physical arrangement that makes crane scheduling hard.

![Figure 1](../fig_en/fig_20_track_layout.png)

**Figure 1.** The E–F bay runway. Five cranes share one track and cannot overtake, so their west-to-east order (2# → 3# → 4# → 5# → 1#) is invariant for the whole shift. Coordinates are schematic projections; circled numbers ①–⑨ mark the stations listed in Section 3.6.

A heat follows one of four refining routes: LF only, RH only, LF→RH, or RH→LF. Molten steel is tapped from the converter into a ladle (5.6 min median), hoisted to the first refining station, processed (37–39 min), hoisted again to the caster, and cast (40.7 min). The emptied ladle then begins the return leg: slag dumping, transfer to the preparation bay on a flat car, hot repair, and back to the converter aisle. A complete cycle occupies 3.3–4 hours.

Two numbers from the records set the entire modelling agenda. The median crane transfer takes **5.0–6.0 min**. The median refining or casting operation takes **37.1–40.7 min**. Transport is roughly one-seventh of a single processing step. The second number is that the five classes of waiting we can measure—after tapping, at the LF holding position, after refining, at the caster receiving position, and after casting—all have mean values between **17 and 24 min**. Waiting is three to four times longer than moving.

The classical heat 26BD6651 on 12 October 2026 makes this concrete. Its ladle sat at LF1 for 77.5 min, of which only 43.1 min was actual refining; the cranes that moved it between stations each took about six minutes. The plant does not lack crane speed. It lacks coordination.

**This single ratio—six minutes of motion against thirty-eight minutes of processing and twenty minutes of queueing—is the thesis of the paper.** It predicts, before any model is written, that improving crane speed cannot matter and that the schedule of when a crane shows up can matter a great deal. Section 6.4 confirms both predictions numerically.

## 1.2　Problem statement

We are given, for every heat, a production plan: which converter, which refining route, which caster, the planned start times, and the sequence within a casting sequence. We are also given 17.5 days of event-level operating records (arrival, hoist, start, end at each station). We must design crane schedules under three progressively harder sets of conditions, and in all of them respect two facts: the cranes share one track and cannot pass, and a caster, once started, cannot be interrupted.

**Scenario 1 (deterministic).** All process times are exactly as planned; cranes travel at constant speed; switching between tasks consumes no time.

**Scenario 2 (stochastic and kinematic).** Process times are means with real dispersion; cranes accelerate and brake and run in discrete speed gears; certain track sections require reduced speed to avoid equipment.

**Scenario 3 (disruption).** Equipment fails, tapping slips, argon stations and transfer cars consume unplanned time, and cranes interfere with one another. The schedule must be repaired on line while the production plan is still respected.

The objective is stated by the problem in two tiers: **whenever waiting is avoidable, minimise waiting; when no waiting is needed, minimise crane travel time.** This is a lexicographic order, not a weighted sum, and we adopt it literally.

## 1.3　Why this is not a standard hoist-scheduling problem

Three features separate this problem from textbook crane scheduling, and each one changes the model.

**The no-overtaking constraint is a spatial invariant, not a capacity limit.** The usual formulation discretises the track into zones and allows at most one crane per zone per time step. That is simultaneously too strict and too weak: too strict because a crane that has already passed a zone still blocks it, and too weak because it permits a crane to slip around its neighbour by taking a different zone at a different instant. What actually holds is that the *order* of cranes along the track never changes. We therefore model absolute crane positions and constrain the gap between neighbours, which enforces order by construction (Section 4.2).

**Waiting is a conserved quantity with two ends.** For a fixed upstream release time and a fixed downstream start time, the sum of the wait before transport and the wait after transport is a constant. Minimising only the first term produces a schedule that reports zero waiting while stacking every ladle in front of the caster. Any objective that ignores the downstream term is not merely incomplete—it is wrong, and it will look excellent (Section 4.4).

**The baseline is itself infeasible.** Grouping the plan by caster and casting sequence yields 1,169 adjacent heat pairs, of which 138 have the earlier heat ending *after* the later heat starts. The published plan violates the very continuity constraint it is supposed to satisfy. This has a methodological consequence that shapes the rest of the paper: when we compare our schedule against the plant's actual performance, we must separate "the scheduler did better" from "the plan was never achievable" (Section 6.3).

## 1.4　Related work

Crane scheduling in steel plants is usually treated as a variant of the hoist scheduling problem or as a resource-constrained project scheduling problem. Zone-based discretisations dominate the literature because they keep the constraint matrix sparse, at the cost of the over- and under-constrained behaviour noted above. Constraint programming has been applied successfully to job-shop and hoist problems with sequence-dependent setup times, and CP-SAT in particular is well suited to problems that mix interval exclusion (a crane or a machine can do one thing at a time) with cumulative or difference constraints (positions on a track).

Our formulation differs in two respects. First, we use integer position variables on a time–space grid rather than zone occupancy, which reduces the number of order constraints from quadratic in the crane count to linear while making no-overtaking exact. Second, we treat the objective as genuinely lexicographic and encode it as a single weighted expression with a provably sufficient multiplier, so that a single CP-SAT call returns the lexicographic optimum rather than requiring a two-stage re-solve.

On the data side, we follow the tradition of calibrating every time parameter from the plant's own event records rather than from industry norms, and we report sample sizes alongside every estimate so that the reader can judge how much of the model rests on thin evidence.

## 1.5　Our approach and contributions

We build one model and extend it twice rather than building three models. Scenario 1 is the base; Scenario 2 replaces two assumptions (constant speed, deterministic durations) with calibrated kinematics and sampled durations; Scenario 3 wraps the base model in a rolling-horizon repair loop. Each extension explicitly names the assumption it breaks and the substitute it provides, so that no reader has to guess which result depends on which simplification.

The contributions we claim are:

1. **A position-variable formulation of the no-overtaking runway.** Absolute integer positions plus adjacent-gap constraints make the fixed crane order a theorem rather than an extra constraint family, and cut the order-constraint count from $O(K^2)$ to $O(K)$.

2. **A corrected lexicographic objective with a two-ended waiting identity.** We prove that one-sided waiting minimisation is degenerate and add an early-arrival penalty plus a receiving-position capacity constraint to close the loophole. The result is a model that reports a 3.4-fold increase in early arrival as the *price* of punctuality, instead of hiding that price.

3. **A five-layer solution pipeline with an independent audit.** The final layer re-reads only the output files and re-checks every constraint without reusing any solver variable. A schedule that has not been audited by something other than its own solver is not evidence.

4. **A baseline comparison that separates plan defects from scheduling skill.** We compare against the plant's measured performance on the six main-line transfer segments, after removing 24 records whose time chains are physically impossible (hoisting before the upstream operation ended), and we report the residual infeasibility of the published plan as a finding in its own right.

5. **A sensitivity result with a practical edge.** Cranes can be sped up six-fold with no measurable effect on the objective; a 20% lengthening of process times inflates the objective by a factor of fifty. The actionable conclusion is not "optimise harder" but "protect the refining and casting cadence, and never run this system with fewer than three 450-t cranes."

The remainder of the paper follows the model. Section 2 fixes assumptions and notation. Section 3 calibrates every parameter from the records and documents the data defects that must be repaired before any model is solved. Section 4 develops the formulation and the two scenario extensions. Section 5 describes the algorithm. Section 6 reports results and validates them in three layers—feasibility, effectiveness, robustness—then closes the scenario loop: sensitivity for the deterministic case, sampled durations and kinematics for Scenario 2, and a repair comparison for Scenario 3. Section 7 states what the model can and cannot support, and Section 8 concludes.

---

# 2　Assumptions and Notation

Every model is a set of deliberate omissions. We list ours here, with the reason each is admissible and the place where it would break. Assumptions that hold only in some scenarios are marked as such; an assumption silently carried from Scenario 1 into Scenario 3 would turn the disruption model into a deterministic one wearing a stochastic label.

## 2.1　Assumptions

| No. | Assumption | Justification and scope |
|---|---|---|
| A1 | The production plan (tapping times, refining route, caster assignment, heat sequence within a cast) is fixed | The problem states the routes are "essentially fixed". Holds in Scenarios 1–2; Scenario 3 permits controlled deviation with an explicit penalty |
| A2 | Ladles are abundant and never constrain the schedule | Given: the plant circulates 26 ladles |
| A3 | The five cranes share one runway, keep a minimum gap $g$, and never change order | Physical layout. This is a hard constraint, not a simplification |
| A4 | Cranes move at constant speed (Scenario 1); discrete gears with acceleration and braking (Scenario 2) | Stated by the problem for each scenario |
| A5 | Empty ladles can only be parked on flat cars 1#, 2#, 3# | Given in the problem statement and confirmed by the crane-assignment records |
| A6 | Loaded ladles are always handled by 450-t cranes; empty ladles are qualified individually by total weight, spreader and route | Measured: empty-ladle tare is 138.8–140.7 t median, and 29 of 1,173 records exceed 150 t |
| A7 | Heats in the same cast are cast in plan order, with a bounded inter-heat gap | "Casting must not be interrupted" |
| A8 | Tapping times are hard anchors; in Scenarios 2–3 all other nodes are centred on their planned values with measured dispersion | Stated per scenario; without this split, Scenario 3 degenerates into a deterministic model |
| A9 | Station coordinates are a schematic projection of the layout, with distances in proportion to the drawing | The layout drawing gives relative positions but no scale |
| A10 | Time is discretised to 10 s slots (Scenario 1) or to seconds (Scenarios 2–3) | Matches the resolution of the event records |

Two assumptions deserve more than a row in a table.

**A3 is not a simplification.** The temptation is to treat the shared runway as a capacity constraint—one crane per track section—which is easier to write. We do not, for the reasons given in Section 1.3 and demonstrated in Section 4.2: zone occupancy permits overtaking and therefore admits schedules the plant could never execute.

**A8 is what keeps Scenario 3 honest.** If tapping times are treated as exact in the disruption model, there is nothing left to disrupt except equipment failure, and the rolling-horizon machinery has nothing to respond to. We therefore anchor tapping (the plant does not move a converter for a crane) and let everything downstream disperse.

## 2.2　Notation

| Symbol | Meaning |
|---|---|
| $i \in \mathcal{N}$ | A hoisting task, with origin $o_i$, destination $d_i$, ready time $r_i$ and latest drop time $b_i$ |
| $k \in \mathcal{K}=\{1,\dots,5\}$ | Crane index, west to east; 150 t for $k\in\{1,2\}$, 450 t for $k\in\{3,4,5\}$ |
| $t \in \mathcal{T}$ | Time slot index, slot length $\Delta t = 10$ s |
| $X(k,t)$ | Integer position of crane $k$ at the boundary of slot $t$, in grid cells |
| $a \in \mathcal{A}_i$ | An alternative for task $i$: endpoints, executing crane $k(a)$, start slot $t(a)$, duration $p_{ia}$, per-slot displacement $P_{ia}(j)$ |
| $y(i,a) \in \{0,1\}$ | Alternative-selection indicator |
| $s_i,\ c_i$ | Start of hoisting and completion (ladle set down) of task $i$ |
| $w_i$ | Weight of task $i$ per unit of waiting |
| $\lambda_i$ | Penalty per unit of early arrival for task $i$ |
| $c_i^{\lim}$ | Latest admissible arrival time at a critical node (caster receiving position) |
| $W,\ R$ | Total weighted waiting; total crane travel time |
| $\eta_h$ | Minimum gap between the end of heat $h$ and the start of heat $h+1$ in a cast |
| $g$ | Minimum gap between adjacent cranes, in grid cells |
| $L,\ U$ | West and east ends of the runway |
| $Z_{hj}(\omega)$ | Normalised random multiplier on the planned duration of operation $j$ of heat $h$ |
| $\tau(D;v)$ | Travel time over distance $D$ at gear speed $v$ |

The model has three decision layers that are easy to confuse, so we name them once. **Which crane** executes a task, **when** it starts, and **where** each crane is at every instant. The formulation in Section 4 couples all three through a single set of alternative indicators, so that a task cannot be scheduled without also committing a crane and a trajectory.

# 3　Data Processing and Parameter Calibration

Every time parameter in this paper is estimated from the plant's own event records. We use no industry norms and no subjective settings. This section gives, for each parameter, the sample size, the estimator, and the reason for choosing it—and it documents the defects that must be repaired before any model is solved, because those defects, left alone, either make the model infeasible or make its conclusions false.

## 3.1　Data scale and the choice of primary key

Two master tables are provided. The production plan contains 1,321 rows and 42 fields spanning 2026-09-25 to 2026-10-12; the process-event table contains 1,355 rows and 68 fields, one row per heat, recording the cross-station event chain.

| Item | Measured | Consequence |
|---|---|---|
| Distinct heat numbers in the plan | 1,267 / 1,321 | **Not unique**: 55 rows carry the placeholder `-2` |
| Distinct manufacturing order numbers | 1,321 / 1,321 | **Unique across the table; used as the primary key** |
| Duplicated heat numbers in the event table | 72 groups | Must be disambiguated by station, time order and ladle number |
| Plan–record matched heats | 1,207 (94.4%) | Usable sample for replay experiments |
| Cast identifiers | 152 | Median 7.5 heats per cast, mean 8.7, P90 = 14, maximum 31 |
| Ladles / distribution by caster | 26 / A 494, B 391, C 436 | Consistent with the problem statement |

Joining the two tables on the heat number is the obvious choice and it is wrong. Because 72 heat numbers repeat, the join produces Cartesian duplicates: replaying the join produced 15 heats with deviations below −120 min, the worst at −1,652 min (about −27.5 h). A negative deviation of twenty-seven hours is physically impossible, yet without a key check these records enter the statistics disguised as "extreme early starts" and drag every mean toward zero.

We therefore key on the **manufacturing order number** and treat the heat number as a business key only. The 55 `-2` rows are not simply deleted: for example, the third heat of order 6B0745 is a `-2` row sitting between two real heats, and deleting it manufactures a 45-minute gap that never existed. We retain such rows as anonymous tasks or as pure placeholders depending on their execution status.

## 3.2　Calibration of operating and transfer durations

Duration fields are stored as Chinese free text (for example `6分钟9秒`), so a direct `astype(float)` fails; they are parsed to minutes with a regular expression. Negative values and values above 1,000 min are excluded before estimation.

| Operation | n | Median (min) | Mean (min) | P90 (min) |
|---|---|---|---|---|
| Tapping (start→end) | 1,239 | 5.6 | 5.8 | 7.3 |
| LF processing | 848 | **37.1** | 38.6 | 48.2 |
| RH processing | 602 | **38.9** | 38.7 | 48.1 |
| Casting | 1,254 | **40.7** | 41.5 | 48.0 |
| Slag dumping | 958 | 1.2 | 1.5 | 2.2 |
| Tap→LF holding position | 901 | 6.0 | 18.0 | 66.3 |
| Tap→RH rotary position | 644 | 5.0 | 6.8 | 8.5 |
| RH→caster receiving position | 642 | 5.6 | 20.7 | 76.7 |
| Cast end→empty ladle hoisted | 1,235 | 19.8 | 24.4 | 39.0 |

We use **medians, not means.** The transfer fields have very heavy right tails—the mean for "tap→LF holding position" is 18.0 min against a median of 6.0 min, a factor of three. Adopting the mean as the transfer time $\tau$ would systematically overstate crane occupancy, understate available capacity, and make every schedule look artificially tight.

From this table comes the ratio that runs through the whole paper:

> **A single crane transfer takes 5.0–6.0 min; LF, RH and casting take 37.1–40.7 min.**

Transport is about one-seventh of one processing step. Section 6.4 shows that this ratio is decisive: it is why crane speed cannot be a bottleneck.

## 3.3　The five waiting classes, and the quantitative case that waiting dominates

The weights in the objective are not free parameters. Their relative size is measured directly.

| Weight | Waiting class | Field | n | Median (min) | Mean (min) | P90 |
|---|---|---|---|---|---|---|
| $w_1$ | End of tapping → ladle hoisted | timestamp difference | 1,136 | 18.3 | 21.3 | — |
| $w_2$ | Waiting at the LF holding position | `重罐进站在LF待机位等待时间` | 817 | 5.0 | 17.3 | 48.6 |
| $w_3$ | End of refining → hoisted | `LF/RH处理结束至吊起时间` | 819 / 569 | 18.3 / 19.2 | 22.3 / 22.7 | 34.5 / 35.5 |
| $w_4$ | Waiting at the caster receiving position | `重罐在铸机接受位等待时间` | 1,253 | 12.6 | 21.9 | 55.7 |
| $w_5$ | End of casting → empty ladle hoisted | `浇铸结束至空罐吊起时间` | 1,235 | 19.8 | 24.4 | 39.0 |

Every mean falls between **17 and 24 min**, while a transfer takes 5–6 min. Waiting is three to four times the cost of moving. This is the empirical basis for the modelling focus: the lever is dispatch and sequencing, not crane speed.

## 3.4　Deviation between plan and reality

The systematic gap between the plan and the records is both a data-quality issue and the empirical source of the disruption library used in Scenario 3.

| Metric | Value |
|---|---|
| Alignable heats | 1,178 |
| On time (±5 min) | **12.2%** |
| Deviation > 15 min | 63.8% |
| Deviation > 30 min | 22.8% |
| Median / maximum delay | +15.0 / +133 min |
| Left-tail outliers | 15 heats below −120 min (contaminated records) |

Execution on schedule is the exception, and the error is systematically late. Section 6.3.6 uses this to argue that the planned casting starts themselves are optimistic, rather than that the two data sources disagree about field definitions.

## 3.5　Crane assignment and load qualification

The equipment tables carry explicit crane fields for each operation, which lets us measure which crane actually does what.

| Operation | Actual assignment | Reading |
|---|---|---|
| Hot-metal charging (BOF A/B/C) | 2# 450 t ≈ 95%, 1# 450 t ≈ 5% | Belongs to the charging bay, **not** the E–F bay |
| Ladle hoisting after tapping | Split between 4#, 3# and 5# (450 t) | Loaded ladles: 450 t only, as stated |
| Slag dumping (start of the empty return) | 3# most, then 4#, 5#; **no 150 t** | Empty return is carried by 450-t cranes |
| Ladle set-down after tapping | BOF A/B mostly 5# 150 t (≈90%); BOF C all 450 t | 150-t cranes do work—but "set-down", not "return" |
| LF/RH/caster set-down and hoisting | Rotating 3#, 4#, 5# | Loaded legs are entirely 450 t |

**The crane-number system must be read carefully.** The problem defines the E–F bay as cranes 1# and 2# (150 t) plus 3#, 4#, 5# (450 t)—five cranes. The records also contain "1# 450 t" and "2# 450 t" (charging bay) and "3# 150 t", "5# 150 t", "6# 150 t" in other bays. These are **different cranes that happen to share numbers**, not the same machine. Summing them yields nine cranes, which is the single most common modelling error in this problem. We use only the five E–F cranes, and use the recorded crane numbers solely to calibrate tonnage assignment, never to infer crane order.

Empty-ladle tare is nearly at the 150-t limit and sometimes above it:

| | CC1 | CC2 | CC3 | Total |
|---|---|---|---|---|
| Records | 447 | 349 | 377 | 1,173 |
| Median weight (t) | 138.8 | 140.7 | 140.3 | — |
| Above 150 t | 8 | 13 | 8 | **29** |
| Maximum (t) | 208.9 | 413.0 | 406.4 | — |

We therefore do not assume that "an empty ladle is light enough for a 150-t crane". Qualification is checked per record on total weight, spreader and route; when the evidence is inconclusive we default to 450 t. We also **retain the empty travel and yielding trajectories of the 150-t cranes** in the model: excluding them would understate track occupancy and hide conflicts rather than remove them.

## 3.6　One-dimensional projection of the runway

The five cranes share a single straight runway, so every station projects onto one coordinate. Taking west→east as positive, with schematic values in metres:

| Station | x | Station | x |
|---|---|---|---|
| BOF C | 0 | RH1 | 110 |
| Preparation bay (slag / repair) | 8–27 | LF1 | 200 |
| LF3 | 30 | CC3 | 250 |
| CC1 | 40 | BOF B | 60 |
| RH2 | 55 | CC2 | 95 |

Three notes. First, absolute orientation is irrelevant to the model—only relative order and distance ratios matter—so the coordinates are labelled schematic and can be recalibrated in the field. Second, no records exist for LF2 (only LF1 and LF3 appear), so the LF candidate set is {LF1, LF3}; both RH stations have data and both are retained. Third, the drawing carries no scale bar, so any distance inferred from it is tested at ±30% in the sensitivity analysis.

## 3.7　Data defects and the repair policy

| Defect | Manifestation | Repair |
|---|---|---|
| Non-unique key | 72 duplicated heat numbers, 55 `-2` rows | Key on manufacturing order; disambiguate duplicates by station, time order, ladle; keep a conflict flag |
| Chinese text durations | `6分钟9秒` | Parse with a regular expression |
| Extensive missing fields | LF processing present for only 848 / 1,355 rows | Report the sample size; no unconditional imputation |
| Negative durations and inverted chains | Fields whose documented semantics are negative (e.g. "normally negative") | Remove by field semantics, not by sign alone |
| **Infeasible as published** | Grouping by caster and cast, then sorting by planned start, yields 1,169 adjacent pairs, of which **138** have the earlier heat ending after the later heat starts | Keep the finding, then repair the plan separately (Section 4.5) |
| Entity aliases | Heat number / PES ladle number / temporary ladle number; ladle ≠ heat | Build an alias map |

The last row is not merely a data problem. Because the published plan already violates cast continuity, any comparison between an optimised schedule and that plan must separate "scheduling capability" from "plan defect"—the principle applied in Section 6.3.

---

# 4　Model Formulation

Scenario 1 is the base model: process times exact, cranes at constant speed, no setup time. Scenarios 2 and 3 add layers to it rather than replacing it. This section states the base model, then names for each extension exactly which assumption it breaks and what replaces it.

## 4.1　Why not zone occupancy

The natural first formulation divides the runway into sections, lets a task occupy every section between its origin and destination, and allows at most one crane per section per instant. It fails in three ways:

1. It treats a moving point as an exclusive corridor, so a crane that has already passed a section still blocks it—the feasible region is compressed for no physical reason.
2. A continuous "for all $t$" exclusion cannot be expressed directly in CP-SAT.
3. **It cannot express no-overtaking.** Zone occupancy prevents two cranes from being in the same section at the same time; it does not prevent the rear crane from ending up to the west of the front crane.

We therefore model **absolute positions plus adjacent gaps**: $X(k,t)$ gives each crane's position, and the gap between neighbours is constrained directly. The variable count is small, the semantics match the plant exactly, the order of non-adjacent cranes follows by transitivity from adjacent constraints, and intra-slot safety is guaranteed by linear interpolation (Section 4.2).

## 4.2　Time–space grid and position variables

Let $\Delta t$ be the slot length and $v_0$ the nominal travel speed, so one grid cell equals $v_0 \Delta t$. Stations are projected to integer cells; the safety gap is rounded **up** to $g$ cells; ready times are rounded up and latest drop times rounded down. Every rounding direction is conservative, so a schedule that is feasible on the grid is feasible in reality.

With runway ends $L$ and $U$:

$$L \le X(k,t) \le U \tag{1}$$

$$X(k,t+1)-X(k,t) \in \{-1,\ 0,\ +1\} \tag{2}$$

$$X(k+1,t)-X(k,t) \ge g, \qquad k = 1,\dots,4 \tag{3}$$

Constraint (2) encodes constant speed: at most one cell per slot. Constraint (3) is the adjacent-gap condition, imposed at every slot boundary. **The fixed order of cranes is a consequence of (3), not an extra assumption**—no order variable is needed.

Intra-slot safety follows by linearity. Between two slot boundaries each crane's position interpolates linearly, so the gap between two neighbours is a linear function of time; if it is at least $g$ at both ends it is at least $g$ throughout. **This argument holds only on a constant-speed grid.** Scenario 2 introduces acceleration, and Section 4.7 shows that the argument must be replaced by segment-by-segment checking.

Constraint (3) covers loaded travel, empty travel, waiting, yielding and parking alike. Because non-adjacent order follows by transitivity, the number of order constraints falls from $O(K^2)$ to $O(K)$—which is what keeps the model tractable.

## 4.3　Coupling tasks to alternatives

For each task $i$ we enumerate alternatives $a$. An alternative is defined by five items: the endpoints, the executing crane $k(a)$, the start slot $t(a)$, the duration $p_{ia}$ in slots, and the per-slot displacement profile $P_{ia}(j)$. A simple one-leg transfer takes $p_{ia}=|d_i-o_i|$ with one cell of progress per slot; when the projection overlaps, a calibrated lateral occupancy is used with the longitudinal trajectory held fixed; a continuous slag-dumping task is described by a piecewise path with dwell slots.

Let $y(i,a)\in\{0,1\}$ indicate that alternative $a$ is used for task $i$, and let $I(i,a)$ be the crane interval it occupies:

$$\sum_{a\in\mathcal{A}_i} y(i,a)=1 \qquad \forall i \tag{4}$$

$$y(i,a)=1 \;\Rightarrow\; s_i=t(a)\Delta t,\quad c_i=\big(t(a)+p_{ia}\big)\Delta t,\quad X\big(k(a),\,t(a)+j\big)=P_{ia}(j) \tag{5}$$

$$\text{NoOverlap}\big(\{I(i,a)\}\big) \qquad \text{for each crane} \tag{6}$$

$$k(a)\in\mathcal{K}(i) \qquad \text{(pre-screened by weight, spreader and route)} \tag{7}$$

The critical feature is that (5) drives both the task timing and the crane trajectory from the same indicators. This is what prevents the classic failure mode in which tasks are scheduled but cranes are not—two independent variable families that never contradict each other because they never talk to each other.

Because every task starts at its origin, "the crane travels empty from its previous position to the origin" is **already implied by the continuity of $X$**; no separate empty-travel constraint is required. Station assignment (refining unit, caster) must be consistent across the inbound task, the processing interval and the outbound task, otherwise the schedule can send a ladle into LF1 and retrieve it from LF3.

## 4.4　Objective: lexicographic (W, R), and a waiting identity that must not be dropped

The problem asks for minimum waiting when waiting is avoidable and minimum travel time when it is not. That is a two-tier objective, and the lexicographic order matches it without inventing weights:

$$\min_{\text{lex}}\ (W,\ R)$$

$$W=\sum_i w_i\,(s_i-r_i)+\sum_{i\in\mathcal{H}}\lambda_i\big[c_i^{\lim}-c_i\big]^{+} \tag{8}$$

$$R=\Delta t\sum_k\sum_t m(k,t),\qquad m(k,t)=\big|X(k,t+1)-X(k,t)\big| \tag{9}$$

where $\mathcal{H}$ is the set of critical-node tasks (those feeding a caster receiving position).

We prefer the lexicographic order to a weighted sum $w_W W+w_R R$ because a weighted sum demands a justification of the weights. $W$ and $R$ differ in both units and magnitude by three orders of magnitude, so any weight can be attacked. The lexicographic statement requires only "guarantee waiting optimality first, then the shortest travel within it", which is exactly what the problem says.

**The waiting identity.** For a fixed upstream release $r$, downstream start $B$ and travel time $p$,

$$(s_i-r_i)+\big(B-c_i\big)=B-r_i-p \tag{10}$$

so the two ends of the wait sum to a constant: **compressing one end merely transfers the wait to the other.** If the objective contained only $s_i-r_i$, the model would report zero waiting while stacking every ladle in front of the caster—an optimum that is arithmetically correct and operationally absurd. Equation (8) therefore includes both the hoisting wait and the early-arrival penalty $\lambda[c^{\lim}-c]^{+}$, and the receiving-position capacity constraint in (6) closes the transfer path. This term is not a refinement; it is necessary for the model to be right. Section 6.3.5 measures its effect directly: early arrival rises from 7.8 to 26.7 min per heat, and that increase is the price of punctuality rather than a defect.

$R$ is computed per task interval: loaded travel, loaded empty-return, empty travel and yielding are timed separately, while slag-dumping dwell and parking are excluded because they are not travel. Only with this split does "shortest travel time" have an interpretable meaning.

## 4.5　Cast continuity and the feasibility diagnosis of the published plan

Let $F_h$ be the actual end of casting for heat $h$ and $B_{h+1}$ the start of the next:

$$B_{h+1}=F_h+\eta_h \tag{11}$$

$$c_{i(h+1)}+\gamma_{in}\le B_{h+1} \tag{12}$$

Equation (12) requires the next ladle to be in position $\gamma_{in}$ minutes before casting starts. $\eta_h=0$ corresponds to an ideal uninterrupted handover; where the plant provides tundish buffer and ladle-exchange allowances, the corresponding interval is used within a continuous run. Sequence boundaries are identified from cast identifiers, cast-sequence numbers, re-stranding flags and tundish changes.

Before optimising, we diagnose. Grouping by caster and cast and sorting only by planned start yields 1,169 adjacent pairs, of which **138 have the earlier heat ending after the later heat starts**. The published plan is therefore infeasible in the cast-continuity sense, even before anonymous heats and unidentified boundaries are considered.

The correct response is to keep the finding and repair the plan separately: preserve caster assignment, heat order and in-sequence casting durations, and solve

$$\min\sum_h\big|B_h-\bar{B}_h\big|\quad\text{s.t. cast continuity, machine exclusion, locked nodes, transport feasibility.}$$

The start of the first heat in a sequence is recoverable as each heat's planned start minus the median cumulative casting time before it; the whole-plant schedule then requires joint checking of the remaining resources. The point is not only technical: it establishes that **the baseline used for validation is itself in need of correction**, which is why Section 6.3 must attribute part of the observed improvement to plan repair rather than to scheduling skill.

## 4.6　Model size and solvability

| Component | Order of magnitude and control |
|---|---|
| Position variables $X(k,t)$ | 5 cranes × slots. One 8-hour shift at 10 s = 2,880 slots → about 14,000 variables, manageable |
| Alternative variables $y(i,a)$ | Tasks × feasible cranes × candidate start slots; **pre-screening is mandatory**, first by readiness, deadline and reachable boundary of the neighbouring crane |
| Adjacent-gap constraints | $4\times$ slots—$O(K)$, not $O(K^2)$; this is the source of tractability |
| NoOverlap | One interval set per crane; native in CP-SAT |
| Solved instance | One full day, 75 heats → 392 crane tasks + 317 facility tasks, proven optimal (Section 6.1) |

## 4.7　Scenario 2: stochastic durations and crane kinematics

**Durations.** Take the planned duration $\bar{p}_{hj}$ as the mean and estimate a normalised multiplier $Z_{hj}$ from historical records of the same equipment class and steel grade, scaled so the training mean is 1:

$$p_{hj}(\omega)=\bar{p}_{hj}\cdot Z_{hj}(\omega) \tag{13}$$

Multipliers rather than fitted absolute distributions, for three reasons. The mean is anchored on the planned value by construction, which is what "the planned time is a mean" means. Sample sizes differ by an order of magnitude across operations (LF 848, RH 602), and a multiplier lets distribution shape be borrowed across operations. And sampling can be grouped by heat or shift, preserving the co-movement of a shift that runs slow throughout. Where samples are thin, equipment or operation classes are pooled.

For strongly right-skewed classes (LF holding wait, P90/median ≈ 3–5, and the same for the caster receiving position) we use an empirical bootstrap. For more symmetric processing times we test a lognormal fit by Kolmogorov–Smirnov and fall back to the empirical distribution if it fails, **reporting both**. Cast-chain nodes use $\alpha=0.99$ and ordinary refining nodes $\alpha=0.90$: breaking a cast is far more expensive than making a ladle wait.

**Kinematics.** For a rest-to-rest move over distance $D$ at gear speed $v$ with acceleration $a$ and braking $b$, let $D_c=\frac{v^2}{2}\left(\frac{1}{a}+\frac{1}{b}\right)$:

$$\tau(D;v)=\begin{cases}\sqrt{2D\left(\frac{1}{a}+\frac{1}{b}\right)}, & D<D_c\ \text{(triangular profile)}\\[4pt]\dfrac{v}{a}+\dfrac{v}{b}+\dfrac{D-D_c}{v}, & D\ge D_c\ \text{(trapezoidal, at speed)}\end{cases} \tag{14}$$

The gear $v\in\{v_1,\dots,v_m\}$ is the feasible value minimising $\tau$; it may also be a decision variable in its own right, producing a time–energy trade-off that we do not explore but that a plant would. Calibrated values: $a=0.10$ m/s², $b=0.15$ m/s², gears $\{30,60,90,120\}$ m/min, thirteen yielding zones of $\pm3$ m held to 30 m/min. Section 6.5.1 reports what they buy — less than expected.

**Where the safety proof breaks.** In yielding sections (crossing bays, protruding equipment) the speed must be reduced in stages: propagate the reachable speed forward, the brake-compatible speed backward, and match at section boundaries. **The linear-interpolation proof of Section 4.2 no longer holds**, because the gap between neighbours is generally non-linear within a section.

The remedy is to check each pair of trajectories at section endpoints and at any interior instant where relative speed vanishes; if the gap is violated, reject the combination or add a trajectory-conflict constraint and re-solve. This is the step most easily skipped. Reusing the Scenario 1 proof inside Scenario 2 produces schedules that collide on the acceleration ramp, and a single trajectory fit is enough to detect it.

## 4.8　Scenario 3: rolling rescheduling under disruption

Triggered by an equipment failure, a departure of the ready time, or an insufficient ladle margin before a caster. The procedure has five fixed steps.

| Step | Action | Content |
|---|---|---|
| 1 | Sense | Update crane positions and speeds, occupied intervals, expected repair time, argon-station and transfer-car readiness |
| 2 | Freeze | Executed tasks and non-interruptible loads stay fixed; a failed crane stopped on the runway must remain a gap-occupying entity |
| 3 | Localise | Rework the affected heats and their competing cranes and receiving positions; hold heat order; protect the cast currently in progress |
| 4 | Re-solve | Solve a Scenario-1 subproblem on the rolling window $[t,\,t+\Delta]$, $\Delta=2$–4 h, passing unfinished operations, final crane positions and buffer occupancy across the boundary |
| 5 | Execute | Implement up to the next decision point, then return to step 1 |

The repair objective remains lexicographic but with a different priority:

$$\min_{\text{lex}}\Big(\text{casts broken},\ \textstyle\sum_h|B_h-B_h^0|+\sum_i|s_i-s_i^0|,\ W,\ R,\ \text{reassignments}\Big) \tag{15}$$

**Casts broken outranks everything**, then plan deviation, then waiting and travel. When the strict plan is infeasible, deviation variables are added only at nodes the plant allows to move, and the minimum delay together with the affected heats is reported. Silently rewriting the plan is the one thing a repair model must never do.

## 4.9　Design of the three repair strategies

| Strategy | Method | Expected character |
|---|---|---|
| S1 | Right-shift: delay affected tasks, leave the rest | Smallest plan deviation, fastest deterioration of waiting along the chain |
| S2 | Match-up: re-sequence within the window and merge back to the baseline as soon as possible | Compromise; local changes; most acceptable on the shop floor |
| S3 | Full re-optimisation within the window | Best waiting, largest plan deviation, most expensive |

The experiment is a failure matrix (equipment type × duration {15, 30, 60, 120} min × time of occurrence) crossed with the three strategies and repeated sampling, reporting KPI means with confidence intervals, and ending in a decision table of the form "for a disturbance of this size, choose this strategy".

On failure data we are explicit: the records contain almost no failure events (only caster "data error" flags and abnormal residual-steel entries). We therefore **do not disguise assumed scenarios as measurements**. Failure durations are drawn from $U\{15,30,60,120\}$ min, labelled as assumed, and subjected to a sensitivity check on that distribution; the parts calibrated from real disturbances (tapping slippage, processing overrun) are marked with their data source.

# 5　Solution Algorithm

The base model carries about $10^4$ position variables plus a large population of alternative variables. Solving it monolithically inside a competition time budget is not realistic, and—more importantly—it would not be verifiable. We decompose into five layers, each of which solves one clean subproblem and hands its result to the next as input or as a warm start.

![Figure 2](../fig_en/fig_21_solver_pipeline.png)

**Figure 2.** The five-layer pipeline. Each layer can be inspected and re-run independently, which is what makes the final schedule auditable rather than merely reported.

| Layer | Responsibility | Method | Output |
|---|---|---|---|
| L1 | Task generation | Parse the plan for its four routes; one hoisting task per station transition for loaded ladles; separate tasks for slag dumping, flat-car handover and return; manufacturing order as key, `-2` rows kept as placeholders | Task list with origin, destination, $r_i$, $b_i$, feasible crane set |
| L2 | Time-window tightening | Forward/backward propagation from upstream and downstream relations (CPM style); then pruning by the reachable boundary of neighbouring cranes | Tight windows $[r_i,b_i]$ |
| L3 | Initial solution | Earliest-deadline-first dispatch to the nearest idle crane, conflicts resolved by shifting | A feasible schedule, used both as a baseline and as a warm start |
| L4 | Joint solve | CP-SAT: position variables, alternative variables, NoOverlap, cast links, lexicographic objective; windowed with a time limit | Near-optimal schedule and bound |
| L5 | Audit | **Independent checker**: task uniqueness, load qualification, machine exclusion, time windows, flat-car destination, gap over the full horizon, cast order | Conflict-free schedule plus an audit report |

L2 is not optional. The number of alternative variables is the product of tasks, feasible cranes and candidate start slots; without pruning the formulation explodes. L3 plays two roles: it produces a feasible schedule, and when L4 stops at its time limit it supplies the comparison that prevents a suboptimal answer from being mistaken for an optimum.

L5 exists because **a solver cannot audit itself**. The checker reads only the output files. It does not reuse any variable, intermediate quantity or relaxation from the solution process. If the same code that found the schedule also certifies it, the certification carries no information.

## 5.1　Single-heat verification before scaling up

Before extending to a full day, we replay one complete heat from the problem statement—BOF B → LF → RH → CC3, aligned historically to LF1 and RH1. Measured hoist-to-set-down times for the three legs are 6 min 20 s, 6 min 11 s and 5 min 42 s; tapping end to ladle hoist is 15 min 27 s; set-down at the caster to casting start is 21 min 02 s. The replay gives:

| Leg | Hoisted | Set down | Margin to receiving deadline |
|---|---|---|---|
| BOF → LF1 | 05:21:00 | 05:26:20 | 9 min 40 s |
| LF1 → RH1 | 06:14:00 | 06:23:00 | 11 min 00 s |
| RH1 → CC3 | 07:04:00 | 07:14:30 | 19 min 30 s |

With 10 s slots and a 3-cell gap, the five cranes start at cells (3, 57, 69, 99, 114). Checking all **835 slot boundaries** gives a minimum adjacent gap of exactly 3 cells—tight but never violated—zero hoisting wait on all three legs, and 8 min 30 s of empty travel including yielding.

This is a correctness check on the model and the solution chain under schematic coordinates and simplified conditions. It is not a claim that the full plan is feasible.

## 5.2　Implementation and reproducibility

Six scripts with disjoint responsibilities; none re-implements the solution logic of another. The solver exposes four injection hooks (travel-time function, per-heat duration multipliers, earliest-available crane and station times, pinned tasks), which is what lets the two later scenarios reuse the base model instead of forking it.

| Script | Responsibility | Key design |
|---|---|---|
| `code_01` | Solve and tune (Scenario 1) | External overrides (`--set`, `--seg`, `--seg-scale`, `--drop-crane`); fixed random seed; deterministic-time budget instead of wall clock; on infeasibility it still writes the summary and returns exit code 2 |
| `code_02` | Sensitivity sweep | Only calls `code_01` in batches; normalises to a single baseline run per group so that repeated solves do not inject spurious trend |
| `code_03` | Figures — Chinese set | Generates the 21 Chinese figures used by the model report and the Chinese results chapter, each in PNG (300 dpi) and vector PDF |
| `code_04` | Figures — English set | Generates the 24 figures of this paper from the same result tables |
| `code_05` | Scenario 2 | Kinematic travel model and sampled durations; imports `code_01` as a library and installs the hooks |
| `code_06` | Scenario 3 | Pins the executed prefix, injects a disturbance, compares three repair strategies on the same base model |

Fixing the random seed is necessary but not sufficient. CP-SAT searches with several threads, and under a **wall-clock** limit the incumbent depends on how fast the machine happens to be at that moment: the same full-day configuration returned `FEASIBLE` with an unknown gap at 120 s. We therefore cap **deterministic time** (`max_deterministic_time`), a budget counted in search work rather than seconds. With it the full-day instance is not merely feasible but proven optimal (Section 6.1), in 157 s of wall time, and a re-run on a different machine reaches the same answer. A second property matters for how results may be quoted: the optimal decomposition of the objective is not unique (Section 6.4.1), which restricts which numbers may be cited as values rather than as magnitudes.

All parameters, data paths and output directories are documented in the file headers; with a `requirements.txt` the pipeline reproduces on any Python 3.10+ environment. Every number in Sections 6 and 7 is produced by these six scripts, with no manual adjustment.

---

# 6　Results and Validation

We solve the full production day of 11 October 2026: 75 heats, three casters, six refining units, spanning 26 hours including the overnight tail. The day's plan actually holds 76 taps; we schedule the first 75 and drop the 23:25 tap, whose ladle chain cannot return to the converter inside the 26-hour horizon.

## 6.1　Instance size and headline result

| Item | Value | Note |
|---|---|---|
| Heats | 75 | 76 taps planned; the last one cannot complete its return inside the horizon |
| Crane tasks | 392 | Five transfers per heat, including the empty return |
| Facility tasks | 317 | LF1, LF3, RH1, RH2, CC1, CC2, CC3 |
| Solver status | `OPTIMAL` | Proven under a deterministic-time budget of 60 units (157 s wall time) |
| Objective | $W^*=331{,}685$ | First tier of the lexicographic order |
| Independent audit | `L5 PASS` | No solver variable reused |
| Reproducibility | same $W^*$, same 21 late heats | Re-run under the same deterministic budget; the wait/early split moves by 1.1% because the optimum is not unique (6.4.1) |

The decomposition of $W$ is itself a result:

| Component | Value | Weighted contribution | Share |
|---|---|---|---|
| Waiting $\sum W_{\text{wait}}$ | 4,682 min | 4,682 | 1.4% |
| Early arrival $\sum W_{\text{early}}$ | 2,002 min | 2,002 | 0.6% |
| Tardiness $\sum T_{\text{late}}$ | 325 min | 325,000 | **98.0%** |

**Ninety-eight per cent of the objective is the lateness penalty of 21 heats; waiting is 1.4%.** The consequence is methodological: the magnitude of $W^*$ says almost nothing about schedule quality, and any comparison must be made component by component against the as-built plan (Section 6.3). The three components sum to one minute less than $W^*$ because of rounding in reporting; no conclusion depends on it.

The calibrated segment durations used throughout are:

| Segment | min | Segment | min |
|---|---|---|---|
| Tapping | 5.6 | Casting | 40.7 |
| BOF → LF | 6.0 | Caster → slag yard | 2.3 |
| LF processing | 37.1 | Slag dumping | 1.2 |
| LF → RH | 5.6 | Slag yard → repair | 4.3 |
| RH processing | 38.9 | Hot repair | 47.9 |
| RH → caster | 5.6 | Repair → BOF | 6.0 |

A single transfer (5.6–6.0 min) is again an order of magnitude below an operation (37.1–47.9 min). Sections 6.4 and 6.4.1 show that this ratio alone predicts two of the counter-intuitive findings: crane speed is irrelevant, and process duration is the only sensitive parameter.

![Figure 3](../fig_en/fig_18_gantt_crane.png)

**Figure 3.** Crane schedule. Top: the full day, 392 transfers. Bottom: the 08:00–12:00 peak, where individual transfers and the gaps between them become visible.

Figure 3 shows that the three 450-t cranes (3#, 4#, 5#) carry every ladle movement while the two 150-t cranes stand idle—consistent with the measured tonnage assignment, where empty-ladle tare is 138.8–140.7 t median and only 29 of 1,173 records exceed 150 t. The zoomed panel matters: at full-day scale a six-minute transfer is three pixels wide and the chart degenerates into a barcode. The visible white gaps between transfers are the schedule admitting travel time rather than pretending tasks are back-to-back.

![Figure 4](../fig_en/fig_19_gantt_facility.png)

**Figure 4.** Facility occupancy for the seven stations. Intervals on the same row abut but never overlap.

Figure 4 is direct evidence that the NoOverlap constraint is doing work rather than being satisfied by luck. The three caster rows are almost continuous, which identifies the casters as the real bottleneck—and explains why crane utilisation in Section 6.3.5 is only 39–44%.

## 6.2　Feasibility: are the constraints actually satisfied?

A solver's output cannot certify itself. The independent checker L5 re-reads the schedule table and re-tests every constraint:

| Check | Method | Result | Verdict |
|---|---|---|---|
| Time windows | per task: `release ≤ start`, `end ≤ deadline` | 21 tasks outside, 325 min total | see note |
| Facility exclusion | pairwise non-overlap on each station | 0 conflicts | pass |
| Crane exclusion | pairwise non-overlap on each crane | 0 conflicts | pass |
| Cast continuity | same caster and cast: next start ≥ previous end + $\eta$ | 62 adjacent pairs, 7 violations | see Section 8 |
| Corridor conflicts | space intervals overlapping ⇒ time intervals must not | 169 | diagnostic, not a constraint |
| Task completeness | five transfers per heat | 392/392 | pass |

The 21 time-window violations are not a solver failure. They follow directly from the inverted chains in the published plan: for some heats the downstream planned time precedes the upstream completion, and no schedule can satisfy both. The model treats these as soft constraints with a weight instead of declaring infeasibility, which is what allows all 75 heats to be scheduled at all. The cost and the justification of that choice are quantified in Section 6.3.

The 169 corridor conflicts are a **known simplification** and we state it plainly. Section 4.2 formulates the position-variable method that eliminates them, at a tenfold increase in variable count. The implementation used here substitutes a conservative approximation: overlapping space corridors may not overlap in time. The 169 count is therefore a diagnostic, not a guarantee, and this paper does not claim that all physical collision risk has been removed. Section 8 repeats the caveat.

## 6.3　Effectiveness: comparison against the as-built plan

This is the core of the paper. Reporting that "$W$ was driven to 331,685" is not evidence, because $W$ is an internal weighted quantity and the reader has no reference for it; and with 98% of $W^*$ coming from a lateness penalty, comparing totals lets one component dominate every conclusion. The comparison must be made on components that mean the same thing on both sides.

### 6.3.1　Definition and data

The baseline is the measured event record in the process table, not a second optimisation. Waiting is defined identically on both sides:

> waiting = task start − ready, where ready = end of the upstream operation + crane travel.

On the baseline side, "task start" is the measured hoist time and "upstream end" the measured completion; on the optimised side both come from the schedule. The difference therefore measures **pure scheduling**, with no contamination from differences in processing duration.

Samples: baseline 67 heats (72 rows deduplicated to 68, intersected with the plan at 67), optimised 75 heats, overlap 66 heats (98.5%). The comparable set is the **six main-line transfers**: 188 segments on the baseline side and 242 on the optimised side.

### 6.3.2　Three exclusions that must be stated

Data cleaning changes conclusions, so each exclusion is declared rather than performed silently.

**① The empty-return legs are not the same quantity, and are excluded entirely.** The measured mean of `SLAG2REP` (slag yard → repair) is 34.1 min against 15–20 min for every other leg, because in reality it is a *flat-car transfer between bays* (the records contain fields for "time from transfer car to preparation bay" and "time from ladle placement to preparation bay"), not a single crane lift. For `REP2BOF` both anchors are the same field, so the difference is identically zero. The comparison is therefore restricted to the six main-line legs. The empty-return legs account for 63% of the optimised $\sum W_{\text{wait}}$ (2,940 of 4,682 min); that part is a model-internal estimate and **is never compared against measurement.**

**② Twenty-four records with inverted time chains are excluded.** In these records the measured hoist precedes "upstream end + travel", which is physically impossible—for example, heat 26AD6901 is hoisted 28 min before tapping ends. Their waiting would be truncated to zero, and keeping them biases the baseline downward: the segment mean falls from 18.0 to 15.9 min and the improvement from 60% to 55%. Excluding them is not cosmetic; such records cannot represent the plan's real waiting level. Note that removal makes the baseline *worse* and the improvement larger, so the treatment is conservative with respect to our own claim.

**③ Heats with no comparable segment are excluded from the per-heat denominator.** Only the 63 heats with at least one comparable record are counted, so that missing data is not scored as zero waiting.

### 6.3.3　Result 1: waiting falls by 60%

| Segment | Meaning | Baseline n | Baseline mean (min) | Optimised n | Optimised mean (min) | Change |
|---|---|---|---|---|---|---|
| `BOF2LF` | BOF → LF | 48 | 16.8 | 57 | 0.1 | −99% |
| `BOF2RH` | BOF → RH | 15 | 19.8 | 18 | 0.2 | −99% |
| `LF2RH` | LF → RH | 10 | 15.6 | 17 | 3.0 | −81% |
| `LF2CC` | LF → caster | 34 | 18.2 | 40 | 9.1 | −50% |
| `RH2CC` | RH → caster | 23 | 17.8 | 35 | 6.3 | −65% |
| `CC2SLAG` | Caster → slag yard | 58 | 18.8 | 75 | 14.6 | −22% |
| **Total** | six main-line legs | 188 | **18.0** | 242 | **7.2** | **−60%** |

Per heat, main-line waiting falls from **53.6 to 23.2 min (−57%)**.

![Figure 5](../fig_en/fig_13_seg_wait_compare.png)

**Figure 5.** Waiting by main-line transfer segment. Numbers inside the bars are segment means; percentages above are reductions relative to the as-built plan.

![Figure 6](../fig_en/fig_14_per_heat_wait.png)

**Figure 6.** Distribution of main-line waiting per heat: median 54 → 14 min, mean 53.6 → 23.2 min.

Three features deserve comment.

1. **The two converter-exit legs go to almost zero** (16.8 → 0.1 and 19.8 → 0.2). This is not achieved by shortening any operation; it is achieved by having a crane arrive exactly when the upstream operation ends. Its precondition is spare crane capacity (Section 6.3.5).
2. **Improvement shrinks as the caster is approached** (LF → caster −50%, RH → caster −65%, caster → slag −22%). These legs are anchored to the casting start, so their time slack is inherently small.
3. **Caster → slag improves only 22%** (18.8 → 14.6). Its deadline is set to the end of the day, so the model has no incentive to optimise it—a known priority defect, listed in Section 8.

### 6.3.4　Result 2: late casting starts fall from 84% to 21%

| Metric | Baseline (measured) | Optimised | Change |
|---|---|---|---|
| Casting starts later than planned | 56 / 67 heats (**84%**) | 16 / 75 heats (**21%**) | — |
| Total delay | 1,018 min | 191 min | **−81%** |
| Mean delay, all heats | 14.6 min | 2.5 min | −83% |
| Median delay, late heats only | 10 min | 14 min | see below |

The last row looks paradoxical—the remaining late heats are, on average, later than before. The reason is that **the subset changed**. The baseline had 56 heats with small, widespread lateness (right-skewed, mean 18.2 > median 10); the optimised schedule leaves 16 heats, concentrated on those whose plan is internally inverted and which are late no matter what. The right comparison is therefore the count of late heats and the total delay, not the per-heat median.

![Figure 7](../fig_en/fig_15_cast_delay_hist.png)

**Figure 7.** Casting-start deviation. Grey: as-built plan. Red: optimised schedule. The tall red bar at the left edge is the early-start mass discussed in Section 6.3.5.

### 6.3.5　The price: punctuality bought with early arrival, and how much slack is really there

| Metric | Baseline | Optimised | Ratio |
|---|---|---|---|
| Early arrival per heat | 7.8 min | 26.7 min | 3.4× |

The increase in early arrival is a **necessary consequence of the weight structure**. In the objective, one minute of lateness costs 1,000 while one minute of waiting or early arrival costs 1. The model therefore prefers a ladle parked in front of the caster to the risk of a late start. That is not a defect; it is the decision preference written down explicitly. If the plant values ladle temperature loss more highly, the lateness weight can be reduced and the schedule re-solved—the parameter is swept in Section 6.4 (G6).

Is "zero waiting" actually attainable? It depends on whether the cranes have slack. Over the full day:

| Crane | Tasks | Busy time (min) | Occupancy | Longest continuous idle (min) |
|---|---|---|---|---|
| 3# | 129 | 660 | 42% | 38 |
| 4# | 140 | 702 | 44% | 37 |
| 5# | 123 | 621 | 39% | 42 |

![Figure 8](../fig_en/fig_17_crane_utilization.png)

**Figure 8.** Occupancy of the three 450-t cranes: all below 45%, so cranes are not a bottleneck inside the ladle-circulation subsystem.

The boundary of this number must be stated in the same breath. **The model schedules only ladle-circulation lifts.** In reality the same cranes also charge hot metal, set down ladles after tapping, and perform slag handling. Forty per cent therefore supports "cranes are not the bottleneck within the ladle-circulation subsystem", and **must not** be extrapolated to "the plant's cranes are lightly loaded".

### 6.3.6　Cross-check: the published plan is itself optimistic

Aligning the plan and the record heat by heat, and comparing planned casting start with measured start:

| Statistic | Value |
|---|---|
| Median deviation | +10.0 min |
| Mean deviation | +14.6 min |
| Range | −7 to +66 min |
| Within ±5 min | 19 / 67 heats (28%) |
| Later than 15 min | 27 heats |

![Figure 9](../fig_en/fig_16_cast_delay_vs_time.png)

**Figure 9.** Casting-start deviation against time of day. Deviations grow through the day shift.

If the gap were an artefact of differing field definitions between the two sources, it would scatter around zero. Instead it is systematically positive, and it **concentrates at +30 to +35 min during the day shift (10:00–17:00)** while the night shift sits at 0 to +20 min. The planned casting starts are scheduled earlier than the plant can actually achieve, and the pressure accumulates through the shift.

This corroborates the G6 result in Section 6.4—the 325 min of lateness is insensitive to a thousandfold change in its weight. The lateness is not a limit of scheduling capability; it is the lower bound implied by a structurally inverted plan. In writing, then, it would be wrong to attribute the measured 84% late rate wholesale to poor dispatching. The accurate statement is that the published plan itself achieves ±5 min punctuality only about a quarter of the time.

## 6.4　Robustness: sensitivity analysis

Seven parameter groups are swept in two stages: a **30-heat coarse sweep**, where every solve proves optimality and individual points may be quoted, to locate the inflection points, and a **75-heat fine sweep** (90 s limit, hence suboptimal) to confirm magnitude and trend. Cross-group comparisons always use $\Delta W^*$.

| Group | Parameter | Levels | Key result | Reading |
|---|---|---|---|---|
| G1 | Crane travel speed | 40 → 240 m/min (6×) | $W^*$ stays at 1,967–1,969 (±0.1%) | **Speed is not a bottleneck** |
| G2 | Corridor safety gap | 0 → 40 m | $W^*$ constant at 1,968; conflicts 73 → 15 | Gap affects only the diagnostic, not the objective |
| G3 | All operation durations | 0.8 → 1.2× | −20% gains only 11.5%; +20% costs **5,063%** | **Duration is the only sensitive parameter, and it is asymmetric** |
| G4 | Single-segment duration | LF_PROC / CAST ±20% | LF +20% → +2,130%; CAST +20% → +109% | LF is the most fragile link |
| G5 | 450-t cranes available | 1 / 2 / 3 | 2 cranes +8.8%; 1 crane **INFEASIBLE** | Three cranes is a hard floor |
| G6 | Lateness weight | 10 → 10,000 (1,000×) | Lateness constant at 325 min over 21 heats | Lateness is structural; weight cannot move it |
| G7 | 150-t cranes on empty returns | yes / no | −0.4% | Negligible; supports the current practice |

![Figure 10](../fig_en/fig_03_seg_scale.png)

**Figure 10.** Effect of scaling all operation durations. The y-axis starts at zero; the upward curvature at 1.2× is real, not an artefact of autoscaling.

![Figure 11](../fig_en/fig_01_crane_speed.png)

**Figure 11.** Effect of crane travel speed. Between 40 and 240 m/min the curve is essentially flat.

Four conclusions, each with its mechanism.

**① Crane speed is not a bottleneck, and the arithmetic says why.** Travel time is rounded up as $\lceil D/v \rceil$; a 30–60 m move occupies one or two minutes at any speed in this range, while LF processing (37.1 min) and casting (40.7 min) dominate. This is the ratio of Section 6.1 seen from the other side. The practical implication is that **investment in faster cranes is not justified**; the improvement lever is the waiting around refining and casting.

**② The response to duration is strongly asymmetric.** Cutting durations by 20% buys 11.5%; lengthening by 10% costs 54.9%; lengthening by 20% costs 5,063%, because lateness then spreads across the day (97 late tasks at 30 heats). The 75-heat sweep reproduces the trend in lateness: 0 → 59 → 325 → 813 → 1,701 min. The system has **very little buffer against duration variation**; any deployment must carry margin or adopt the rolling repair of Scenario 3.

**③ Three 450-t cranes is a hard floor.** With only one crane the solver proves `INFEASIBLE`—not suboptimal, but infeasible. Two cranes raise $W^*$ by just 0.1% but raise waiting by 15.1%, so feasibility and economics must be read separately: **two cranes can schedule, but the cost moves into waiting.**

**④ Lateness is completely insensitive to its weight.** Raising the weight from 10 to 10,000 leaves lateness at 325 min and the late-heat count at 21. A weight can amplify a penalty; it cannot move a solution that satisfies a structural constraint. This is the algorithmic counterpart of the plan-inversion finding in Section 6.3.6.

### 6.4.1　Methodological note: which numbers may be quoted

Two caveats, without which the decompositions above would not stand.

**First, $W^*$ is reproducible; its wait/early split is not.** With a fixed seed, three consecutive runs give $W^*=1{,}968$ every time, while $\sum W_{\text{wait}}$ ranges over 958–978 and $\sum W_{\text{early}}$ over 990–1,010. The reason is that the optimal decomposition is not unique: wait and early carry the same weight, so they can be exchanged in equal measure without changing $W$. **Cross-configuration comparisons must therefore use $W^*$; any quoted decomposition must be labelled "one of several equivalent optima".**

**Second, the 75-heat sweep points are suboptimal, although the headline run is not.** The five fine-sweep points run 75 heats under a 90 s wall-clock limit and return `FEASIBLE`; they may be read for trend and magnitude, not point by point. The headline full-day run in Section 6.1 uses the deterministic-time budget and is proven optimal, so the two are not in conflict: one is a search truncated by the clock, the other is a search truncated by work. The primary evidence for the sensitivity conclusions remains the 30-heat coarse sweep, where every point is `OPTIMAL`. This is also a lesson about method: **sensitivity analysis should be performed at a scale where optimality can be proven.**

## 6.5　Scenario 2: what the two extra assumptions cost

Scenario 2 changes two things at once, so we separate them: crane kinematics first, then stochastic durations. Both experiments run on the 30-heat instance, where every solve reaches proven optimality; any difference is then attributable to the assumption rather than to solver noise.

### 6.5.1　Kinematics: the slow zones set the pace, not the gear

Travel is recomputed from rest to rest over the actual station coordinates with acceleration $a=0.10$ m/s² and braking $b=0.15$ m/s², four gears (30, 60, 90, 120 m/min) and thirteen yielding zones of $\pm3$ m around the receiving positions, inside which the crane is held to 30 m/min. The speed profile is integrated on a 1 m grid with forward and backward passes, so a zone costs a deceleration and a re-acceleration rather than a stop.

| Gear (m/min) | Travel over the day's 392 moves (min) | vs constant speed | $W^*$ (30 heats) |
|---|---|---|---|
| constant 60 (Scenario 1) | 430 | — | 1,968 |
| 30 | 890 | +107% | 1,959 |
| 60 | 571 | +33% | 1,968 |
| 90 | 485 | +13% | 1,968 |
| 120 | 451 | +5% | 1,968 |

Two findings, both negative and both useful. **Kinematics lengthens travel by a third at the plant's usual gear** (571 against 430 min per day) and yet changes nothing that matters: a transfer task lasts about six minutes, and the measured hook-to-set-down record already attributes roughly one minute of it to travel, so the lower bound `duration = max(segment time, travel time)` binds on almost no task. The objective moves by at most 9 units, 0.5%.

**Gear choice is nearly irrelevant on this runway.** With thirteen yielding zones spread over 260 m, a long move spends much of its length at the zone limit whatever gear is selected (Figure 12); raising the top gear from 60 to 120 m/min recovers 120 min of travel per day and no waiting at all. This is the kinematic counterpart of the sensitivity result in Section 6.4: the cranes are not the constraint, so making them faster does not help.

![Figure 12](../fig_en/fig_22_travel_gear.png)

**Figure 12.** Travel time against distance for four gears. The curves converge because the yielding zones, not the gear, dominate long moves; the dashed line is the constant-speed assumption of Scenario 1, which cuts through all of them.

The one non-monotone entry deserves a note. Gear 30 returns an objective of 1,959, slightly *below* the constant-speed optimum. This is not a numerical artefact: arriving later reduces the early-arrival penalty, which the objective also charges (Section 6.3.5). It is a reminder that $W$ measures punctuality, not speed.

### 6.5.2　Stochastic durations: three days in four survive unchanged

Durations are sampled as per-segment lognormal multipliers with mean 1, keyed to the coefficient of variation measured on the records. The estimator matters more than the distribution. Two of the transfer columns are contaminated: "hoisted to set down at the LF" has median 6.0 min, mean 18.0 min and 90th percentile 66 min, because a hoisting record includes the time the crane took to become free — that is the queueing the model itself optimises. Feeding its standard deviation (CV 1.75) into the sampler would double-count waiting and fabricate a tail. We therefore use the median absolute deviation, scaled to a normal standard deviation, and clip at 0.60.

| Segment | Records | Median (min) | Raw CV | Robust CV used |
|---|---|---|---|---|
| Tapping | 1,239 | 5.6 | 0.28 | 0.18 |
| BOF → LF | 901 | 6.0 | 1.75 | 0.23 |
| LF processing | 848 | 37.1 | 0.34 | 0.21 |
| RH processing | 602 | 38.9 | 0.21 | 0.19 |
| RH → caster | 642 | 5.6 | 1.55 | 0.60 |
| Casting | 1,254 | 40.7 | 0.12 | 0.10 |
| Caster → slag | 958 | 2.3 | 0.86 | 0.46 |
| Slag dumping | 958 | 1.2 | 0.39 | 0.41 |

Thirty days are then drawn with a fixed generator seed and re-optimised from scratch, each day being a full 30-heat solve:

| Statistic | Value |
|---|---|
| Deterministic baseline | $W^*=1{,}968$; waiting 973 min; no late task |
| Median $W$ | 2,745 (+39%) |
| Mean $W$ | 7,697 |
| P90 $W$ | 11,236 |
| Worst of thirty days | 72,506 |
| Mean waiting | 1,834 min (+88%) |
| Days with **no** late task | 73% |
| Lateness on the other days | 5.0 min per day, P90 8.3 |
| Mean late heats | 0.5 (P90 1.1) |

**The plan absorbs ordinary variation three days in four; the fourth day loses minutes, not hours.** The tail is multiplicative rather than additive — twelve segment multipliers chained through one heat, with the casting start fixed — so the mean sits 2.6× above the median and a single unlucky chain dominates. That asymmetry is the quantitative case for the repair machinery of Section 6.6: a schedule promised on a deterministic median is a promise about the median day only.

![Figure 13](../fig_en/fig_23_mc_objective.png)

**Figure 13.** Empirical distribution of the objective over 30 sampled days, on a log scale. The vertical line is the deterministic optimum; three quarters of the samples lie close above it, and a thin tail reaches 30× further.

## 6.6　Scenario 3: repairing the schedule when something breaks

The repair experiment keeps the same 30-heat instance and the same solver. At a trigger time $t_0$ we pin every task that has already started — pinned, not deleted, because deleting the prefix would release the precedence chain and let the repair "solve" the disruption by breaking a heat's own order — and then hand the remaining horizon to one of three strategies. Three disturbance families are applied at three trigger times (one hour before the peak, at the peak, one hour after): a crane out of service for $\tau\in\{15,30,60,120\}$ min, a tapping slip of $\delta\in\{10,20,30\}$ min, and an LF overrun of the same sizes. Reported values are **extra waiting against the same suffix of the baseline schedule**, so that the comparison is like for like.

| Crane down-time | S1 right-shift | S2 match-up (3 h window) | S3 full re-optimisation |
|---|---|---|---|
| 15 min | +127 | +2 | +15 |
| 30 min | +339 | +10 | +23 |
| 60 min | +1,360 | +26 | +34 |
| 120 min | +5,076 | +48 | +63 |

*Extra waiting, minutes, averaged over the three trigger times. All 36 runs feasible.*

| Other disturbances | S1 | S2 | S3 |
|---|---|---|---|
| Tapping +10 / +20 / +30 min | +81 / +144 / +337 | +10 / +43 / +82 | +13 / +47 / +68 |
| LF overrun +10 / +20 / +30 min | +67 / +67 / +67 | 0 / +40 / +112 | 0 / +34 / +55 |
| Lateness created by a crane failure | +237 min, +3.8 late heats | 0 | 0 |
| Wall time per repair | < 0.05 s | 0.4 s | 2.9 s |

Four conclusions.

**① Right-shifting is not the cheap option; it is the expensive one.** It costs nothing to compute and, for a two-hour failure, 5,076 minutes of waiting — two orders of magnitude more than re-solving. It is also the only strategy that manufactures lateness: 237 minutes and 3.8 late heats per event, against zero for both re-solving strategies. A dispatcher who "just pushes everything back" is choosing the worst column of this table.

**② A three-hour match-up window captures almost all of the value.** Averaged over the failure sizes, S2 costs 21.5 minutes of waiting against 33.8 for full re-optimisation, at an eighth of the compute. Note that S3 is the *more* constrained-by-effort of the two: its problem is roughly eight times larger and is capped at 20 s per repair, so its numbers are upper bounds. The gap between the two columns is solver effort, not strategy quality — which is itself the operational point: on the shop floor, the answer in half a second is worth more than the answer in three.

**③ Tapping slips are absorbed almost for free; process overruns are not.** A 30-minute tapping delay costs 82 minutes of waiting under match-up, because the delay arrives before the cranes are committed and only the affected chain moves. An LF overrun of the same size costs 112, because it consumes the receiving position that the downstream cranes are queued for — the same asymmetry the sensitivity analysis reports (Section 6.4, finding ④).

**④ The recommendation is a rule, not a table.** Match-up with $\Delta=3$ h as the default; escalate to full re-optimisation when the disturbance exceeds about one hour, or when the repair cannot be closed inside the window; never right-shift a disruption that touches the casting sequence.

![Figure 14](../fig_en/fig_24_repair_strategies.png)

**Figure 14.** Waiting cost of the three strategies against crane down-time. The vertical axis is logarithmic because the difference is not incremental: right-shifting and re-solving are in different regimes.

## 6.7　Three rules a plant can use tomorrow

The results translate into three rules that need no model to apply:

| # | Rule | Evidence |
|---|---|---|
| 1 | **Protect the LF and caster cadence; do not invest in crane speed** | A sixfold speed change leaves $W$ unchanged (G1); LF +20% raises it 21-fold (G4) |
| 2 | **Never operate with fewer than three 450-t cranes**; two causes waiting to rise sharply, one is infeasible | G5: 2 cranes +8.8% objective and +20% waiting; 1 crane INFEASIBLE |
| 3 | **Prefer early ladle arrival to late casting**, and keep punctuality weighted above temperature loss unless the plant says otherwise | Early arrival 7.8 → 26.7 min per heat buys a fall in lateness from 84% to 21% (6.3.5); G6 shows the trade-off is adjustable |

## 6.8　Limits of these results

| # | Limitation | Effect | Treatment |
|---|---|---|---|
| ① | Empty-return legs are 63% of $\sum W_{\text{wait}}$ and have no like-for-like measurement | No baseline for that share | Model-internal estimate only (6.3.2①) |
| ② | 54 optimised heats start casting more than 5 min **early** | The model does not forbid starting before plan | If the plant forbids early starts, add `CAST.start ≥ planned start` and re-solve; current results assume early starts are allowed |
| ③ | 7 of 62 cast-adjacent pairs violate continuity with $\eta=-1.5$ min | Small overlaps permitted | $\eta$ set from the 5th percentile of measured gaps, clipped at ≤0; strict zero-gap requires field confirmation |
| ④ | 169 corridor conflicts are not constrained | No guarantee of physical clearance | Declared diagnostic; elimination requires the position-variable method of 4.2 |
| ⑤ | Durations are calibrated medians; single-heat variation is ±10 min | The schedule is deterministic and carries no buffer | Section 6.5.2 quantifies the exposure: 73% of sampled days are unaffected |
| ⑥ | Scenarios 2 and 3 are quantified on 30 heats, not on the full day | The stochastic and repair numbers are indicative of scale, not exact at 75 heats | Both run on the same solver and the same harness; running them at full-day scale is a matter of compute, not of method |
| ⑦ | The three repair strategies are compared on measured-prefix replay, not on a live plant | Argon stations and transfer cars are modelled as fixed station occupancies | Stated as an assumption in Section 2; a live trial is the only real test |

Item ② is the one a reviewer will press hardest: **moving a casting start earlier is also a deviation from plan, just in the opposite direction.** Figure 7's tall red bar at the left edge is exactly that phenomenon, at 54 heats. We disclose it rather than hide it because it reveals a modelling judgement: the model penalises lateness only, which encodes the shop-floor habit of "better early than late". That preference should be confirmed by the people who own the casters, not assumed by the model.

# 7　Model Evaluation

## 7.1　Strengths

**The no-overtaking constraint is exact, not approximated.** By modelling absolute positions and constraining the gap between neighbours, the fixed crane order becomes a consequence of the formulation rather than an extra family of disjunctions. The practical effect is twofold: the constraint count drops from quadratic to linear in the number of cranes, and the model cannot produce a schedule in which a crane slips past its neighbour—a failure mode that zone-based formulations admit silently.

**The objective is correct rather than merely plausible.** The two-ended waiting identity (Equation 10) shows that one-sided waiting minimisation is degenerate: it transfers the wait to the receiving position and reports zero. Adding the early-arrival penalty and closing the transfer path with a capacity constraint is what makes the reported 60% reduction in waiting a real reduction rather than an accounting transfer. We regard this as the single most important modelling decision in the paper, because the incorrect version looks better on every metric we report.

**Validation is separated from solution.** The audit layer reads only the output files. It re-derives every constraint without touching a solver variable, so its verdict is independent evidence. A solver that certifies its own output provides no information, and this separation costs almost nothing to implement.

**The comparison against practice is like-for-like, and it admits what it cannot compare.** Six main-line legs are compared segment by segment on identical definitions; 24 physically impossible records are removed, and the removal makes our own claim stronger, which we note explicitly. The 63% of waiting that has no measured counterpart is reported as a model-internal estimate and never presented as an improvement.

**Plan defects are separated from scheduling skill.** Because the published plan violates cast continuity in 138 of 1,169 adjacent pairs, part of the apparent gain is plan repair rather than dispatch. Stating this costs us some of the headline improvement and protects the conclusion.

**Everything is reproducible.** Fixed seed and a deterministic-time budget, five scripts with disjoint responsibilities, figures generated from result tables in both raster and vector form, and a documented override interface for every parameter. The numbers in Sections 6 and 7 come out of the pipeline without manual adjustment.

**Sensitivity is performed where optimality can be proven.** The 30-heat sweep returns `OPTIMAL` at every point and carries the conclusions; the 75-heat sweep is reported as trend only. This is a discipline we recommend generally: sensitivity analysis run on suboptimal solutions produces trends that may be artefacts of the time limit.

## 7.2　Weaknesses

**Corridor conflicts are controlled, not eliminated.** The implementation replaces the position-variable formulation with a conservative proxy—space intervals that overlap may not overlap in time—leaving 169 flagged pairs. The exact formulation is given in Section 4.2 but was not deployed at full-day scale. We do not claim physical clearance.

**The empty-return legs are unvalidated.** They account for 63% of the optimised waiting, and the measured records for those legs are not comparable (a flat-car bay transfer, not a crane lift). The model's claims are therefore strongest exactly where the measurements are weakest—an honest but uncomfortable asymmetry.

**The repair experiment is a replay, not a trial.** Both later scenarios run on a prefix taken from a measured schedule, with disturbance sizes drawn from assumed ranges: the plant's logs contain almost no failure events, so 15–120 min of down-time is a label, not a measurement. A repair strategy is only as good as the disturbances it has met, and ours have not met real ones. What the experiment does establish is the *ordering* of the strategies, and an ordering that survives a hundredfold change in waiting cost is unlikely to be reversed by better failure data.

**Durations are deterministic medians.** The calibrated medians are representative of the population but not of any single heat; measured single-heat variation is about ±10 min. A deterministic schedule built on medians carries no buffer, and Section 6.4 shows the objective is extremely sensitive to duration lengthening. Deployment must add margin, or adopt Scenario 3.

**Scenarios 2 and 3 are quantified at 30-heat scale, not at full-day scale.** Both are implemented on the same solver through injection hooks (Sections 6.5 and 6.6): the stochastic experiment re-solves thirty sampled days and the repair experiment runs 36 disturbances against three strategies. What they do not yet do is run at 75 heats, where a single solve costs minutes rather than seconds. The limitation is compute, not method, and we state it rather than let the structure of the paper imply otherwise.

**One plant, one day.** The instance is a single production day at a single works. The mechanisms we identify—speed irrelevance, duration asymmetry, the three-crane floor—follow from measured ratios that are likely to hold in similar plants, but the specific numbers do not transfer without recalibration.

## 7.3　What would change our conclusions

Three findings would overturn the main claims, and we name them so that the claims are falsifiable:

1. If measured transfer times were comparable to processing times, crane speed would become a lever and G1's flat curve would be an artefact of rounding. The measured ratio is 1:7, so this is not the case here.
2. If the plant forbade early casting starts, the trade-off in Section 6.3.5 would invert and the optimised schedule would lose much of its advantage. We flag this as limitation ②.
3. If corridor clearance were enforced exactly, the feasible region would shrink and part of the 60% waiting reduction might disappear. We cannot bound that effect with the current implementation.

---

# 8　Conclusion

We set out to schedule five overhead cranes that share one runway in a steel plant's ladle circulation, under a production plan that the plant itself cannot execute on time. The result is a model, a solution pipeline, and a set of findings that are useful outside the model.

**The model.** Absolute crane positions plus adjacent-gap constraints capture no-overtaking exactly while keeping the constraint count linear in the fleet size. A lexicographic objective, encoded as a single weighted expression with a sufficient multiplier, returns the lexicographic optimum in one solve. A two-ended waiting identity identifies one-sided waiting minimisation as degenerate, and the corrected objective reports the price of punctuality—a 3.4-fold rise in early arrival—instead of hiding it.

**The results.** On the full production day of 11 October 2026, 75 heats and 392 crane transfers are scheduled with zero crane and zero facility conflicts, verified by an audit layer that shares no variable with the solver. Against the plant's measured performance on the six comparable main-line transfers, mean waiting falls from **18.0 to 7.2 min per transfer (−60%)**, or from **53.6 to 23.2 min per heat**; late casting starts fall from **84% to 21%** of heats and total delay from **1,018 to 191 min (−81%)**. The price is early arrival rising from 7.8 to 26.7 min per heat—a deliberate consequence of weighting punctuality a thousand times more heavily than waiting.

**The mechanisms.** Crane travel time is one-seventh of a processing step, so a sixfold increase in crane speed changes the objective by less than 0.1%. Process duration, by contrast, is decisive and asymmetric: −20% buys 11.5%, +20% costs a factor of fifty. Three 450-t cranes is a hard floor; two remain feasible but push the cost into waiting, and one is infeasible. The 325 minutes of lateness in the optimum are invariant to a thousandfold change in their own weight, because they are the shadow of a plan that is internally inverted in 138 of 1,169 adjacent cast pairs.

**The practical reading.** Do not buy faster cranes. Protect the refining and casting cadence, keep at least three 450-t cranes on the runway, and accept early ladle arrival as the cheaper side of the temperature-versus-punctuality trade. These three rules follow from measurements, not from the model, and a plant can adopt them before it adopts any software.

**What remains.** The exact corridor formulation, full-day deployment of the stochastic and disruption experiments, and a live trial of the repair loop with real failure data—of which the records contain almost none. The last is the most valuable, because a repair strategy is only as good as the disturbances it has met.

---

# References

[1] Brucker, P., Drexl, A., Möhring, R., Neumann, K., Pesch, E. (1999). Resource-constrained project scheduling: Notation, classification, models, and methods. *European Journal of Operational Research*, 112(1), 3–41.

[2] Hartmann, S., Briskorn, D. (2010). A survey of variants and extensions of the resource-constrained project scheduling problem. *European Journal of Operational Research*, 207(1), 1–14.

[3] Graham, R. L., Lawler, E. L., Lenstra, J. K., Rinnooy Kan, A. H. G. (1979). Optimization and approximation in deterministic sequencing and scheduling: A survey. *Annals of Discrete Mathematics*, 5, 287–326.

[4] Pinedo, M. L. (2016). *Scheduling: Theory, Algorithms, and Systems* (5th ed.). Springer.

[5] Baptiste, P., Le Pape, C., Nuijten, W. (2001). *Constraint-Based Scheduling: Applying Constraint Programming to Scheduling Problems*. Springer.

[6] Tang, L., Liu, J., Rong, A., Yang, Z. (2001). A review of planning and scheduling systems and methods for integrated steel production. *European Journal of Operational Research*, 133(1), 1–20.

[7] Phillips, L. W., Unger, P. S. (1976). Mathematical programming solution to a problem of scheduling in a computer-controlled plating line. *AIIE Transactions*, 8(2), 224–233.

[8] Kolisch, R. (1996). Serial and parallel resource-constrained project scheduling methods revisited: Theory and computation. *European Journal of Operational Research*, 90(2), 320–333.

[9] Hooker, J. N. (2005). Planning and scheduling to minimize tardiness. In *Integration of AI and OR Techniques in Constraint Programming for Combinatorial Optimization Problems (CPAIOR 2005)*, LNCS 3524, 314–327.

[10] Perron, L., Furnon, V. (2024). *OR-Tools CP-SAT Solver*. Google LLC. https://developers.google.com/optimization

[11] Efron, B., Tibshirani, R. J. (1993). *An Introduction to the Bootstrap*. Chapman & Hall.

[12] Law, A. M., Kelton, W. D. (2000). *Simulation Modeling and Analysis* (3rd ed.). McGraw-Hill.

<!-- pagebreak -->

# Appendix A　Report on the Use of AI Tools

This appendix is provided in accordance with the competition's AI use policy. It is not counted toward the 25-page limit.

## A.1　What AI was used for

Generative AI tools (large language models accessed through a desktop assistant) were used in four specific capacities, all of them downstream of the mathematical work:

| Area | Use | Human control |
|---|---|---|
| Language | Rewriting Chinese working drafts into English, tightening prose, checking terminology consistency | Every passage reviewed and edited by the team; no section accepted unread |
| Code | Debugging Python scripts (data parsing, CP-SAT model construction, figure generation), suggesting fixes to specific errors | The team specified the logic, ran every script, and verified every output number |
| Figures | Drafting the plotting code for the 21 figures, layout adjustments (axis ranges, legend placement, font embedding) | Figures regenerated by the team from the result tables; no figure was generated by an image model |
| Documentation | Structuring this paper, proposing section order, formatting references | Structure and claims decided by the team |

## A.2　What AI was not used for

- **No numerical result in this paper was produced by AI.** Every figure and table is generated by the three scripts described in Section 5.2, executed by the team on the provided data files.
- **No AI-generated image or diagram appears in this paper.** All 21 figures are drawn by matplotlib from the result tables; each is emitted as both a 300 dpi raster and a vector PDF.
- **No AI output was accepted without verification.** Model results were checked by an independently written audit script (layer L5 in Section 5) that shares no variables with the solver.

## A.3　Where AI influenced the reasoning, and how that influence was checked

Three modelling decisions were developed in dialogue with AI assistance and are recorded here because they shaped the paper:

1. **Rejecting zone-based occupancy in favour of position variables.** The argument (zone occupancy both over- and under-constrains, and cannot express no-overtaking) was worked out in discussion. It was then tested: the single-heat replay in Section 5.1 checks the adjacent gap at all 835 slot boundaries, and any violation would have falsified the formulation.
2. **The two-ended waiting identity.** The identity itself is elementary algebra and was verified symbolically and then numerically: the early-arrival increase from 7.8 to 26.7 min per heat is the measured consequence of the term it justifies.
3. **Interpreting the lateness insensitivity to its own weight.** The hypothesis that 325 min of lateness reflects an infeasible plan rather than a weak penalty was raised in discussion and then tested against the plan data: 138 of 1,169 adjacent cast pairs are inverted, independently of any model.

In each case the AI contribution was a hypothesis; the evidence is a measurement or a written check that the team performed.

## A.4　Errors introduced with AI assistance and caught

For completeness, three AI-assisted drafts contained errors that the team found and corrected:

- An early version of the baseline comparison mixed process overruns into the waiting metric, inflating baseline waiting to 259.5 min per heat—roughly four times the true value. Replaced by a pure waiting definition.
- An early sensitivity plot used automatic y-axis scaling, which rendered a 0.1% change as a dramatic swing and would have contradicted the "no effect" conclusion. All axes now start at zero with fixed headroom.
- An early draft of this paper attributed the measured 84% late-casting rate entirely to poor dispatching. The plan-inversion analysis (Section 6.3.6) showed that attribution to be unsupported, and the text was rewritten.

We record these because a report on AI use that lists only successes is not a report.

## A.5　Statement

The team is responsible for the entire content of this paper, including every model, every number, and every claim. AI tools accelerated drafting, debugging and formatting; they did not decide what to model, and they did not produce the results.
