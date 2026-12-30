#!/usr/bin/env python3
"""Exercise the SQLite backup/restore helpers inserted by the release patcher.

This test extracts the pure helper functions from the patched backend so it can
run using only Python's standard library (the full web app is not imported).
"""
from __future__ import annotations

import ast
import datetime
import logging
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import uuid
from pathlib import Path


def fail(message: str) -> None:
    raise SystemExit(message)


if len(sys.argv) != 2:
    fail("Usage: test_database_backup_restore.py PATH_TO_PATCHED_MAIN_PY")

backend_path = Path(sys.argv[1])
tree = ast.parse(backend_path.read_text(encoding="utf-8"))
wanted = {
    "_DATABASE_BACKUP_DIR",
    "_DATABASE_BACKUP_RETENTION",
    "_DATABASE_RESTORE_MAX_BYTES",
    "_DATABASE_BACKUP_NAME_RE",
    "_prune_database_backups",
    "_create_database_backup",
    "_validate_database_backup",
    "_restore_database_file",
}
nodes = []
for node in tree.body:
    name = None
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        name = node.name
    elif isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name):
                name = target.id
                break
    if name in wanted:
        nodes.append(node)

found = set()
for node in nodes:
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name):
                found.add(target.id)
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        found.add(node.name)
missing = wanted - found
if missing:
    fail("Missing SQLite backup helpers: " + ", ".join(sorted(missing)))

with tempfile.TemporaryDirectory(prefix="xray-reseller-db-test-") as temp:
    root = Path(temp)
    namespace = {
        "Path": Path,
        "datetime": datetime.datetime,
        "timezone": datetime.timezone,
        "sqlite3": sqlite3,
        "os": os,
        "re": re,
        "uuid": uuid,
        "logging": logging,
        "DATA_DIR": root,
        "DB_PATH": root / "xray_reseller.db",
    }
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(backend_path), "exec"), namespace)

    # A minimal schema with the core tables and an active global administrator.
    con = sqlite3.connect(namespace["DB_PATH"])
    con.executescript(
        """
        CREATE TABLE users(
            id INTEGER PRIMARY KEY, username TEXT, display_name TEXT,
            password_hash TEXT, role TEXT, quota_gb INTEGER, active INTEGER, created_at TEXT
        );
        CREATE TABLE sessions(token_hash TEXT, user_id INTEGER, expires_at TEXT);
        CREATE TABLE settings(key TEXT, value TEXT);
        CREATE TABLE managed_clients(
            id INTEGER PRIMARY KEY, reseller_id INTEGER, email TEXT,
            client_label TEXT, inbound_id INTEGER, inbound_remark TEXT,
            quota_gb INTEGER, used_bytes INTEGER, remote_enabled INTEGER,
            status TEXT, created_at TEXT, updated_at TEXT
        );
        CREATE TABLE audit_log(id INTEGER PRIMARY KEY, actor_id INTEGER, action TEXT, target TEXT, details TEXT, created_at TEXT);
        CREATE TABLE auth_throttle(scope_hash TEXT, window_started INTEGER, attempts INTEGER, blocked_until INTEGER);
        CREATE TABLE usage_daily(id INTEGER PRIMARY KEY, client_id INTEGER, reseller_id INTEGER, day TEXT, used_bytes INTEGER, quota_gb INTEGER);
        CREATE TABLE qos_inbound_limits(inbound_id INTEGER PRIMARY KEY, port INTEGER, download_mbps REAL, upload_mbps REAL, active INTEGER, updated_at TEXT);
        CREATE TABLE marker(value TEXT);
        INSERT INTO users VALUES(1, 'admin', 'Admin', 'hash', 'admin', 100, 1, '2026-01-01');
        INSERT INTO settings VALUES('restore-test', 'snapshot-value');
        INSERT INTO marker VALUES('snapshot-value');
        """
    )
    con.commit()
    con.close()

    create_backup = namespace["_create_database_backup"]
    validate_backup = namespace["_validate_database_backup"]
    restore_database = namespace["_restore_database_file"]
    backup = create_backup("manual")

    assert backup.is_file(), "Backup file was not created."
    assert (backup.stat().st_mode & 0o777) == 0o600, "Backup file permissions must be 0600."
    backup_dir = namespace["_DATABASE_BACKUP_DIR"]
    assert (backup_dir.stat().st_mode & 0o777) == 0o700, "Backup directory permissions must be 0700."
    assert namespace["_DATABASE_BACKUP_NAME_RE"].fullmatch(backup.name), "Backup name did not match the safe filename pattern."
    validate_backup(backup)

    # Mutate the live DB, then restore and verify the snapshot's data returns.
    con = sqlite3.connect(namespace["DB_PATH"])
    con.execute("UPDATE settings SET value='changed' WHERE key='restore-test'")
    con.execute("UPDATE marker SET value='changed'")
    con.commit()
    con.close()
    restore_database(backup)

    con = sqlite3.connect(namespace["DB_PATH"])
    assert con.execute("SELECT value FROM settings WHERE key='restore-test'").fetchone()[0] == "snapshot-value"
    assert con.execute("SELECT value FROM marker").fetchone()[0] == "snapshot-value"
    con.close()

    # Reject corrupt files and valid SQLite databases without an active admin.
    corrupt = root / "corrupt.db"
    corrupt.write_bytes(b"not a sqlite database" * 20)
    try:
        validate_backup(corrupt)
    except ValueError:
        pass
    else:
        fail("A corrupt file unexpectedly passed backup validation.")

    no_admin = root / "no-admin.db"
    con = sqlite3.connect(no_admin)
    con.executescript(
        """
        CREATE TABLE users(
            id INTEGER PRIMARY KEY, username TEXT, display_name TEXT,
            password_hash TEXT, role TEXT, quota_gb INTEGER, active INTEGER, created_at TEXT
        );
        CREATE TABLE sessions(token_hash TEXT, user_id INTEGER, expires_at TEXT);
        CREATE TABLE settings(key TEXT, value TEXT);
        CREATE TABLE managed_clients(
            id INTEGER PRIMARY KEY, reseller_id INTEGER, email TEXT,
            client_label TEXT, inbound_id INTEGER, inbound_remark TEXT,
            quota_gb INTEGER, used_bytes INTEGER, remote_enabled INTEGER,
            status TEXT, created_at TEXT, updated_at TEXT
        );
        CREATE TABLE audit_log(id INTEGER PRIMARY KEY, actor_id INTEGER, action TEXT, target TEXT, details TEXT, created_at TEXT);
        CREATE TABLE auth_throttle(scope_hash TEXT, window_started INTEGER, attempts INTEGER, blocked_until INTEGER);
        CREATE TABLE usage_daily(id INTEGER PRIMARY KEY, client_id INTEGER, reseller_id INTEGER, day TEXT, used_bytes INTEGER, quota_gb INTEGER);
        CREATE TABLE qos_inbound_limits(inbound_id INTEGER PRIMARY KEY, port INTEGER, download_mbps REAL, upload_mbps REAL, active INTEGER, updated_at TEXT);
        INSERT INTO users VALUES(2, 'reseller', 'Reseller', 'hash', 'reseller', 10, 1, '2026-01-01');
        """
    )
    con.commit()
    con.close()
    try:
        validate_backup(no_admin)
    except ValueError as exc:
        assert "مدیر کل" in str(exc)
    else:
        fail("A database without an active global admin unexpectedly passed validation.")

    # Keep no more than the configured number of server-side backup files.
    for index in range(25):
        old = backup_dir / f"xray_reseller_manual_20200101_000000_{index:08x}.db"
        old.write_bytes(b"old")
        timestamp = 1_600_000_000 + index
        os.utime(old, (timestamp, timestamp))
    namespace["_prune_database_backups"]()
    retained = list(backup_dir.glob("xray_reseller_*.db"))
    assert len(retained) <= namespace["_DATABASE_BACKUP_RETENTION"], "Backup retention limit was not enforced."


print("PASS: SQLite snapshot, secure file permissions, validation, restore, corrupt/no-admin rejection, and backup retention.")
