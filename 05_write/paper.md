# Summary Sheet

## Keeping Atlanta in the Game

### A cash-aware operating policy for the Atlanta Dream

Atlanta's 30-win 2025 season provides a strong competitive starting point, but adding payroll and debt at the same time can expose the team to a bad local market. This practice solution to COMAP Problem D [1] connects team strength, ticket demand and finance in a four-block model and replays the season structure under the 2026 expansion rules. It uses 286 WNBA games. Financial outcomes are scenario estimates under explicit assumptions about receipts, wages and prices. Codex [13] assisted throughout the study, as documented in the AI use report.

**Historical check.** On the final 86 games of 2025, our sequential Elo model achieved a Brier score of {{brier}}, compared with {{base_brier}} for a fixed home-win probability. This comparison supports the competitive model used in the planning exercise. The financial assumptions are tested through scenarios rather than historical prediction.

**Financing and acquisition.** Among 18 policy combinations under Toronto and Portland expansion, a draft-first roster, adjustable credit and flexible ticket prices rank first on the lower-tail-weighted objective. The policy produces {{wins}} expected wins and ${{profit}} million in accounting profit before taxes under the scenario assumptions. Its worst simulated borrowing reaches ${{peak}} million. Fixed borrowing and no borrowing each fall below the $450,000 cash floor in 25% of the scenario weight, while adjustable credit avoids breaches across the tested paths at the base inputs.

**Expansion and tickets.** Portland adds longer travel exposure. Toronto is the less costly of the two announced entrants in the isolated city experiments. A hypothetical Nashville entrant reduces profit more than either because the assumed loss of local demand dominates its travel advantage. Relative to flat prices, tiered pricing adds about ${{gate_gain}} thousand in gate receipts and {{fan_gain}} admissions in the joint expansion case.

**Injury response.** Keep the roster flexible and move reserve minutes first. A 24-Elo temporary replacement improves the objective at $30,000 per block and loses that advantage at $60,000 per block. The often tempting $180,000 intervention lifts expected wins by only {{replacement_wins}} and creates cash stress. Reassess the price and projected minutes after every medical update.

**Keywords** · WNBA · Elo · Liquidity · Ticket pricing · Expansion · Expected shortfall

===
# Contents

@contents

## Study design

Estimate the competitive component from public games, then ask which operating rules survive jointly adverse ticket demand, on-court performance and player availability. The rule set is the 2026 WNBA environment as confirmed later in 2026. The exercise reuses the 2025 game structure and does not rely on 2026 game outcomes.

## Research basis

FiveThirtyEight's historical WNBA work [4] establishes a game-by-game Elo benchmark. We use the same logistic family with a transparent home and rest adjustment. One season supports the chronological test below. We retain a simple fixed-rate comparator because it measures the improvement over merely knowing whether a team plays at home.

Gallego and van Ryzin [5] treat perishable inventory as a pricing problem with a finite selling horizon. A seat shares that property after tip-off. We make the application estimable with five price levels and a venue-specific capacity, and give a sold seat an additional retention contribution. Rockafellar and Uryasev's tail-risk framework [6] motivates averaging adverse outcomes rather than focusing on a single worst case. That makes the recommendation sensitive to both the severity and the weight of operating losses.

The league's CBA and expansion releases [8–10] determine which actions are feasible. In particular, roster protection can influence the value of depth, while a payroll cap constrains replacement even when the club can afford the cash outlay.

===
# 1. Data and competitive validation

## 1.1 Public observations

We join schedule scores and attendance [2, 3] by date, home team and away team. The regular season includes 250 games labeled regular and 36 Commissioner's Cup games that count toward standings. Each of the 13 teams plays 44 games. All 286 rows have a matched attendance record. Atlanta wins 30 games, which agrees with its published regular-season record [7]. Its 22 designated home dates comprise 20 Gateway dates, one State Farm Arena date and one neutral-site date in Vancouver. State Farm's observed attendance is 17,044. The Gateway median is 3,265 and 11 of the 20 observed values equal 3,265. Repeated observations around that level motivate treating observed demand as censored when seating is tight.

## 1.2 Sequential win probability

For home team <i>i</i> and away team <i>j</i>, estimate the home win probability from an Elo difference with home advantage and rest days. Rest is capped at four days and set to three before the first game. All teams start at 1,500. After observing the game, move the two ratings in opposite directions by 24 times the home result minus the probability.

@equation p(home win) = 1 / [1 + 10<super>−(R<sub>i</sub> − R<sub>j</sub> + 45 + 7 Δrest)/400</super>]

The test begins on {{test_start}} after 200 games. Each probability is computed before its result is seen. The home-rate comparator remains at {{home_rate}} throughout. The test accuracy is {{accuracy}} for Elo and {{base_accuracy}} for the comparator. Brier loss falls from {{base_brier}} to {{brier}}. The second calibration bin still overstates the observed home-win frequency, so the fit should be checked on an additional season before deployment.

@calibration

===
# 2. Integrated decision model

The front office chooses its roster approach, financing rule and pricing rule before the first game. The season has four blocks of 11 games. A block begins with opening cash, debt and the currently available roster. From block 2 onward, the observed market and a ±45 Elo form adjustment enter the planning inputs. An injury is observed when it starts and remains active through its specified block. Block 1 prices and credit are decided using common prior inputs. We evaluate 27 scenarios from three independent market states, three injury durations and three form states.

@scenarios

## 2.1 Link between wins, demand and owner value

For the season projection, shrink the 2025 final rating toward 1,500 by 25%. Adjust Atlanta's resulting rating by the acquisition gain, current form, uncovered injury loss and expansion exposure. Games use a ±45 home adjustment and a 0.004 Elo loss per modeled kilometer on the substituted road fixture. A new entrant starts at 1,450 before shrinkage. Expected regular-season wins are the sum of 44 probabilities. Vancouver's nominal home slot is reassigned to a standard Atlanta venue in the replay.

At home game <i>g</i>, ticket sales are the smaller of capacity <i>K</i> and demand at the selected price multiplier <i>a</i>. The latent demand uses observed attendance anchors, market conditions, a roster appeal term, expansion lift minus leakage, injury status and estimated win probability. The pricing rule maximizes receipts plus a $2 per attendee contribution for future retention within the five allowed price levels. Terminal value is a proxy for the incremental sporting and fan value created during the season.

@equation Q<sub>g</sub>(a) = min[K<sub>g</sub>, D<sub>g</sub> a<super>−ε</super>], &nbsp; V = 0.12(E[W | path] − 23) + 2ΣQ<sub>g</sub>/10<super>6</super>

Latent demand equals the attendance anchor times the market multiplier times an adjustment. The adjustment starts at one, adds roster appeal (0%, 2% or 11%), adds expansion lift and subtracts leakage from Table 4, subtracts 0.06 when the key player is out, and adds 0.30 times the deviation of game win probability from 0.60. These coefficients are scenario inputs.

Operating profit <i>π</i> is receipts minus expenses, interest and transaction fees. Utility <i>U</i> adds the terminal proxy and penalizes cash shortfall below $0.45 million at a rate of 2.5 per dollar. We rank combinations by 70% expected utility plus 30% mean utility in the lowest 10% of scenario probability. Fractional scenario weights are used when the tail cuts through a discrete outcome. All owner metrics use USD millions unless indicated.

===
# 3. Cash and leverage

Opening cash is $1.05 million. Under the ordinary market, commercial receipts are $2.45 million per block before gate revenue. Baseline payroll is $5.35 million per season and non-payroll cost is $1.08 million per block. Interest is annual APR divided by four times the target balance. A fee of 0.5% applies to changes in that balance. With cash <i>C</i>, debt <i>B</i>, block operating surplus <i>O</i> and dividends <i>X</i>, the accounting update is

@equation C<sub>t+1</sub> = C<sub>t</sub> + O<sub>t</sub> − (APR<sub>t</sub>/4)B<sub>t+1</sub> − 0.005|B<sub>t+1</sub> − B<sub>t</sub>| + B<sub>t+1</sub> − B<sub>t</sub> − X<sub>t</sub>.

Set the target balance to the smallest amount that keeps projected cash above $450,000, up to the $1.25 million line. With no borrowing, distribute any surplus above $1.30 million. In the unobserved first block, the underwriting calculation uses a conservative operating forecast of −$0.48 million. In later blocks the cash forecast uses the same market and planned ticket revenue as the forward simulation. Consequently the within-block cash path remains an idealization. A live implementation should refresh expected collections weekly.

@cashchart

@finance

In the soft market with severe injury and cold form, the authorized line closes at ${{peak}} million. Starting with only $0.60 million or reducing the line to $0.90 million each raises the cash breach weight to 25%. The owner should protect opening cash and avoid funding a trade with the working-capital facility. The decision score considers the liquidity benefit real even when expected interest makes no borrowing slightly more profitable in isolation.

===
# 4. Roster and injury

## 4.1 Price the role before the player

Atlanta's 2025 core offers three complementary roles. Allisha Gray scored 18.4 points per game across 42 games, Rhyne Howard made 102 threes in 33 games, and Brionna Jones collected 319 rebounds in 44 games [11]. These observations support prioritizing a reserve wing who can absorb minutes and create spacing, with frontcourt rebounding as a secondary requirement. They do not identify a causal player-to-win coefficient. The candidate profiles therefore represent hypothetical increments relative to a retained core, not specific offers.

@roster

Protect the highest combined replacement and commercial value under the league's five-player limit, subject to actual team rights. Retain draft capital and evaluate low-cost rookie options. Use free agency for dependable reserve minutes if the draft cannot fill the role. A trade for a star is appropriate only if signed commercial commitments or the value of extra wins overturn the cost and liquidity gap. Before an offer, verify roster eligibility, available cap, roster size and minimum salaries under the CBA. The model assumes the baseline payroll already covers the remaining required roster spots.

## 4.2 Injury and recourse

An injured core player costs 95 Elo before depth coverage. Under the draft-first approach, a short injury reduces trend-case expected wins by about 1.27 and a severe injury by 2.55. Moving reserve minutes is the first action. Reassess coverage and ticket pricing on a medical update. Use a $30,000 per block decision ceiling for the tested 24-Elo reinforcement and a cap charge equal to scenario salary. At $60,000 the intervention ranks below internal cover. A longer outage may warrant a different threshold if playoff odds or credible replacement quality are materially higher.

@injurychart

===
# 5. Expansion and location

The league's 2026 structure adds Toronto and Portland [9, 10]. The expansion draft limits incumbent protection to five players and allows up to two losses across the two rounds. Our planning exercise first isolates each entrant, then combines them. It substitutes one road slot per new city. Each expansion case includes an 18-Elo systemwide roster shock. This is a common depth-loss scenario rather than a claim about which athletes were actually selected. The road costs use direct great-circle distance from Atlanta and $35 per kilometer. The location comparison also allows a local audience leakage and a league visibility lift. Nashville is a hypothetical high-overlap entrant.

@expansion

@expchart

Toronto is the most favorable isolated entrant in this comparison. Its visibility assumption roughly offsets its local audience leakage, and the trip is shorter than Portland's. Portland mainly raises travel expense in this model. Nashville, despite being closest, is the least favorable owing to the assumed 11% local leakage. The two-entrant case reduces expected wins by about {{exp_wins}} and accounting profit by ${{exp_profit}} thousand versus no expansion. The reserve-credit rule is retained but peak modeled debt rises from ${{peak_none}} million to ${{peak}} million. Locate partners with evidence of regional overlap and pair Portland with other Western trips when the league schedule allows.

===
# 6. Ticket policy and stress tests

The optimized price grid uses 80%, 90%, 100%, 110% and 120% of illustrative anchor prices of $36 at Gateway and $65 for the premium date. Choose among these for each remaining game using the current block information. Standard and premium modeled capacities are 3,350 and 17,500. The market multipliers change latent demand, which is adjusted by the assumed linear appeal, injury, expansion and win-probability effects. Because historical sales prices are unavailable, use ε = 1.25 as a base input and test 0.75–1.75.

@pricingchart

## 6.1 What moves the recommendation

The adaptive price grid raises expected gate receipts from ${{flat_gate}} million to ${{gate}} million and admissions from {{flat_fans}} to {{fans}}. Under soft demand, the selected later-block average factor falls to 0.80. Under strong demand it exceeds 1.16 in the illustrated case. Capacity creates different price responses across demand states. The recommended three-part policy stays first across the tested elasticity grid. The gain is conditional on the assumptions and the finite menu, and does not establish a field-tested demand curve.

The sport model uses one historical season and the financial model uses illustrative receipts, rates and costs. Scenario market, health and form are treated as independent, and common shocks could make the downside more severe. The basic cash model omits intrablock working-capital timing, taxes and a credit commitment fee. The star trade omits the future value of traded assets. The valuation proxy assumes fixed rewards per expected win and attendee. Replace these inputs with contracts, ticket scans, price history and sponsorship exposure before setting budgets. A real-time check should compare changes in net ticket revenue, attendance and retention under randomized game-level price or offer pilots.

===
# Letter to the owner and general manager

Dear Atlanta Dream Ownership and General Manager,

Enter the season with a draft-first plan and enough flexibility to respond if ticket demand softens or a core player misses time. In our replay under the expanded league, that combination is projected to provide {{wins}} expected wins and ${{profit}} million of accounting profit under the base scenario set. The draft-first route gives up about 2.39 expected wins compared with the modeled star trade and protects both cash and cap space. Our projections use public 2025 basketball data and illustrative finances. The immediate goal is a decision rule your staff can recalibrate with the club's records.

**Before the season.** Put together the five-player protection list based on verified rights and replacement value. Preserve draft assets and look first for a wing who can cover minutes and maintain spacing. Ask the finance team to confirm at least $1.05 million of planned opening liquidity and negotiate access to a $1.25 million line in this illustrative budget. Confirm the lender's draw fees and minimum cash covenants. In the soft market, the modeled balance can rise to ${{peak}} million. In the ordinary healthy scenario it remains at zero.

**During the season.** At the start of each 11-game block, reforecast ticket collections, commercial receipts and team performance. Finance should draw only enough to keep projected closing cash at $450,000, then repay as collections recover. Recheck weekly if the line is approaching its limit. Keep base prices visible and adjust the next block's offers by demand and available seating. Price-sensitive games in a soft market should get the lowest tier, and premium games with limited seats can move up a tier. Judge the pilot on net gate revenue, attendance and subsequent repeat buying.

**When a key player is injured.** Reallocate minutes first and take a new expected absence estimate from the medical team. In the scenario, a short-term addition worth 24 Elo can beat internal cover at $30,000 per block. It loses that comparison at $60,000 per block. Use the lower tested cost as a decision ceiling until the full cash and cap estimates justify another number. Do not trade future picks to pay for a temporary dip. If the club is close to a playoff threshold, revalue the wins and reconsider the ceiling.

**During expansion.** Concentrate on protecting existing depth, combining travel where the schedule allows and tracking local sponsor renewals. The Toronto-only scenario has less measured downside than Portland in our assumptions. A future nearby market can pose a larger commercial threat even when it cuts the travel bill. Obtain evidence of overlap from buyer ZIP codes and sponsor territory before changing regional spending.

Respectfully,<br/>The Atlanta planning study team

===
# References and reproducibility

@references

## Reproduce the calculations

The companion game table contains dates, team names, scores, venue and attendance. Run <font name="Courier">python 04_code/model.py</font> from the workspace root to generate <font name="Courier">04_code/results.json</font>. That file contains all 18 policy combinations for five expansion settings, the 27 weighted paths per combination and the input sensitivity grid. To rebuild the PDF, run <font name="Courier">python 05_write/build_paper.py</font> with ReportLab installed. The text and figures are built from the same result file. Code asserts data coverage, cap feasibility, pre-information consistency and cash/debt reconciliation. The 45-paper style scan is archived separately with sample-level source links.

===
# Report on Use of AI Tools

**Tool used.** OpenAI Codex in the Codex desktop app [13], on 28 November 2026. This practice report follows the disclosure principles in the COMAP AI policy [12].

**Use.** The user requested six modeling roles in separate folders, a writing-format review of several dozen Outstanding solutions, and a fully worked paper for the selected problem. Codex found the public problem and examples, automated download and extraction, devised the sports and business models, wrote and executed the Python code, generated the tables and figures, drafted the English paper and management letter, and revised both text and assumptions after model checks. This is an AI-generated practice study.

**Examples of instructions.** The user asked to build an agent workflow with roles for reading, analysis, modeling, code, writing and reverse review. They then asked to study the writing format in dozens of Outstanding papers and produce the solution paper. They emphasized literature review, high-quality figures and repeated revision.

**Verification and remaining decisions.** The analysis cross-checked sample team IDs against COMAP results, matched games to attendance, compared the win model to a chronological benchmark, and checked policy constraints and output consistency. Public sport observations and league rules are linked in the references. Unobserved financial quantities appear as explicitly stated assumptions. The team would still need to make its own substantive review and record any further use of AI before reuse.
