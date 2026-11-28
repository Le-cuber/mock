# Summary Sheet

## Scheduling Steelmaking Ladles on a Shared Rail

Every heat must reach its caster before its place in the casting sequence, while five cranes sharing the E–F runway retain their order. We use the plant's plans and event logs to connect production readiness, ladle transport and casting. We evaluate a deterministic schedule, examine the effects of variable processing times and crane motion, and compare recovery strategies after disruptions.

**Deterministic scheduling.** We audit the archived 75-heat schedule and find seven simultaneous handoff pairs at the same modeled point and 14 positive gaps within casting campaigns. With rail separation and continuous casting enforced, a 30-heat case meets all 156 transfer windows and all 24 modeled handoffs at a minimum 5 m clearance. In a matched 20-heat comparison, enforcing rail constraints raises total release-to-pickup time from 744 to 1,019 min.

**Variable durations and travel.** A direction-aware model incorporates acceleration, braking, gears and local speed limits. At the 60 m/min gear, total movement time across 392 archived transfers rises from 429.9 to 625.0 min. A fixed-policy replay preserves all eight casting handoffs in only 2 of 256 duration draws. In 228 draws it still meets every broad caster-delivery deadline. The difference identifies a synchronization risk that deadline counts alone miss.

**Disruption repair.** At a simulated 8 min release delay, we freeze started work and all five current crane positions. Gap-first repair cuts the casting interruption from 8 to 3 min relative to a certified global right-shift. When crane 3 is stationary on the rail for 8 min, the same repair logic cuts the interruption from 8 to 4 min. Both repair experiments retain the modeled clearance.

First test casting continuity and physical crane positions, then optimize waiting among schedules that pass. The trajectory results are conditional on schematic station coordinates and a common movement speed limit. Track geometry, stopping clearances, receiving arms and transfer-car positions need field confirmation before operational use.

**Keywords** Shared runway, crane interference, steelmaking, continuous casting, constraint programming, rolling-horizon repair

===
# Contents

@contents

## Symbols and measures

| Symbol | Meaning |
| t, xₖ(t) | Minutes since midnight, and longitudinal position in metres of crane k |
| g, v | Assumed minimum gap between adjacent cranes and common movement speed limit |
| rⱼ, sⱼ, eⱼ, dⱼ | Benchmark release, scheduled pickup, scheduled drop, and benchmark deadline of transfer j |
| aₕ, bₕ | Start and finish of the casting operation for heat h |
| W, R | Weighted wait, early arrival and tardiness objective, and completion time of the last task |
| T | Disruption detection time at which executed and committed work is frozen |

**Heat and ladle.** A heat is one batch of steel. A ladle is the vessel transporting it through the plant. Heat ID identifies matched experimental records, while manufacturing order distinguishes individual planned requests. A casting campaign is an ordered sequence of heats sharing one caster and tundish.

===
# 1. Introduction and approach

At the end of a cast, the next ladle must be in position to keep steel flowing. Releasing it immediately after refining can instead leave hot steel waiting at the caster. Either timing decision also moves a crane whose neighbors share the same runway. The plant therefore needs a production and transport schedule that can be executed by five ordered cranes, including the two 150 t cranes that may be idle when heavy jobs are assigned.

The case has three linked questions [1]. Under exact processing times, constant-speed travel and zero switching time, build a feasible schedule with little waiting. Then substitute variable processing times, acceleration, braking and reduced-speed sections. Finally, update the plan as failures, late tapping and delayed readiness at the argon station or steel car become known.

## 1.1 Related work

Pang et al. [2] integrate equipment plans and crane interference in the steelmaking–casting process. Zhang et al. [3] model spatiotemporal crane constraints, connecting collision prevention directly to task assignment. Their treatment motivates an explicit position certificate here, since two individually valid crane timelines can be incompatible on one track. Bean et al. [4] repair the affected section of a resource schedule so that production can rejoin the original plan. Zheng et al. [5] apply a similar emphasis on material availability and schedule change to dynamic steelmaking. Our three scenarios share one task representation so that the same precedence and casting checks can follow each model extension.

## 1.2 Study design

@flow

**Figure 1.** The workflow keeps the same heat, task and resource records throughout. The historical comparisons, deterministic certificate and policy stress tests carry different levels of evidence.

===
# 2. Plant data and planning assumptions

Steel moves from one of three converters through LF and/or RH refining to one of three casters. The four routes are LF, RH, LF–RH and RH–LF. After casting, slag is dumped, the empty ladle is set down on one of three transfer cars, and it passes through hot repair before returning. The problem assumes enough ladles to complete production. The full model retains a transfer-car resource at the handoff. The present trajectory experiment keeps the benchmark's return task chain and pooled slag and repair nodes.

@process

**Figure 2.** Material flow and fixed lineup of cranes. The track strip encodes order and crane ratings. Spacing in the strip is schematic.

The supplied archives contain 1,321 plan rows, including 55 placeholders, and 1,355 integrated process records over approximately 17.5 days [1, 6]. We preserve the manufacturing order identifier and use heat IDs only for records that can be linked unambiguously. The comparisons use a 75-heat benchmark starting on 11 October 2026, 67 observed casting records and their 66-heat intersection. The smaller optimization instances hold the included heat routes, station assignments and operation durations fixed.

Heat 26BD6651 illustrates how the event data drive the model. On 12 October, tapping ended at 05:10:08 and the ladle was lifted at 05:25:35. It moved from converter B through LF1 and RH1, reached CC3 at 07:47:49 and began casting at 08:08:51. Approximately 6 min of transfer can occur alongside much longer processing or queueing intervals. The gap from an operation's finish to the next pickup and the gap from drop to downstream start are recorded as distinct waits.

| Assumption | Use in the model |
| Runway | West to east, the order is 2, 4, 3, 5, 1. All five occupy the runway, even when idle. |
| Rail coordinates | Use schematic coordinates and rail bounds [−20, 275] m for numerical tests. The clearance is 5 m and the initial positions in rail order are 0, 60, 120, 180, 240 m. |
| Crane eligibility | Route each benchmark lift to an eligible 450 t crane. The 150 t cranes remain in the position model. |
| Casting | Each included consecutive pair from a campaign meets at a common casting boundary. A single point per station represents the crane handoff in the trajectory test. |

===
# 3. Scenario 1 · Deterministic model

## 3.1 Production intervals and waiting

A job is a transfer or a station operation linked to its predecessors. Assign each transfer to exactly one eligible crane, enforce non-overlap on each crane and station, and impose sⱼ ≥ rⱼ. Downstream work cannot start before its predecessor completes. For consecutive heats within the included portion of a casting campaign, set aₕ₊₁ = bₕ. The repair preserves the archived flattened releases, broad due windows and casting sequence. Report deviations from inconsistent plan timestamps separately from scheduled pickup wait.

For a lift between fixed upstream completion u and downstream start c, with duration p, the identity

@equation (s − u) + [c − (s + p)] = c − u − p

shows that an earlier pickup can shift waiting to the receiving side. An operational model should verify buffer occupancy and temperature limits. The first-level objective is W = Σ(sⱼ − rⱼ) + E + 1000 Σ[eⱼ − dⱼ]₊. E is computed from the benchmark's deadline-minus-duration threshold for caster moves. We then minimize R, the last completion time. Both terms use benchmark reference times. Measuring how long a ready ladle waits or sits at the caster requires physical event timestamps.

## 3.2 Exact certificate for fixed motion profiles

On the shared line, require L ≤ xₖ(t) ≤ U and xₖ₊₁(t) − xₖ(t) ≥ g. Each crane moves no faster than v. Transform to yₖ(t) = xₖ(t) − (k−1)g. Then L ≤ y₁(t) ≤ ··· ≤ y₅(t) ≤ U−4g, and each trajectory has the same slope bound. An anchor (k,t,y) prescribes a position at a given time. For every pair of anchors a, b with kₐ ≤ kᵦ, feasibility requires

@equation y(a) − y(b) ≤ v |t(a) − t(b)| .

The inequality follows from ordering and the bound on motion over the time difference. Conversely, yₖ(t) = max{L, maxₐ: ₖₐ≤ₖ [yₐ − v|t − tₐ|]} satisfies the ordering and speed bound, and recovers every in-band anchor. The same-crane case requires both directions of the inequality. With fixed affine lift profiles, add all active profile positions at shared event knots and linearly interpolate. The distance between adjacent trajectories is affine between knots, so its endpoint minima certify the whole interval.

## 3.3 Solving and checking

The inherited CP-SAT build supplies intervals, precedences, assignment choices and a warm start [6]. We forbid incompatible relative start offsets, enforce exact casting handoffs and independently reconstruct all five trajectories. In the fixed-profile variant, each lift follows a straight line over its benchmark occupation interval under a 60 m/min speed bound. As a separate check, a 12-heat trajectory on a one-second grid preserves the scheduled stations and times for 63 lifts, maintains 5 m clearance, and moves at 1 m/s between stops across 28,141 sampled times. Within-task stops and instantaneous switching are allowed in this grid variant.

===
# 4. Scenario 1 · Deterministic results

## 4.1 What the 75-heat benchmark measures

The archive's formal 75-heat solution contains 392 transfers and 317 facility intervals [6]. Its reported objective is 331,685, including 4,631 min from release to pickup, 2,053 min of earliness and 325 min of transport tardiness. The 21 late transport tasks involve nine distinct heats. This solver did not enforce a continuous shared-rail trajectory. It also left 14 positive gaps among 62 successive pairs in the same caster and campaign, with a maximum of 200 min.

@matched

**Figure 3.** Start deviations from the same plan timestamps on the intersection of 66 observed and modeled heats. The historical solver is a relaxation benchmark. Positive deviations count as late.

Observed and modeled starts are late for 55 and 13 of the common heats, respectively. The positive deviation totals are 1,003 and 128 min. Seventeen modeled starts advance at least 30 min, compared with zero observed starts. The modeled median deviation is −23.5 min, versus +10 min observed. Lower lateness accompanies a substantial shift to earlier starts. Separately, six comparable process legs average 18.0 min over 188 observed transfers and 7.0 min over 242 modeled transfers. This comparison uses different transfer cohorts.

## 4.2 Direct evidence of incompatibility

We extracted 784 pickup and drop anchors from the archive. Seven disjoint pairs place two different cranes at the same named station in the same minute. At 06:26, for example, crane 3 drops an empty ladle at the single modeled slag point while crane 4 picks one up there. A positive gap is impossible at one point. The 04:20 pair at CC1 requires separate geometry if two physical arms can be accessed independently. Using the schematic positions and 60 m/min limit, an anchor-only audit finds 236 incompatible pairs, including a matching of 111 disjoint pairs. Each pair requires a change to at least one job under these assumptions.

===
# 5. Scenario 1 · Continuous rail schedules

We solved the same 20-heat instance with and without rail cuts, holding its 103 transfers, 83 facility intervals, production assignments and benchmark windows fixed. Both runs enforce the 16 included campaign handoffs. The rail-constrained solution passes the gap and speed checks at 166 trajectory knots. Equal-objective solutions can redistribute minutes among the objective components.

| Measure | Rail constraints omitted | Rail constraints enforced |
| Weighted objective W | 1,402 | 1,586 |
| Pickup wait from benchmark release | 744 min | 1,019 min |
| Completion of last task | 569 min | 570 min |
| Transfer windows met | 103 of 103 | 103 of 103 |
| Exact casting handoffs | 16 of 16 | 16 of 16 |
| Modeled incompatible trajectory pairs | 74 | 0 |
| Verified minimum adjacent clearance | — | 5 m |

Release-to-pickup time rises by 275 min, with a 1 min increase in final completion. The matched relaxation has both the same continuity requirement and the same transfer windows. This isolates the effect of adding the adopted rail constraints on the included timetable, while holding the routes and durations fixed.

An earlier matched experiment on 12 heats adds 193 min of release-to-pickup time and 4 min to final completion. Its 37 incompatible profile pairs fall to zero. The solver reached its objective bound at 12 and 20 heats. A 30-heat feasible schedule meets all 156 transfer windows and all 24 included campaign handoffs. A limited 75-heat search ended with unknown status.

For the fixed 20-heat timetable, separate trajectory optimization gives a minimum total longitudinal travel of 11,889 m under the same speed and position constraints. This is equivalent to 198.15 crane-minutes at the speed bound. The sum across cranes and the last-job completion time measure different aspects of the schedule.

===
# Scenario 1 continued · Trajectory check

@trajectory

**Figure 4.** Time–position check for the 20-heat window. The first panel reconstructs the simultaneous 04:20 handoff conflict in the archived day. The next two panels show the separate 20-heat optimization and its nearest-neighbor clearance under the adopted geometry. Both 150 t cranes enter the gap check even when they do not lift.

The gap trace reaches the 5 m boundary repeatedly, which makes clearance a binding constraint even when some cranes do not lift. Comparing individual crane timelines or counting resource overlaps would miss this dependence. With unmeasured track geometry, the trajectory is a certificate for the model inputs and a guide to the coordinates that matter most for recalibration.

===
# 6. Scenario 2 · Motion and uncertain times

## 6.1 Direction-aware travel times

Use the selected gear and the local track limit to define node speed caps. For segment length Δx, forward acceleration imposes vᵢ₊₁² ≤ vᵢ² + 2aΔx; the backward pass similarly enforces braking. Integrating the resulting profile includes acceleration, braking and cruise. With 13 modeled ±3 m slow zones, the assumed acceleration is 0.10 m/s², braking is 0.15 m/s² and the local cap is 30 m/min. We calculate each archived route in its actual travel direction, including loaded transfers and empty-ladle carriage.

@motion

**Figure 5.** Left, aggregate route movement time on the same 392 archived tasks. Right, pickup waiting on archived 30-heat duration draws. The routes are evaluated individually and exclude crane deadheading.

The 60 m/min setting needs 625.0 min of movement, compared with 484.3 min without slow zones and 429.9 min in the constant-speed version. In 46 of 392 tasks, the calculated motion alone exceeds the archived job's entire assigned interval. Increasing gear from 60 to 120 m/min recovers 85.0 min of aggregate motion; it does not establish an achievable day schedule. Nonlinear moving profiles need gap checks at breakpoints and any interior extrema of the relative position.

## 6.2 Duration stress test

The archived team experiment draws stage-specific duration multipliers from a mean-one lognormal before clipping. Median absolute deviations from process histories inform the dispersion. Thirty draws on the 30-heat case yield a median W of 2,745 and a 90th percentile of 11,236.2, with 22 zero-tardiness draws. Each sample is solved after all durations are disclosed, and the travel-time and stochastic tests are separate. A policy assessment should sample realized durations while revealing completions only at their event times, then replan using the observed state [6].

===
# Scenario 2 continued · Fixed dispatch

On the 12-heat nominal schedule, we hold crane and machine assignments, resource order and nominal start floors fixed. A job starts once the start floor and the latest observed predecessor completion, including directional deadhead time where needed, permit. We impose rest-to-rest travel floors at gear 60 m/min and use 256 independent draws of the team's lognormal duration multipliers, clipped to [0.55, 2], with sample seed 20261128. The fixed dispatch rule receives no advance information about future durations.

@sync

**Figure 6.** Synchronization versus broad delivery deadlines under the fixed dispatch rule. The 12-heat input passed the deterministic rail check. Retimed paths measure timing risk before any new clearance certification.

At nominal durations the motion replay preserves all eight handoffs. With variable durations, it preserves every handoff on only two draws, though 228 of 256 meet all broad caster-delivery deadlines. The median draw interrupts four handoffs for a total of 26 min. Total gap minutes reach 50 at the 90th percentile. The rates depend on the independent duration assumptions and the fixed rule. They show why a rolling dispatch needs to protect each handoff rather than monitor deadline slack alone.

## 6.3 Holding the first heat

Evaluate a planned hold before the first heat of each included multi-heat segment. The same 256 fresh duration draws apply to each hold setting. Raising the hold from 0 to 10 min reduces the median total interruption from 23.5 to 11 min, while the number of draws meeting all delivery windows falls from 224 to 219.

@buffer

**Figure 7.** Added slack protects some casting handoffs at the cost of more delivery-window misses. The fixed-order replay does not check clearance or the thermal cost of holding a hot ladle.

===
# 7. Scenario 3 · Repair after disruption

## 7.1 Event-triggered rolling schedule

At disruption time T, carry forward the executed operations, five crane positions, running tasks, caster state and occupied buffer slots. Freeze any non-interruptible lift that can safely finish. A failed crane contributes a stationary obstacle until its return to service, and it cannot receive new jobs while unavailable. Replace the affected heat's release with the latest estimate of when tapping, argon work and steel-car delivery are all complete. Treat casting interruptions, if unavoidable, as an explicit service failure requiring escalation.

Replan the jobs that can change within a moving window and preserve the confirmed part of the future schedule when the boundary state is reachable. Extend the window if the next casting boundary or a feasible end position cannot be reached. Compare this procedure with fixed assignments and right-shifting, and with a rebuild of all uncommitted tasks. First assess feasibility, then compare incremental waiting and time needed to recover and complete production.

@disrupt

**Figure 8.** Mean additional pickup wait over paired solved historical cases, compared on identical disruptions within each category. The archived policies omit continuous trajectory certification. The window method has one unsolved tapping-delay case, omitted from the paired averages.

In 12 archived crane outage cases, mean additional wait is 1,725.4 min under right-shifting, 21.5 min with a three-hour repair window and 33.8 min after re-optimization. For three refining overruns, re-optimization instead gives the lowest average added wait (29.7 min). In the archive, right-shifting omits facility constraints during crane dispatch, unpinned work can move before detection, and crane unavailability does not enforce a stationary obstacle. The archived rankings compare these simplified implementations.

===
# Scenario 3 continued · Certified recovery

Start from the certified five-heat instance. At minute 127, heat 26BD6619's first lift becomes available 8 min later than planned. The repair fixes six started lifts, six started process intervals and all five crane positions at detection. When the original casting boundary becomes unattainable, minimize total interruption before W and final completion. Compare against a certified global right-shift of unstarted work. For a simulated outage, fix the failed crane at its detection position throughout its unavailability and prevent new assignments to it.

| Disruption at minute 127 | Global-shift gap | Gap-first repair gap |
| Heat 26BD6619 release delayed 8 min | 8 min | 3 min |
| Crane 3 stationary at 60 m for 8 min | 8 min | 4 min |
| Crane 3 stationary at 60 m for 18 min | 18 min | 14 min |
| Crane 5 stationary at 100 m for 18 min | 18 min | 15 min |

@shock

**Figure 9.** Casting comparison under the same 8 min release shock. Both responses respect the five-crane spacing under the schematic geometry.

For the 8 min release delay, repair cuts release-to-pickup time from 242 to 129 min and final completion from minute 299 to 294. Both responses meet all 26 benchmark transfer windows. An 18 min crane-3 outage trades fewer total gap minutes for two interrupted handoffs instead of one. An operator who prioritizes the number of breaks needs an objective that counts them as well as their duration.

===
# 8. Findings and limits

## 8.1 When the model can be trusted

The archived full-day study measures timing potential under a relaxed model. The 12-, 20- and 30-heat results preserve the included casting boundaries and a continuous 5 m clearance under the assumed geometry. In a fixed-timetable sensitivity check, the 20-heat schedule remains feasible at a speed limit of 55 m/min with a 5 m gap. Holding 60 m/min, it fails when the required gap is raised to 6 m. These checks fix the schedules. Re-optimizing with the stronger requirement may produce a different result.

The current design separates geometric and process evidence. Schematic coordinates and clearance choices can change which crane fits each endpoint, and a positive modeled gap does not replace a measured plant stopping distance. The current numerical schedule freezes station assignments and uses existing transfer durations and pooled locations. It omits distinct accepting-arm and transfer-car positions, thermal dynamics and an explicit inventory model. Temperature and holding constraints can be added as facility-specific upper limits on arrival-to-processing time once they are supplied.

The stochastic archive solves after learning each complete draw. The causal replay checks synchronization without recertifying clearance after delays. The five-heat release and outage cases preserve clearance and executed work under their local scenario assumptions. Evaluating policy reliability jointly requires an event-driven replay that combines uncertainty, directional motion and stationary obstacles.

## 8.2 Practical conclusions

For the deterministic schedule, release from a validated production sequence and optimize timing within an ordered-track model. For uncertain travel and processing, recalculate gear-specific route times before reserving windows, and measure tails rather than using only mean durations. For disruptions, replan a short affected window first, verify continuity and positions, and enlarge the window when its boundary cannot reconnect. The decisive output is a schedule accompanied by a checkable trajectory and clearly stated assumptions.

===
# References and team contributions

**[1]** University of Electronic Science and Technology of China. *2027 Mathematical Modeling Competition, Problem B*: ladle circulation and production scheduling, official statement and workbook attachments. Local contest archive.

**[2]** Pang, X., Liu, W., Li, H., Ma, Y., Cheng, Y., and Chen, Y. (2019). Crane scheduling method in steelmaking-continuous casting process. *Information and Control*, 48(6), 745–753, 760. DOI 10.13976/j.cnki.xk.2019.8502.

**[3]** Zhang, Q., Xu, A., Feng, K., and Wang, Y. (2025). Modeling and solving of crane scheduling in steelmaking-continuous casting section under spatio-temporal constraints. *Metallurgical Industry Automation*, 49(1), 11–20. DOI 10.3969/j.issn.1000-7059.2025.01.002.

**[4]** Bean, J. C., Birge, J. R., Mittenthal, J., and Noon, C. E. (1991). Matchup scheduling with multiple resources, release dates and disruptions. *Operations Research*, 39(3), 470–483. DOI 10.1287/opre.39.3.470.

**[5]** Zheng, Z., Long, J., and Gao, X. (2017). Production scheduling problems of steelmaking-continuous casting process in dynamic production environment. *Journal of Iron and Steel Research International*, 24(6), 586–594. DOI 10.1016/S1006-706X(17)30089-4.

**[6]** Team H095. B project archive, including the historical solver, empirical comparisons, process fit and trajectory diagnostics, archived duration and outage experiment outputs, the combined team model and earlier English paper. Snapshot dated 28 November 2026.

The earlier team materials supplied the five-crane and caster layout interpretation, the CP-SAT task pipeline, initial calibration, full-day benchmark and experimental design. Jiang Zhengyang's V3 note reconciled rail order, casting arms and timing definitions. The cjl work supplied scheduling code and data comparisons. The tm review identified assumptions requiring verification. This revision reconciles numeric cohorts, derives the rail certificate, and applies the new audit and repair to the saved input. Source files, exact settings and machine-readable outputs remain with the reproducible project.

## AI use statement

Codex agents assisted in reading the local workbooks and draft, reconciling the model and the evidence, implementing and running tests, inspecting figures and revising the text. The team selected the contest task, supplied the previous work and reference paper, and retains responsibility for verifying the assumptions and accepting the final claims.
