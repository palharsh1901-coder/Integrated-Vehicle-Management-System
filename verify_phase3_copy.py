
import hashlib
import json

from integration import SOURCES, get_connection

TABLES = {
    "CAPTURE": "vehicle_capture",
    "REGISTRATION": "registration_info",
    "INSURANCE": "policy_records",
    "INCIDENT": "vehicle_incidents",
    "MINISTRY": "ministry_reports",
}


def get_primary_key(cursor, table):
    cursor.execute(f"SHOW INDEX FROM `{table}`")
    indexes = cursor.fetchall()

    primary = sorted(
        [row for row in indexes if row[2] == "PRIMARY"],
        key=lambda row: row[3]
    )

    return [row[4] for row in primary]


def get_columns(cursor, table):
    cursor.execute(f"SHOW FULL COLUMNS FROM `{table}`")
    return [
        tuple(list(row[:7]) + [row[8]])
        for row in cursor.fetchall()
    ]


def get_indexes(cursor, table):
    cursor.execute(f"SHOW INDEX FROM `{table}`")

    return sorted(
        (
            row[1],  # Non_unique
            row[2],  # Key_name
            row[3],  # Seq_in_index
            row[4],  # Column_name
            row[7],  # Sub_part
            row[10], # Index_type
        )
        for row in cursor.fetchall()
    )


def calculate_hash(cursor, table, primary_key):
    order = ", ".join(f"`{column}`" for column in primary_key)

    cursor.execute(f"SELECT * FROM `{table}` ORDER BY {order}")

    digest = hashlib.sha256()
    count = 0

    while True:
        rows = cursor.fetchmany(500)

        if not rows:
            break

        for row in rows:
            encoded = json.dumps(
                row,
                default=str,
                ensure_ascii=False,
                separators=(",", ":")
            ).encode("utf-8")

            digest.update(encoded)
            digest.update(b"\n")
            count += 1

    return count, digest.hexdigest()


def verify(source, table):
    target_db = source["db"] + "_phase3"

    src = get_connection(source["host"], source["db"])
    dst = get_connection("localhost", target_db)

    sc = src.cursor()
    dc = dst.cursor()

    try:
        print(f"\n--- {source['name'].upper()} ---")

        source_columns = get_columns(sc, table)
        target_columns = get_columns(dc, table)

        source_indexes = get_indexes(sc, table)
        target_indexes = get_indexes(dc, table)

        primary_key = get_primary_key(sc, table)

        if not primary_key:
            raise RuntimeError(f"No primary key found for {table}")

        source_count, source_hash = calculate_hash(sc, table, primary_key)
        target_count, target_hash = calculate_hash(dc, table, primary_key)

        print("Column definitions:", "PASS" if source_columns == target_columns else "FAIL")
        print("Indexes:", "PASS" if source_indexes == target_indexes else "FAIL")
        print("Row count:", source_count, "/", target_count)
        print("Data hash:", "PASS" if source_hash == target_hash else "FAIL")

        if (
            source_columns != target_columns
            or source_indexes != target_indexes
            or source_count != target_count
            or source_hash != target_hash
        ):
            raise RuntimeError(f"Verification failed for {table}")

        print("Overall: PASS")

    finally:
        sc.close()
        dc.close()
        src.close()
        dst.close()


def main():
    for source in SOURCES:
        table = TABLES[source["name"].upper()]
        verify(source, table)

    print("\nALL FIVE DATABASE COPIES VERIFIED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
