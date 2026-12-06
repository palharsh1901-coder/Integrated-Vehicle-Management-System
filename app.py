
import logging
import os

from flask import Flask, redirect, render_template, request

from integration import get_vehicle_data
from phase3_unstructured_context import load_unstructured_evidence
from decision_engine import make_decision

import cleansing
import adding
import history


# ---------------------------------------------------------
# LOGGING AND FLASK CONFIGURATION
# ---------------------------------------------------------

os.makedirs("logs", exist_ok=True)

logging.basicConfig(
    filename="logs/project.log",
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
app.config["MAX_FORM_MEMORY_SIZE"] = 4 * 1024 * 1024


# ---------------------------------------------------------
# BUILD COMPLETE VEHICLE INFORMATION
# ---------------------------------------------------------

def build_vehicle(data, final_decision):

    capture = data["capture"] or {}
    registration = data["registration"] or {}
    insurance = data["insurance"] or {}
    incident = data["incident"] or {}
    ministry = data["ministry"] or {}

    plates = (
        [data["resolved_plate"]]
        + [v["recorded"] for v in data["noisy_variants"]]
    )

    # -----------------------------------------------------
    # PHASE 3: UNSTRUCTURED OCR EVIDENCE
    # -----------------------------------------------------

    try:
        unstructured_evidence = load_unstructured_evidence(
            data["vehicle_number"]
        )

    except Exception as e:
        logger.exception(
            "Could not load unstructured evidence for %s",
            data["vehicle_number"]
        )

        unstructured_evidence = {
            "status": "LOAD_ERROR",
            "images": [],
            "message": str(e)
        }

    return {

        "vehicle_number": data["vehicle_number"],

        # -------------------------------------------------
        # CAPTURE INFORMATION
        # -------------------------------------------------

        "vehicle_type": capture.get("vehicle_type"),
        "vehicle_make": capture.get("vehicle_make"),
        "vehicle_model": capture.get("vehicle_model"),
        "vehicle_color": capture.get("vehicle_color"),
        "capture_datetime": capture.get("capture_datetime"),
        "camera_id": capture.get("camera_id"),
        "location": capture.get("location"),

        # -------------------------------------------------
        # REGISTRATION INFORMATION
        # -------------------------------------------------

        "registered_on": registration.get("registered_on"),
        "registering_authority": registration.get(
            "registering_authority"
        ),
        "owner_name": registration.get("owner_name"),
        "vehicle_class": registration.get("vehicle_class"),
        "registration_status": registration.get(
            "registration_status"
        ),

        # -------------------------------------------------
        # INSURANCE INFORMATION
        # -------------------------------------------------

        "policy_id": insurance.get("policy_id"),
        "insurer_name": insurance.get("insurer_name"),
        "policy_start": insurance.get("policy_start"),
        "policy_expiry": insurance.get("policy_expiry"),
        "premium": insurance.get("premium"),
        "insurance_status": insurance.get("insurance_status"),

        # -------------------------------------------------
        # INCIDENT INFORMATION
        # -------------------------------------------------

        "theft_status": incident.get("theft_status"),
        "recovery_status": incident.get("recovery_status"),
        "shredding_status": incident.get("shredding_status"),
        "shredding_date": incident.get("shredding_date"),

        # -------------------------------------------------
        # MINISTRY INFORMATION
        # -------------------------------------------------

        "report_date": ministry.get("report_date"),
        "reason": ministry.get("reason"),
        "risk_level": ministry.get("risk_level"),
        "recommended_action": ministry.get("recommended_action"),
        "report_status": ministry.get("report_status"),

        # -------------------------------------------------
        # PHASE 3: FK-BASED RELATED CONTEXT
        # -------------------------------------------------

        "phase3_context": data.get("phase3_context", {}),

        "phase3_context_status": data.get(
            "phase3_context_status",
            "NOT_FETCHED"
        ),

        # -------------------------------------------------
        # PHASE 3: UNSTRUCTURED OCR EVIDENCE
        # -------------------------------------------------

        "unstructured_evidence": unstructured_evidence.get(
            "images", []
        ),

        "unstructured_evidence_status": unstructured_evidence.get(
            "status", "NOT_FETCHED"
        ),

        "unstructured_evidence_message": unstructured_evidence.get(
            "message", ""
        ),

        # -------------------------------------------------
        # EXISTING FUNCTIONALITY
        # -------------------------------------------------

        "final_decision": final_decision,

        "photos": history.list_photos(plates),

        "timeline": history.build_timeline(data["members"]),
    }


# ---------------------------------------------------------
# GLOBAL SEARCH HISTORY
# ---------------------------------------------------------

@app.context_processor
def inject_search_history():
    """
    The History tab is available on every page.
    """

    return {
        "recent_searches": history.recent_searches()
    }


# ---------------------------------------------------------
# VEHICLE SEARCH
# ---------------------------------------------------------

def search(vehicle_number, context, scan_image=None, log=True):
    """
    Runs federated vehicle search and returns:
    (vehicle, info, error)
    """

    data = get_vehicle_data(vehicle_number, context)

    # No registration record = not registered.
    if not data["resolved_plate"] or not data["registration"]:

        logger.warning("Not registered: %s", vehicle_number)

        if log:
            history.log_search(
                vehicle_number,
                None,
                "NOT REGISTERED"
            )

        return (
            None,
            {
                "searched": vehicle_number,
                "not_registered": True,
                "closest": data["closest"],
                "fetched": data["fetched"],
                "full_scan": data["full_scan"]
            },
            None
        )

    # Save scanned image only when its plate matches the search.
    if scan_image:

        try:
            history.save_data_url(
                data["resolved_plate"],
                scan_image,
                "scan"
            )

        except Exception as e:
            logger.error(
                "Could not save scan image: %s",
                e
            )

    # Generate final decision.
    decision = make_decision(data)

    logger.info(
        "Decision for %s: %s",
        data["resolved_plate"],
        decision
    )

    info = {
        "searched": vehicle_number,
        "matches": data["matches"],
        "variants": data["noisy_variants"],
        "ambiguous": data["ambiguous"],
        "fetched": data["fetched"],
        "full_scan": data["full_scan"]
    }

    vehicle = build_vehicle(data, decision)

    # Record search history.
    if log:

        history.log_search(
            vehicle_number,
            data["resolved_plate"],
            decision,
            f"{vehicle['vehicle_make'] or ''} "
            f"{vehicle['vehicle_model'] or ''}",
            data["matches"][0]["score"],
            vehicle["photos"][0]["path"]
            if vehicle["photos"]
            else None
        )

    return vehicle, info, None


# ---------------------------------------------------------
# HOME / MAIN SEARCH ROUTE
# ---------------------------------------------------------

@app.route("/", methods=["GET", "POST"])
def home():

    vehicle, error, info = None, None, {}

    if request.method == "POST":

        vehicle_number = (
            request.form["vehicle_number"]
            .strip()
            .upper()
        )

        context = {
            k: request.form.get(k, "").strip()
            for k in ("make", "model", "color")
        }

        context = {
            k: v for k, v in context.items() if v
        }

        logger.info(
            "Vehicle search started: %s ctx=%s",
            vehicle_number,
            context
        )

        try:

            scan = request.form.get("scan_image")

            if (
                history.normalize(
                    request.form.get("scan_plate", "")
                )
                != history.normalize(vehicle_number)
            ):
                scan = None

            vehicle, info, error = search(
                vehicle_number,
                context,
                scan
            )

        except Exception as e:

            error = f"Database error: {e}"

            logger.exception(
                "Error while searching vehicle %s",
                vehicle_number
            )

    return render_template(
        "index.html",
        vehicle=vehicle,
        error=error,
        info=info,
        cleanse=None
    )


# ---------------------------------------------------------
# ADD VEHICLE PHOTO
# ---------------------------------------------------------

@app.route("/vehicle_photo", methods=["POST"])
def vehicle_photo():

    """
    Add a photo to an existing vehicle from the History section.
    """

    plate = request.form.get("plate", "")
    error = None

    try:

        f = request.files.get("photo")

        if not f or not f.filename:
            raise ValueError("Choose a photo first.")

        history.save_image(
            plate,
            f.read(),
            "upload"
        )

    except Exception as e:

        error = f"Photo not saved: {e}"

    try:

        vehicle, info, err = search(
            plate,
            {},
            log=False
        )

    except Exception as e:

        vehicle, info = None, {}
        err = f"Database error: {e}"

    return render_template(
        "index.html",
        vehicle=vehicle,
        info=info,
        error=error or err,
        cleanse=None,
        history_open=True
    )


# ---------------------------------------------------------
# ADD NEW VEHICLE
# ---------------------------------------------------------

@app.route("/add_vehicle", methods=["POST"])
def add_vehicle():

    form = request.form

    add_success = None
    add_error = None
    added_plate = None

    try:

        res = adding.add_vehicle(form)

        added_plate = res["plate"]
        add_success = res["message"]

        if res["failed"]:

            add_error = (
                "Some systems failed: "
                + " | ".join(res["failed"])
            )

        photo = request.files.get("photo")

        if photo and photo.filename:

            try:

                history.save_image(
                    added_plate,
                    photo.read(),
                    "add"
                )

                add_success += " Photo saved."

            except Exception as e:

                add_error = (
                    (add_error + " | ")
                    if add_error
                    else ""
                ) + f"Photo not saved: {e}"

        form = {}

    except Exception as e:

        add_error = f"Could not add vehicle: {e}"

        logger.exception(add_error)

    return render_template(
        "index.html",
        vehicle=None,
        info={},
        error=None,
        cleanse=None,
        form=form,
        add_success=add_success,
        add_error=add_error,
        added_plate=added_plate
    )


# ---------------------------------------------------------
# CLEAR SEARCH HISTORY
# ---------------------------------------------------------

@app.route("/history/clear", methods=["POST"])
def clear_history():

    history.clear_searches()

    return redirect("/#history")


# ---------------------------------------------------------
# DATA CLEANSING
# ---------------------------------------------------------

@app.route("/cleanse", methods=["GET", "POST"])
def cleanse():

    """
    GET  = Preview cleansing changes.
    POST = Apply cleansing changes.
    """

    applied = request.method == "POST"

    try:

        plan, anomalies = cleansing.run(
            apply=applied
        )

        result = {
            "applied": applied,
            "plan": plan,
            "anomalies": anomalies
        }

        error = None

    except Exception as e:

        result = None
        error = f"Cleansing error: {e}"

        logger.exception(error)

    return render_template(
        "index.html",
        vehicle=None,
        error=error,
        info={},
        cleanse=result
    )


# ---------------------------------------------------------
# APPLICATION ENTRY POINT
# ---------------------------------------------------------

if __name__ == "__main__":

    logger.info("Application started")

    app.run(debug=True)
