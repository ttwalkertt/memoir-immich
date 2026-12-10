from contextlib import closing
from pathlib import Path
from sqlite3 import connect as sqlite_connect

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import URL, create_engine, inspect


def migration_config() -> Config:
    config = Config()
    config.set_main_option("script_location", "memoir.repositories:migrations")
    return config


def database_status(path: Path) -> str:
    if not path.exists():
        return "missing"
    with closing(sqlite_connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        tables = {
            row[0]
            for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if not tables:
            return "empty"
        if not {"alembic_version", "media_reference"}.issubset(tables):
            return "unrecognized schema"
        versions = list(db.execute("SELECT version_num FROM alembic_version"))
    head = ScriptDirectory.from_config(migration_config()).get_current_head()
    return "ready" if versions == [(head,)] else "migration required"


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.touch(mode=0o600, exist_ok=True)
    engine = create_engine(URL.create("sqlite", database=str(path.resolve())))
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            tables = inspect(connection).get_table_names()
            if tables and "alembic_version" not in tables:
                raise ValueError("Unrecognized database")
            config = migration_config()
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            connection.commit()
    finally:
        engine.dispose()
