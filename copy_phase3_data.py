
import re
from integration import SOURCES, get_connection

BATCH_SIZE = 500

def copy_table(source, target_db, table):
    print(f"\nCopying {source['name']}: {table}")

    src_conn = get_connection(source["host"], source["db"])
    dst_conn = get_connection("localhost", target_db)

    src_cur = src_conn.cursor()
    dst_cur = dst_conn.cursor()

    try:
        # Read exact table definition from source.
        src_cur.execute(f"SHOW CREATE TABLE `{table}`")
        create_sql = src_cur.fetchone()[1]

        # Do not overwrite an existing destination table.
        dst_cur.execute(f"SHOW TABLES LIKE '{table}'")
        if dst_cur.fetchone():
            raise RuntimeError(
                f"Destination table {table} already exists in {target_db}. "
                "Stopping to avoid overwriting data."
            )

        # Create the same table structure locally.
        dst_cur.execute(create_sql)

        # Read source records.
        src_cur.execute(f"SELECT * FROM `{table}`")
        columns = [desc[0] for desc in src_cur.description]

        column_sql = ", ".join(f"`{col}`" for col in columns)
        placeholders = ", ".join(["%s"] * len(columns))

        insert_sql = (
            f"INSERT INTO `{table}` ({column_sql}) "
            f"VALUES ({placeholders})"
        )

        total = 0

        while True:
            rows = src_cur.fetchmany(BATCH_SIZE)

            if not rows:
                break

            dst_cur.executemany(insert_sql, rows)
            total += len(rows)

        dst_conn.commit()

        # Verify destination row count.
        dst_cur.execute(f"SELECT COUNT(*) FROM `{table}`")
        destination_count = dst_cur.fetchone()[0]

        if total != destination_count:
            raise RuntimeError(
                f"Row count mismatch: source={total}, "
                f"destination={destination_count}"
            )

        print(f"Copied rows: {total}")
        print(f"Verified rows: {destination_count}")
        print("Status: SUCCESS")

    except Exception:
        dst_conn.rollback()

        # Remove the newly created table if copying failed.
        dst_cur.execute(f"DROP TABLE IF EXISTS `{table}`")
        dst_conn.commit()
        raise

    finally:
        src_cur.close()
        dst_cur.close()
        src_conn.close()
        dst_conn.close()


def main():
    for source in SOURCES:
        target_db = source["db"] + "_phase3"

        # All original source tables were inspected in advance.
        table_map = {
            "CAPTURE": "vehicle_capture",
            "REGISTRATION": "registration_info",
            "INSURANCE": "policy_records",
            "INCIDENT": "vehicle_incidents",
            "MINISTRY": "ministry_reports",
        }

        table = table_map[source["name"].upper()]
        copy_table(source, target_db, table)

    print("\nAll five Phase 3 tables copied and verified.")


if __name__ == "__main__":
    main()
