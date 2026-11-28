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
