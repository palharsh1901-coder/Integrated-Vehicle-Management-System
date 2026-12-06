"""Read-only Phase 3 schema inspection for all configured MySQL databases.
Run from the project directory: python inspect_db_schema.py
This script does not create, alter, update, or delete any database objects/data.
"""
from integration import SOURCES, get_connection


def inspect_source(source):
    print("\n" + "=" * 88)
    print(f"SYSTEM: {source['name']} | HOST: {source['host']} | DATABASE: {source['db']}")
    print("=" * 88)
    conn = get_connection(source["host"], source["db"])
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA=%s ORDER BY TABLE_NAME",
            (source["db"],),
        )
        tables = cur.fetchall()
        if not tables:
            print("  No tables found.")

        for table_name, table_type in tables:
            print(f"\nTABLE: {table_name} ({table_type})")
            cur.execute(f"SHOW CREATE TABLE `{table_name}`")
            create_row = cur.fetchone()
            if create_row:
                print(create_row[1])

        cur.execute(
            "SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY, "
            "COLUMN_DEFAULT, EXTRA FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA=%s ORDER BY TABLE_NAME, ORDINAL_POSITION",
            (source["db"],),
        )
        print("\nCOLUMN SUMMARY:")
        for row in cur.fetchall():
            print(" | ".join(str(value) if value is not None else "NULL" for value in row))

        cur.execute(
            "SELECT TABLE_NAME, COLUMN_NAME, CONSTRAINT_NAME, "
            "REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME "
            "FROM information_schema.KEY_COLUMN_USAGE "
            "WHERE TABLE_SCHEMA=%s AND REFERENCED_TABLE_NAME IS NOT NULL "
            "ORDER BY TABLE_NAME, CONSTRAINT_NAME",
            (source["db"],),
        )
        fks = cur.fetchall()
        print("\nFOREIGN KEYS:")
        if fks:
            for row in fks:
                print(" | ".join(str(value) for value in row))
        else:
            print("  No declared foreign keys found.")
        cur.close()
    finally:
        conn.close()


def main():
    failures = []
    for source in SOURCES:
        try:
            inspect_source(source)
        except Exception as exc:
            failures.append((source["name"], str(exc)))
            print(f"\nCONNECTION/INSPECTION FAILED for {source['name']}: {exc}")

    print("\n" + "=" * 88)
    print("INSPECTION SUMMARY")
    print("=" * 88)
    if failures:
        for name, error in failures:
            print(f"FAILED: {name}: {error}")
        print("Some databases could not be inspected. Resolve connectivity/permissions and rerun.")
    else:
        print("All configured databases inspected successfully.")
    print("Read-only inspection complete; no schema or data was changed.")


if __name__ == "__main__":
    main()
