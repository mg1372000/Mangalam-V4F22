"""Connection helper for Mangalam's future completed-BMR archive database.

This module is deliberately not wired into application routes yet. No batch is
copied, moved, deleted, or redirected by importing this module.
"""
import os

import psycopg
from psycopg.rows import dict_row


def archive_db():
    """Open a connection to the separately configured archive PostgreSQL DB.

    Set ARCHIVE_DATABASE_URL in the server environment. It may point to
    localhost initially and to a separate office PC later. There is
    intentionally no fallback to the active database: a missing archive
    configuration must fail closed rather than send archive operations to the
    production database by mistake.
    """
    dsn = (os.getenv("ARCHIVE_DATABASE_URL") or "").strip()
    if not dsn:
        raise RuntimeError(
            "ARCHIVE_DATABASE_URL is not configured; archive database access "
            "is unavailable."
        )

    return psycopg.connect(
        dsn,
        row_factory=dict_row,
        connect_timeout=5,
        options="-c timezone=Asia/Kolkata",
    )
