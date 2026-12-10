import argparse
import sys
from collections.abc import Sequence
from importlib.metadata import PackageNotFoundError, version
from uuid import UUID


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(prog="memoir")
    groups = cli.add_subparsers(dest="group", required=True)
    groups.add_parser("doctor")
    groups.add_parser(
        "smoke",
        help="Run live diagnostics and send one Immich preview to the configured model",
    ).add_argument(
        "--send-one-photo",
        action="store_true",
        required=True,
        help="authorize external analysis for this run",
    )
    groups.add_parser("db").add_subparsers(dest="action", required=True).add_parser(
        "init"
    )
    media = groups.add_parser("immich").add_subparsers(dest="action", required=True)
    media.add_parser("status")
    media.add_parser("assets").add_argument(
        "--limit", type=int, default=5, choices=range(1, 26)
    )
    media.add_parser("asset").add_argument("id", type=UUID)
    return cli


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.group == "doctor":
        missing = False
        for package in ("alembic", "httpx", "pydantic", "sqlalchemy"):
            try:
                print(f"{package} {version(package)}")
            except PackageNotFoundError:
                print(f"{package} missing. Run uv sync --locked.")
                missing = True
        if missing:
            return 1
    try:
        from memoir.cli.commands import run

        return run(args)
    except ModuleNotFoundError:
        print("Missing runtime dependency. Run uv sync --locked.", file=sys.stderr)
        return 1
