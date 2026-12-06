
from integration import SOURCES, get_connection

EXTRA_COLUMNS = {
    "capture": ["camera_id", "location"],
    "registration": ["registering_authority", "vehicle_class", "registration_status"],
    "insurance": ["insurer_name", "insurance_status"],
    "incident": ["theft_status", "recovery_status", "shredding_status"],
    "ministry": ["risk_level", "report_status"],
}

for source in SOURCES:
    name = source["name"]
    table = source["table"]
    plate = source["plate_col"]

    print("\n" + "=" * 65)
    print("DATABASE:", name)
    print("=" * 65)

    conn = None
    cur = None

    try:
        conn = get_connection(source["host"], source["db"])
        cur = conn.cursor(dictionary=True)

        cur.execute(f"""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(DISTINCT `{plate}`) AS distinct_vehicle_numbers,
                SUM(`{plate}` IS NULL) AS null_vehicle_numbers
            FROM `{table}`
        """)

        print("MAIN TABLE SUMMARY:", cur.fetchone())

        cur.execute(f"""
            SELECT COUNT(*) AS duplicate_vehicle_numbers
            FROM (
                SELECT `{plate}`
                FROM `{table}`
                WHERE `{plate}` IS NOT NULL
                GROUP BY `{plate}`
                HAVING COUNT(*) > 1
            ) AS duplicates
        """)

        print("DUPLICATE VEHICLE NUMBERS:", cur.fetchone())

        for column in EXTRA_COLUMNS[name]:
            cur.execute(f"""
                SELECT
                    COUNT(DISTINCT `{column}`) AS distinct_values,
                    SUM(`{column}` IS NULL) AS null_values
                FROM `{table}`
            """)

            print(column, ":", cur.fetchone())

    except Exception as e:
        print("ERROR:", e)

    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

print("\nDATA PROFILING COMPLETED.")
