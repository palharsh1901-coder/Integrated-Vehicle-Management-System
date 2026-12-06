
from integration import SOURCES, get_connection

source = next(s for s in SOURCES if s["name"].upper() == "REGISTRATION")
database = source["db"] + "_phase3"

connection = get_connection("localhost", database)
cursor = connection.cursor()


def column_exists(table, column):
    cursor.execute("""
        SELECT COUNT(*)
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = %s
          AND COLUMN_NAME = %s
    """, (database, table, column))
    return cursor.fetchone()[0] > 0


def foreign_key_exists(constraint_name):
    cursor.execute("""
        SELECT COUNT(*)
        FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = %s
          AND CONSTRAINT_NAME = %s
          AND CONSTRAINT_TYPE = 'FOREIGN KEY'
    """, (database, constraint_name))
    return cursor.fetchone()[0] > 0


try:
    print("=" * 65)
    print("REGISTRATION DATABASE EXPANSION")
    print("=" * 65)

    # 1. Registry of registering authorities
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS authority_registry (
            authority_id INT AUTO_INCREMENT PRIMARY KEY,
            authority_name VARCHAR(50) NOT NULL UNIQUE
        ) ENGINE=InnoDB
    """)

    # 2. Normalized owner details
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS owner_details (
            owner_id INT AUTO_INCREMENT PRIMARY KEY,
            owner_name VARCHAR(50) NOT NULL UNIQUE
        ) ENGINE=InnoDB
    """)

    # 3. Add foreign-key columns to the existing main table
    if not column_exists("registration_info", "authority_id"):
        cursor.execute("""
            ALTER TABLE registration_info
            ADD COLUMN authority_id INT NULL
        """)

    if not column_exists("registration_info", "owner_id"):
        cursor.execute("""
            ALTER TABLE registration_info
            ADD COLUMN owner_id INT NULL
        """)

    # 4. Populate authority registry from existing records
    cursor.execute("""
        INSERT IGNORE INTO authority_registry (authority_name)
        SELECT DISTINCT registering_authority
        FROM registration_info
        WHERE registering_authority IS NOT NULL
          AND TRIM(registering_authority) <> ''
    """)

    # 5. Populate owner details from existing records
    cursor.execute("""
        INSERT IGNORE INTO owner_details (owner_name)
        SELECT DISTINCT owner_name
        FROM registration_info
        WHERE owner_name IS NOT NULL
          AND TRIM(owner_name) <> ''
    """)

    # 6. Link existing registration records to their authority
    cursor.execute("""
        UPDATE registration_info r
        JOIN authority_registry a
          ON r.registering_authority = a.authority_name
        SET r.authority_id = a.authority_id
    """)

    # 7. Link existing registration records to their owner
    cursor.execute("""
        UPDATE registration_info r
        JOIN owner_details o
          ON r.owner_name = o.owner_name
        SET r.owner_id = o.owner_id
    """)

    # 8. Registration history: factual snapshot derived from source data
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS registration_history (
            history_id INT AUTO_INCREMENT PRIMARY KEY,
            registration_id INT NOT NULL,
            record_type VARCHAR(40) NOT NULL,
            effective_date DATE NULL,
            registration_status VARCHAR(20) NULL,
            source_note VARCHAR(100) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_history_registration
                FOREIGN KEY (registration_id)
                REFERENCES registration_info(registration_id)
        ) ENGINE=InnoDB
    """)

    cursor.execute("""
        INSERT INTO registration_history (
            registration_id,
            record_type,
            effective_date,
            registration_status,
            source_note
        )
        SELECT
            r.registration_id,
            'SOURCE_RECORD_SNAPSHOT',
            r.registered_on,
            r.registration_status,
            'Snapshot derived from existing registration record'
        FROM registration_info r
        WHERE NOT EXISTS (
            SELECT 1
            FROM registration_history h
            WHERE h.registration_id = r.registration_id
              AND h.record_type = 'SOURCE_RECORD_SNAPSHOT'
        )
    """)

    # 9. Registration documents metadata table.
    # No fake documents are inserted.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS registration_documents (
            document_id INT AUTO_INCREMENT PRIMARY KEY,
            registration_id INT NOT NULL,
            document_type VARCHAR(50) NOT NULL,
            file_path VARCHAR(255) NULL,
            verification_status VARCHAR(30) DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_document_registration
                FOREIGN KEY (registration_id)
                REFERENCES registration_info(registration_id)
        ) ENGINE=InnoDB
    """)

    # 10. Add foreign keys from main registration table
    if not foreign_key_exists("fk_registration_authority"):
        cursor.execute("""
            ALTER TABLE registration_info
            ADD CONSTRAINT fk_registration_authority
            FOREIGN KEY (authority_id)
            REFERENCES authority_registry(authority_id)
        """)

    if not foreign_key_exists("fk_registration_owner"):
        cursor.execute("""
            ALTER TABLE registration_info
            ADD CONSTRAINT fk_registration_owner
            FOREIGN KEY (owner_id)
            REFERENCES owner_details(owner_id)
        """)

    connection.commit()

    print("\nREGISTRATION DATABASE EXPANSION COMPLETED")

    tables = [
        "registration_info",
        "authority_registry",
        "owner_details",
        "registration_history",
        "registration_documents"
    ]

    print("\nTABLES:")
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
        print(f"- {table}: {cursor.fetchone()[0]} rows")

    cursor.execute("""
        SELECT COUNT(*)
        FROM registration_info
        WHERE authority_id IS NOT NULL
          AND owner_id IS NOT NULL
    """)
    print("\nLinked registration records:", cursor.fetchone()[0])

except Exception:
    connection.rollback()
    raise

finally:
    cursor.close()
    connection.close()
