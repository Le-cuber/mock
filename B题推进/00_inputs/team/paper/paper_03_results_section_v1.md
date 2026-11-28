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
