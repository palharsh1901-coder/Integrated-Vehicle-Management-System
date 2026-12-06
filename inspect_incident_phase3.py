
from integration import SOURCES, get_connection

source = next(s for s in SOURCES if s["name"].upper() == "INCIDENT")
database = source["db"] + "_phase3"

connection = get_connection("localhost", database)
cursor = connection.cursor()

try:
    print("=" * 70)
    print("INCIDENT DATABASE - PHASE 3 SCHEMA")
    print("=" * 70)

    cursor.execute("SHOW TABLES")
    print("\nEXISTING TABLES:")
    for row in cursor.fetchall():
        print("-", row[0])

    cursor.execute("SHOW CREATE TABLE vehicle_incidents")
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
          AND TABLE_NAME = 'vehicle_incidents'
        ORDER BY ORDINAL_POSITION
    """, (database,))

    print("\nCOLUMN DETAILS:")
    for row in cursor.fetchall():
        print(row)

    cursor.execute("SELECT COUNT(*) FROM vehicle_incidents")
    print("\nINCIDENT ROW COUNT:", cursor.fetchone()[0])

    cursor.execute("SELECT * FROM vehicle_incidents LIMIT 5")
    columns = [description[0] for description in cursor.description]

    print("\nSAMPLE RECORDS:")
    print(columns)
    for row in cursor.fetchall():
        print(row)

finally:
    cursor.close()
    connection.close()
