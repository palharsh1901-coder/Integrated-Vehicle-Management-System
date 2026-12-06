
from integration import SOURCES, get_connection
from phase3_context import fetch_related_context


# Known vehicle numbers from the earlier OCR/database investigation.
TEST_PLATES = [
    "DL03SA3496",
    "HR26DC0165",
    "UP14BEN4001",
]


def main():

    print("=" * 75)
    print("PHASE 3 - FK BASED CONTEXT DISCOVERY TEST")
    print("=" * 75)

    members = []

    # Retrieve matching parent rows from the verified Phase 3 copies.
    for source in SOURCES:

        database = source["db"] + "_phase3"

        conn = get_connection("localhost", database)
        cursor = conn.cursor(dictionary=True)

        placeholders = ", ".join(["%s"] * len(TEST_PLATES))

        sql = f"""
            SELECT *
            FROM {source['table']}
            WHERE UPPER(
                REPLACE(
                    REPLACE(
                        REPLACE({source['plate_col']}, ' ', ''),
                    '-', ''),
                '.', '')
            ) IN ({placeholders})
        """

        cursor.execute(sql, tuple(TEST_PLATES))
        rows = cursor.fetchall()

        for row in rows:
            members.append({
                "source": source["name"],
                "plate": row.get(source["plate_col"]),
                "row": row,
            })

        print(
            f"{source['name'].upper():15} "
            f"matched parent rows: {len(rows)}"
        )

        cursor.close()
        conn.close()

    print("\nMatched parent members:", len(members))

    context = fetch_related_context(
        members,
        SOURCES,
        get_connection
    )

    print("\n" + "=" * 75)
    print("RELATED RECORD SUMMARY")
    print("=" * 75)

    total = 0

    for source, data in context.items():

        print(f"\n{source.upper()}")
        print("Parent IDs:", data["parent_ids"])

        for relationship, rows in data["related"].items():
            print(f"  {relationship}: {len(rows)} row(s)")

        print(
            "  Total related records:",
            data["total_related_records"]
        )

        total += data["total_related_records"]

    print("\n" + "=" * 75)
    print("TOTAL RELATED RECORDS:", total)
    print("FK CONTEXT DISCOVERY TEST COMPLETED")
    print("=" * 75)


if __name__ == "__main__":
    main()
