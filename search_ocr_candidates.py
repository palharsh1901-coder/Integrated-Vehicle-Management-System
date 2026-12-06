
from integration import get_connection

# All Phase 3 databases are local copies.
DATABASES = [
    {
        "name": "CAPTURE",
        "db": "vehicle_capture_db_phase3",
        "table": "vehicle_capture",
        "column": "plate_number"
    },
    {
        "name": "REGISTRATION",
        "db": "registration_info_db_phase3",
        "table": "registration_info",
        "column": "registration_number"
    },
    {
        "name": "INSURANCE",
        "db": "insurance_db_phase3",
        "table": "policy_records",
        "column": "vehicle_registration"
    },
    {
        "name": "INCIDENT",
        "db": "theft_shredding_db_phase3",
        "table": "vehicle_incidents",
        "column": "vehicle_ref"
    },
    {
        "name": "MINISTRY",
        "db": "ministry_reporting_db_phase3",
        "table": "ministry_reports",
        "column": "vehicle_number"
    }
]

# OCR readings, visual readings and folder labels.
CANDIDATES = [
    "MH14TCL348",
    "MHI4TCL348",
    "HR26DC0165",
    "MH47BP8265",
    "MHH40B",
    "MH4OBP4231",
    "UP14BN4001",
    "UP14BEN4001",
    "DL03SA3496",
    "HE1TC131",
    "HE1TCL31"
]


def main():

    print("=" * 75)
    print("PHASE 3 - OCR CANDIDATE DATABASE VERIFICATION")
    print("=" * 75)

    print("\nCandidates being searched:")
    print(", ".join(CANDIDATES))

    placeholders = ", ".join(["%s"] * len(CANDIDATES))

    total_matches = 0

    for source in DATABASES:

        print("\n" + "=" * 75)
        print(source["name"])
        print("=" * 75)

        connection = None
        cursor = None

        try:
            connection = get_connection(
                "localhost",
                source["db"]
            )

            cursor = connection.cursor(dictionary=True)

            query = f"""
                SELECT *
                FROM `{source['table']}`
                WHERE UPPER(
                    REPLACE(`{source['column']}`, ' ', '')
                ) IN ({placeholders})
            """

            cursor.execute(query, CANDIDATES)

            rows = cursor.fetchall()

            if not rows:
                print("No exact candidate matches found.")
                continue

            for row in rows:
                total_matches += 1

                print("\nMATCH FOUND:")

                for key, value in row.items():
                    print(f"{key}: {value}")

        except Exception as error:
            print("DATABASE ERROR:", error)

        finally:
            if cursor:
                cursor.close()

            if connection:
                connection.close()

    print("\n" + "=" * 75)
    print("DATABASE SEARCH COMPLETED")
    print("Total matching rows:", total_matches)
    print("=" * 75)


if __name__ == "__main__":
    main()
