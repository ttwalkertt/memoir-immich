import argparse
import json
import logging
import sqlite3
import sys

from alembic.util import CommandError
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from memoir.config import Settings
from memoir.domain.interview import InterviewError
from memoir.integrations.immich.client import ImmichError, connect
from memoir.integrations.llm.openai import ModelError
from memoir.repositories.database import database_status, initialize
from memoir.tools.photos import PhotoTools


def doctor(settings: Settings) -> int:
    print("Configuration valid.")
    state = database_status(settings.database)
    print(f"Database {state}." + (" Run memoir db init." if state != "ready" else ""))
    if not settings.url:
        print(
            "Immich skipped. Set IMMICH_URL, IMMICH_API_KEY and IMMICH_REPOSITORY_ID."
        )
    else:
        with connect(settings) as media:
            print(f"Immich {media.version} authenticated.")
    return 0 if state == "ready" else 1


def show_photos(media: PhotoTools, args: argparse.Namespace) -> None:
    if args.action == "asset":
        print(media.asset(args.id).model_dump_json(indent=2))
    else:
        photos = media.assets(args.limit)
        if not photos:
            print("No accessible still photographs found.")
        for photo in photos:
            print(f"{photo.reference.asset_id}  {json.dumps(photo.filename)}")


def run(args: argparse.Namespace) -> int:
    try:
        settings = Settings.load()
    except ValidationError as exc:
        fields = ", ".join(
            str(e["loc"][0]) if e["loc"] else "related settings"
            for e in exc.errors(include_input=False)
        )
        print(f"Invalid configuration ({fields}). Check .env.example.", file=sys.stderr)
        return 2
    logging.basicConfig(level=settings.log_level)
    for name in ("httpx", "httpcore", "sqlalchemy", "alembic"):
        logging.getLogger(name).setLevel(logging.WARNING)
    try:
        if args.group == "interview":
            from memoir.cli.interview import run_interview

            return run_interview(settings, args)
        if args.group == "smoke":
            from memoir.smoke import run_smoke

            return run_smoke(settings)
        if args.group == "doctor":
            return doctor(settings)
        if args.group == "db":
            initialize(settings.database)
            print("Memoir database initialized.")
        else:
            with connect(settings) as media:
                if args.action == "status":
                    print(f"Immich {media.version} authenticated.")
                else:
                    show_photos(media, args)
    except (InterviewError, ImmichError, ModelError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (CommandError, SQLAlchemyError, sqlite3.Error, OSError, ValueError):
        print(
            "Local operation failed. Check database schema, path, permissions and TLS settings.",
            file=sys.stderr,
        )
        return 1
    return 0
