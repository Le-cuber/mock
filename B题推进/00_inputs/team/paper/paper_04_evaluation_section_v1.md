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
