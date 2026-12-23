"""Ordered SQL migrations for SQLite: apply once, verify they have not changed, roll back on failure.

Each migration is a version string and some SQL. Applied versions are recorded with a checksum of the
SQL, so editing a migration that already ran is an error instead of a silent divergence between
environments. Every migration runs inside its own transaction: a failure leaves the schema as it was
and the version unrecorded.
"""
from __future__ import annotations

import hashlib
import sqlite3
import time


class MigrationError(Exception):
    pass


class Migrator:
    def __init__(self, connection: sqlite3.Connection, table: str = "schema_migrations"):
        if not isinstance(connection, sqlite3.Connection):
            raise TypeError("connection must be a sqlite3.Connection")
        self.connection = connection
        self.table = table
        self._migrations: dict[str, str] = {}
        self.connection.execute(
            f"CREATE TABLE IF NOT EXISTS {table} ("
            "version TEXT PRIMARY KEY, checksum TEXT NOT NULL, applied_at REAL NOT NULL)"
        )
        self.connection.commit()

    def add(self, version: str, sql: str) -> None:
        if not isinstance(version, str) or not version:
            raise MigrationError("a version must be a non-empty string")
        if not isinstance(sql, str) or not sql.strip():
            raise MigrationError("a migration needs SQL")
        if version in self._migrations:
            raise MigrationError(f"duplicate migration version {version!r}")
        self._migrations[version] = sql

    @staticmethod
    def _checksum(sql: str) -> str:
        return hashlib.sha256(" ".join(sql.split()).encode("utf-8")).hexdigest()

    def applied(self) -> dict[str, str]:
        rows = self.connection.execute(f"SELECT version, checksum FROM {self.table}").fetchall()
        return {version: checksum for version, checksum in rows}

    def pending(self) -> list[str]:
        done = self.applied()
        for version, checksum in done.items():
            if version in self._migrations and self._migrations[version] is not None:
                if self._checksum(self._migrations[version]) != checksum:
                    raise MigrationError(
                        f"migration {version!r} changed after it was applied")
        return sorted(version for version in self._migrations if version not in done)

    def apply(self) -> list[str]:
        done = []
        for version in self.pending():
            sql = self._migrations[version]
            checksum = self._checksum(sql)
            try:
                self.connection.executescript("BEGIN;\n" + sql + "\nCOMMIT;")
                self.connection.execute(
                    f"INSERT INTO {self.table}(version, checksum, applied_at) VALUES (?, ?, ?)",
                    (version, checksum, time.time()),
                )
                self.connection.commit()
            except sqlite3.Error as exc:
                self.connection.rollback()
                raise MigrationError(f"migration {version!r} failed: {exc}") from None
            done.append(version)
        return done

    def status(self) -> list[tuple[str, bool]]:
        done = self.applied()
        return [(version, version in done) for version in sorted(self._migrations)]
