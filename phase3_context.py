
"""
phase3_context.py

Phase 3: FK-PK based context discovery.

Reads related records from local Phase 3 database copies.
Does not modify any database.
"""

import logging

logger = logging.getLogger(__name__)


# Each query uses the exact FK-PK relationships from the verified schemas.
# The first argument is the parent primary-key column in the matched row.

QUERIES = {
    "capture": {
        "camera_details": """
            SELECT vc.capture_id, cr.camera_id, cr.location AS camera_location,
                   cr.camera_status, cr.created_at AS camera_created_at
            FROM vehicle_capture vc
            LEFT JOIN camera_registry cr
                ON vc.camera_id = cr.camera_id
            WHERE vc.capture_id IN ({})
        """,
        "events": """
            SELECT *
            FROM capture_events
            WHERE capture_id IN ({})
        """,
        "media": """
            SELECT *
            FROM capture_media
            WHERE capture_id IN ({})
        """,
        "verification": """
            SELECT *
            FROM capture_verification
            WHERE capture_id IN ({})
        """,
    },

    "registration": {
        "linked_entities": """
            SELECT r.registration_id,
                   r.registration_number,
                   r.authority_id,
                   a.authority_name,
                   r.owner_id,
                   o.owner_name AS linked_owner_name
            FROM registration_info r
            LEFT JOIN authority_registry a
                ON r.authority_id = a.authority_id
            LEFT JOIN owner_details o
                ON r.owner_id = o.owner_id
            WHERE r.registration_id IN ({})
        """,
        "history": """
            SELECT *
            FROM registration_history
            WHERE registration_id IN ({})
        """,
        "documents": """
            SELECT *
            FROM registration_documents
            WHERE registration_id IN ({})
        """,
    },

    "insurance": {
        "linked_entities": """
            SELECT p.policy_id,
                   p.vehicle_registration,
                   p.insurer_id,
                   i.insurer_name AS linked_insurer_name
            FROM policy_records p
            LEFT JOIN insurer_directory i
                ON p.insurer_id = i.insurer_id
            WHERE p.policy_id IN ({})
        """,
        "claims": """
            SELECT *
            FROM policy_claims
            WHERE policy_id IN ({})
        """,
        "payments": """
            SELECT *
            FROM policy_payments
            WHERE policy_id IN ({})
        """,
        "documents": """
            SELECT *
            FROM policy_documents
            WHERE policy_id IN ({})
        """,
    },

    "incident": {
        "evidence": """
            SELECT *
            FROM incident_evidence
            WHERE incident_id IN ({})
        """,
        "investigation": """
            SELECT *
            FROM investigation_details
            WHERE incident_id IN ({})
        """,
        "recovery_updates": """
            SELECT *
            FROM recovery_updates
            WHERE incident_id IN ({})
        """,
        "shredding_records": """
            SELECT *
            FROM shredding_records
            WHERE incident_id IN ({})
        """,
    },

    "ministry": {
        "linked_actions": """
            SELECT m.report_id, m.action_id,
                   a.action_name AS linked_action_name
            FROM ministry_reports m
            LEFT JOIN report_actions a
                ON m.action_id = a.action_id
            WHERE m.report_id IN ({})
        """,
        "recommendations": """
            SELECT *
            FROM report_recommendations
            WHERE report_id IN ({})
        """,
        "documents": """
            SELECT *
            FROM report_documents
            WHERE report_id IN ({})
        """,
        "history": """
            SELECT *
            FROM report_history
            WHERE report_id IN ({})
        """,
    },
}


PARENT_ID_COLUMNS = {
    "capture": "capture_id",
    "registration": "registration_id",
    "insurance": "policy_id",
    "incident": "incident_id",
    "ministry": "report_id",
}


def _fetch_rows(cursor, query, ids):
    """Execute a parameterized IN query for the supplied parent IDs."""

    if not ids:
        return []

    placeholders = ", ".join(["%s"] * len(ids))
    sql = query.format(placeholders)

    cursor.execute(sql, tuple(ids))
    return cursor.fetchall()


def fetch_related_context(members, sources, connection_factory):
    """
    Retrieve related Phase 3 records for matched entity members.

    Parameters:
        members:
            Entity members from integration.py.
            Each member contains source and row.

        sources:
            Existing SOURCES configuration from integration.py.

        connection_factory:
            Existing get_connection function.

    Returns:
        Dictionary containing related records grouped by database
        and relationship.
    """

    result = {}

    source_map = {s["name"]: s for s in sources}

    for source_name, id_column in PARENT_ID_COLUMNS.items():

        source_members = [
            m for m in members
            if m.get("source") == source_name
        ]

        parent_ids = list(dict.fromkeys(
            m["row"].get(id_column)
            for m in source_members
            if m.get("row", {}).get(id_column) is not None
        ))

        result[source_name] = {
            "parent_ids": parent_ids,
            "related": {},
            "total_related_records": 0,
        }

        if not parent_ids:
            continue

        source = source_map[source_name]
        phase3_database = source["db"] + "_phase3"

        conn = None
        cursor = None

        try:
            logger.info(
                "Fetching Phase 3 context from %s for %d parent record(s)",
                phase3_database, len(parent_ids)
            )

            conn = connection_factory("localhost", phase3_database)
            cursor = conn.cursor(dictionary=True)

            for relationship, query in QUERIES[source_name].items():

                rows = _fetch_rows(cursor, query, parent_ids)

                result[source_name]["related"][relationship] = rows
                result[source_name]["total_related_records"] += len(rows)

                logger.info(
                    "%s.%s: %d related record(s)",
                    source_name, relationship, len(rows)
                )

        except Exception:
            logger.exception(
                "Phase 3 context discovery failed for %s",
                phase3_database
            )
            raise

        finally:
            if cursor:
                cursor.close()

            if conn:
                conn.close()

    return result
