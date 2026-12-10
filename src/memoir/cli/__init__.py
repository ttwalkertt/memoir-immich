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
    interview = groups.add_parser("interview").add_subparsers(
        dest="action", required=True
    )
    interview.add_parser(
        "start", help="Start a session for one Immich photograph"
    ).add_argument("asset", type=UUID)
    interview.add_parser(
        "show", help="Display the private saved transcript and assertions"
    ).add_argument("session", type=UUID)
    interview.add_parser(
        "assertions",
        help="List assertions, review revisions and quoted evidence locally",
    ).add_argument("session", type=UUID)
    for decision in ("confirm", "reject", "correct"):
        cmd = interview.add_parser(
            decision, help=f"{decision.capitalize()} an assertion locally"
        )
        cmd.add_argument("session", type=UUID)
        cmd.add_argument("assertion", type=UUID)
        cmd.add_argument("--after", type=int, help="Expected current review revision")
        cmd.add_argument(
            "--request-id", type=UUID, help="Stable ID for replaying this review"
        )
    for action in ("reply", "retry"):
        cmd = interview.add_parser(action)
        cmd.add_argument("session", type=UUID)
        cmd.add_argument(
            "--send-context",
            action="store_true",
            required=True,
            help="Authorize sending this session’s context and photograph to the provider",
        )
        if action == "reply":
            cmd.add_argument(
                "--request-id",
                type=UUID,
                help="Stable ID for replaying this submission",
            )
            cmd.add_argument(
                "--after", type=int, help="Expected number of submitted turns"
            )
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
