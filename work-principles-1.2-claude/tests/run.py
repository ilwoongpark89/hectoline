"""Run each try. A try that cannot run here counts as not run, never as passed.

    python3 tests/run.py [TRY...]
"""
import importlib
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import harness  # noqa: E402

MODULES = ['t_entry', 't_result', 't_look', 't_guard', 't_box']


def main(argv):
    only, ran, missed = set(argv), 0, 0
    for name in MODULES:
        module = importlib.import_module(name)
        for key in sorted(k for k in vars(module) if k.startswith('t_')):
            if only and key not in only:
                continue
            ran += 1
            try:
                print('ok   %s: %s' % (key, vars(module)[key]()), flush=True)
            except Exception:
                missed += 1
                print('MISS %s\n%s' % (key, traceback.format_exc()), flush=True)
            for work in harness.WORKS[:]:
                work.close()
                harness.WORKS.remove(work)
    print('%d tries ran, %d missed, tool %s' % (ran, missed, harness.TOOL))
    return 1 if missed or not ran else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
