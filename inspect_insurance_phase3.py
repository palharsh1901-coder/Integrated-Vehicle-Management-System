
from integration import SOURCES, get_connection

source = next(s for s in SOURCES if s["name"].upper() == "INSURANCE")
database = source["db"] + "_phase3"

connection = get_connection("localhost", database)
cursor = connection.cursor()

try:
    print("=" * 70)
    print("INSURANCE DATABASE - PHASE 3 SCHEMA")
    print("=" * 70)

    cursor.execute("SHOW TABLES")
    print("\nEXISTING TABLES:")
    for row in cursor.fetchall():
        print("-", row[0])

    cursor.execute("SHOW CREATE TABLE policy_records")
    result = cursor.fetchone()
    print("\nMAIN TABLE CREATE STATEMENT:\n")
    print(result[1])

    cursor.execute("""
        SELECT
            COLUMN_NAME,
            COLUMN_TYPE,
            IS_NULLABLE,
            COLUMN_KEY,
            COLUMN_DEFAULT
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = 'policy_records'
        ORDER BY ORDINAL_POSITION
    """, (database,))

    print("\nCOLUMN DETAILS:")
    for row in cursor.fetchall():
        print(row)

    cursor.execute("SELECT COUNT(*) FROM policy_records")
    print("\nINSURANCE ROW COUNT:", cursor.fetchone()[0])

    cursor.execute("SELECT * FROM policy_records LIMIT 5")
    columns = [description[0] for description in cursor.description]

    print("\nSAMPLE RECORDS:")
    print(columns)
    for row in cursor.fetchall():
        print(row)

finally:
    cursor.close()
    connection.close()
