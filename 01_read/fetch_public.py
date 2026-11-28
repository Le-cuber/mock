"""Download the public paper corpus and source data, then normalize the latter."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
import csv
import re

ROOT = Path(__file__).resolve().parent
ORIGIN = 'https://raw.githubusercontent.com/xianDE1234561/American-Mathematical-Modeling-Competition-Preparation/main/'
ARCHIVE = '历年官方资料_2021-2025/'
OFFICIAL = 'https://www.contest.comap.com/undergraduate/contests/mcm/contests/'
ATT = 'https://wnba.acrossthetimeline.com/seasons/2025/'


def download(url, path):
    if not path.exists():
        response = urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=35)
        with response:
            content = response.read()
        if path.suffix == '.pdf' and not content.startswith(b'%PDF-'):
            raise ValueError(f'{url}: expected a PDF')
        path.write_bytes(content)
    return path


class Rows(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.rows, self.row, self.cell = [], None, None
        self.feed(file.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = []

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None

    def handle_data(self, value):
        if self.cell is not None:
            self.cell.append(value)


def main():
    references = ROOT / 'references'
    data = ROOT / 'data'
    references.mkdir(exist_ok=True)
    data.mkdir(exist_ok=True)
    index = download(ORIGIN + quote(ARCHIVE + 'README_资料导航.md'), references / 'source_index.md')
    rows = []
    for line in index.read_text(encoding='utf-8').splitlines():
        match = re.match(r'\|\s*(20\d\d)\s*\|\s*([A-F])\s*\|\s*(\d{7})\s*\|', line)
        if match:
            year, problem, team = match.groups()
            filename = f'{year}_{problem}_O奖_{team}.pdf'
            url = ORIGIN + quote(f'{ARCHIVE}{year}/获奖论文_公开资料库/{problem}题/{filename}')
            rows.append((year, problem, team, url, filename))
    if len(rows) != 45 or len({r[2] for r in rows}) != 45:
        raise ValueError(f'Unexpected sample index size: {len(rows)}')
    official = [(OFFICIAL + f'{year}/results/', references / f'official_{year}.html')
                for year in sorted({row[0] for row in rows})]
    jobs = [(url, references / filename) for _, _, _, url, filename in rows] + official + [
        (OFFICIAL + '2026/problems/2026_ICM_Problem_D.pdf', ROOT / 'problem.pdf'),
        (ATT + 'games/regular/', data / 'schedule.html'),
        (ATT + 'attendance/games/', data / 'attendance.html'),
    ]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for (url, path), job in zip(jobs, [pool.submit(download, *item) for item in jobs]):
            try:
                job.result()
            except Exception as exc:
                print(f'UNAVAILABLE {path.name}: {exc}', flush=True)

    with (references / 'index.csv').open('w', newline='', encoding='utf-8-sig') as file:
        writer = csv.writer(file)
        writer.writerow(['year', 'problem', 'team', 'pdf_url', 'filename', 'official_results'])
        for year, problem, team, url, filename in rows:
            writer.writerow([year, problem, team, url, filename, OFFICIAL + f'{year}/results/'])

    dates = r'[A-Z][a-z]{2} \d{1,2}'
    attendance = {
        (date, home, away): count.replace(',', '')
        for date, home, away, count, kind, venue in
        (row[:6] for row in Rows(data / 'attendance.html').rows if len(row) >= 6)
        if re.fullmatch(dates, date) and re.fullmatch(r'[\d,]+', count)
        and kind in ('Regular Season', "Commissioner's Cup")
    }
    games = [
        (date, home, away, hp, ap, venue, attendance.get((date, home, away), ''))
        for date, time, kind, home, hp, away, ap, venue in
        (row[:8] for row in Rows(data / 'schedule.html').rows if len(row) >= 8)
        if re.fullmatch(dates, date) and hp.isdigit() and ap.isdigit() and kind in ('Regular', 'Cup')
    ]
    if len(games) != 286 or len({row[:3] for row in games}) != 286:
        raise ValueError(f'Unexpected regular-season game count: {len(games)}')
    with (data / 'games_2025.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(['date', 'home', 'away', 'home_points', 'away_points', 'venue', 'attendance'])
        writer.writerows(games)
    print(f'{len(games)} games, {sum(bool(row[-1]) for row in games)} attendance matches', flush=True)


if __name__ == '__main__':
    main()
