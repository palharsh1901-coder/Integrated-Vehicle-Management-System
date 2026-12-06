import hashlib
import re
from pathlib import Path

import pytesseract
from PIL import Image, ImageEnhance, ImageFilter, ImageOps


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

IMAGE_ROOT = Path("static/vehicle_images")

OUTPUT_DIR = Path("ocr_debug")
OUTPUT_DIR.mkdir(exist_ok=True)

# Indian vehicle registration format:
# State + RTO + Series + Number
PLATE_PATTERN = re.compile(
    r"^[A-Z]{2}\d{1,2}[A-Z]{1,3}\d{1,4}$"
)


# --------------------------------------------------
# DUPLICATE IMAGE DETECTION
# --------------------------------------------------

def image_hash(image_path):
    digest = hashlib.sha256()

    with open(image_path, "rb") as file:
        for chunk in iter(lambda: file.read(8192), b""):
            digest.update(chunk)

    return digest.hexdigest()


# --------------------------------------------------
# IMAGE PREPROCESSING
# --------------------------------------------------

def preprocess_image(image):
    image = ImageOps.grayscale(image)
    image = ImageOps.autocontrast(image)

    image = image.resize(
        (image.width * 4, image.height * 4)
    )

    image = ImageEnhance.Contrast(image).enhance(2.0)
    image = ImageEnhance.Sharpness(image).enhance(2.0)

    return image


def get_image_views(image):
    width, height = image.size

    # Full image
    full_image = preprocess_image(image)

    # General lower-centre crop
    general_crop = image.crop((
        int(width * 0.10),
        int(height * 0.50),
        int(width * 0.90),
        int(height * 0.90)
    ))

    general_crop = preprocess_image(general_crop)

    # Narrower centre crop for front-facing vehicle images
    centre_crop = image.crop((
        int(width * 0.15),
        int(height * 0.55),
        int(width * 0.85),
        int(height * 0.88)
    ))

    centre_crop = preprocess_image(centre_crop)

    return {
        "full": full_image,
        "general_crop": general_crop,
        "centre_crop": centre_crop
    }


# --------------------------------------------------
# OCR EXECUTION
# --------------------------------------------------

def run_ocr(image, psm):
    config = (
        f"--oem 3 --psm {psm} "
        "-c tessedit_char_whitelist="
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    )

    return pytesseract.image_to_string(
        image,
        config=config
    ).strip()


# --------------------------------------------------
# OCR CHARACTER CORRECTION
# --------------------------------------------------

def generate_candidates(raw_text):
    """
    Generate possible Indian registration numbers.

    Original OCR text is preserved.
    Corrections are suggestions, not confirmed identities.
    """

    cleaned = re.sub(
        r"[^A-Z0-9]",
        "",
        raw_text.upper()
    )

    candidates = set()

    # Try possible splits between series and number.
    for series_length in (1, 2, 3):

        number_length = len(cleaned) - 4 - series_length

        if not 1 <= number_length <= 4:
            continue

        state = cleaned[:2]
        rto = cleaned[2:4]
        series = cleaned[4:4 + series_length]
        number = cleaned[4 + series_length:]

        # Common OCR confusion corrections
        rto = (
            rto.replace("I", "1")
               .replace("L", "1")
               .replace("O", "0")
               .replace("S", "5")
               .replace("B", "8")
        )

        number = (
            number.replace("O", "0")
                  .replace("I", "1")
                  .replace("L", "1")
                  .replace("S", "5")
                  .replace("B", "8")
            )

        series = (
            series.replace("0", "O")
                  .replace("1", "I")
                  .replace("5", "S")
                  .replace("8", "B")
        )

        candidate = state + rto + series + number

        if PLATE_PATTERN.fullmatch(candidate):
            candidates.add(candidate)

    return sorted(candidates)


# --------------------------------------------------
# PROCESS ONE IMAGE
# --------------------------------------------------

def process_image(image_path, duplicate_of=None):

    folder_number = image_path.parent.name

    print("\n" + "=" * 75)
    print("Image:", image_path)
    print("Folder number:", folder_number)

    if duplicate_of:
        print("Duplicate of:", duplicate_of)

    image = Image.open(image_path).convert("RGB")

    views = get_image_views(image)

    all_raw_results = []
    all_candidates = set()

    for view_name, view_image in views.items():

        # Save debug crops
        if view_name != "full":
            debug_path = OUTPUT_DIR / (
                image_path.stem + "_" + view_name + ".png"
            )

            view_image.save(debug_path)

        for psm in (6, 7, 11):

            raw = run_ocr(view_image, psm)

            if not raw:
                continue

            candidates = generate_candidates(raw)

            all_raw_results.append(raw)
            all_candidates.update(candidates)

            print(
                f"{view_name} | PSM {psm} | "
                f"Raw: {raw!r} | Candidates: {candidates}"
            )

    print("\nFinal candidate list:", sorted(all_candidates))

    if not all_candidates:
        print("Status: REVIEW - No valid candidate detected")

    elif folder_number in all_candidates:
        print("Status: FOLDER MATCH - Candidate found")

    else:
        print("Status: REVIEW - Folder and OCR candidate differ")

    if len(all_candidates) > 1:
        print("Status: MULTIPLE CANDIDATES - Manual verification needed")

    return sorted(all_candidates)


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    image_files = sorted(
        path
        for path in IMAGE_ROOT.rglob("*")
        if path.suffix.lower() in (
            ".jpg",
            ".jpeg",
            ".png"
        )
    )

    print("Total images found:", len(image_files))

    if not image_files:
        print("No images found.")
        return

    seen_hashes = {}

    total_duplicates = 0

    for image_path in image_files:

        digest = image_hash(image_path)

        duplicate_of = seen_hashes.get(digest)

        if duplicate_of:
            total_duplicates += 1
        else:
            seen_hashes[digest] = image_path

        try:
            process_image(
                image_path,
                duplicate_of
            )

        except Exception as error:
            print("\nERROR:", image_path, error)

    print("\n" + "=" * 75)
    print("OCR PROCESSING COMPLETED")
    print("Total images:", len(image_files))
    print("Unique image contents:", len(seen_hashes))
    print("Duplicate images:", total_duplicates)
    print("Debug crops saved in:", OUTPUT_DIR)


if __name__ == "__main__":
    main()