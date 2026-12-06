
from integration import SOURCES, get_connection
from collections import defaultdict

# Read-only analysis: no INSERT, UPDATE, DELETE, ALTER or CREATE.

PROFILE_COLUMNS = {
    "capture": [
        "camera_id", "location", "vehicle_type",
        "vehicle_make", "vehicle_model", "vehicle_color"
    ],
    "registration": [
        "registering_authority", "vehicle_class",
        "registration_status"
    ],
    "insurance": [
        "insurer_name", "insurance_status"
    ],
    "incident": [
        "theft_status", "recovery_status", "shredding_status"
    ],
    "ministry": [
        "risk_level", "report_status"
    ]
}


def analyze_source(source):
    name = source["name"]
    table = source["table"]
    plate_col = source["plate_col"]

    print("\n" + "=" * 70)
    print(f"DATABASE: {name}")
    print("=" * 70)

    conn = get_connection(source["host"], source["db"])

    try:
        cursor = conn.cursor()

        # 1. Total and distinct vehicle numbers
        cursor.execute(
            f"SELECT COUNT(*), COUNT(DISTINCT `{plate_col}`) "
            f"FROM `{table}`"
        )
        total, distinct = cursor.fetchone()

        print(f"Total rows: {total}")
        print(f"Distinct vehicle numbers: {distinct}")
        print(f"Duplicate extra rows: {total - distinct}")

        # 2. Duplicate vehicle-number groups
        cursor.execute(
            f"""
            SELECT COUNT(*)
            FROM (
                SELECT `{plate_col}`
                FROM `{table}`
                GROUP BY `{plate_col}`
                HAVING COUNT(*) > 1
            ) AS duplicates
            """
        )
        duplicate_groups = cursor.fetchone()[0]
        print(f"Duplicate vehicle-number groups: {duplicate_groups}")

        # 3. Distinct values in categorical columns
        for column in PROFILE_COLUMNS.get(name, []):
            cursor.execute(
                f"SELECT DISTINCT `{column}` "
                f"FROM `{table}` "
                f"WHERE `{column}` IS NOT NULL "
                f"ORDER BY `{column}`"
            )
            values = [row[0] for row in cursor.fetchall()]

            print(f"\n{column}: {len(values)} distinct values")
            for value in values[:30]:
                print(f"  - {value}")

            if len(values) > 30:
                print(f"  ... and {len(values) - 30} more")

        # 4. Read vehicle numbers for cross-database comparison
        cursor.execute(
            f"SELECT DISTINCT `{plate_col}` "
            f"FROM `{table}` "
            f"WHERE `{plate_col}` IS NOT NULL"
        )

        plates = {
            str(row[0]).strip().upper().replace(" ", "").replace("-", "")
            for row in cursor.fetchall()
        }

        print(f"\nUnique normalized vehicle numbers: {len(plates)}")
        return plates

    finally:
        conn.close()


def main():
    source_plates = {}

    for source in SOURCES:
        try:
            source_plates[source["name"]] = analyze_source(source)
        except Exception as error:
            print(f"\nERROR in {source['name']}: {error}")

    print("\n" + "=" * 70)
    print("CROSS-DATABASE VEHICLE NUMBER OVERLAP")
    print("=" * 70)

    names = list(source_plates.keys())

    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            first = names[i]
            second = names[j]

            overlap = source_plates[first] & source_plates[second]

            print(
                f"{first} <-> {second}: "
                f"{len(overlap)} common vehicle numbers"
            )


if __name__ == "__main__":
    main()
