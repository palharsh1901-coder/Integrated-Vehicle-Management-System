
from integration import SOURCES, get_connection

TABLES = {
    "CAPTURE": ("vehicle_capture", "plate_number"),
    "REGISTRATION": ("registration_info", "registration_number"),
    "INSURANCE": ("policy_records", "vehicle_registration"),
    "INCIDENT": ("vehicle_incidents", "vehicle_ref"),
    "MINISTRY": ("ministry_reports", "vehicle_number"),
}

for source in SOURCES:
    name = source["name"].upper()
    table, column = TABLES[name]

    connection = get_connection(
        "localhost",
        source["db"] + "_phase3"
    )
    cursor = connection.cursor()

    try:
        cursor.execute(f"SHOW INDEX FROM `{table}`")

        indexes = cursor.fetchall()

        matching = [
            row for row in indexes
            if row[4] == column
            and row[2] == f"idx_{column}"
        ]

        if matching:
            print(f"{name}: PASS - {matching[0][2]}")
        else:
            print(f"{name}: FAIL - index missing")

    finally:
        cursor.close()
        connection.close()

print("\nIndex verification completed.")
