from __future__ import annotations

import argparse
from pathlib import Path

from burnflow.config import AppPaths
from burnflow.generator import BurnOrderGenerator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='Generate burn order Excel from source Excel.')
    parser.add_argument(
        '--source',
        required=False,
        help='Path to the source Excel file in .xlsx format.',
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if not args.source:
        raise SystemExit('Please provide --source for CLI mode, or use the React UI by starting `uvicorn server:app --reload --host 0.0.0.0 --port 8000` and `npm run dev` inside `frontend`.')

    paths = AppPaths.from_project_root(Path(__file__).resolve().parent)
    paths.ensure_directories()

    generator = BurnOrderGenerator(paths)
    output_paths = generator.generate(Path(args.source).resolve())

    for output_path in output_paths:
        print(f'Generated file: {output_path}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
