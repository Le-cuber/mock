"""Preserve the contest and teammate inputs with a provenance manifest."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import csv

WORK = Path(__file__).resolve().parent / '00_inputs'
DOWNLOADS = Path('C:/Users/86152/Downloads')
DESKTOP = Path('C:/Users/86152/Desktop/美赛')
PRIOR = Path('C:/Users/86152/Documents/ChatGPT/美赛')
OFFICIAL = Path('D:/小项目/美赛/2027年电子科大美赛模拟赛竞赛题目.zip')


def main():
    records = []

    def preserve(name, origin, data):
        path = WORK.joinpath(*name.parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            if path.read_bytes() != data:
                raise ValueError(f'The snapshot changed: {path}')
        else:
            path.write_bytes(data)
        records.append((name.as_posix(), origin, len(data), sha256(data).hexdigest()))

    with ZipFile(DESKTOP / '模型/总.zip') as team:
        for item in team.infolist():
            path = PurePosixPath(item.filename)
            if not item.is_dir() and path.parts[0] == '总' and '..' not in path.parts:
                preserve(PurePosixPath('team', *path.parts[1:]), f'{team.filename}#{item.filename}', team.read(item))

    with ZipFile(OFFICIAL) as source:
        for item in source.infolist():
            path = PurePosixPath(item.filename)
            if not item.is_dir() and any(part.startswith('B题：炼钢') for part in path.parts[:-1]):
                preserve(PurePosixPath('official', path.name), f'{OFFICIAL}#{item.filename}', source.read(item))

    copies = [
        (PRIOR / 'B题行车调度模型初稿.md', 'prior'),
        (DESKTOP / '模型/Model_01_蒋正杨_v3.md(1).txt', 'teammate'),
        (DESKTOP / '模型/code_03_cjl_v2.py', 'teammate'),
        (DESKTOP / '模型/requirements.txt', 'teammate'),
        (DESKTOP / '问题汇总/change_01_number_alignment_2026-11-28_v1.md', 'teammate'),
        (DOWNLOADS / 'model_01_cjl_v1.pdf', 'teammate'),
        (DOWNLOADS / '新建 DOC 文档(1).doc', 'teammate'),
        (DOWNLOADS / '2025_E题论文.pdf', 'reference'),
    ]
    for source, group in copies:
        preserve(PurePosixPath(group, source.name), str(source), source.read_bytes())

    with (WORK / 'manifest.csv').open('w', newline='', encoding='utf-8-sig') as file:
        writer = csv.writer(file)
        writer.writerow(['snapshot', 'source', 'bytes', 'sha256'])
        writer.writerows(records)
    for official in (WORK / 'official').iterdir():
        team_path = WORK / 'team/data' / official.name
        if not team_path.is_file() or team_path.read_bytes() != official.read_bytes():
            raise ValueError(f'Official and team data differ: {official.name}')
    print(f'{len(records)} files. Official B inputs match the team archive byte for byte.')


if __name__ == '__main__':
    main()
