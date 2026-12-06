
from integration import SOURCES, get_connection

source = next(s for s in SOURCES if s["name"].upper() == "INCIDENT")
database = source["db"] + "_phase3"

connection = get_connection("localhost", database)
cursor = connection.cursor()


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
    print("INCIDENT DATABASE EXPANSION")
    print("=" * 65)

    # 1. Evidence metadata
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS incident_evidence (
            evidence_id INT AUTO_INCREMENT PRIMARY KEY,
            incident_id INT NOT NULL,
            evidence_type VARCHAR(50) NOT NULL,
            file_path VARCHAR(255) NULL,
            verification_status VARCHAR(30) DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_evidence_incident
                FOREIGN KEY (incident_id)
                REFERENCES vehicle_incidents(incident_id)
        ) ENGINE=InnoDB
    """)

    # 2. Recovery status snapshots derived from source records
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recovery_updates (
            update_id INT AUTO_INCREMENT PRIMARY KEY,
            incident_id INT NOT NULL,
            record_type VARCHAR(40) NOT NULL,
            recovery_status VARCHAR(30) NULL,
            update_date DATE NULL,
            source_note VARCHAR(150) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_recovery_snapshot (incident_id, record_type),
            CONSTRAINT fk_recovery_incident
                FOREIGN KEY (incident_id)
                REFERENCES vehicle_incidents(incident_id)
        ) ENGINE=InnoDB
    """)

    # 3. Investigation details - populated only when actual details exist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS investigation_details (
            investigation_id INT AUTO_INCREMENT PRIMARY KEY,
            incident_id INT NOT NULL,
            investigating_authority VARCHAR(100) NULL,
            investigation_status VARCHAR(40) NULL,
            investigation_reference VARCHAR(100) NULL,
            investigation_notes TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_investigation_incident
                FOREIGN KEY (incident_id)
                REFERENCES vehicle_incidents(incident_id)
        ) ENGINE=InnoDB
    """)

    # 4. Shredding status snapshots derived from source records
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS shredding_records (
            shredding_record_id INT AUTO_INCREMENT PRIMARY KEY,
            incident_id INT NOT NULL,
            record_type VARCHAR(40) NOT NULL,
            shredding_status VARCHAR(30) NULL,
            shredding_date DATE NULL,
            source_note VARCHAR(150) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_shredding_snapshot (incident_id, record_type),
            CONSTRAINT fk_shredding_incident
                FOREIGN KEY (incident_id)
                REFERENCES vehicle_incidents(incident_id)
        ) ENGINE=InnoDB
    """)

    # 5. Populate recovery snapshots from existing source data
    cursor.execute("""
        INSERT IGNORE INTO recovery_updates (
            incident_id,
            record_type,
            recovery_status,
            update_date,
            source_note
        )
        SELECT
            incident_id,
            'SOURCE_RECORD_SNAPSHOT',
            recovery_status,
            NULL,
            'Snapshot derived from existing vehicle incident record'
        FROM vehicle_incidents
    """)

    # 6. Populate shredding snapshots from existing source data
    cursor.execute("""
        INSERT IGNORE INTO shredding_records (
            incident_id,
            record_type,
            shredding_status,
            shredding_date,
            source_note
        )
        SELECT
            incident_id,
            'SOURCE_RECORD_SNAPSHOT',
            shredding_status,
            shredding_date,
            'Snapshot derived from existing vehicle incident record'
        FROM vehicle_incidents
    """)

    connection.commit()

    print("\nINCIDENT DATABASE EXPANSION COMPLETED")

    tables = [
        "vehicle_incidents",
        "incident_evidence",
        "recovery_updates",
        "investigation_details",
        "shredding_records"
    ]

    print("\nTABLES:")
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
        print(f"- {table}: {cursor.fetchone()[0]} rows")

    print("\nSOURCE STATUS DISTRIBUTION:")

    for column in ["theft_status", "recovery_status", "shredding_status"]:
        cursor.execute(f"""
            SELECT `{column}`, COUNT(*)
            FROM vehicle_incidents
            GROUP BY `{column}`
            ORDER BY COUNT(*) DESC
        """)
        print(f"\n{column}:")
        for row in cursor.fetchall():
            print(row)

except Exception:
    connection.rollback()
    raise

finally:
    cursor.close()
    connection.close()
