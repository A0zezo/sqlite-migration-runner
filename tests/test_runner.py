import sqlite3

import pytest

from migrator import MigrationError, Migrator


@pytest.fixture()
def db():
    return sqlite3.connect(":memory:")


def test_applies_in_order_and_creates_schema(db):
    migrator = Migrator(db)
    migrator.add("002_add_column", "ALTER TABLE users ADD COLUMN email TEXT;")
    migrator.add("001_create_users", "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT);")
    assert migrator.apply() == ["001_create_users", "002_add_column"]
    columns = [row[1] for row in db.execute("PRAGMA table_info(users)")]
    assert columns == ["id", "name", "email"]


def test_second_run_applies_nothing(db):
    migrator = Migrator(db)
    migrator.add("001_create", "CREATE TABLE things (id INTEGER);")
    assert migrator.apply() == ["001_create"]
    assert migrator.apply() == []
    assert migrator.status() == [("001_create", True)]


def test_editing_an_applied_migration_is_an_error(db):
    migrator = Migrator(db)
    migrator.add("001_create", "CREATE TABLE things (id INTEGER);")
    migrator.apply()
    migrator._migrations["001_create"] = "CREATE TABLE things (id INTEGER, name TEXT);"
    with pytest.raises(MigrationError):
        migrator.pending()


def test_failure_rolls_back_and_is_not_recorded(db):
    migrator = Migrator(db)
    migrator.add("001_ok", "CREATE TABLE ok (id INTEGER);")
    migrator.add("002_bad", "CREATE TABLE bad (id INTEGER); INSERT INTO missing VALUES (1);")
    with pytest.raises(MigrationError):
        migrator.apply()
    assert migrator.applied() == {"001_ok": migrator.applied()["001_ok"]}
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "bad" not in tables
    assert "ok" in tables


def test_status_reports_pending(db):
    migrator = Migrator(db)
    migrator.add("001_a", "CREATE TABLE a (id INTEGER);")
    migrator.add("002_b", "CREATE TABLE b (id INTEGER);")
    migrator.apply()
    migrator.add("003_c", "CREATE TABLE c (id INTEGER);")
    assert migrator.status() == [("001_a", True), ("002_b", True), ("003_c", False)]


def test_validation(db):
    migrator = Migrator(db)
    with pytest.raises(MigrationError):
        migrator.add("", "SELECT 1;")
    with pytest.raises(MigrationError):
        migrator.add("001", "   ")
    migrator.add("001", "SELECT 1;")
    with pytest.raises(MigrationError):
        migrator.add("001", "SELECT 2;")
    with pytest.raises(TypeError):
        Migrator("not a connection")
