
import csv
import json
from pathlib import Path

from ocr_vehicle_images import (
    IMAGE_ROOT,
    image_hash,
    get_image_views,
    run_ocr,
    generate_candidates,
)
from integration import get_connection
from matching import normalize


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

OUTPUT_DIR = Path("phase3_evidence")
OUTPUT_DIR.mkdir(exist_ok=True)

CSV_FILE = OUTPUT_DIR / "unstructured_evidence.csv"
JSON_FILE = OUTPUT_DIR / "unstructured_evidence.json"

DATABASES = [
    {
        "name": "CAPTURE",
        "db": "vehicle_capture_db_phase3",
        "table": "vehicle_capture",
        "column": "plate_number",
    },
    {
        "name": "REGISTRATION",
        "db": "registration_info_db_phase3",
        "table": "registration_info",
        "column": "registration_number",
    },
    {
        "name": "INSURANCE",
        "db": "insurance_db_phase3",
        "table": "policy_records",
        "column": "vehicle_registration",
    },
    {
        "name": "INCIDENT",
        "db": "theft_shredding_db_phase3",
        "table": "vehicle_incidents",
        "column": "vehicle_ref",
    },
    {
        "name": "MINISTRY",
        "db": "ministry_reporting_db_phase3",
        "table": "ministry_reports",
        "column": "vehicle_number",
    },
]


# --------------------------------------------------
# READ-ONLY DATABASE LOOKUP
# --------------------------------------------------

def load_database_plates():

    database_records = {}

    for source in DATABASES:

        connection = None
        cursor = None

        try:
            connection = get_connection(
                "localhost",
                source["db"]
            )

            cursor = connection.cursor(dictionary=True)

            query = (
                f"SELECT `{source['column']}` AS plate "
                f"FROM `{source['table']}`"
            )

            cursor.execute(query)

            rows = cursor.fetchall()

            records = []

            for row in rows:

                plate = row["plate"]

                if plate is None:
                    continue

                records.append({
                    "plate": str(plate),
                    "normalized": normalize(str(plate))
                })

            database_records[source["name"]] = records

            print(
                f"{source['name']}: "
                f"{len(records)} plate records loaded"
            )

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()

    return database_records


# --------------------------------------------------
# EXACT DATABASE MATCHING
# --------------------------------------------------

def find_database_matches(candidates, database_records):

    matches = []

    normalized_candidates = {
        normalize(candidate)
        for candidate in candidates
        if normalize(candidate)
    }

    for source_name, records in database_records.items():

        for record in records:

            if record["normalized"] in normalized_candidates:

                matches.append({
                    "database": source_name,
                    "database_plate": record["plate"],
                    "normalized_plate": record["normalized"],
                    "match_type": "EXACT_NORMALIZED"
                })

    return matches


# --------------------------------------------------
# OCR PROCESSING
# --------------------------------------------------

def process_one_image(image_path, seen_hashes):

    folder_number = image_path.parent.name

    digest = image_hash(image_path)

    duplicate_of = seen_hashes.get(digest)

    if duplicate_of is None:
        seen_hashes[digest] = str(image_path)

    image_record = {
        "image_path": str(image_path),
        "folder_label": folder_number,
        "sha256": digest,
        "duplicate_of": duplicate_of,
        "raw_ocr": [],
        "ocr_candidates": [],
        "folder_label_in_ocr_candidates": False,
        "folder_label_database_matches": [],
        "candidate_database_matches": [],
        "review_status": ""
    }

    from PIL import Image

    image = Image.open(image_path).convert("RGB")

    views = get_image_views(image)

    all_candidates = set()

    for view_name, view_image in views.items():

        for psm in (6, 7, 11):

            raw_text = run_ocr(view_image, psm)

            if not raw_text:
                continue

            candidates = generate_candidates(raw_text)

            image_record["raw_ocr"].append({
                "view": view_name,
                "psm": psm,
                "raw_text": raw_text,
                "generated_candidates": candidates
            })

            all_candidates.update(candidates)

    image_record["ocr_candidates"] = sorted(all_candidates)

    image_record["folder_label_in_ocr_candidates"] = (
        normalize(folder_number) in {
            normalize(candidate)
            for candidate in all_candidates
        }
    )

    return image_record


# --------------------------------------------------
# EVIDENCE INTEGRATION
# --------------------------------------------------

def main():

    print("=" * 75)
    print("PHASE 3 - UNSTRUCTURED DATA INTEGRATION")
    print("=" * 75)

    image_files = sorted(
        path
        for path in IMAGE_ROOT.rglob("*")
        if path.suffix.lower() in (".jpg", ".jpeg", ".png")
    )

    print("\nImages discovered:", len(image_files))

    if not image_files:
        print("No images found.")
        return

    print("\nLoading Phase 3 database records...")

    database_records = load_database_plates()

    print("\nProcessing images and OCR...")

    seen_hashes = {}
    evidence_records = []

    for index, image_path in enumerate(image_files, start=1):

        print(
            f"\n[{index}/{len(image_files)}] "
            f"Processing: {image_path}"
        )

        try:

            record = process_one_image(
                image_path,
                seen_hashes
            )

            candidates = record["ocr_candidates"]

            record["candidate_database_matches"] = (
                find_database_matches(
                    candidates,
                    database_records
                )
            )

            record["folder_label_database_matches"] = (
                find_database_matches(
                    [record["folder_label"]],
                    database_records
                )
            )

            exact_match_found = bool(
                record["candidate_database_matches"]
            )

            folder_match = (
                record["folder_label_in_ocr_candidates"]
            )

            if record["duplicate_of"]:
                status = "DUPLICATE_REVIEW"

            elif not candidates:
                status = "REVIEW_NO_OCR_CANDIDATE"

            elif not exact_match_found:
                status = "REVIEW_NO_EXACT_DATABASE_MATCH"

            elif not folder_match:
                status = "REVIEW_FOLDER_OCR_MISMATCH"

            else:
                status = "DATABASE_MATCH_REQUIRES_VISUAL_REVIEW"

            record["review_status"] = status

            evidence_records.append(record)

            print("Folder:", record["folder_label"])
            print("Candidates:", candidates)
            print("Database matches:", len(
                record["candidate_database_matches"]
            ))
            print("Status:", status)

        except Exception as error:

            print("ERROR:", error)

            evidence_records.append({
                "image_path": str(image_path),
                "folder_label": image_path.parent.name,
                "sha256": None,
                "duplicate_of": None,
                "raw_ocr": [],
                "ocr_candidates": [],
                "folder_label_in_ocr_candidates": False,
                "folder_label_database_matches": [],
                "candidate_database_matches": [],
                "review_status": "PROCESSING_ERROR: " + str(error)
            })

    # --------------------------------------------------
    # SAVE JSON REPORT
    # --------------------------------------------------

    with open(JSON_FILE, "w", encoding="utf-8") as file:

        json.dump(
            evidence_records,
            file,
            indent=4,
            ensure_ascii=False
        )

    # --------------------------------------------------
    # SAVE CSV REPORT
    # --------------------------------------------------

    csv_columns = [
        "image_path",
        "folder_label",
        "sha256",
        "duplicate_of",
        "raw_ocr",
        "ocr_candidates",
        "folder_label_in_ocr_candidates",
        "folder_label_database_matches",
        "candidate_database_matches",
        "review_status"
    ]

    with open(
        CSV_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=csv_columns
        )

        writer.writeheader()

        for record in evidence_records:

            row = record.copy()

            for field in (
                "raw_ocr",
                "ocr_candidates",
                "folder_label_database_matches",
                "candidate_database_matches"
            ):
                row[field] = json.dumps(
                    row[field],
                    ensure_ascii=False
                )

            writer.writerow(row)

    # --------------------------------------------------
    # SUMMARY
    # --------------------------------------------------

    print("\n" + "=" * 75)
    print("UNSTRUCTURED DATA INTEGRATION COMPLETED")
    print("=" * 75)

    print("Total images:", len(evidence_records))

    print(
        "Unique image contents:",
        len({
            record["sha256"]
            for record in evidence_records
            if record["sha256"]
        })
    )

    print(
        "Duplicate images:",
        sum(
            1 for record in evidence_records
            if record["duplicate_of"]
        )
    )

    print(
        "Exact database matches:",
        sum(
            1 for record in evidence_records
            if record["candidate_database_matches"]
        )
    )

    print("\nReview status distribution:")

    statuses = {}

    for record in evidence_records:

        status = record["review_status"]

        statuses[status] = statuses.get(status, 0) + 1

    for status, count in sorted(statuses.items()):
        print(f"{status}: {count}")

    print("\nReports saved:")
    print(CSV_FILE)
    print(JSON_FILE)


if __name__ == "__main__":
    main()
