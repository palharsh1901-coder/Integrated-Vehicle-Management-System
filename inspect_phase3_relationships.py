
from integration import SOURCES, get_connection

print("=" * 90)
print("PHASE 3 - EXACT TABLE COLUMNS AND FOREIGN KEY RELATIONSHIPS")
print("=" * 90)

for source in SOURCES:
    database = source["db"] + "_phase3"

    print(f"\n{'=' * 80}")
    print(f"DATABASE: {source['name'].upper()} | SCHEMA: {database}")
    print("=" * 80)

    conn = get_connection("localhost", database)
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE,
               IS_NULLABLE, COLUMN_KEY
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s
        ORDER BY TABLE_NAME, ORDINAL_POSITION
    """, (database,))

    current_table = None

    for row in cur.fetchall():
        if row["TABLE_NAME"] != current_table:
            current_table = row["TABLE_NAME"]
            print(f"\nTABLE: {current_table}")

        print(
            f"  {row['COLUMN_NAME']:<30} "
            f"{row['COLUMN_TYPE']:<22} "
            f"NULL={row['IS_NULLABLE']:<3} "
            f"KEY={row['COLUMN_KEY'] or '-'}"
        )

    cur.execute("""
        SELECT TABLE_NAME, COLUMN_NAME,
               CONSTRAINT_NAME,
               REFERENCED_TABLE_NAME,
               REFERENCED_COLUMN_NAME
        FROM information_schema.KEY_COLUMN_USAGE
        WHERE TABLE_SCHEMA = %s
          AND REFERENCED_TABLE_NAME IS NOT NULL
        ORDER BY TABLE_NAME, CONSTRAINT_NAME
    """, (database,))

    print("\nFOREIGN KEY RELATIONSHIPS:")

    relationships = cur.fetchall()

    for row in relationships:
        print(
            f"  {row['TABLE_NAME']}.{row['COLUMN_NAME']}"
            f" -> {row['REFERENCED_TABLE_NAME']}."
            f"{row['REFERENCED_COLUMN_NAME']}"
            f" [{row['CONSTRAINT_NAME']}]"
        )

    print(f"Total foreign keys: {len(relationships)}")

    cur.close()
    conn.close()

print("\n" + "=" * 90)
print("SCHEMA INSPECTION COMPLETED")
print("=" * 90)
