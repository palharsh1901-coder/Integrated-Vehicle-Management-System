# Integrated Vehicle Management System

A Flask-based vehicle information and verification system that integrates multiple MySQL databases to provide a consolidated view of vehicle registration, insurance, theft incidents, camera capture records, and ministry reports.

## Project Overview

The Integrated Vehicle Management System brings vehicle-related information from multiple independent databases into a unified application. Users can search using a vehicle registration number, review related records, inspect vehicle photographs, and view an overall vehicle status.

The project was developed in three phases, progressively adding database integration, approximate vehicle-number matching, and relational context discovery.

## Key Features

- Federated search across five MySQL databases.
- Consolidated vehicle information from multiple sources.
- Approximate vehicle registration number matching.
- OCR-aware matching for common character recognition errors.
- Entity resolution using vehicle attributes and contextual information.
- Vehicle status and decision generation.
- Vehicle photograph upload and OCR processing.
- Vehicle history timeline and local search history.
- Add new vehicle records through the application.
- Data cleansing with preview and optional application.
- Foreign-key-based related-record discovery.
- Database verification and testing utilities.

## Technology Stack

- **Backend:** Python, Flask
- **Frontend:** HTML, Jinja2
- **Database:** MySQL
- **Local history storage:** SQLite
- **Matching:** Damerau-Levenshtein distance, Jaro similarity, Jaro-Winkler similarity
- **OCR:** Tesseract OCR, pytesseract
- **Image processing:** Pillow
- **Configuration:** python-dotenv

## Project Architecture

The application follows a modular architecture:

1. Flask application (`app.py`) handles user requests and the web interface.
2. Integration module (`integration.py`) retrieves vehicle records from multiple MySQL databases.
3. Matching module (`matching.py`) handles approximate matching and entity resolution.
4. Phase 3 context module (`phase3_context.py`) discovers related records through foreign-key relationships.
5. Decision engine (`decision_engine.py`) generates the final vehicle status.
6. History module (`history.py`) manages vehicle photographs, timelines, and local search history.


## Application Homepage

![Vehicle Management System Homepage](docs/images/homepage.png)


## Development Phases

### Phase 1 – Integrated Vehicle Management

The initial phase established the core vehicle management application.

- Flask-based web interface.
- Integration of five independent MySQL databases.
- Vehicle search using registration numbers.
- Consolidation of registration, insurance, incident, capture, and ministry information.
- Vehicle status generation.
- Addition of vehicle records.
- Photograph management and vehicle history.
- Data cleansing utilities.

### Phase 2 – Approximate Matching and Entity Resolution

The second phase improved search reliability when vehicle registration numbers contain OCR errors or character variations.

Matching techniques include:

- Text normalization and removal of non-alphanumeric characters.
- Weighted Damerau-Levenshtein similarity.
- Jaro similarity.
- Jaro-Winkler similarity.
- Handling of common OCR character confusions.
- Context-based comparison using available vehicle attributes such as make, model, and colour.

The matching process combines plate similarity and contextual similarity to rank candidate records.

### Phase 3 – Relational Context and Database Expansion

The third phase expanded the database structure and introduced foreign-key-based context discovery.

- Five Phase 3 database copies were created.
- Each database was expanded to five tables.
- Foreign-key relationships were introduced between related tables.
- Related records can be discovered using FK-PK relationships.
- Parameterized queries are used for related-record retrieval.
- Federated search and Phase 3 context verification utilities were developed.
- Unstructured image evidence and OCR processing were incorporated into the workflow.

**Database verification:** The recorded Phase 3 verification reported 25 tables and 20 foreign-key relationships across the five expanded databases. Some child tables contain no records; the verification confirms their schema and relationships, not that every table is populated.

## Vehicle Decision Rules

The decision engine evaluates available vehicle information in the following priority order:

| Condition | Decision |
|---|---|
| Theft status is Stolen | SUSPICIOUS - STOLEN VEHICLE |
| Shredding status is Shredded | SUSPICIOUS - SHREDDED VEHICLE |
| Registration record is missing | NOT REGISTERED |
| Insurance record is missing | UNINSURED |
| Insurance status is Expired | UNINSURED |
| Insurance status is Active | INSURED |
| No matching condition | UNKNOWN |

## Database Structure

The system integrates five original MySQL databases:

| Database | Main table | Information |
|---|---|---|
| Vehicle Capture | `vehicle_capture` | Camera capture records |
| Registration | `registration_info` | Vehicle registration details |
| Insurance | `policy_records` | Insurance policy information |
| Theft and Shredding | `vehicle_incidents` | Theft and shredding information |
| Ministry Reporting | `ministry_reports` | Ministry-related vehicle reports |

Phase 3 uses separate expanded database copies:

- `vehicle_capture_db_phase3`
- `registration_info_db_phase3`
- `insurance_db_phase3`
- `theft_shredding_db_phase3`
- `ministry_reporting_db_phase3`

The expanded schemas contain five tables each, with four foreign-key relationships per database.

## Project Structure

```text
Integrated-Vehicle-Management-System/
│
├── app.py
├── integration.py
├── matching.py
├── decision_engine.py
├── phase3_context.py
├── adding.py
├── cleansing.py
├── history.py
├── ocr_vehicle_images.py
├── vehicle_writer.py
│
├── templates/
│   └── index.html
│
├── docs/
│   ├── PROJECT_DOCUMENTATION.md
│   └── DATABASE_DESIGN.md
│
├── requirements.txt
├── .env.example
└── .gitignore
```

Additional Python scripts provide database inspection, Phase 3 expansion, verification, OCR candidate searching, and automated tests.

## Installation and Setup

### Prerequisites

- Python 3.10 or later.
- MySQL Server.
- Access to the five configured MySQL databases.
- Tesseract OCR installed separately for image text recognition.

### 1. Clone the repository

```bash
git clone https://github.com/palharsh1901-coder/Integrated-Vehicle-Management-System.git
cd Integrated-Vehicle-Management-System
```

### 2. Create and activate a virtual environment

Windows CMD:

```cmd
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```cmd
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root using `.env.example` as a template.

Configure the following variables with your own database credentials and host addresses:

- `LOCAL_DB_PASSWORD`
- `REMOTE_DB_PASSWORD`
- `CAPTURE_DB_HOST`
- `INSURANCE_DB_HOST`
- `INCIDENT_DB_HOST`

Registration and ministry databases are configured for localhost in the current implementation.

Do not commit `.env` or publish database passwords.

### 5. Configure Tesseract OCR

Install Tesseract OCR separately and ensure its executable path is configured in the OCR module for your operating system.

The Python package `pytesseract` alone does not install the Tesseract executable.

### 6. Run the application

```cmd
python app.py
```

Open the application at:

http://127.0.0.1:5000

The Flask development server is configured with debug mode enabled. Use an appropriate production server and disable debug mode for deployment.

## Testing and Verification

The repository includes scripts for different project components:

| Script | Purpose |
|---|---|
| `test_connections.py` | Database connectivity checks |
| `test_matching.py` | Approximate matching tests |
| `test_federated_phase3.py` | Federated search verification |
| `test_phase3_context.py` | FK-related context tests |
| `verify_all_phase3_databases.py` | Combined Phase 3 schema verification |
| `verify_phase3_copy.py` | Phase 3 database copy verification |

Run individual tests using Python, for example:

```cmd
python test_matching.py
python test_phase3_context.py
python verify_all_phase3_databases.py
```

Database-related tests require the relevant MySQL databases and credentials to be configured.

## Important Limitations

- Search results depend on the availability and accuracy of the connected databases.
- Approximate matching identifies possible candidates; it does not independently prove vehicle identity.
- OCR output may contain recognition errors and should be treated as supporting evidence, not definitive verification.
- Missing incident or insurance records should not automatically be interpreted as proof that no such record exists.
- Some Phase 3 child tables are currently empty.
- The original distributed databases may not be available to users who clone the repository. Database access must be configured separately.

## Security and Privacy

- Database credentials are provided through environment variables.
- Local environment files, logs, database files, private evidence, and vehicle photographs are excluded from the public repository.
- Users must configure their own database access.
- Do not publish private database credentials, personal vehicle information, or confidential evidence.

## Future Improvements

- Improved OCR accuracy and image preprocessing.
- More comprehensive automated integration tests.
- Enhanced database availability and error handling.
- Additional reporting and analytics.
- Production deployment and authentication.

## Author

**Harsh Pal**

GitHub: [palharsh1901-coder](https://github.com/palharsh1901-coder)

---

*Academic project – Integrated Vehicle Management System.*