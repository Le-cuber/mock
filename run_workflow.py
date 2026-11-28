"""Run each named MCM/ICM solution independently with the local Codex CLI."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from subprocess import run
import re
import shutil


ROOT = Path(__file__).resolve().parent
STAGES = ('01_read', '02_analyse', '03_model', '04_code', '05_write', '06_reverse')


def run_stage(codex, problem, run_dir, stage, number, prior, additional=''):
    stage_dir = run_dir / f'{number:02}_{stage[3:]}'
    stage_dir.mkdir(exist_ok=True)
    handoff = stage_dir / 'handoff.md'
    instructions = (ROOT / stage / 'AGENTS.md').read_text(encoding='utf-8')
    earlier = '\n'.join(str(path) for path in prior) or '(none)'
    prompt = f'''Problem: {problem}
Run folder: {run_dir}
Create or modify artifacts only in {stage_dir}. Earlier artifacts are read-only.
Look for problem attachments beside the problem file. The reusable award-paper review is at {ROOT / '01_read' / 'format_guide.md'}.
Reference data outside this run may describe an earlier practice problem. Check that it applies before reuse.
Prior handoffs (read the relevant artifacts they reference):
{earlier}
Role instructions:
{instructions}
{additional}
Write the handoff to {handoff}. Include concrete file paths, evidence, unresolved issues and reproducibility commands. Do the work using tools before writing the handoff.
'''
    with (stage_dir / 'codex.log').open('w', encoding='utf-8') as log:
        result = run([codex, 'exec', '--skip-git-repo-check', '--sandbox', 'workspace-write',
                      '--color', 'never', '--cd', str(ROOT), '--', '-'],
                     input=prompt, encoding='utf-8', stdout=log, stderr=log, check=False)
    if result.returncode or not handoff.is_file() or not handoff.stat().st_size:
        raise RuntimeError(f'{run_dir.name}/{stage_dir.name} failed. See {stage_dir / "codex.log"}')
    return handoff


def run_solution(codex, problem, run_dir):
    prior = []
    for number, stage in enumerate(STAGES, 1):
        prior.append(run_stage(codex, problem, run_dir, stage, number, prior))
    prior.append(run_stage(codex, problem, run_dir, '05_write', 7, prior,
                           'Revise the complete paper and figures based on the reverse review. Record all changes.'))
    return run_stage(codex, problem, run_dir, '06_reverse', 8, prior,
                     'Verify the revised paper and list any remaining human decisions in the handoff.')


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('problem', type=Path)
    parser.add_argument('--runs', nargs='+', default=['practice'])
    parser.add_argument('--parallel', type=int, default=3)
    parser.add_argument('--list', action='store_true', help='Show stage order without starting Codex')
    args = parser.parse_args()
    if not args.problem.is_file():
        parser.error(f'Problem does not exist: {args.problem}')
    if len(set(name.lower() for name in args.runs)) != len(args.runs) or any(
        not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', name) for name in args.runs
    ):
        parser.error('Run names must be distinct and contain letters, numbers, hyphens or underscores')
    if args.parallel < 1:
        parser.error('--parallel must be positive')
    folders = [ROOT / 'runs' / name for name in args.runs]
    if args.list:
        print(' -> '.join(STAGES + ('write revision', 'reverse recheck')))
        print('\n'.join(map(str, folders)))
        return
    if existing := [folder for folder in folders if folder.exists()]:
        parser.error(f'Use a new run name. Existing run: {existing[0]}')
    codex = shutil.which('codex')
    if not codex:
        parser.error('An authenticated Codex CLI must be on PATH')
    for folder in folders:
        folder.mkdir(parents=True)
    failures = []
    with ThreadPoolExecutor(max_workers=min(args.parallel, len(folders))) as pool:
        jobs = [pool.submit(run_solution, codex, args.problem.resolve(), folder) for folder in folders]
        for job in jobs:
            try:
                print(job.result())
            except RuntimeError as exc:
                failures.append(str(exc))
    if failures:
        raise SystemExit('\n'.join(failures))


if __name__ == '__main__':
    main()
