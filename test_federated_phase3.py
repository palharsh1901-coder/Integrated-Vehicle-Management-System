
from integration import SOURCES, get_connection, get_vehicle_data


TEST_CASES = [
    {
        "plate": "DL03SA3496",
        "expected_sources": {
            "capture", "registration", "insurance",
            "incident", "ministry"
        }
    },
    {
        "plate": "HR26DC0165",
        "expected_sources": {
            "capture", "registration", "insurance",
            "incident", "ministry"
        }
    },
    {
        "plate": "UP14BEN4001",
        "expected_sources": {
            "capture", "registration", "insurance",
            "ministry"
        }
    },
]


def verify_database(source, phase3=False):
    """Verify database connectivity and main table accessibility."""

    host = "localhost" if phase3 else source["host"]

    database = (
        source["db"] + "_phase3"
        if phase3
        else source["db"]
    )

    connection = None
    cursor = None

    try:
        connection = get_connection(host, database)
        cursor = connection.cursor()

        cursor.execute(
            f"SELECT COUNT(*) FROM `{source['table']}`"
        )

        count = cursor.fetchone()[0]

        if count <= 0:
            raise RuntimeError("Main table contains no records")

        if phase3:
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()

            if len(tables) != 5:
                raise RuntimeError(
                    f"Expected 5 tables, found {len(tables)}"
                )

        return {
            "status": "PASS",
            "rows": count
        }

    except Exception as error:
        return {
            "status": "FAIL",
            "error": str(error)
        }

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


def main():

    print("=" * 80)
    print("PHASE 3 - FEDERATED SEARCH VERIFICATION")
    print("=" * 80)

    failures = 0

    # --------------------------------------------------
    # TEST 1: ORIGINAL DATABASE CONNECTIVITY
    # --------------------------------------------------

    print("\nTEST 1: ORIGINAL DATABASE CONNECTIVITY")

    for source in SOURCES:

        result = verify_database(source)

        print(
            f"{source['name'].upper():15} "
            f"Host={source['host']:18} "
            f"Status={result['status']}"
        )

        if result["status"] == "PASS":
            print(f"  Main table rows: {result['rows']}")
        else:
            failures += 1
            print(f"  Error: {result['error']}")

    # --------------------------------------------------
    # TEST 2: PHASE 3 DATABASE CONNECTIVITY
    # --------------------------------------------------

    print("\nTEST 2: PHASE 3 DATABASE CONNECTIVITY")

    for source in SOURCES:

        result = verify_database(source, phase3=True)

        print(
            f"{source['name'].upper():15} "
            f"Database={source['db'] + '_phase3':35} "
            f"Status={result['status']}"
        )

        if result["status"] == "PASS":
            print(f"  Main table rows: {result['rows']}")
            print("  Total tables: 5")
        else:
            failures += 1
            print(f"  Error: {result['error']}")

    # --------------------------------------------------
    # TEST 3: FEDERATED VEHICLE SEARCH
    # --------------------------------------------------

    print("\nTEST 3: FEDERATED VEHICLE SEARCH")

    for test in TEST_CASES:

        plate = test["plate"]
        expected = test["expected_sources"]

        print("\n" + "-" * 80)
        print("SEARCHED VEHICLE:", plate)
        print("-" * 80)

        try:
            data = get_vehicle_data(plate)

            resolved = data["resolved_plate"]
            members = data["members"]

            matched_sources = {
                member["source"]
                for member in members
            }

            print("Resolved plate:", resolved)
            print("Ambiguous:", data["ambiguous"])
            print("Full scan:", data["full_scan"])
            print("Fetched rows:", data["fetched"])

            print("Matched sources:", sorted(matched_sources))

            if resolved != plate:
                raise AssertionError(
                    f"Unexpected resolved plate: {resolved}"
                )

            if not expected.issubset(matched_sources):
                missing = expected - matched_sources

                raise AssertionError(
                    f"Expected source(s) missing: {sorted(missing)}"
                )

            print("SOURCE MATCHING: PASS")

            # ------------------------------------------
            # TEST 4: FK CONTEXT DISCOVERY
            # ------------------------------------------

            print(
                "FK context status:",
                data["phase3_context_status"]
            )

            if data["phase3_context_status"] != "SUCCESS":
                raise AssertionError(
                    data["phase3_context_status"]
                )

            context = data["phase3_context"]
            total_related = 0

            for source_name in sorted(matched_sources):

                details = context.get(source_name)

                if details is None:
                    raise AssertionError(
                        f"No FK context returned for {source_name}"
                    )

                parent_ids = details["parent_ids"]
                related = details["related"]
                count = details["total_related_records"]

                total_related += count

                print(f"\n{source_name.upper()}")
                print("  Parent IDs:", parent_ids)
                print("  Related records:", count)

                for relationship, rows in related.items():
                    print(
                        f"  {relationship}: {len(rows)}"
                    )

                if not parent_ids:
                    raise AssertionError(
                        f"No parent IDs found for {source_name}"
                    )

            if total_related < 1:
                raise AssertionError(
                    "No related FK records retrieved"
                )

            print("\nTOTAL RELATED RECORDS:", total_related)
            print("FK CONTEXT DISCOVERY: PASS")
            print("FEDERATED SEARCH: PASS")

        except Exception as error:
            failures += 1
            print("TEST FAILED:", error)

    # --------------------------------------------------
    # FINAL REPORT
    # --------------------------------------------------

    print("\n" + "=" * 80)
    print("FINAL FEDERATED SEARCH VERIFICATION")
    print("=" * 80)

    print("Original databases checked:", len(SOURCES))
    print("Phase 3 databases checked:", len(SOURCES))
    print("Vehicle test cases:", len(TEST_CASES))
    print("Total failures:", failures)

    print("\nMachine distribution:")

    for source in SOURCES:
        print(
            f"{source['name']:15} -> {source['host']}"
        )

    print("\nRESULT:",
          "PASS" if failures == 0 else "FAIL")

    print("=" * 80)


if __name__ == "__main__":
    main()
