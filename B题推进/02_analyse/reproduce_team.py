"""Replay the unmodified team solver with portable inputs and output paths."""
from argparse import ArgumentParser
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / '00_inputs'
TEAM_CODE = INPUTS / 'team/code'
OUTPUT = Path(__file__).resolve().parent / 'reruns'
sys.path.insert(0, str(ROOT / '.deps'))
sys.dont_write_bytecode = True


def import_source(name, filename):
    spec = spec_from_file_location(name, TEAM_CODE / filename)
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['baseline', 'kinematics', 'sched', 'mc', 'repair'])
    options, extra = parser.parse_known_args()
    day = '2026-10-11'
    out = OUTPUT / options.mode
    out.mkdir(parents=True, exist_ok=True)
    mode = options.mode
    data = INPUTS / 'official'
    if mode == 'baseline':
        module = import_source('team_base', 'code_01_ladle_scheduling_solver_v3.py')
        sys.argv = [sys.argv[0], '--date', day, '--max-heats', '75', '--det-time', '60',
                    '--data-root', str(data), '--output', str(out), *extra]
    else:
        filename = ('code_06_scenario3_disruption_repair_v1.py' if mode == 'repair' else
                    'code_05_scenario2_kinematics_stochastic_v1.py')
        module = import_source('team_experiment', filename)
        load_solver = module.load_solver

        def portable_solver():
            solver = load_solver()
            solver.set_data_root(data)
            return solver

        module.load_solver = portable_solver
        module.OUT = out
        if mode == 'kinematics':
            (out / '_baseline' / f'{day}_cjl_v3_75heats_det').mkdir(parents=True, exist_ok=True)
        mode_arguments = [] if mode == 'repair' else ['--phase', mode]
        sys.argv = [sys.argv[0], '--date', day, '--max-heats', '30', *mode_arguments, *extra]
    module.main()


if __name__ == '__main__':
    main()
