#!/usr/bin/env python3
"""List disposable Python bytecode caches. No user data, logs or generated sets are removed.

    python tools/clean.py           # preview only
    python tools/clean.py --apply   # remove only recognized bytecode files, no recursive deletion
"""
import argparse
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
CACHE_DIRS = ('__pycache__', 'tools/__pycache__', 'tests/__pycache__')


def clean(base, apply=False):
    base = Path(base).resolve(); failures = 0; count = 0
    for relative in CACHE_DIRS:
        directory = base / relative
        if not directory.is_dir() or directory.is_symlink() or directory.resolve() != directory:
            continue
        for candidate in directory.glob('*.pyc'):
            if not candidate.is_file() or candidate.is_symlink() or candidate.resolve().parent != directory:
                continue
            if not apply:
                print('Would remove:', candidate.relative_to(base)); count += 1; continue
            try:
                candidate.unlink(); count += 1; print('Removed:', candidate.relative_to(base))
            except OSError:
                failures += 1; print('Could not remove:', candidate.relative_to(base))
        if apply:
            try: directory.rmdir()
            except OSError: pass  # Nonempty/unrecognized files are intentionally retained.
    print(f'{"Removed" if apply else "Would remove"} {count} bytecode file(s); {failures} failure(s).')
    print('Imported handbooks, generated question sets, images, logs and learner data are always retained.')
    return 1 if failures else 0


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--apply',action='store_true')
    return clean(BASE,parser.parse_args().apply)


if __name__ == '__main__':
    raise SystemExit(main())
