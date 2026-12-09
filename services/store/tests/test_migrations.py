from src.migrate import migrate


def test_migrations_are_idempotent(pool):
    assert migrate(pool) == []          # already applied by the fixture


def test_all_tables_exist(pool):
    with pool.connection() as c:
        names = {r["table_name"] for r in c.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema='public'")}
    assert {"users", "profiles", "ideas", "idea_versions", "verdicts", "dimension_scores", "approvals",
            "traces_index", "conversations", "runs", "schema_migrations"} <= names


def test_migration_recorded_in_order(pool):
    with pool.connection() as c:
        rows = [r["name"] for r in c.execute("SELECT name FROM schema_migrations ORDER BY name")]
    assert rows == ["001_init.sql", "002_indexes.sql"]
