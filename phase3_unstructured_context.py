
import json
from pathlib import Path

from matching import normalize


EVIDENCE_FILE = Path("phase3_evidence") / "unstructured_evidence.json"


def load_unstructured_evidence(vehicle_number):
    """
    Load OCR evidence associated with a vehicle folder label.

    Folder association is not proof of vehicle identity.
    Every returned image must be treated as unverified evidence.
    """
    if not EVIDENCE_FILE.exists():
        return {
            "status": "FILE_NOT_FOUND",
            "images": [],
            "message": str(EVIDENCE_FILE) + " not found"
        }

    try:
        with open(EVIDENCE_FILE, "r", encoding="utf-8") as file:
            records = json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        return {
            "status": "READ_ERROR",
            "images": [],
            "message": str(error)
        }

    target = normalize(vehicle_number or "")
    matched = []

    for record in records:
        folder_label = record.get("folder_label", "")

        if normalize(folder_label) != target:
            continue

        item = dict(record)

        # Convert the project image path into a Flask static-relative path.
        raw_path = str(item.get("image_path", "")).replace("\\", "/")
        marker = "static/"

        position = raw_path.lower().find(marker)

        if position >= 0:
            item["static_image_path"] = raw_path[position + len(marker):]
        else:
            item["static_image_path"] = ""

        # Explicitly distinguish folder association from verified identity.
        item["identity_verified"] = False
        item["evidence_warning"] = (
            "Folder association only. OCR/database identity is not verified."
        )

        matched.append(item)

    return {
        "status": "SUCCESS",
        "images": matched,
        "message": ""
    }
