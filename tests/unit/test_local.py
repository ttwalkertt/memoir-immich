import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from memoir.cli import main
from memoir.config import Settings
from memoir.integrations.llm import ConversationModel, Message, Reply, Turn
from memoir.repositories.database import database_status


@pytest.mark.parametrize(
    "env",
    [
        {"IMMICH_URL": "http://photos.invalid/api"},
        {"IMMICH_API_KEY": "secret-value"},
        {"IMMICH_CA_FILE": "/missing.pem"},
        {"MEMOIR_LOG_LEVEL": "all"},
        {"MEMOIR_LLM_MODEL": "example"},
        {"IMMICH_ASSET_IDS": "bad-id"},
    ],
)
def test_invalid_configuration(env):
    with pytest.raises(ValidationError):
        Settings.load(env)


@pytest.mark.parametrize(
    "url",
    [
        "http://photos.invalid/api",
        "https://user:pass@photos.invalid/api",
        "https://photos.invalid/api?token=value",
        "https://photos.invalid",
    ],
)
def test_secure_origin(url):
    with pytest.raises(ValidationError):
        Settings.load(
            {
                "IMMICH_URL": url,
                "IMMICH_API_KEY": "synthetic",
                "IMMICH_REPOSITORY_ID": str(uuid4()),
            }
        )


def test_cli_database_and_doctor(capsys):
    path = Settings.load().database
    assert main(["doctor"]) == 1
    assert not path.exists()
    assert main(["db", "init"]) == main(["db", "init"]) == 0
    assert database_status(path) == "ready"
    with sqlite3.connect(path) as connection:
        row = (uuid4().hex, uuid4().hex, uuid4().hex)
        connection.execute("INSERT INTO media_reference VALUES (?,?,?)", row)
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO media_reference VALUES (?,?,?)", (uuid4().hex, *row[1:])
            )
    assert main(["doctor"]) == 0
    assert "Immich skipped" in capsys.readouterr().out
    assert main(["immich", "status"]) == 1


def test_cli_errors_redacted(monkeypatch, capsys):
    monkeypatch.setenv("IMMICH_API_KEY", "private-marker")
    assert main(["doctor"]) == 2
    assert "private-marker" not in capsys.readouterr().err


def test_preserve_unrelated_database(tmp_path: Path):
    path = Settings.load().database
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE unrelated (id INTEGER)")
    assert main(["db", "init"]) == 1
    assert database_status(path) == "unrecognized schema"


def test_provider_double():
    class Echo:
        def respond(self, turn: Turn) -> Reply:
            return Reply(text=turn.context[-1].text, structured={"synthetic": True})

    model: ConversationModel = Echo()
    assert (
        model.respond(Turn(context=[Message(role="user", text="hello")])).text
        == "hello"
    )


def test_doctor_with_missing_dependency(monkeypatch, capsys):
    from importlib.metadata import PackageNotFoundError

    def unavailable(name):
        raise PackageNotFoundError(name)

    monkeypatch.setattr("memoir.cli.version", unavailable)
    assert main(["doctor"]) == 1
    assert "httpx missing" in capsys.readouterr().out
