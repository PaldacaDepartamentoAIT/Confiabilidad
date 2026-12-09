import base64
import shutil
from io import StringIO
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from django.core.management import call_command
from django.test import override_settings
from psycopg import sql

from apps.backups.services import database_url_from_settings, parse_pg_url
from apps.core.models import DemoRecord

pytestmark = pytest.mark.django_db(transaction=True)


def _db_url(base_url: str, dbname: str) -> str:
    t = parse_pg_url(base_url)
    auth = f"{t.user}:{t.password}@" if t.password else (f"{t.user}@" if t.user else "")
    return f"postgres://{auth}{t.host}:{t.port}/{dbname}"


@pytest.mark.skipif(
    not (shutil.which("pg_dump") and shutil.which("pg_restore")),
    reason="pg_dump and pg_restore are required for PostgreSQL E2E test",
)
def test_e2e_cli_encrypted_backup_and_clean_db_restore(tmp_path: Path) -> None:
    marker = f"e2e-{uuid4().hex[:8]}"
    DemoRecord.objects.create(label=marker, source="e2e")
    key = "e2e-k1:" + base64.b64encode(b"\x09" * 32).decode("ascii")
    source_url = database_url_from_settings()
    clean_db = f"clean_e2e_{uuid4().hex[:8]}"
    admin_url, clean_url = _db_url(source_url, "postgres"), _db_url(source_url, clean_db)
    with psycopg.connect(admin_url, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(clean_db)))
    try:
        with override_settings(
            BACKUP_STORAGE_BACKEND="filesystem",
            BACKUP_LOCAL_DIR=str(tmp_path / "external_e2e"),
            BACKUP_ENCRYPTION_ACTIVE_KEY=key,
            BACKUP_ENCRYPTION_LEGACY_KEYS=[],
        ):
            call_command("db_backup", "backup", stdout=StringIO())
            out_list = StringIO()
            call_command("db_backup", "list", "--source", "external", stdout=out_list)
            assert "e2e-k1" in out_list.getvalue()
            call_command("db_backup", "restore", "--target-database-url", clean_url)
            out_verify = StringIO()
            call_command("db_backup", "verify-restore", stdout=out_verify)
            assert "Verified restore for backup" in out_verify.getvalue()
        with psycopg.connect(clean_url) as conn, conn.cursor() as cur:
            cur.execute("SELECT label FROM core_demorecord WHERE label = %s", (marker,))
            assert cur.fetchone() == (marker,)
        with psycopg.connect(admin_url) as conn, conn.cursor() as cur:
            cur.execute("SELECT datname FROM pg_database WHERE datname LIKE 'restore_verify_%'")
            assert cur.fetchall() == []
    finally:
        with psycopg.connect(admin_url, autocommit=True) as conn:
            conn.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(clean_db))
            )
