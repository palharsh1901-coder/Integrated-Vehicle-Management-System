
from integration import SOURCES, get_connection

source = next(s for s in SOURCES if s["name"].upper() == "MINISTRY")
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
    print("MINISTRY DATABASE EXPANSION")
    print("=" * 65)

    # 1. Unique recommended-action catalogue
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS report_actions (
            action_id INT AUTO_INCREMENT PRIMARY KEY,
            action_name VARCHAR(100) NOT NULL UNIQUE
        ) ENGINE=InnoDB
    """)

    # 2. Add action relationship to existing reports
    if not column_exists("ministry_reports", "action_id"):
        cursor.execute("""
            ALTER TABLE ministry_reports
            ADD COLUMN action_id INT NULL
        """)

    # 3. Populate action catalogue from source data
    cursor.execute("""
        INSERT IGNORE INTO report_actions (action_name)
        SELECT DISTINCT recommended_action
        FROM ministry_reports
        WHERE recommended_action IS NOT NULL
          AND TRIM(recommended_action) <> ''
    """)

    # 4. Link reports to their actions
    cursor.execute("""
        UPDATE ministry_reports r
        JOIN report_actions a
          ON r.recommended_action = a.action_name
        SET r.action_id = a.action_id
    """)

    # 5. Report-wise recommendation snapshots
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS report_recommendations (
            recommendation_id INT AUTO_INCREMENT PRIMARY KEY,
            report_id INT NOT NULL,
            record_type VARCHAR(40) NOT NULL,
            reason VARCHAR(100) NULL,
            risk_level VARCHAR(20) NULL,
            recommended_action VARCHAR(100) NULL,
            source_note VARCHAR(150) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_recommendation_snapshot (report_id, record_type),
            CONSTRAINT fk_recommendation_report
                FOREIGN KEY (report_id)
                REFERENCES ministry_reports(report_id)
        ) ENGINE=InnoDB
    """)

    # 6. Report status history snapshots
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS report_history (
            history_id INT AUTO_INCREMENT PRIMARY KEY,
            report_id INT NOT NULL,
            record_type VARCHAR(40) NOT NULL,
            report_status VARCHAR(30) NULL,
            status_date DATE NULL,
            source_note VARCHAR(150) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_report_snapshot (report_id, record_type),
            CONSTRAINT fk_history_report
                FOREIGN KEY (report_id)
                REFERENCES ministry_reports(report_id)
        ) ENGINE=InnoDB
    """)

    # 7. Document metadata - no fabricated documents
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS report_documents (
            document_id INT AUTO_INCREMENT PRIMARY KEY,
            report_id INT NOT NULL,
            document_type VARCHAR(50) NOT NULL,
            file_path VARCHAR(255) NULL,
            verification_status VARCHAR(30) DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_document_report
                FOREIGN KEY (report_id)
                REFERENCES ministry_reports(report_id)
        ) ENGINE=InnoDB
    """)

    # 8. Populate recommendation snapshots from existing reports
    cursor.execute("""
        INSERT IGNORE INTO report_recommendations (
            report_id,
            record_type,
            reason,
            risk_level,
            recommended_action,
            source_note
        )
        SELECT
            report_id,
            'SOURCE_RECORD_SNAPSHOT',
            reason,
            risk_level,
            recommended_action,
            'Snapshot derived from existing ministry report'
        FROM ministry_reports
    """)

    # 9. Populate report status snapshots
    cursor.execute("""
        INSERT IGNORE INTO report_history (
            report_id,
            record_type,
            report_status,
            status_date,
            source_note
        )
        SELECT
            report_id,
            'SOURCE_RECORD_SNAPSHOT',
            report_status,
            report_date,
            'Snapshot derived from existing ministry report'
        FROM ministry_reports
    """)

    # 10. Add foreign key from main report to action catalogue
    if not foreign_key_exists("fk_ministry_action"):
        cursor.execute("""
            ALTER TABLE ministry_reports
            ADD CONSTRAINT fk_ministry_action
            FOREIGN KEY (action_id)
            REFERENCES report_actions(action_id)
        """)

    connection.commit()

    print("\nMINISTRY DATABASE EXPANSION COMPLETED")

    tables = [
        "ministry_reports",
        "report_actions",
        "report_recommendations",
        "report_documents",
        "report_history"
    ]

    print("\nTABLES:")
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
        print(f"- {table}: {cursor.fetchone()[0]} rows")

    cursor.execute("""
        SELECT COUNT(*)
        FROM ministry_reports
        WHERE action_id IS NOT NULL
    """)
    print("\nReports linked to actions:", cursor.fetchone()[0])

    print("\nREPORT STATUS DISTRIBUTION:")
    cursor.execute("""
        SELECT report_status, COUNT(*)
        FROM ministry_reports
        GROUP BY report_status
        ORDER BY COUNT(*) DESC
    """)
    for row in cursor.fetchall():
        print(row)

except Exception:
    connection.rollback()
    raise

finally:
    cursor.close()
    connection.close()
