"""Runs every offline test in this repository (no game, no Mantella, no network) and lists the ones that failed.
usage: py -3.11 tools/run_tests.py [words of a test's path ...]   (no words: all of them)
Needs Python 3.11 and the packages in tools/test-requirements.txt. Used by the GitHub workflow "Tests"."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUB, BACKEND = ROOT / 'Integration Hub' / 'server', ROOT / 'Direct AI Connect' / 'Source' / 'backend'
TIMEOUT_SECONDS = 600
# (folder the test runs in, pattern of the test files, arguments)
SUITES = [
    (HUB, 'tests/test_*.py', [str(HUB)]),
    (BACKEND, 'tests/test_*.py', [str(BACKEND)]),
    *[(ROOT / module, pattern, []) for module, pattern in (
        ('Arousal', 'test/check_*.py'), ('Followers', 'test/check_*.py'), ('Knowledge', 'tests/test_*.py'), ('Missives', 'tests/test_*.py'),
        ('OStim Expansion', 'test/check_consent.py'), ('OStim Expansion', 'test/check_realism.py'), ('OStim Expansion', 'test/test_*.py'),
        ('OStim Expansion', 'test/simulate_affection.py'), ('Quests', 'tests/test_*.py'), ('Relationships', 'test/test_*.py'),
        ('Survival', 'test/check_*.py'),
        ('Touch', 'test/check_*.py'), ('World', 'test/check_*.py'), ('World', 'test/simulate_events.py'), ('World', 'test/token_budget.py'))],
]


def find_tests(words):
    """[(folder, test file, arguments)], only those whose path holds every word."""
    found = [(folder, test, arguments) for folder, pattern, arguments in SUITES for test in sorted(folder.glob(pattern))]
    return [entry for entry in found if all(word.lower() in str(entry[1]).lower() for word in words)]


def run_test(folder, test, arguments):
    """(passed, output) of one test file in its own process."""
    environment = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    try:
        run = subprocess.run([sys.executable, str(test), *arguments], cwd=folder, env=environment, capture_output=True,
                             encoding='utf-8', errors='replace', timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        return False, f'still running after {TIMEOUT_SECONDS} seconds'
    output = run.stdout + run.stderr
    return run.returncode == 0 and not any(line.startswith('FAIL') for line in output.splitlines()), output


def main():
    tests, failed = find_tests(sys.argv[1:]), []
    if not tests:
        sys.exit('no test matches')
    for folder, test, arguments in tests:
        passed, output = run_test(folder, test, arguments)
        name = test.relative_to(ROOT).as_posix()
        print(('ok    ' if passed else 'FAILED') + ' ' + name, flush=True)
        if not passed:
            failed.append(name)
            lines = output.splitlines()
            print('\n'.join('    ' + line for line in [*(l for l in lines if l.startswith('FAIL')), *lines[-15:]]), flush=True)
    print(f'\n{len(tests) - len(failed)} of {len(tests)} test files passed')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
