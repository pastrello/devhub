"""Independent, deterministic Task #001 oracle executed ONLY inside a Linux sandbox.

Do not invoke this module directly on host when validating untrusted code.
The trusted launcher mounts this file and the candidate read-only in bubblewrap.
"""
import importlib.util
import json
import random
import re
import sys

PATTERN = re.compile(r'^[a-z0-9][a-z0-9-]{0,62}$')

def cases():
    values = [
        '', 'a', '1', '0', 'z', 'ia-01', 'ia-01-', 'ia--01',
        '-ia01', '--', '-', 'a--b', 'a-b-c', '123-456-7890',
        'alice123', 'bob456-789', 'jane.doe-456', 'foo_bar',
        'ABC', 'abcDEF', 'A', 'Ü', 'á', 'Ω', '💻', '\x00', 'abc\n',
        'a/b', 'a\\b', 'a b', 'a\tb', 'a@b', 'a:b', 'a.b', 'a$b',
        'A'*63, 'a'*63, 'a'*64, '1'*63, '1'*64, 'a'*62+'-',
        'a'*61+'--', 'a'*64+'-', 'a'*62+'Z', 'z'*62+'9',
    ]
    rng = random.Random(700101)
    alphabet = 'abz09-_.AZ @'
    for _ in range(96):
        n = rng.choice([0, 1, 2, 3, 7, 32, 62, 63, 64, 65, 80])
        values.append(''.join(rng.choice(alphabet) for _ in range(n)))
    return values

def main():
    # This import can execute attacker-controlled module-level Python.
    # It must NEVER run outside the external bubblewrap security boundary.
    spec = importlib.util.spec_from_file_location('candidate', '/work/candidate.py')
    if spec is None or spec.loader is None:
        raise RuntimeError('Missing candidate in isolated filesystem')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    validator = getattr(module, 'validate_worker_id', None)
    if not callable(validator):
        raise RuntimeError('No validate_worker_id callable')
    failures = []
    total = 0
    failed = 0
    for value in cases():
        expected = PATTERN.fullmatch(value) is not None
        total += 1
        try:
            actual = validator(value)
            passed = type(actual) is bool and actual == expected
        except Exception:
            passed = False
        if not passed:
            failed += 1
            if len(failures) < 12:
                failures.append({'input_repr': repr(value)[:100], 'expected': expected})
    print(json.dumps({'schema': 1, 'total_cases': total,
                      'failed_cases': failed, 'examples': failures,
                      'all_passed': failed == 0}, separators=(',', ':')))

if __name__ == '__main__':
    main()
