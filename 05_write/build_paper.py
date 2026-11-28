"""Build the English paper and vector figures from the scenario outputs."""
from pathlib import Path
from xml.sax.saxutils import escape
import json
import re

from reportlab.graphics.shapes import Drawing, Line, Circle, String, Rect, PolyLine
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = ROOT / 'output/pdf/Atlanta_Dream_ICM_D.pdf'
NAVY = HexColor('#172e46')
TEAL = HexColor('#157c77')
ORANGE = HexColor('#a54d24')
GRAY = HexColor('#52606e')
GRID = HexColor('#dbe3e9')
WIDTH = 492
FONT = 'Helvetica'

styles = {
    'title': ParagraphStyle('title', fontName='Times-Bold', fontSize=26, leading=30,
                            textColor=NAVY, spaceAfter=17),
    'h2': ParagraphStyle('h2', fontName='Helvetica-Bold', fontSize=11.5, leading=14,
                         textColor=NAVY, spaceBefore=6, spaceAfter=6),
    'hero': ParagraphStyle('hero', fontName='Times-Bold', fontSize=38, leading=41,
                           textColor=NAVY, spaceBefore=3, spaceAfter=8),
    'subtitle': ParagraphStyle('subtitle', fontName='Times-Italic', fontSize=16, leading=21,
                               textColor=TEAL, spaceAfter=24),
    'body': ParagraphStyle('body', fontName='Times-Roman', fontSize=11.1, leading=14.7,
                           textColor=NAVY, spaceAfter=9),
    'equation': ParagraphStyle('equation', fontName='Times-Italic', fontSize=11.5, leading=15,
                               textColor=TEAL, alignment=TA_CENTER, spaceBefore=3, spaceAfter=11),
    'caption': ParagraphStyle('caption', fontName=FONT, fontSize=8.5, leading=11.7,
                               textColor=GRAY, spaceBefore=5, spaceAfter=10),
    'cell': ParagraphStyle('cell', fontName=FONT, fontSize=8.7, leading=11, textColor=NAVY),
    'cellhead': ParagraphStyle('cellhead', fontName='Helvetica-Bold', fontSize=8.7,
                               leading=11, textColor=white),
    'ref': ParagraphStyle('ref', fontName='Times-Roman', fontSize=10.4, leading=13,
                          textColor=NAVY, spaceAfter=6),
}


def p(value, style='body'):
    return Paragraph(value.replace('**', '<b>', 1).replace('**', '</b>', 1), styles[style])


def table(rows, widths):
    values = [[p(escape(str(value)), 'cellhead' if index == 0 else 'cell') for value in row]
              for index, row in enumerate(rows)]
    item = Table(values, colWidths=widths, hAlign='LEFT')
    item.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), NAVY),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), (white, HexColor('#eef3f6'))),
        ('LINEBELOW', (0, -1), (-1, -1), .6, GRID),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    return item


def text_at(drawing, x, y, text, color=NAVY, size=8, anchor='start'):
    drawing.add(String(x, y, text, fontName=FONT, fontSize=size, fillColor=color, textAnchor=anchor))


def lines(title, unit, labels, low, high, ticks, series, reference=None, height=169):
    plot = Drawing(WIDTH, height)
    left, right, bottom, top = 40, WIDTH-23, 37, height-44
    x = lambda i: left+(right-left)*i/(len(labels)-1)
    y = lambda value: bottom+(top-bottom)*(value-low)/(high-low)
    text_at(plot, 0, height-15, title, size=11)
    text_at(plot, 0, height-30, unit, GRAY)
    for tick in ticks:
        plot.add(Line(left, y(tick), right, y(tick), strokeColor=GRID, strokeWidth=.7))
        text_at(plot, left-8, y(tick)-2.7, f'{tick:g}', GRAY, anchor='end')
    for index, label in enumerate(labels):
        text_at(plot, x(index), bottom-13, label, GRAY, anchor='middle')
    if reference:
        value, label = reference
        plot.add(Line(left, y(value), right, y(value), strokeColor=GRAY, strokeDashArray=[4, 3]))
        text_at(plot, right-3, y(value)+5, label, GRAY, anchor='end')
    for index, (key, values, color) in enumerate(series):
        points = [(x(i), y(v)) for i, v in enumerate(values)]
        plot.add(PolyLine(points, strokeColor=color, strokeWidth=1.7))
        for px, py in points:
            plot.add(Circle(px, py, 2.7, fillColor=color, strokeColor=white, strokeWidth=.45))
        start = 12+index*157
        plot.add(Line(start, 6, start+13, 6, strokeColor=color, strokeWidth=2))
        text_at(plot, start+18, 3.5, key, color)
    return plot


def calibration(data):
    plot = Drawing(WIDTH, 182)
    text_at(plot, 0, 167, 'Holdout calibration of the Elo forecast', size=11)
    text_at(plot, 0, 151, 'Observed home-win rate', GRAY)
    x = lambda v: 42 + 409*v
    y = lambda v: 34 + 103*v
    for value in (0, .25, .5, .75, 1):
        plot.add(Line(x(0), y(value), x(1), y(value), strokeColor=GRID))
        text_at(plot, 31, y(value)-3, f'{value:.0%}', GRAY, anchor='end')
        text_at(plot, x(value), 20, f'{value:.0%}', GRAY, anchor='middle')
    plot.add(Line(x(0), y(0), x(1), y(1), strokeColor=GRAY, strokeDashArray=[4, 3]))
    for forecast, observed, count in data:
        plot.add(Circle(x(forecast), y(observed), 4.5, fillColor=TEAL, strokeColor=white))
        text_at(plot, x(forecast)+9, y(observed)+4, f'n={count}', TEAL)
    text_at(plot, 244, 5, 'Mean predicted home-win probability', GRAY, anchor='middle')
    return plot


def expansion_chart(league):
    plot = Drawing(WIDTH, 155)
    reference = league['No expansion'][0]['profit']
    text_at(plot, 0, 140, 'Atlanta profit effect of league expansion', size=11)
    text_at(plot, 0, 126, 'Change from no expansion, USD thousands', GRAY)
    base = 440
    factor = 1.14
    for i, (name, policies) in enumerate((item for item in league.items() if item[0] != 'No expansion')):
        value = (reference-policies[0]['profit'])*1000
        y = 100-i*23
        text_at(plot, 0, y+2, name)
        plot.add(Rect(base-value*factor, y, value*factor, 11, fillColor=ORANGE if name == 'Nashville' else TEAL,
                      strokeColor=None))
        text_at(plot, base+9, y+2, f'−{value:.0f}')
    plot.add(Line(base, 21, base, 118, strokeColor=GRAY, strokeWidth=.65))
    return plot


REFERENCES = [
    ('COMAP. 2026 ICM Problem D. Managing Sports for Success.', 'https://www.contest.comap.com/undergraduate/contests/mcm/contests/2026/problems/2026_ICM_Problem_D.pdf'),
    ('Across the Timeline. 2025 WNBA regular-season schedule and scores.', 'https://wnba.acrossthetimeline.com/seasons/2025/games/regular/'),
    ('Across the Timeline. 2025 WNBA attendance by game.', 'https://wnba.acrossthetimeline.com/seasons/2025/attendance/games/'),
    ('FiveThirtyEight. WNBA team Elo data and methodology.', 'https://github.com/fivethirtyeight/WNBA-stats'),
    ('Gallego, G. and van Ryzin, G. (1994). Optimal dynamic pricing of inventories with stochastic demand over finite horizons. Management Science, 40(8), 999–1020.', 'https://doi.org/10.1287/mnsc.40.8.999'),
    ('Rockafellar, R. T. and Uryasev, S. (2000). Optimization of conditional value-at-risk. Journal of Risk, 2(3), 21–41.', 'https://doi.org/10.21314/JOR.2000.038'),
    ('Atlanta Dream. 2026 regular-season schedule announcement and 2025 record.', 'https://dream.wnba.com/news/next-stop-dream-season-2026-atlanta-dream-announces-regular-season-schedule'),
    ('WNBA and WNBPA. 2026 collective bargaining agreement terms and salary cap.', 'https://www.wnba.com/news/wnba-wnbpa-tentative-cba-deal-2026'),
    ('WNBA and WNBPA. Execution of the long-form collective bargaining agreement.', 'https://www.wnba.com/news/wnba-and-wnbpa-execute-long-form-collective-bargaining-agreement'),
    ('WNBA. 2026 Expansion Draft rules and FAQ.', 'https://www.wnba.com/webview/news/2026-expansion-draft-faq'),
    ('WNBA Stats. 2025 regular-season player totals.', 'https://stats.wnba.com/leaders/?PerMode=Totals&Season=2025&SeasonType=Regular+Season'),
    ('COMAP. Contest policy on the use of AI tools.', 'https://contest.comap.org/undergraduate/contests/mcm/flyer/Contest_AI_Policy.pdf'),
    ('OpenAI. Codex desktop. Used for this practice study on 28 November 2026.', 'https://openai.com/codex/'),
]


def peak(policy):
    return max(a['debt'] for outcome in policy['outcomes'].values() for a in outcome['actions'])


def main():
    data = json.loads((ROOT / '04_code/results.json').read_text(encoding='utf-8'))
    league = data['league']
    validation = data['validation']
    policies = league['Toronto + Portland']
    best = policies[0]
    flat = next(p for p in policies if (p['roster'], p['finance'], p['pricing']) ==
                (best['roster'], best['finance'], 'Flat'))
    no_expansion = league['No expansion'][0]
    numbers = {
        'brier': f"{validation['elo_brier']:.3f}", 'base_brier': f"{validation['base_brier']:.3f}",
        'test_start': validation['test_start'], 'home_rate': f"{validation['home_rate']:.0%}",
        'accuracy': f"{validation['elo_accuracy']:.1%}", 'base_accuracy': f"{validation['base_accuracy']:.1%}",
        'wins': f"{best['wins']:.2f}", 'profit': f"{best['profit']:.2f}", 'peak': f'{peak(best):.2f}',
        'peak_none': f'{peak(no_expansion):.2f}', 'gate_gain': f"{1000*(best['gate']-flat['gate']):.0f}",
        'fan_gain': f"{best['fans']-flat['fans']:,.0f}", 'gate': f"{best['gate']:.3f}",
        'flat_gate': f"{flat['gate']:.3f}", 'fans': f"{best['fans']:,.0f}", 'flat_fans': f"{flat['fans']:,.0f}",
        'exp_wins': f"{no_expansion['wins']-best['wins']:.2f}",
        'exp_profit': f"{1000*(no_expansion['profit']-best['profit']):.0f}",
        'replacement_wins': f"{data['replacement']['0.18']['wins']-best['wins']:.2f}",
    }
    source = (HERE / 'paper.md').read_text(encoding='utf-8')
    source = re.sub(r'\{\{([a-z_]+)\}\}', lambda match: numbers[match[1]], source)
    pages = [page.strip().split('\n\n') for page in source.split('\n===\n')]
    titles = [page[0][2:] for page in pages]
    blocks = ['11', '22', '33', '44']
    outcomes = best['outcomes']
    healthy = outcomes['Base/Healthy/Trend']['actions']
    stress = outcomes['Soft/Severe/Cold']['actions']
    strong = outcomes['Strong/Healthy/Hot']['actions']
    ticket_stress = outcomes['Soft/Severe/Trend']['actions']
    replacement = data['replacement']
    cash_chart = lines('Cash and borrowing in a joint stress path', 'USD millions · cumulative games played',
                       blocks, 0, 1.5, (0, .5, 1, 1.5), [
                           ('Stress cash', [a['cash'] for a in stress], ORANGE),
                           ('Stress debt', [a['debt'] for a in stress], TEAL),
                           ('Ordinary cash', [a['cash'] for a in healthy], GRAY)],
                       (.45, '$0.45m cash floor'))
    price_chart = lines('Ticket prices respond to demand and seat constraints',
                        'Mean price multiplier · by games played at block end', blocks, .75, 1.25, (.8, 1, 1.2), [
                            ('Soft / severe / trend', [a['avg_price_factor'] for a in ticket_stress], ORANGE),
                            ('Base / healthy / trend', [a['avg_price_factor'] for a in healthy], GRAY),
                            ('Strong / healthy / hot', [a['avg_price_factor'] for a in strong], TEAL)])
    injury_chart = lines('A replacement has a narrow cost window', 'Decision score · USD millions equivalent',
                         [f'${float(cost)*1000:.0f}k' for cost in replacement], 1.65, 1.90,
                         (1.65, 1.75, 1.85, 1.9), [
                             ('Sign in injury blocks', [v['score'] for v in replacement.values()], TEAL)],
                         (best['score'], 'Internal cover'))
    def figure(drawing, caption):
        return [drawing, p(caption, 'caption')]

    finance_rows = [['Financing rule', 'Expected profit', 'Cash breach weight', 'Score']]
    for policy in policies:
        if (policy['roster'], policy['pricing']) == ('Draft-first', 'Adaptive'):
            finance_rows.append([policy['finance'], f"${policy['profit']:.3f}m",
                                 f"{policy['cash_breach']:.1%}", f"{policy['score']:.3f}"])
    roster_rows = [['Acquisition policy', 'Extra pay', 'Elo gain / cover', 'Expected wins', 'Profit / score']]
    for policy in policies:
        if (policy['finance'], policy['pricing']) == ('Adaptive credit', 'Adaptive'):
            cost, profile = {'Draft-first': ('0.32', '12 / 8'), 'Depth-first': ('0.65', '22 / 42'),
                             'Star trade': ('1.30', '55 / 14')}[policy['roster']]
            roster_rows.append([policy['roster'], f'${cost}m', profile, f"{policy['wins']:.2f}",
                                f"${policy['profit']:.2f}m / {policy['score']:.2f}"])
    expansion_rows = [['Entrant', 'Distance (km)', 'Leakage / lift', 'Expected wins', 'Peak debt']]
    for name, entries in league.items():
        policy = entries[0]
        mix = {'No expansion': '0.0% / 0.0%', 'Toronto': '1.0% / 1.8%', 'Portland': '0.7% / 1.4%',
               'Nashville': '11.0% / 2.5%', 'Toronto + Portland': '1.7% / 3.2%'}[name]
        distance = f"{data['distances'][name]:,.0f}" if name in data['distances'] else '—'
        expansion_rows.append([name, distance, mix, f"{policy['wins']:.2f}", f'${peak(policy):.3f}m'])
    figures = {
        'contents': [table([['Section', 'Page']] + [[title, i] for i, title in enumerate(titles, 1) if i != 2],
                           [430, 62]), Spacer(1, 12)],
        'calibration': figure(calibration(validation['calibration']),
                              '<b>Figure 1.</b> Time-ordered 2025 holdout. The diagonal marks perfect calibration. Four bins account for all 86 games.'),
        'scenarios': [table([['Input', 'Soft / short / cold', 'Base / healthy / trend', 'Strong / severe / hot'],
                             ['Market weight', '25%', '50%', '25%'],
                             ['Ticket demand multiplier', '0.65', '1.00', '1.15'],
                             ['Commercial multiplier / APR', '0.62 / 13%', '1.00 / 8%', '1.17 / 6%'],
                             ['Injury weight / blocks out', '25% / 2', '65% / none', '10% / 2 and 3'],
                             ['Form weight / Elo adjustment', '20% / −45', '60% / 0', '20% / +45']], [151, 113, 113, 115]),
                      p('<b>Table 1.</b> The columns group labels for display. Market, injury and form are crossed independently.', 'caption')],
        'cashchart': figure(cash_chart, '<b>Figure 2.</b> Replayed season. A soft market, two injury blocks and cold form produce draws after games 33 and 44.'),
        'finance': [table(finance_rows, [152, 108, 116, 116]),
                    p('<b>Table 2.</b> Finance comparison holds acquisition and pricing fixed.', 'caption')],
        'roster': [table(roster_rows, [122, 75, 100, 85, 110]),
                   p('<b>Table 3.</b> Modeled annual pay increments and injury coverage. The cap for each scenario is $7.0 million.', 'caption')],
        'injurychart': figure(injury_chart, '<b>Figure 3.</b> Utility advantage disappears between the $30k and $60k test points. Each quote is a cost per affected block.'),
        'expansion': [table(expansion_rows, [127, 91, 100, 87, 87]),
                      p('<b>Table 4.</b> Location inputs and selected-policy outcomes. Leakage and lift are assumptions.', 'caption')],
        'expchart': figure(expansion_chart(league), '<b>Figure 4.</b> Nashville is a hypothetical high-overlap stress case. Each case uses the same acquisition, credit and pricing rules.'),
        'pricingchart': figure(price_chart, '<b>Figure 5.</b> The first-block plan is common. Later prices adapt to market information. Values average the scheduled home games in each block.'),
        'references': [p(f'[{i}] {escape(label)} <link href="{escape(url)}" color="#157c77">[source]</link>', 'ref')
                       for i, (label, url) in enumerate(REFERENCES, 1)],
    }
    story = []
    for index, page in enumerate(pages):
        if index:
            story.append(PageBreak())
        for para in page:
            if para.startswith('@equation '):
                story.append(p(para[10:], 'equation'))
            elif para.startswith('@'):
                story.extend(figures[para[1:]])
            elif para.startswith('### '):
                story.append(p(para[4:], 'subtitle'))
            elif para.startswith('## '):
                story.append(p(para[3:], 'h2' if index else 'hero'))
            elif para.startswith('# '):
                story.append(p(para[2:], 'title'))
            else:
                story.append(p(para))

    def furniture(canvas, document):
        canvas.setFillColor(GRAY)
        canvas.setFont(FONT, 8)
        canvas.drawString(60, 755, '2026 ICM  /  PROBLEM D')
        canvas.drawRightString(552, 755, 'ATLANTA DREAM  /  PRACTICE STUDY')
        canvas.setStrokeColor(GRID)
        canvas.line(60, 746, 552, 746)
        canvas.line(60, 51, 552, 51)
        canvas.drawString(60, 35, 'Managing Sports for Success')
        canvas.drawRightString(552, 35, f'{document.page:02d}')

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(str(OUTPUT), pagesize=(612, 792), leftMargin=54, rightMargin=54,
                                 topMargin=56, bottomMargin=51,
                                 title='Keeping Atlanta in the Game', author='Atlanta planning study')
    document.build(story, onFirstPage=furniture, onLaterPages=furniture)
    print(OUTPUT)


if __name__ == '__main__':
    main()
