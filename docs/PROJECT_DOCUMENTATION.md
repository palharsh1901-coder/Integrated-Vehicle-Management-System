# Integrated Vehicle Management System
## Detailed Project Documentation

## 1. Introduction

The Integrated Vehicle Management System is a web-based application developed using Python Flask and MySQL. Its primary objective is to consolidate vehicle-related information stored across multiple independent databases and provide a unified interface for vehicle search, verification, and history analysis.

Vehicle information is often distributed across different systems, such as registration authorities, insurance providers, camera capture systems, incident databases, and ministry reporting systems. This project integrates these sources to provide a consolidated view of a vehicle.

The system was developed incrementally through three phases:

- Phase 1: Core application and multi-database integration.
- Phase 2: Approximate matching and entity resolution.
- Phase 3: Database expansion, relational context discovery, and unstructured evidence processing.

## 2. System Objectives

The main objectives are:

1. Integrate vehicle information from multiple independent databases.
2. Provide a unified vehicle search interface.
3. Retrieve and consolidate information from different sources.
4. Handle variations and OCR errors in vehicle registration numbers.
5. Identify potentially matching vehicle records using contextual attributes.
6. Generate an overall vehicle status using predefined decision rules.
7. Maintain vehicle photographs and search history.
8. Discover related records through database relationships.
9. Support data inspection, cleansing, and verification.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Web framework | Flask |
| Frontend | HTML, Jinja2 |
| Relational database | MySQL |
| Local history database | SQLite |
| Database connector | mysql-connector-python |
| Approximate matching | Damerau-Levenshtein, Jaro, Jaro-Winkler |
| OCR engine | Tesseract OCR |
| OCR Python interface | pytesseract |
| Image processing | Pillow |
| Configuration management | python-dotenv |

## 4. System Architecture

The application uses a modular architecture in which different components handle web requests, database access, matching, decision generation, image processing, and history management.

### 4.1 High-Level Architecture

```text
                 USER
                  |
                  v
          Flask Web Interface
               app.py
                  |
                  v
          Vehicle Search Request
                  |
                  v
          Integration Module
             integration.py
                  |
        +---------+----------+
        |         |          |
        v         v          v
     Capture  Registration Insurance
       DB         DB          DB
        |         |           |
        +---------+-----------+
                  |
        +---------+----------+
        |                    |
        v                    v
    Incident DB          Ministry DB
        |                    |
        +---------+----------+
                  |
                  v
        Candidate Consolidation
                  |
                  v
       Approximate Matching
             matching.py
                  |
                  v
       Entity Resolution and
       Contextual Comparison
                  |
                  v
       Phase 3 FK-PK Context
          phase3_context.py
                  |
                  v
          Decision Engine
         decision_engine.py
                  |
                  v
        Consolidated Result
                  |
                  v
           Flask Interface
```

### 4.2 Module Responsibilities

| Module | Responsibility |
|---|---|
| `app.py` | Flask application, routes, request handling, and result rendering |
| `integration.py` | Database connections, federated search, candidate retrieval, and consolidation |
| `matching.py` | Registration-number similarity and entity resolution |
| `decision_engine.py` | Final vehicle status generation |
| `phase3_context.py` | Foreign-key-based related-record discovery |
| `adding.py` | Adding new vehicle records |
| `cleansing.py` | Data cleansing and preview/apply operations |
| `history.py` | Vehicle images, timelines, and search history |
| `ocr_vehicle_images.py` | Image preprocessing and OCR processing |
| `vehicle_writer.py` | Vehicle-related database writing operations |

## 5. Phase 1 – Core Vehicle Management and Database Integration

### 5.1 Overview

The first phase established the core web application and integrated five independent MySQL databases.

Each database contains information related to a different aspect of vehicle management.

### 5.2 Integrated Data Sources

| Source | Main table | Registration number column |
|---|---|---|
| Vehicle Capture | `vehicle_capture` | `plate_number` |
| Registration | `registration_info` | `registration_number` |
| Insurance | `policy_records` | `vehicle_registration` |
| Theft and Shredding | `vehicle_incidents` | `vehicle_ref` |
| Ministry Reporting | `ministry_reports` | `vehicle_number` |

The databases are independently maintained. The integration module retrieves relevant records from these sources and consolidates them for application-level processing.

### 5.3 Database Connectivity

The `integration.py` module manages database connections using MySQL Connector.

Connection configuration is externalized through environment variables for database passwords and configurable remote database hosts.

The application uses separate connection configurations for local and remote database systems.

### 5.4 Federated Search

Federated search allows the application to retrieve vehicle-related information from multiple databases using a single search request.

General workflow:

1. Receive the vehicle registration number from the user.
2. Normalize the registration number.
3. Generate database search candidates.
4. Retrieve relevant records from the configured data sources.
5. Consolidate records from different systems.
6. Pass the retrieved information to the matching and decision modules.
7. Display the consolidated result.

### 5.5 Vehicle Management Interface

The Flask application provides the following capabilities:

- Search for vehicle information.
- Display registration and insurance details.
- Display incident and ministry information.
- Add vehicle information through a form.
- Upload or associate vehicle photographs.
- Display vehicle history and timeline.
- View recent search history.
- Clear local search history.
- Access data cleansing functionality.

### 5.6 Vehicle Decision Engine

The `decision_engine.py` module evaluates retrieved information and produces an overall status.

The evaluation priority is:

1. If theft status is `Stolen`, return `SUSPICIOUS - STOLEN VEHICLE`.
2. If shredding status is `Shredded`, return `SUSPICIOUS - SHREDDED VEHICLE`.
3. If registration information is missing, return `NOT REGISTERED`.
4. If insurance information is missing, return `UNINSURED`.
5. If insurance status is `Expired`, return `UNINSURED`.
6. If insurance status is `Active`, return `INSURED`.
7. Otherwise, return `UNKNOWN`.

The ordering is important because theft and shredding conditions are evaluated before registration and insurance conditions.

### 5.7 Vehicle History

The `history.py` module manages:

- Uploaded vehicle photographs.
- Scanned images.
- Vehicle-related timeline events.
- Recent search history.

Search history is stored locally using SQLite, while vehicle-related information is retrieved from the configured MySQL sources.

### 5.8 Data Cleansing

The `cleansing.py` module supports data quality improvement.

Its functionality includes:

- Date normalization.
- Vocabulary correction.
- Generation of cleansing plans.
- Previewing proposed changes.
- Optional application of changes.

The cleansing operation defaults to preview mode (`apply=False`). Changes should only be applied when explicitly requested.

## 6. Phase 2 – Approximate Matching and Entity Resolution

### 6.1 Motivation

Exact string matching can fail when registration numbers contain OCR errors, character substitutions, missing characters, or transpositions.

For example, two strings representing the same intended registration number may differ because an OCR system recognizes a character incorrectly.

Phase 2 introduces approximate matching to identify likely candidates instead of depending exclusively on exact equality.

### 6.2 Registration Number Normalization

The matching process first normalizes the registration number.

Typical operations include:

- Converting text to uppercase.
- Removing spaces and non-alphanumeric characters.
- Applying OCR-related normalization and character handling.

Normalization reduces differences caused by formatting variations.

### 6.3 Similarity Algorithms

The system uses multiple similarity measures.

#### A. Damerau-Levenshtein Distance

Damerau-Levenshtein distance measures the minimum number of operations required to transform one string into another.

The operations include:

- Insertion.
- Deletion.
- Substitution.
- Adjacent character transposition.

A weighted version is used so that common OCR character confusions and transpositions can have different costs.

Configured costs include:

- OCR confusion pair: 0.25
- Character transposition: 0.8

A lower edit cost indicates greater similarity.

#### B. Jaro Similarity

Jaro similarity compares two strings based on matching characters and their ordering.

It is useful when two registration numbers contain similar characters but differ in a few positions.

#### C. Jaro-Winkler Similarity

Jaro-Winkler extends Jaro similarity by giving additional importance to common prefixes.

It can improve matching for strings that share the same starting characters.

### 6.4 Combined Plate Similarity

The base plate similarity score combines weighted Damerau-Levenshtein similarity and Jaro-Winkler similarity:

\[
S_{\text{plate}} =
0.65S_{\text{DL}} + 0.35S_{\text{JW}}
\]

Where:

- \(S_{\text{DL}}\) is normalized weighted Damerau-Levenshtein similarity.
- \(S_{\text{JW}}\) is Jaro-Winkler similarity.

### 6.5 Contextual Similarity

Registration-number similarity alone may not be sufficient to distinguish between similar vehicle records.

The system can use contextual attributes such as:

- Vehicle make.
- Vehicle model.
- Vehicle colour.

These attributes provide additional evidence when comparing candidate records.

### 6.6 Combined Matching Score

The final combined score uses plate similarity and contextual similarity:

\[
S_{\text{combined}} =
0.75S_{\text{plate}} + 0.25S_{\text{context}}
\]

This approach gives greater importance to registration-number similarity while also considering vehicle attributes.

### 6.7 Candidate Ranking and Entity Resolution

The system ranks candidate records according to their matching scores.

The configured thresholds include:

| Parameter | Value |
|---|---:|
| Search ranking threshold | 0.75 |
| Entity resolution threshold | 0.80 |
| Ambiguity gap | 0.03 |
| Candidate limit | 500 |

The matching module uses these thresholds to distinguish likely matches from weak or ambiguous candidates.

The registration authority source is treated as the defining source for real vehicle records.

A high similarity score indicates a potential match; it does not independently prove vehicle identity.

## 7. Phase 3 – Database Expansion and Relational Context Discovery

### 7.1 Overview

The third phase focuses on expanding the database schemas and improving the amount of related information available during vehicle searches.

Separate Phase 3 database copies were created so that schema expansion and relationship verification could be performed independently of the original databases.

### 7.2 Expanded Databases

The five expanded databases are:

1. `vehicle_capture_db_phase3`
2. `registration_info_db_phase3`
3. `insurance_db_phase3`
4. `theft_shredding_db_phase3`
5. `ministry_reporting_db_phase3`

Each expanded database contains five tables and four foreign-key relationships.

### 7.3 Expanded Table Structure

#### A. Vehicle Capture Database

| Table | Purpose |
|---|---|
| `vehicle_capture` | Main vehicle capture records |
| `camera_registry` | Camera information |
| `capture_events` | Capture event details |
| `capture_media` | Related capture media |
| `capture_verification` | Capture verification information |

#### B. Registration Database

| Table | Purpose |
|---|---|
| `registration_info` | Main registration records |
| `authority_registry` | Registration authority information |
| `owner_details` | Vehicle owner information |
| `registration_history` | Registration history |
| `registration_documents` | Registration documents |

#### C. Insurance Database

| Table | Purpose |
|---|---|
| `policy_records` | Main insurance policy records |
| `insurer_directory` | Insurance provider information |
| `policy_payments` | Payment records |
| `policy_claims` | Insurance claims |
| `policy_documents` | Insurance documents |

#### D. Theft and Shredding Database

| Table | Purpose |
|---|---|
| `vehicle_incidents` | Main incident records |
| `incident_evidence` | Incident evidence |
| `recovery_updates` | Recovery information |
| `investigation_details` | Investigation information |
| `shredding_records` | Shredding records |

#### E. Ministry Reporting Database

| Table | Purpose |
|---|---|
| `ministry_reports` | Main ministry reports |
| `report_actions` | Actions associated with reports |
| `report_recommendations` | Report recommendations |
| `report_documents` | Report documents |
| `report_history` | Report history |

### 7.4 Foreign-Key and Primary-Key Relationships

Foreign-key relationships connect additional tables to their parent records.

These relationships allow the application to retrieve more context than the original main-table search alone provides.

For example:

```text
Parent Vehicle Record
        |
        | Primary Key
        |
        v
Related Child Record
        |
        | Foreign Key
        |
        v
Additional Vehicle Context
```

The relationships are defined in the database schemas and are used by the Phase 3 context discovery module.

### 7.5 FK-PK Context Discovery

The `phase3_context.py` module provides functionality for discovering related records through database relationships.

General workflow:

1. Identify the relevant vehicle records.
2. Determine the parent records and their identifiers.
3. Inspect the configured foreign-key relationships.
4. Construct parameterized queries to retrieve related child records.
5. Execute the queries against the appropriate Phase 3 database.
6. Associate the retrieved records with the corresponding vehicle.
7. Return the additional context to the integration module.

Parameterized queries help keep database operations structured and reduce SQL injection risk.

### 7.6 Integration with Federated Search

The Phase 3 context functionality is integrated into `integration.py`.

The overall process is:

1. Perform the vehicle search across the configured sources.
2. Retrieve and consolidate candidate records.
3. Identify the relevant vehicle records.
4. Invoke the Phase 3 context discovery functionality.
5. Retrieve related records through FK-PK relationships.
6. Include the additional context in the consolidated result.

This improves the completeness of the information available to the application.

### 7.7 Database Verification

A combined verification utility checks the expanded database structures.

The previously recorded verification reported:

| Verification item | Expected | Verified |
|---|---:|---:|
| Phase 3 databases | 5 | 5 |
| Tables | 25 | 25 |
| Foreign-key relationships | 20 | 20 |

The recorded overall verification result was PASS.

**Important:** This verifies the reported database schema and relationship counts. It does not imply that every child table contains records. Some expanded tables currently have zero rows.

## 8. Unstructured Evidence and OCR Processing

### 8.1 Purpose

Vehicle photographs may contain registration numbers that can be used as supporting evidence during a search.

The project uses Tesseract OCR to extract possible registration numbers from images.

### 8.2 OCR Processing Workflow

The OCR workflow includes:

1. Load the vehicle image.
2. Preprocess the image to improve readability.
3. Apply image transformations where required.
4. Run OCR using configured Tesseract page segmentation modes.
5. Extract recognized text.
6. Normalize the recognized registration number.
7. Generate possible candidates.
8. Compare the candidates with available database records.

### 8.3 Image Processing

The project uses Pillow for image processing operations such as:

- Grayscale conversion.
- Contrast enhancement.
- Image resizing.
- Sharpness enhancement.
- Image preprocessing for OCR.

### 8.4 OCR Limitations

OCR is not guaranteed to recognize every character correctly.

An OCR-generated registration number is a candidate, not proof of vehicle identity.

The system should consider database matching and other available contextual evidence before treating an OCR result as a likely match.

A folder association alone is also not proof of identity.

## 9. Testing and Verification

The repository contains scripts for testing different modules and verifying database structures.

| Script | Purpose |
|---|---|
| `test_connections.py` | Checks configured database connectivity |
| `test_matching.py` | Tests approximate matching |
| `test_federated_phase3.py` | Tests federated search and Phase 3 integration |
| `test_phase3_context.py` | Tests FK-PK context discovery |
| `verify_all_phase3_databases.py` | Checks all five expanded database schemas |
| `verify_phase3_copy.py` | Verifies Phase 3 database copies |
| `verify_capture_expansion.py` | Checks capture database expansion |
| `verify_registration_expansion.py` | Checks registration database expansion |
| `verify_insurance_expansion.py` | Checks insurance database expansion |
| `verify_incident_expansion.py` | Checks incident database expansion |
| `verify_ministry_expansion.py` | Checks ministry database expansion |

### Running Tests

Examples:

```cmd
python test_matching.py
python test_phase3_context.py
python verify_all_phase3_databases.py
```

Database-dependent tests require the corresponding MySQL databases and valid environment configuration.

Previously recorded federated verification evidence is separate from the current public repository. Live federated verification requires the original database systems to be available.

## 10. Security and Configuration

The project uses environment variables for database configuration.

Important practices:

- Keep `.env` local.
- Never commit database passwords.
- Use `.env.example` as a configuration template.
- Do not publish private database addresses.
- Keep logs, local database files, and private evidence outside the public repository.
- Configure database users with appropriate privileges.

## 11. Limitations and Future Scope

### Current Limitations

- The application depends on the availability of the configured MySQL databases.
- Remote database access must be configured separately by each user.
- OCR accuracy depends on image quality and character recognition.
- Approximate matching may produce false positives or ambiguous candidates.
- Some Phase 3 child tables are empty.
- Missing records do not necessarily prove that a vehicle has no insurance or incident history.
- The application currently uses Flask's development server configuration.

### Future Enhancements

- Authentication and role-based access control.
- Improved OCR and image recognition.
- More comprehensive automated tests.
- Better handling of unavailable database sources.
- Improved reporting and analytics.
- Production deployment with a production-grade web server.
- Enhanced data validation and audit logging.

## 12. Conclusion

The Integrated Vehicle Management System demonstrates the integration of multiple independent databases into a unified web application.

Phase 1 established the core application and multi-database search functionality. Phase 2 introduced approximate registration-number matching and entity resolution to handle OCR-related variations. Phase 3 expanded the database schemas and introduced foreign-key-based context discovery, along with unstructured image evidence processing.

Together, these phases provide a modular foundation for consolidated vehicle information retrieval, matching, and status analysis.

---

**Project:** Integrated Vehicle Management System
**Author:** Harsh Pal
