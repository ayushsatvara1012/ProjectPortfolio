"""SQLAlchemy URL helpers shared by Alembic environments."""

from __future__ import annotations


def normalize_psycopg2_url(url: str) -> str:
    """Force bare ``postgres(ql)://`` URLs onto the ``psycopg2`` DBAPI dialect.

    SQLAlchemy 2.1+ changed the default driver for bare ``postgresql://`` URLs
    from ``psycopg2`` to ``psycopg`` (v3), whereas this engine ships
    ``psycopg2-binary``. Explicit driver schemes (e.g. ``postgresql+psycopg2://``)
    and non-Postgres URLs are returned unchanged.
    """
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url
