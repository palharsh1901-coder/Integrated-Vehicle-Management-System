
from integration import SOURCES, get_connection

EXPECTED = {
    "CAPTURE": {
        "main": "vehicle_capture",
        "count": 3008,
        "tables": [
            "vehicle_capture", "camera_registry",
            "capture_events", "capture_media",
            "capture_verification"
        ]
    },
    "REGISTRATION": {
        "main": "registration_info",
        "count": 3006,
        "tables": [
            "registration_info", "authority_registry",
            "owner_details", "registration_history",
            "registration_documents"
        ]
    },
    "INSURANCE": {
        "main": "policy_records",
        "count": 3007,
        "tables": [
            "policy_records", "insurer_directory",
            "policy_payments", "policy_claims",
            "policy_documents"
        ]
    },
    "INCIDENT": {
        "main": "vehicle_incidents",
        "count": 3005,
        "tables": [
            "vehicle_incidents", "incident_evidence",
            "recovery_updates", "investigation_details",
            "shredding_records"
        ]
    },
    "MINISTRY": {
        "main": "ministry_reports",
        "count": 3006,
        "tables": [
            "ministry_reports", "report_actions",
            "report_recommendations", "report_documents",
            "report_history"
        ]
    }
}

print("=" * 75)
print("PHASE 3 - COMBINED DATABASE VERIFICATION")
print("=" * 75)

overall_pass = True
total_tables = 0
total_foreign_keys = 0

for source in SOURCES:
    name = source["name"].upper()

    if name not in EXPECTED:
        continue

    config = EXPECTED[name]
    database = source["db"] + "_phase3"

    print(f"\n{'=' * 65}")
    print(f"DATABASE: {name}")
    print(f"SCHEMA: {database}")
    print("=" * 65)

    connection = get_connection("localhost", database)
    cursor = connection.cursor()

    try:
        # Check table existence and counts
        cursor.execute("""
            SELECT TABLE_NAME
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = %s
        """, (database,))

        existing_tables = {row[0] for row in cursor.fetchall()}

        table_pass = True

        for table in config["tables"]:
            if table not in existing_tables:
                print(f"MISSING TABLE: {table}")
                table_pass = False
                overall_pass = False
                continue

            cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
            count = cursor.fetchone()[0]
            print(f"{table}: {count} rows")
            total_tables += 1

        # Check main table row count
        cursor.execute(
            f"SELECT COUNT(*) FROM `{config['main']}`"
        )
        main_count = cursor.fetchone()[0]

        main_pass = main_count == config["count"]

        print(
            f"\nMain table row count: {main_count} "
            f"(expected {config['count']})"
        )
        print("Main table count:", "PASS" if main_pass else "FAIL")

        # Check foreign keys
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
        """, (database,))

        foreign_keys = cursor.fetchall()
        fk_count = len(foreign_keys)
        total_foreign_keys += fk_count

        print("\nForeign key relationships:")
        for fk in foreign_keys:
            print(
                f"{fk[0]}.{fk[1]} -> "
                f"{fk[3]}.{fk[4]}"
            )

        fk_pass = fk_count == 4
        print(f"Total foreign keys: {fk_count}")
        print("FK check:", "PASS" if fk_pass else "FAIL")

        db_pass = (
            table_pass
            and main_pass
            and fk_pass
        )

        print(
            "\nDATABASE RESULT:",
            "PASS" if db_pass else "FAIL"
        )

        if not db_pass:
            overall_pass = False

    except Exception as error:
        overall_pass = False
        print("ERROR:", error)

    finally:
        cursor.close()
        connection.close()

print("\n" + "=" * 75)
print("FINAL SUMMARY")
print("=" * 75)
print("Expected tables: 25")
print("Verified tables:", total_tables)
print("Expected foreign keys: 20")
print("Verified foreign keys:", total_foreign_keys)
print("OVERALL RESULT:", "PASS" if overall_pass else "REVIEW REQUIRED")
