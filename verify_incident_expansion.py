
from integration import SOURCES, get_connection

source = next(s for s in SOURCES if s["name"].upper() == "INCIDENT")
database = source["db"] + "_phase3"

tables = [
    "vehicle_incidents",
    "incident_evidence",
    "recovery_updates",
    "investigation_details",
    "shredding_records"
]

connection = get_connection("localhost", database)
cursor = connection.cursor()

try:
    print("=" * 65)
    print("INCIDENT DATABASE VERIFICATION")
    print("=" * 65)

    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
        print(f"{table}: {cursor.fetchone()[0]} rows")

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

    cursor.execute("""
        SELECT COUNT(*)
        FROM recovery_updates
        WHERE record_type = 'SOURCE_RECORD_SNAPSHOT'
    """)
    recovery_snapshots = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM shredding_records
        WHERE record_type = 'SOURCE_RECORD_SNAPSHOT'
    """)
    shredding_snapshots = cursor.fetchone()[0]

    print("\nRecovery snapshots:", recovery_snapshots)
    print("Shredding snapshots:", shredding_snapshots)

    if len(foreign_keys) == 4 and recovery_snapshots > 0 and shredding_snapshots > 0:
        print("\nFK verification: PASS")
    else:
        print("\nFK verification: REVIEW")

finally:
    cursor.close()
    connection.close()
