
import csv
import json
from pathlib import Path

from integration import get_connection


DB_HOST = "localhost"
DB_NAME = "vehicle_capture_db_phase3"
CSV_PATH = Path("phase3_evidence/unstructured_evidence.csv")

# Folder labels are used only as evidence associations.
# They are NOT treated as verified vehicle identities.


def main():
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Evidence CSV not found: {CSV_PATH}")

    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        evidence_rows = list(csv.DictReader(f))

    connection = get_connection(DB_HOST, DB_NAME)
    cursor = connection.cursor()

    inserted_events = 0
    inserted_media = 0
    inserted_verifications = 0
    skipped_media = 0

    try:
        # Add an explicit field to distinguish folder association
        # from confirmed vehicle identity.
        cursor.execute("DESCRIBE capture_media")
        media_columns = {row[0] for row in cursor.fetchall()}

        if "association_status" not in media_columns:
            cursor.execute("""
                ALTER TABLE capture_media
                ADD COLUMN association_status VARCHAR(100)
                NOT NULL DEFAULT 'FOLDER_ASSOCIATED_UNVERIFIED'
            """)

        # Fetch all matching parent records.
        cursor.execute("""
            SELECT capture_id, plate_number, capture_datetime
            FROM vehicle_capture
        """)
        captures = cursor.fetchall()

        captures_by_plate = {}
        for capture_id, plate_number, capture_datetime in captures:
            captures_by_plate.setdefault(plate_number, []).append(
                (capture_id, capture_datetime)
            )

        # --------------------------------------------------
        # 1. CAPTURE EVENTS
        # These are derived from source capture timestamps.
        # They are not independent historical event records.
        # --------------------------------------------------
        for capture_id, plate_number, capture_datetime in captures:
            if capture_datetime is None:
                continue

            event_type = "CAPTURE_TIMESTAMP_DERIVED"
            notes = (
                "Derived from vehicle_capture.capture_datetime. "
                "This is not an independently recorded historical event."
            )

            cursor.execute("""
                SELECT event_id
                FROM capture_events
                WHERE capture_id = %s
                  AND event_type = %s
                  AND event_notes = %s
                LIMIT 1
            """, (capture_id, event_type, notes))

            if cursor.fetchone() is None:
                cursor.execute("""
                    INSERT INTO capture_events
                    (capture_id, event_type, event_datetime, event_notes)
                    VALUES (%s, %s, %s, %s)
                """, (capture_id, event_type, capture_datetime, notes))
                inserted_events += 1

        # --------------------------------------------------
        # 2. CAPTURE MEDIA
        # Process only one representative for each unique hash.
        # Insert only when exactly one parent capture exists.
        # --------------------------------------------------
        seen_hashes = set()

        for row in evidence_rows:
            folder = row.get("folder_label", "").strip()
            image_path = row.get("image_path", "").strip()
            image_hash = row.get("sha256", "").strip()
            duplicate_of = row.get("duplicate_of", "").strip()

            if not image_hash or not image_path:
                continue

            if duplicate_of or image_hash in seen_hashes:
                continue

            seen_hashes.add(image_hash)

            matching_captures = captures_by_plate.get(folder, [])

            # No parent or multiple possible parents:
            # do not invent a foreign-key association.
            if len(matching_captures) != 1:
                skipped_media += 1
                print(
                    f"MEDIA SKIPPED: {image_path} "
                    f"(folder={folder}, matching captures="
                    f"{len(matching_captures)})"
                )
                continue

            capture_id = matching_captures[0][0]

            cursor.execute("""
                SELECT media_id
                FROM capture_media
                WHERE capture_id = %s AND file_hash = %s
                LIMIT 1
            """, (capture_id, image_hash))

            if cursor.fetchone() is not None:
                continue

            cursor.execute("""
                INSERT INTO capture_media
                (capture_id, file_path, media_type, file_hash,
                 association_status)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                capture_id,
                image_path,
                "image",
                image_hash,
                "FOLDER_ASSOCIATED_UNVERIFIED"
            ))
            inserted_media += 1

        # --------------------------------------------------
        # 3. CAPTURE VERIFICATION
        # Preserve OCR evidence for manual review.
        # Never assign a verified status automatically.
        # --------------------------------------------------
        evidence_by_folder = {}

        for row in evidence_rows:
            folder = row.get("folder_label", "").strip()

            # Keep one representative OCR record per folder.
            if folder not in evidence_by_folder:
                evidence_by_folder[folder] = row

        for folder, row in evidence_by_folder.items():
            matching_captures = captures_by_plate.get(folder, [])

            if not matching_captures:
                print(f"VERIFICATION SKIPPED: no capture for {folder}")
                continue

            try:
                ocr_data = json.loads(row.get("raw_ocr", "[]"))
            except (json.JSONDecodeError, TypeError):
                ocr_data = []

            raw_texts = [
                item.get("raw_text", "")
                for item in ocr_data
                if item.get("raw_text")
            ]

            review_status = row.get("review_status", "UNKNOWN")

            for capture_id, _ in matching_captures:
                if len(matching_captures) > 1:
                    review_notes = (
                        "AMBIGUOUS_PARENT: multiple capture records exist "
                        "for this folder label. "
                    )
                else:
                    review_notes = ""

                review_notes += (
                    f"Folder label: {folder}. "
                    f"Evidence review status: {review_status}. "
                    "Folder association is not proof of vehicle identity. "
                    "No automatic identity verification was performed. "
                    f"OCR text: {' | '.join(raw_texts)}"
                )

                cursor.execute("""
                    SELECT verification_id
                    FROM capture_verification
                    WHERE capture_id = %s
                      AND ocr_engine = %s
                      AND verification_status = %s
                    LIMIT 1
                """, (capture_id, "Tesseract", "PENDING_REVIEW"))

                if cursor.fetchone() is not None:
                    continue

                cursor.execute("""
                    INSERT INTO capture_verification
                    (capture_id, observed_plate, ocr_engine,
                     verification_status, confidence, reviewed_at,
                     review_notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (
                    capture_id,
                    None,
                    "Tesseract",
                    "PENDING_REVIEW",
                    None,
                    None,
                    review_notes
                ))
                inserted_verifications += 1

        connection.commit()

        print("\nPHASE 3 CAPTURE DETAILS POPULATION")
        print("----------------------------------")
        print("New events inserted:", inserted_events)
        print("New media records inserted:", inserted_media)
        print("New verification records inserted:", inserted_verifications)
        print("Media records skipped:", skipped_media)
        print("Unique image hashes examined:", len(seen_hashes))
        print("Transaction committed successfully.")

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    main()
