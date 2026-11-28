"""Reproduce the historical check and the four-block Atlanta planning exercise."""
from collections import Counter, defaultdict
from datetime import datetime
from itertools import product
from math import asin, cos, exp, radians, sin, sqrt
from pathlib import Path
import csv
import json
import statistics as st

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / '01_read/data/games_2025.csv'
OUT = Path(__file__).resolve().parent / 'results.json'
ATL = 'Atlanta'
ROSTERS = {
    'Draft-first': (0.32, 12, 8, 0.00),
    'Depth-first': (0.65, 22, 42, 0.02),
    'Star trade': (1.30, 55, 14, 0.11),
}
CITIES = {
    'Toronto': (43.65, -79.38, 0.010, 0.018),
    'Portland': (45.52, -122.68, 0.007, 0.014),
    'Nashville': (36.16, -86.78, 0.110, 0.025),
}
# Markets: probability, demand multiplier, commercial receipts multiplier, APR.
MARKETS = {'Soft': (0.25, 0.65, 0.62, 0.13), 'Base': (0.50, 1.00, 1.00, 0.08),
           'Strong': (0.25, 1.15, 1.17, 0.06)}
# Injury onset is first observed at the start of block 2. Severe persists in block 3.
HEALTH = {'Healthy': (0.65, (0, 0, 0, 0)), 'Short': (0.25, (0, 1, 0, 0)),
          'Severe': (0.10, (0, 1, 1, 0))}
FORM = {'Cold': (.20, -45), 'Trend': (.60, 0), 'Hot': (.20, 45)}
CAP = 7.0
BASE_PAYROLL = 5.35
FLOOR = 0.45


def prob(rating_difference):
    return 1 / (1 + 10 ** (-rating_difference / 400))


def history():
    with DATA.open(encoding='utf-8', newline='') as file:
        games = list(csv.DictReader(file))
    ratings = defaultdict(lambda: 1500.0)
    dates = defaultdict(lambda: None)
    ledger, atl = [], []
    wins, counts = Counter(), Counter()
    for game in games:
        home, away = game['home'], game['away']
        date = datetime.strptime('2025 ' + game['date'], '%Y %b %d').date()
        assert not dates[home] or dates[home] < date
        assert not dates[away] or dates[away] < date
        rest = [min(4, (date - dates[team]).days) if dates[team] else 3 for team in (home, away)]
        edge = ratings[home] - ratings[away] + 45 + 7 * (rest[0] - rest[1])
        outcome = int(int(game['home_points']) > int(game['away_points']))
        forecast = prob(edge)
        ledger.append((game['date'], forecast, outcome))
        change = 24 * (outcome - forecast)
        ratings[home] += change
        ratings[away] -= change
        dates[home] = dates[away] = date
        counts.update((home, away))
        wins[home if outcome else away] += 1
        if ATL in (home, away):
            atl.append({**game, 'opp': away if home == ATL else home, 'at_home': home == ATL})
    assert len(ledger) == 286 and set(counts.values()) == {44} and wins[ATL] == 30
    train, test = ledger[:200], ledger[200:]
    baseline = st.mean(row[2] for row in train)
    return dict(ratings), atl, {
        'train_n': len(train), 'test_n': len(test), 'test_start': test[0][0],
        'home_rate': baseline, 'test_home_rate': st.mean(row[2] for row in test),
        'elo_brier': st.mean((p-y)**2 for _, p, y in test),
        'base_brier': st.mean((baseline-y)**2 for _, _, y in test),
        'elo_accuracy': st.mean(int((p >= 0.5) == y) for _, p, y in test),
        'base_accuracy': st.mean(int((baseline >= 0.5) == y) for _, _, y in test),
        'calibration': [(st.mean(p for _, p, _ in group), st.mean(y for _, _, y in group), len(group))
                        for low, high in ((0, .35), (.35, .5), (.5, .65), (.65, 1))
                        if (group := [row for row in test if low <= row[1] < high])],
    }


def distance(lat, lon):
    lat0, lon0 = map(radians, (33.75, -84.39))
    lat, lon = map(radians, (lat, lon))
    return 12742*asin(sqrt(sin((lat-lat0)/2)**2 + cos(lat0)*cos(lat)*sin((lon-lon0)/2)**2))


def expected_shortfall(values, tail=0.10):
    remaining, total = tail, 0.0
    for value, weight in sorted(values):
        take = min(remaining, weight)
        total += value*take
        remaining -= take
        if remaining <= 1e-10:
            break
    return total/tail


def game_inputs(atl, cities):
    # Replay 44 slots with 22 designated Atlanta home games. A past neutral-site
    # slot becomes a normal Atlanta date. Substitute exactly one away slot per entrant.
    away_indices = [i for i, game in enumerate(atl) if not game['at_home']]
    replace = dict(zip(away_indices[5::10], cities))
    output = []
    for idx, game in enumerate(atl):
        game = dict(game)
        game['opp'] = replace.get(idx, game['opp'])
        if game['at_home']:
            premium = game['venue'] == 'State Farm Arena'
            game.update(demand=17044 if premium else 3265, capacity=17500 if premium else 3350,
                        anchor=65 if premium else 36)
        output.append(game)
    return output


def path(ratings, schedule, cities, roster, finance, pricing, market, health, form, elasticity=1.25,
         exp_loss=18, injury_weight=1, cash_start=1.05, credit_limit=1.25, replace_at=1000,
         replace_cost=.18):
    _, demand_multiplier, receipts, apr = MARKETS[market]
    _, injuries = HEALTH[health]
    salary, strength, coverage, appeal = ROSTERS[roster]
    trips = {city: distance(*CITIES[city][:2]) for city in cities}
    leakage = sum(CITIES[city][2] for city in cities)
    lift = sum(CITIES[city][3] for city in cities)
    # We reserve cash and cap for a temporary replacement but charge only on use.
    base_roster = BASE_PAYROLL + salary
    cash, debt, ewins, profit, dividends, mincash = cash_start, 0., 0., 0., 0., cash_start
    min_slack, game_gate, fan_margin, n_fans = CAP-base_roster, 0., 0., 0.
    actions = []
    for block in range(4):
        # First block decisions share public priors, but actual cash receipts already reflect the market.
        expected_market = 'Base' if block == 0 else market
        _, expected_demand, expected_receipts, expected_apr = MARKETS[expected_market]
        injured = injuries[block]
        lost = max(0, 95*injury_weight-coverage)*injured
        active_roster = 'Replace' if injured and lost >= replace_at and base_roster + replace_cost <= CAP else 'Hold'
        cover = 24 if active_roster == 'Replace' else 0
        injury_cost = replace_cost if active_roster == 'Replace' else 0
        min_slack = min(min_slack, CAP-base_roster-injury_cost)
        games = schedule[11*block:11*(block+1)]
        projected_gate, actual_gate, fans, block_wins = 0., 0., 0., 0.
        prices = []
        for g in games:
            travel = trips.get(g['opp'], 0)
            live_form = FORM[form][1] if block else 0
            score = 1500 + .75*(ratings[ATL]-1500) + strength - lost + cover - exp_loss*bool(cities) + live_form
            opponent = 1500 + .75*(ratings.get(g['opp'], 1450)-1500)
            p = prob(score - opponent + (45 if g['at_home'] else -45) - 0.004*travel)
            block_wins += p
            if not g['at_home']:
                continue
            def demand(multiplier, price):
                latent = g['demand']*multiplier*(1+appeal-leakage+lift-.06*injured + .30*(p-.60))
                return min(g['capacity'], latent*price**(-elasticity))
            # Probability-capped cash-equivalent margin per attendee for future retention.
            margin = 2.0
            factors = (.80, .90, 1., 1.10, 1.20) if pricing == 'Adaptive' else (1.,)
            price = max(factors, key=lambda a: demand(expected_demand, a)*(g['anchor']*a+margin))
            prices.append(price)
            projected_att = demand(expected_demand, price)
            actual_att = demand(demand_multiplier, price)
            projected_gate += g['anchor']*price*projected_att/1e6
            actual_gate += g['anchor']*price*actual_att/1e6
            fans += actual_att
        fixed_receipts = 2.45
        expense = base_roster/4 + 1.08 + injury_cost + sum(.000035*m for g in games if (m := trips.get(g['opp'], 0)))
        # Underwriting reserves current expenses against a conservative receipts forecast.
        projected_operating = (fixed_receipts*expected_receipts+projected_gate-expense)
        if block == 0:
            projected_operating = -.48
        if finance == 'Adaptive credit':
            gap = FLOOR-cash-projected_operating
            fee_slope = .005 if gap + expected_apr/4*debt >= 0 else -.005
            target = (gap+(1-fee_slope)*debt)/(1-expected_apr/4-fee_slope)
            target = min(credit_limit, max(0., target))
        elif finance == 'Fixed debt':
            target = 0.85
        else:
            target = 0.
        interest = target*apr/4
        fee = .005*abs(target-debt)
        operating = fixed_receipts*receipts+actual_gate-expense
        cash += operating-interest-fee+target-debt
        if cash > 1.30 and target == 0:
            dividends += cash-1.30
            cash = 1.30
        debt = target
        ewins += block_wins
        profit += operating-interest-fee
        mincash = min(mincash, cash)
        game_gate += actual_gate
        n_fans += fans
        fan_margin += 2*fans/1e6
        actions.append({'block': block+1, 'debt': debt, 'cash': cash, 'wins': block_wins,
                        'avg_price_factor': st.mean(prices) if prices else 1,
                        'decision': active_roster, 'injury': injured})
    # Terminal equity relative to opening equity. Season distributions and debt
    # repayment reconcile with profit. Terminal going-concern proxy excludes debt.
    assert abs((cash-debt+dividends-cash_start)-profit) < 1e-8
    terminal = .12*(ewins-23) + fan_margin
    utility = profit + terminal - 2.5*max(0, FLOOR-mincash)
    return {'profit': profit, 'terminal': terminal, 'wins': ewins, 'cash_min': mincash,
            'gate': game_gate, 'fans': n_fans, 'slack': min_slack, 'utility': utility, 'actions': actions}


def all_policies(ratings, atl, cities=(), **kwargs):
    schedule = game_inputs(atl, cities)
    evaluated = []
    for roster, finance, pricing in product(ROSTERS, ('Equity', 'Fixed debt', 'Adaptive credit'), ('Flat', 'Adaptive')):
        outcomes = {}
        for market, health, form in product(MARKETS, HEALTH, FORM):
            weight = MARKETS[market][0]*HEALTH[health][0]*FORM[form][0]
            outcomes[f'{market}/{health}/{form}'] = {**path(ratings, schedule, cities, roster, finance, pricing,
                                                           market, health, form, **kwargs), 'weight': weight}
        row = {key: sum(item[key]*item['weight'] for item in outcomes.values())
               for key in ('profit', 'terminal', 'wins', 'gate', 'fans', 'utility')}
        row['cash_breach'] = sum(item['weight'] for item in outcomes.values() if item['cash_min'] < FLOOR-1e-8)
        row['tail'] = expected_shortfall([(i['utility'], i['weight']) for i in outcomes.values()])
        row['score'] = .7*row['utility']+.3*row['tail']
        row.update(roster=roster, finance=finance, pricing=pricing, outcomes=outcomes,
                   min_slack=min(i['slack'] for i in outcomes.values()))
        evaluated.append(row)
    return sorted(evaluated, key=lambda p: p['score'], reverse=True)


def main():
    ratings, atl, validation = history()
    league = {name: all_policies(ratings, atl, cities) for name, cities in (
        ('No expansion', ()), ('Toronto', ('Toronto',)), ('Portland', ('Portland',)),
        ('Nashville', ('Nashville',)), ('Toronto + Portland', ('Toronto','Portland')))}
    nominal = league['Toronto + Portland']
    assert all(p['min_slack'] >= -1e-8 for p in nominal)
    assert all(0 <= p['wins'] <= 44 for p in nominal)
    assert abs(sum(o['weight'] for o in nominal[0]['outcomes'].values())-1) < 1e-8
    early = [o['actions'][0] for o in nominal[0]['outcomes'].values()]
    assert len({(a['debt'], a['avg_price_factor'], a['decision']) for a in early}) == 1
    gateway = [int(g['attendance']) for g in atl if g['at_home'] and g['venue'].startswith('Gateway')]
    results = {'validation': validation, 'atl_rating': ratings[ATL], 'ratings': ratings, 'gateway': gateway,
               'league': league, 'distances': {city: distance(*v[:2]) for city,v in CITIES.items()},
               'elasticity': {str(e): all_policies(ratings, atl, ('Toronto','Portland'), elasticity=e)[0]
                              for e in (.75, 1, 1.25, 1.5, 1.75)},
               'injury': {str(e): all_policies(ratings, atl, ('Toronto','Portland'), injury_weight=e)[0]
                          for e in (.6, 1, 1.4)},
               'cash': {str(c): all_policies(ratings, atl, ('Toronto','Portland'), cash_start=c)[0]
                        for c in (.6, 1.05, 1.5)},
               'credit': {str(c): all_policies(ratings, atl, ('Toronto','Portland'), credit_limit=c)[0]
                          for c in (.9, 1.25, 1.6)},
               'replacement': {str(cost): all_policies(ratings, atl, ('Toronto','Portland'),
                                                        replace_at=65, replace_cost=cost)[0]
                               for cost in (0, .03, .06, .09, .12, .15, .18)}}
    OUT.write_text(json.dumps(results, indent=2), encoding='utf-8')
    print('Historical tests:', validation)
    for name, policies in league.items():
        best = policies[0]
        print(name, [best[k] for k in ('roster','finance','pricing','wins','profit','cash_breach','score')])


if __name__ == '__main__':
    main()
