"""Apply migrations, prove the second run is a no-op, then break one on purpose."""
import sqlite3

from migrator import MigrationError, Migrator

db = sqlite3.connect(":memory:")
migrator = Migrator(db)
migrator.add("001_create_users", "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT NOT NULL);")
migrator.add("002_add_email", "ALTER TABLE users ADD COLUMN email TEXT;")
migrator.add("003_index_email", "CREATE UNIQUE INDEX idx_users_email ON users(email);")

print("status before:", migrator.status())
print("applied:", migrator.apply())
print("status after: ", migrator.status())
print("second run:   ", migrator.apply())
print("rows in the migration table:",
      db.execute("SELECT count(*) FROM schema_migrations").fetchone()[0])

db.execute("INSERT INTO users(name, email) VALUES ('ahmed', 'a@example.com')")
try:
    db.execute("INSERT INTO users(name, email) VALUES ('other', 'a@example.com')")
except sqlite3.IntegrityError as exc:
    print(f"the unique index from 003 is live: {exc}")

print()
print("editing a migration that already ran:")
migrator._migrations["002_add_email"] = "ALTER TABLE users ADD COLUMN email TEXT NOT NULL;"
try:
    migrator.pending()
except MigrationError as exc:
    print(f"  refused: {exc}")

print()
print("a migration that fails halfway:")
broken = Migrator(sqlite3.connect(":memory:"))
broken.add("001_ok", "CREATE TABLE ok (id INTEGER);")
broken.add("002_bad", "CREATE TABLE bad (id INTEGER); INSERT INTO nowhere VALUES (1);")
try:
    broken.apply()
except MigrationError as exc:
    print(f"  {exc}")
tables = [row[0] for row in broken.connection.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print(f"  tables after the failure: {tables}")
print(f"  recorded versions: {sorted(broken.applied())}")
