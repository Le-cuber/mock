"""Inspect the first two pages and search the body of each sample for format signals."""
from pathlib import Path
import csv
import re

import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parent / 'references'


def inspect(record):
    with pdfium.PdfDocument(ROOT / record['filename']) as pdf:
        texts = []
        for page in pdf:
            textpage = page.get_textpage()
            texts.append(textpage.get_text_bounded())
            textpage.close()
            page.close()
    early = '\n'.join(texts[:2])
    text = '\n'.join(texts)
    official = (ROOT / f"official_{record['year']}.html").read_text(encoding='utf-8')
    sections = {
        'summary_label': r'\b(summary|abstract)\b',
        'keywords': r'\bkey\s*words?\s*[:：]',
        'contents': r'\b(contents|table of contents)\b',
        'assumptions': r'\bassumptions?\b',
        'sensitivity': r'\bsensitivity\b',
        'limitations': r'\b(weaknesses|limitations)\b',
        'references': r'\b(references|bibliography)\b',
        'figure_labels': r'\b(fig(?:ure)?\.?)\s*[1-9]\d*\s*[:.]',
        'table_labels': r'\btable\s*[1-9]\d*\s*[:.]',
        'letter_or_memo': r'\b(memorandum|memo|letter to|a letter)\b',
    }
    result = {**record, 'pages': len(texts), 'chars': len(text),
              'team_in_front': int(record['team'] in early),
              'team_in_official': int(record['team'] in official)}
    for field, pattern in sections.items():
        scope = early if field in ('summary_label', 'keywords', 'contents') else text
        result[field] = int(bool(re.search(pattern, scope, re.IGNORECASE)))
    headings = [line.strip() for page in texts[:3] for line in page.splitlines()
                if re.match(r'^\s*[1-9]\d*(?:\.\d+)*\s+\D', line) and len(line) < 115]
    result['opening_headings'] = ' | '.join(headings[:14])
    if len(text) < 1000 or not result['team_in_official']:
        raise ValueError(f'Unreadable or unmatched sample {record["team"]}')
    return result


def main():
    with (ROOT / 'index.csv').open(encoding='utf-8-sig', newline='') as file:
        rows = list(csv.DictReader(file))
    # PDFium's native handles belong to the calling thread. Each document is closed
    # before the next document is opened.
    results = [inspect(row) for row in rows]
    with (ROOT.parent / 'format_observations.csv').open('w', newline='', encoding='utf-8-sig') as file:
        writer = csv.DictWriter(file, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    for column in list(results[0])[8:-1]:
        print(column, sum(row[column] for row in results))
    print('pages', min(r['pages'] for r in results), max(r['pages'] for r in results))


if __name__ == '__main__':
    main()
