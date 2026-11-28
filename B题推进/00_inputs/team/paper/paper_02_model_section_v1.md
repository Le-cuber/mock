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
