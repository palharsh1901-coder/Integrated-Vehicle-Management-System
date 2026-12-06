
from integration import get_connection


DB = "vehicle_capture_db_phase3"


def column_info(cursor, table, column):
    cursor.execute("""
        SELECT COLUMN_TYPE, CHARACTER_SET_NAME, COLLATION_NAME
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = %s
          AND COLUMN_NAME = %s
    """, (DB, table, column))

    result = cursor.fetchone()

    if not result:
        raise RuntimeError(
            f"Column not found: {table}.{column}"
        )

    return result


def foreign_key_exists(cursor, table, constraint):
    cursor.execute("""
        SELECT COUNT(*)
        FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = %s
          AND TABLE_NAME = %s
          AND CONSTRAINT_NAME = %s
          AND CONSTRAINT_TYPE = 'FOREIGN KEY'
    """, (DB, table, constraint))

    return cursor.fetchone()[0] > 0


def main():
    connection = get_connection("localhost", DB)
    cursor = connection.cursor()

    try:
        # Get exact existing column types for FK compatibility.
        camera_type, camera_charset, camera_collation = column_info(
            cursor, "vehicle_capture", "camera_id"
        )

        capture_id_type, _, _ = column_info(
            cursor, "vehicle_capture", "capture_id"
        )

        camera_definition = camera_type

        if camera_charset:
            camera_definition += f" CHARACTER SET {camera_charset}"

        if camera_collation:
            camera_definition += f" COLLATE {camera_collation}"

        # 1. Camera master table
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS camera_registry (
                camera_id {camera_definition} NOT NULL,
                location VARCHAR(100),
                camera_status VARCHAR(20) DEFAULT 'Active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (camera_id)
            ) ENGINE=InnoDB
        """)

        # Populate registry from actual capture records.
        cursor.execute("""
            INSERT IGNORE INTO camera_registry
                (camera_id, location)
            SELECT camera_id, MAX(location)
            FROM vehicle_capture
            WHERE camera_id IS NOT NULL
            GROUP BY camera_id
        """)

        # 2. Capture events
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS capture_events (
                event_id BIGINT AUTO_INCREMENT PRIMARY KEY,
                capture_id {capture_id_type} NOT NULL,
                event_type VARCHAR(50) NOT NULL,
                event_datetime DATETIME,
                event_notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_event_capture (capture_id),
                CONSTRAINT fk_event_capture
                    FOREIGN KEY (capture_id)
                    REFERENCES vehicle_capture(capture_id)
                    ON DELETE CASCADE
            ) ENGINE=InnoDB
        """)

        # 3. Capture media / evidence
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS capture_media (
                media_id BIGINT AUTO_INCREMENT PRIMARY KEY,
                capture_id {capture_id_type} NOT NULL,
                file_path VARCHAR(500) NOT NULL,
                media_type VARCHAR(30) DEFAULT 'image',
                file_hash CHAR(64),
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_media_capture (capture_id),
                CONSTRAINT fk_media_capture
                    FOREIGN KEY (capture_id)
                    REFERENCES vehicle_capture(capture_id)
                    ON DELETE CASCADE
            ) ENGINE=InnoDB
        """)

        # 4. OCR / verification results
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS capture_verification (
                verification_id BIGINT AUTO_INCREMENT PRIMARY KEY,
                capture_id {capture_id_type} NOT NULL,
                observed_plate VARCHAR(20),
                ocr_engine VARCHAR(50),
                verification_status VARCHAR(30) DEFAULT 'Pending',
                confidence DECIMAL(5,2),
                reviewed_at DATETIME,
                review_notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_verification_capture (capture_id),
                CONSTRAINT fk_verification_capture
                    FOREIGN KEY (capture_id)
                    REFERENCES vehicle_capture(capture_id)
                    ON DELETE CASCADE
            ) ENGINE=InnoDB
        """)

        # Connect existing vehicle_capture.camera_id
        # to camera_registry.camera_id.
        if not foreign_key_exists(
            cursor,
            "vehicle_capture",
            "fk_capture_camera"
        ):
            cursor.execute("""
                ALTER TABLE vehicle_capture
                ADD CONSTRAINT fk_capture_camera
                FOREIGN KEY (camera_id)
                REFERENCES camera_registry(camera_id)
            """)

        connection.commit()

        print("CAPTURE DATABASE EXPANSION COMPLETED")
        print("Camera registry populated from existing records.")

        # Verify tables and row counts.
        cursor.execute("SHOW TABLES")
        print("\nTables:")

        for row in cursor.fetchall():
            print("-", row[0])

        cursor.execute("SELECT COUNT(*) FROM camera_registry")
        print(
            "\nCamera registry rows:",
            cursor.fetchone()[0]
        )

        cursor.execute("""
            SELECT COUNT(*)
            FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = %s
              AND REFERENCED_TABLE_NAME IS NOT NULL
        """, (DB,))

        print(
            "Foreign key relationships:",
            cursor.fetchone()[0]
        )

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    main()
