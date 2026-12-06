
import csv
import json
from pathlib import Path

folder = Path("phase3_evidence")

json_file = folder / "unstructured_evidence.json"
csv_file = folder / "unstructured_evidence.csv"

with open(json_file, encoding="utf-8") as file:
    records = json.load(file)

for record in records:

    folder_matches = record.get(
        "folder_label_database_matches", []
    )

    ocr_matches = record.get(
        "candidate_database_matches", []
    )

    candidates = record.get("ocr_candidates", [])

    record["duplicate_image"] = bool(
        record.get("duplicate_of")
    )

    record["folder_database_match_count"] = len(
        folder_matches
    )

    record["ocr_database_match_count"] = len(
        ocr_matches
    )

    if not folder_matches:
        status = "REVIEW_NO_FOLDER_DATABASE_MATCH"

    elif not candidates:
        status = "FOLDER_MATCH_OCR_UNREADABLE"

    elif not ocr_matches:
        status = "FOLDER_MATCH_OCR_DATABASE_MISMATCH"

    elif not record.get("folder_label_in_ocr_candidates"):
        status = "REVIEW_FOLDER_OCR_MISMATCH"

    else:
        status = "FOLDER_AND_OCR_DATABASE_MATCH"

    record["review_status"] = status

with open(json_file, "w", encoding="utf-8") as file:
    json.dump(records, file, indent=4, ensure_ascii=False)

columns = [
    "image_path",
    "folder_label",
    "sha256",
    "duplicate_of",
    "duplicate_image",
    "folder_database_match_count",
    "ocr_database_match_count",
    "raw_ocr",
    "ocr_candidates",
    "folder_label_database_matches",
    "candidate_database_matches",
    "review_status"
]

with open(csv_file, "w", newline="", encoding="utf-8-sig") as file:

    writer = csv.DictWriter(file, fieldnames=columns)
    writer.writeheader()

    for record in records:

        row = {}

        for column in columns:
            value = record.get(column)

            if isinstance(value, (list, dict)):
                value = json.dumps(value, ensure_ascii=False)

            row[column] = value

        writer.writerow(row)

print("EVIDENCE REPORT UPDATED")
print("Total images:", len(records))
print("Duplicates:", sum(r["duplicate_image"] for r in records))

print("\nReview status distribution:")

statuses = {}

for record in records:
    status = record["review_status"]
    statuses[status] = statuses.get(status, 0) + 1

for status, count in sorted(statuses.items()):
    print(status, ":", count)

print("\nUpdated files:")
print(json_file)
print(csv_file)
