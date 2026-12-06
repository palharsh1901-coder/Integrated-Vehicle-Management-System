
from integration import SOURCES, get_connection

source = next(s for s in SOURCES if s["name"].upper() == "INSURANCE")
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


def foreign_key_exists(name):
    cursor.execute("""
        SELECT COUNT(*)
        FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = %s
          AND CONSTRAINT_NAME = %s
          AND CONSTRAINT_TYPE = 'FOREIGN KEY'
    """, (database, name))
    return cursor.fetchone()[0] > 0


try:
    print("=" * 65)
    print("INSURANCE DATABASE EXPANSION")
    print("=" * 65)

    # 1. Insurer master directory
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS insurer_directory (
            insurer_id INT AUTO_INCREMENT PRIMARY KEY,
            insurer_name VARCHAR(60) NOT NULL UNIQUE
        ) ENGINE=InnoDB
    """)

    # 2. Add insurer relationship to existing policy table
    if not column_exists("policy_records", "insurer_id"):
        cursor.execute("""
            ALTER TABLE policy_records
            ADD COLUMN insurer_id INT NULL
        """)

    # 3. Populate insurer directory from existing policy records
    cursor.execute("""
        INSERT IGNORE INTO insurer_directory (insurer_name)
        SELECT DISTINCT insurer_name
        FROM policy_records
        WHERE insurer_name IS NOT NULL
          AND TRIM(insurer_name) <> ''
    """)

    # 4. Link policies to insurers
    cursor.execute("""
        UPDATE policy_records p
        JOIN insurer_directory i
          ON p.insurer_name = i.insurer_name
        SET p.insurer_id = i.insurer_id
    """)

    # 5. Policy payments - no fabricated payment records
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS policy_payments (
            payment_id INT AUTO_INCREMENT PRIMARY KEY,
            policy_id VARCHAR(20) NOT NULL,
            payment_date DATE NULL,
            amount DECIMAL(10,2) NULL,
            payment_status VARCHAR(30) DEFAULT 'Unverified',
            payment_reference VARCHAR(100) NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_payment_policy
                FOREIGN KEY (policy_id)
                REFERENCES policy_records(policy_id)
        ) ENGINE=InnoDB
    """)

    # 6. Policy claims - no fabricated claim records
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS policy_claims (
            claim_id INT AUTO_INCREMENT PRIMARY KEY,
            policy_id VARCHAR(20) NOT NULL,
            claim_date DATE NULL,
            claim_amount DECIMAL(10,2) NULL,
            claim_status VARCHAR(30) DEFAULT 'Unverified',
            claim_description TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_claim_policy
                FOREIGN KEY (policy_id)
                REFERENCES policy_records(policy_id)
        ) ENGINE=InnoDB
    """)

    # 7. Policy documents - metadata only
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS policy_documents (
            document_id INT AUTO_INCREMENT PRIMARY KEY,
            policy_id VARCHAR(20) NOT NULL,
            document_type VARCHAR(50) NOT NULL,
            file_path VARCHAR(255) NULL,
            verification_status VARCHAR(30) DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_policy_document
                FOREIGN KEY (policy_id)
                REFERENCES policy_records(policy_id)
        ) ENGINE=InnoDB
    """)

    # 8. Foreign key from policy_records to insurer_directory
    if not foreign_key_exists("fk_policy_insurer"):
        cursor.execute("""
            ALTER TABLE policy_records
            ADD CONSTRAINT fk_policy_insurer
            FOREIGN KEY (insurer_id)
            REFERENCES insurer_directory(insurer_id)
        """)

    connection.commit()

    print("\nINSURANCE DATABASE EXPANSION COMPLETED")

    tables = [
        "policy_records",
        "insurer_directory",
        "policy_payments",
        "policy_claims",
        "policy_documents"
    ]

    print("\nTABLES:")
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
        print(f"- {table}: {cursor.fetchone()[0]} rows")

    cursor.execute("""
        SELECT COUNT(*)
        FROM policy_records
        WHERE insurer_id IS NOT NULL
    """)
    print("\nPolicies linked to insurers:", cursor.fetchone()[0])

except Exception:
    connection.rollback()
    raise

finally:
    cursor.close()
    connection.close()
