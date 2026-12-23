# sqlite-migration-runner

Ordered SQL migrations for SQLite: apply each one once, record a checksum of the SQL, refuse to run if an applied migration has been edited, and roll back a failing migration so the schema does not end up half-changed.

## Layout

```
migrator/runner.py     Migrator, MigrationError
tests/test_runner.py   6 tests
demo.py                the run below
```

## Run it

```
pip install -r requirements.txt
python demo.py
python -m pytest -q
```

## Real output

`python demo.py`:

```
status before: [('001_create_users', False), ('002_add_email', False), ('003_index_email', False)]
applied: ['001_create_users', '002_add_email', '003_index_email']
status after:  [('001_create_users', True), ('002_add_email', True), ('003_index_email', True)]
second run:    []
rows in the migration table: 3
the unique index from 003 is live: UNIQUE constraint failed: users.email

editing a migration that already ran:
  refused: migration '002_add_email' changed after it was applied

a migration that fails halfway:
  migration '002_bad' failed: no such table: nowhere
  tables after the failure: ['ok', 'schema_migrations']
  recorded versions: ['001_ok']
```

`python -m pytest -q`:

```
......                                                                   [100%]
6 passed in 0.01s
```

## What the numbers say

- Three migrations applied in version order, then a second run applied nothing and the migration table still held three rows.
- The unique index created by the third migration is live: a duplicate email insert raises `UNIQUE constraint failed: users.email`.
- Editing a migration after it ran is refused with `migration '002_add_email' changed after it was applied`, so two environments cannot silently diverge.
- A migration that fails halfway rolls back: the `bad` table is absent afterwards and only the first version is recorded.

## Limits

- SQLite only. The transaction handling and the schema table assume one file or in-memory database.
- No down migrations. Rolling back means restoring a backup, not running a reverse script.
- Checksums ignore whitespace, so reformatting a migration also trips the changed-migration check. That is deliberate, and it means comment edits are refused too.
- A migration containing its own `BEGIN` or `COMMIT` will break the wrapping transaction.
- No locking against two runners at once, and no dry run or SQL preview.
