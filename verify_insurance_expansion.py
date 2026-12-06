
from integration import SOURCES, get_connection

source = next(s for s in SOURCES if s["name"].upper() == "INSURANCE")
database = source["db"] + "_phase3"

tables = [
    "policy_records",
    "insurer_directory",
    "policy_payments",
    "policy_claims",
    "policy_documents"
]

connection = get_connection("localhost", database)
cursor = connection.cursor()

try:
    print("=" * 65)
    print("INSURANCE DATABASE VERIFICATION")
    print("=" * 65)

    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
        print(f"{table}: {cursor.fetchone()[0]} rows")

    cursor.execute("""
        SELECT COUNT(*)
        FROM policy_records
        WHERE insurer_id IS NOT NULL
    """)
    linked = cursor.fetchone()[0]
    print("\nPolicies linked to insurers:", linked)

    cursor.execute("""
        SELECT
            TABLE_NAME,
            COLUMN_NAME,
            CONSTRAINT_NAME,
            REFERENCED_TABLE_NAME,
            REFERENCED_COLUMN_NAME
        FROM information_schema.KEY_COLUMN_USAGE
        WHERE TABLE_SCHEMA = %s
          AND REFERENCED_TABLE_NAME IS NOT NULL
        ORDER BY TABLE_NAME, CONSTRAINT_NAME
    """, (database,))

    foreign_keys = cursor.fetchall()

    print("\nFOREIGN KEY RELATIONSHIPS:")
    for fk in foreign_keys:
        print(f"{fk[0]}.{fk[1]} -> {fk[3]}.{fk[4]} ({fk[2]})")

    print("\nTotal foreign keys:", len(foreign_keys))

    if len(foreign_keys) == 4 and linked > 0:
        print("FK verification: PASS")
    else:
        print("FK verification: REVIEW")

finally:
    cursor.close()
    connection.close()
