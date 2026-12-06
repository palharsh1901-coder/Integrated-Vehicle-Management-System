
import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()
systems = [
    (
        "System 1 - Vehicle Capture",
        os.getenv("CAPTURE_DB_HOST", "localhost"),
        "vehicle_capture_db"
    ),
    (
        "System 2 - Insurance",
        os.getenv("INSURANCE_DB_HOST", "localhost"),
        "insurance_db"
    ),
    (
        "System 3 - Theft/Shredding",
        os.getenv("INCIDENT_DB_HOST", "localhost"),
        "theft_shredding_db"
    ),
    ("System 4 - Registration", "localhost", "registration_info_db"),
    ("System 5 - Ministry", "localhost", "ministry_reporting_db"),
]

for name, host, database in systems:
    try:
        if host == "localhost":
            user = "root"
            password = os.getenv("LOCAL_DB_PASSWORD")
        else:
            user = "integration_user"
            password = os.getenv("REMOTE_DB_PASSWORD")

        if not password:
            raise ValueError("Database password environment variable is not set")

        conn = mysql.connector.connect(
            host=host,
            user=user,
            password=password,
            database=database
        )

        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()

        print(f"SUCCESS: {name}")

        cursor.close()
        conn.close()

    except Exception as e:
        print(f"FAILED: {name} -> {e}")
