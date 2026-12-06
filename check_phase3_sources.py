
from integration import SOURCES, get_connection

for source in SOURCES:
    print(f"\n--- {source['name'].upper()} ---")

    connection = get_connection(source["host"], source["db"])
    cursor = connection.cursor()

    try:
        cursor.execute("SHOW TABLES")
        tables = [row[0] for row in cursor.fetchall()]

        print("Tables:", tables)

        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
            count = cursor.fetchone()[0]
            print(f"{table}: {count} rows")

    finally:
        cursor.close()
        connection.close()

print("\nSource inspection completed.")
