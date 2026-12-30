#!/usr/bin/env python3
"""Generate an importable question set with the common grounded local pipeline."""
import argparse
import json
import os
from pathlib import Path
import generator


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--pdf', required=True)
    parser.add_argument('--key', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--jurisdiction', default='')
    parser.add_argument('--testsize', type=int, default=None)
    parser.add_argument('--passmark', type=int, default=0)
    parser.add_argument('--n', type=int, default=120)
    parser.add_argument('--model', default=os.environ.get('AC7_MODEL', 'local-model'))
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    output = Path(args.out)
    if output.exists() or output.is_symlink():
        raise SystemExit('Output already exists; choose a new path to preserve the existing set.')
    meta = {'key': args.key, 'name': args.name, 'jurisdiction': args.jurisdiction}
    if args.testsize is not None:
        meta['testSize']=args.testsize
    if args.passmark:
        meta['passMark']=args.passmark
    dataset = generator.run_full(pdf_bytes=Path(args.pdf).read_bytes(), meta=meta, model=args.model, target=args.n)
    if len(dataset['questions']) < dataset['testSize']:
        raise SystemExit('Not enough grounded questions for requested test size; reduce --testsize or retry.')
    # Do not include workstation paths, PDF filenames or model IDs in portable metadata.
    serialized = json.dumps(dataset, ensure_ascii=False, indent=2)
    # Exclusive creation also protects against an output appearing while generation ran.
    with output.open('x', encoding='utf-8') as file:
        file.write(serialized)
    print('Question set generated. Review against the official handbook before use.')


if __name__ == '__main__':
    main()
