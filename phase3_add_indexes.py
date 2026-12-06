
from integration import SOURCES, get_connection

TABLES = {
    "CAPTURE": ("vehicle_capture", "plate_number"),
    "REGISTRATION": ("registration_info", "registration_number"),
    "INSURANCE": ("policy_records", "vehicle_registration"),
    "INCIDENT": ("vehicle_incidents", "vehicle_ref"),
    "MINISTRY": ("ministry_reports", "vehicle_number"),
}


def add_index(source):
    name = source["name"].upper()
    table, column = TABLES[name]
    database = source["db"] + "_phase3"

    connection = get_connection("localhost", database)
    cursor = connection.cursor()

    index_name = f"idx_{column}"

    try:
        cursor.execute(f"SHOW INDEX FROM `{table}`")
        existing_indexes = cursor.fetchall()

        indexed_columns = {
            row[4] for row in existing_indexes
        }

        if column in indexed_columns:
            print(f"{name}: Index already exists on {column}")
            return

        cursor.execute(
            f"CREATE INDEX `{index_name}` "
            f"ON `{table}` (`{column}`)"
        )

        connection.commit()
        print(f"{name}: Created index {index_name}")

    finally:
        cursor.close()
        connection.close()


def main():
    for source in SOURCES:
        add_index(source)

    print("\nPhase 3 index creation completed.")


if __name__ == "__main__":
    main()
