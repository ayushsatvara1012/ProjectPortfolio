"""Regression tests for SQLAlchemy/Alembic psycopg2 dialect selection.

SQLAlchemy 2.1+ defaults bare ``postgresql://`` URLs to ``psycopg`` (v3),
whereas the engine ships ``psycopg2-binary``. Both Alembic environments must
normalize bare Postgres URLs to ``postgresql+psycopg2://`` and preserve
percent-encoded characters across configparser interpolation.
"""
from __future__ import annotations

import io
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from db.sqlalchemy_url import normalize_psycopg2_url

_ENGINE_ROOT = Path(__file__).resolve().parent.parent


def test_normalize_psycopg2_url_rewrites_bare_schemes():
    assert (
        normalize_psycopg2_url("postgresql://user:p%40ss@host:5432/db?sslmode=require")
        == "postgresql+psycopg2://user:p%40ss@host:5432/db?sslmode=require"
    )
    assert (
        normalize_psycopg2_url("postgres://user:pass@host/db")
        == "postgresql+psycopg2://user:pass@host/db"
    )


def test_normalize_psycopg2_url_preserves_explicit_drivers_and_other_dialects():
    already_psycopg2 = "postgresql+psycopg2://user:pass@host/db"
    assert normalize_psycopg2_url(already_psycopg2) == already_psycopg2

    other_driver = "postgresql+asyncpg://user:pass@host/db"
    assert normalize_psycopg2_url(other_driver) == other_driver

    sqlite_url = "sqlite:///tmp/test.db"
    assert normalize_psycopg2_url(sqlite_url) == sqlite_url


def test_control_plane_alembic_sets_psycopg2_driver(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://user:p%40ss@db.example.com:5432/postgres?sslmode=require",
    )
    buf = io.StringIO()
    cfg = Config(str(_ENGINE_ROOT / "alembic.ini"), stdout=buf)
    cfg.attributes["configure_logger"] = False

    command.upgrade(cfg, "head", sql=True)

    resolved = make_url(cfg.get_main_option("sqlalchemy.url"))
    assert resolved.drivername == "postgresql+psycopg2"
    assert resolved.password == "p@ss"

    engine = create_engine(resolved)
    assert engine.dialect.driver == "psycopg2"
    engine.dispose()


def test_dataplane_alembic_sets_psycopg2_driver():
    buf = io.StringIO()
    cfg = Config(str(_ENGINE_ROOT / "alembic_dataplane.ini"), stdout=buf)
    cfg.attributes["configure_logger"] = False
    cfg.set_main_option(
        "sqlalchemy.url",
        "postgres://user:p%%40ss@db.example.com:5432/tenant?sslmode=require",
    )

    command.upgrade(cfg, "head", sql=True)

    resolved = make_url(cfg.get_main_option("sqlalchemy.url"))
    assert resolved.drivername == "postgresql+psycopg2"
    assert resolved.password == "p@ss"

    engine = create_engine(resolved)
    assert engine.dialect.driver == "psycopg2"
    engine.dispose()
