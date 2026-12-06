# Database Design
## Integrated Vehicle Management System

## 1. Introduction

The Integrated Vehicle Management System uses five independent MySQL databases to store vehicle-related information. Each database manages a different aspect of the vehicle lifecycle.

The application integrates these databases through Python and Flask to provide a consolidated vehicle search and verification system.

Phase 3 introduces expanded database copies with additional tables and foreign-key relationships to support relational context discovery.

## 2. Original Database Architecture

The original system contains five primary databases.

| No. | Database | Main table | Registration number column |
|---|---|---|---|
| 1 | `vehicle_capture_db` | `vehicle_capture` | `plate_number` |
| 2 | `registration_info_db` | `registration_info` | `registration_number` |
| 3 | `insurance_db` | `policy_records` | `vehicle_registration` |
| 4 | `theft_shredding_db` | `vehicle_incidents` | `vehicle_ref` |
| 5 | `ministry_reporting_db` | `ministry_reports` | `vehicle_number` |

### 2.1 Vehicle Capture Database

**Database:** `vehicle_capture_db`

**Main table:** `vehicle_capture`

**Purpose:** Stores vehicle registration numbers and information obtained through vehicle capture systems.

The application uses the `plate_number` column to search for relevant vehicle records.

### 2.2 Registration Database

**Database:** `registration_info_db`

**Main table:** `registration_info`

**Purpose:** Stores vehicle registration information.

The application uses `registration_number` to identify corresponding vehicle records.

The registration database is treated as the defining source for real vehicle registration records during entity resolution.

### 2.3 Insurance Database

**Database:** `insurance_db`

**Main table:** `policy_records`

**Purpose:** Stores vehicle insurance policy information.

The application uses `vehicle_registration` to associate an insurance policy with a vehicle.

Insurance information contributes to the final vehicle status.

### 2.4 Theft and Shredding Database

**Database:** `theft_shredding_db`

**Main table:** `vehicle_incidents`

**Purpose:** Stores vehicle-related incident information, including theft and shredding status.

The application uses `vehicle_ref` to associate incident records with vehicle searches.

### 2.5 Ministry Reporting Database

**Database:** `ministry_reporting_db`

**Main table:** `ministry_reports`

**Purpose:** Stores vehicle-related ministry reports and associated information.

The application uses `vehicle_number` to retrieve relevant reports.

## 3. Phase 3 Database Architecture

Phase 3 creates expanded copies of the five original databases.

These copies provide additional tables for related records and foreign-key-based context discovery.

| Original database | Expanded database |
|---|---|
| `vehicle_capture_db` | `vehicle_capture_db_phase3` |
| `registration_info_db` | `registration_info_db_phase3` |
| `insurance_db` | `insurance_db_phase3` |
| `theft_shredding_db` | `theft_shredding_db_phase3` |
| `ministry_reporting_db` | `ministry_reporting_db_phase3` |

Each expanded database contains five tables.

**Overall schema:**

- 5 expanded databases
- 25 tables
- 20 foreign-key relationships
- 4 foreign-key relationships per database

## 4. Detailed Phase 3 Table Design

### 4.1 Vehicle Capture Database

**Database:** `vehicle_capture_db_phase3`

| Table | Description |
|---|---|
| `vehicle_capture` | Main vehicle capture records |
| `camera_registry` | Stores camera registry information |
| `capture_events` | Stores related capture events |
| `capture_media` | Stores capture media information |
| `capture_verification` | Stores capture verification information |

**Purpose:** Extends vehicle capture records with camera information, capture events, media, and verification context.

### 4.2 Registration Database

**Database:** `registration_info_db_phase3`

| Table | Description |
|---|---|
| `registration_info` | Main vehicle registration records |
| `authority_registry` | Stores registration authority information |
| `owner_details` | Stores owner-related information |
| `registration_history` | Stores registration history |
| `registration_documents` | Stores registration document information |

**Purpose:** Extends registration information with authority, owner, historical, and document-related context.

### 4.3 Insurance Database

**Database:** `insurance_db_phase3`

| Table | Description |
|---|---|
| `policy_records` | Main insurance policy records |
| `insurer_directory` | Stores insurance provider information |
| `policy_payments` | Stores insurance payment information |
| `policy_claims` | Stores insurance claim information |
| `policy_documents` | Stores policy document information |

**Purpose:** Extends insurance records with insurer, payment, claim, and document-related information.

### 4.4 Theft and Shredding Database

**Database:** `theft_shredding_db_phase3`

| Table | Description |
|---|---|
| `vehicle_incidents` | Main vehicle incident records |
| `incident_evidence` | Stores incident evidence information |
| `recovery_updates` | Stores vehicle recovery updates |
| `investigation_details` | Stores investigation information |
| `shredding_records` | Stores vehicle shredding information |

**Purpose:** Extends incident records with evidence, recovery, investigation, and shredding context.

### 4.5 Ministry Reporting Database

**Database:** `ministry_reporting_db_phase3`

| Table | Description |
|---|---|
| `ministry_reports` | Main ministry report records |
| `report_actions` | Stores actions associated with reports |
| `report_recommendations` | Stores report recommendations |
| `report_documents` | Stores report document information |
| `report_history` | Stores report history |

**Purpose:** Extends ministry reports with action, recommendation, document, and historical information.

## 5. Primary-Key and Foreign-Key Relationships

### 5.1 Purpose of Relationships

Primary keys uniquely identify records in a table. Foreign keys establish relationships between records in different tables.

In Phase 3, foreign-key relationships are used to retrieve related records associated with a vehicle.

General relationship representation:

```text
Parent Table
------------
Primary Key
     |
     | 1-to-many relationship
     |
     v
Child Table
-----------
Foreign Key
```

### 5.2 Example Relationship

One confirmed relationship in the capture database is:

```text
camera_registry.camera_id
           |
           v
vehicle_capture.camera_id
```

This connects vehicle capture records with their corresponding camera registry information.

Other relationships are defined in the respective Phase 3 database schemas. Their exact column mappings should be inspected directly in MySQL rather than inferred from table names.

### 5.3 Relationship Verification

The combined database verification utility checks the foreign-key structure of all five expanded databases.

Previously recorded verification:

| Database | Tables | Foreign keys |
|---|---:|---:|
| `vehicle_capture_db_phase3` | 5 | 4 |
| `registration_info_db_phase3` | 5 | 4 |
| `insurance_db_phase3` | 5 | 4 |
| `theft_shredding_db_phase3` | 5 | 4 |
| `ministry_reporting_db_phase3` | 5 | 4 |
| **Total** | **25** | **20** |

## 6. Recorded Table Row Counts

The following counts are from the previously recorded Phase 3 database verification. They describe that verification snapshot, not guaranteed current database contents.

### 6.1 Capture Database

| Table | Recorded rows |
|---|---:|
| `vehicle_capture` | 3008 |
| `camera_registry` | 53 |
| `capture_events` | 3008 |
| `capture_media` | 4 |
| `capture_verification` | 6 |

### 6.2 Registration Database

| Table | Recorded rows |
|---|---:|
| `registration_info` | 3006 |
| `authority_registry` | 6 |
| `owner_details` | 123 |
| `registration_history` | 3006 |
| `registration_documents` | 0 |

### 6.3 Insurance Database

| Table | Recorded rows |
|---|---:|
| `policy_records` | 3007 |
| `insurer_directory` | 6 |
| `policy_payments` | 0 |
| `policy_claims` | 0 |
| `policy_documents` | 0 |

### 6.4 Theft and Shredding Database

| Table | Recorded rows |
|---|---:|
| `vehicle_incidents` | 3005 |
| `incident_evidence` | 0 |
| `recovery_updates` | 3005 |
| `investigation_details` | 0 |
| `shredding_records` | 3005 |

### 6.5 Ministry Reporting Database

| Table | Recorded rows |
|---|---:|
| `ministry_reports` | 3006 |
| `report_actions` | 4 |
| `report_recommendations` | 3006 |
| `report_documents` | 0 |
| `report_history` | 3006 |

**Data note:** Some additional tables contain zero records in the recorded snapshot. Their presence in the schema does not mean they are populated. The database structure and the availability of related data are separate considerations.

## 7. Database Integration and Data Flow

The `integration.py` module connects the application to the five original databases.

The general search flow is:

```text
User enters registration number
             |
             v
      Input normalization
             |
             v
      Federated database search
             |
     +-------+-------+
     |       |       |
     v       v       v
  Capture Registration Insurance
     |       |       |
     +-------+-------+
             |
     +-------+-------+
     |               |
     v               v
  Incident         Ministry
     |               |
     +-------+-------+
             |
             v
    Candidate consolidation
             |
             v
     Approximate matching
             |
             v
     Phase 3 context discovery
             |
             v
      Consolidated result
```

The Phase 3 databases are used for expanded schema and relationship-context operations. The application also retains the original database configurations for its primary federated search.

## 8. Foreign-Key Context Discovery

The `phase3_context.py` module discovers and retrieves records associated with a vehicle through configured database relationships.

Its responsibilities include:

1. Identifying the relevant parent record.
2. Discovering the applicable foreign-key relationship.
3. Retrieving related child records.
4. Using parameterized SQL queries.
5. Returning the related information to the integration module.

The module is designed to provide additional context beyond the main vehicle record.

The functionality is integrated with `integration.py`, allowing the application to include related Phase 3 records during vehicle information retrieval.

## 9. Database Configuration

Database connection configuration is managed through environment variables.

The `.env.example` file provides the expected configuration variable names:

```text
LOCAL_DB_PASSWORD=your_local_mysql_password
REMOTE_DB_PASSWORD=your_remote_mysql_password

CAPTURE_DB_HOST=your_capture_database_host
INSURANCE_DB_HOST=your_insurance_database_host
INCIDENT_DB_HOST=your_incident_database_host
```

The actual `.env` file must remain local and must not be committed to the public repository.

Registration and ministry databases use local host configuration in the current implementation.

## 10. Database Verification

The repository includes database verification scripts.

| Script | Purpose |
|---|---|
| `verify_all_phase3_databases.py` | Combined verification of all five expanded databases |
| `verify_phase3_copy.py` | Checks Phase 3 database copies |
| `verify_capture_expansion.py` | Verifies capture database expansion |
| `verify_registration_expansion.py` | Verifies registration database expansion |
| `verify_insurance_expansion.py` | Verifies insurance database expansion |
| `verify_incident_expansion.py` | Verifies incident database expansion |
| `verify_ministry_expansion.py` | Verifies ministry database expansion |
| `verify_phase3_indexes.py` | Checks Phase 3 indexes |

### Running Combined Verification

```cmd
python verify_all_phase3_databases.py
```

The verification requires access to the relevant MySQL databases and appropriate database permissions.

The previously recorded combined verification reported:

- All five expanded databases passed.
- All 25 expected tables were verified.
- All 20 expected foreign-key relationships were verified.
- Overall result: PASS.

This is a recorded verification result and should not be interpreted as a fresh test of remote database connectivity.

## 11. Design Considerations

### Data Independence

Each original database maintains its own responsibility and can be managed independently.

### Data Consolidation

The integration module provides a unified view without requiring all original information to be stored in one database.

### Relational Integrity

Foreign-key relationships in Phase 3 provide a structured way to associate parent and child records.

### Extensibility

The expanded schemas provide additional tables for future data such as evidence, payments, claims, documents, and investigation details.

### Security

Database credentials and private host configuration are kept outside the public source code through environment variables.

## 12. Conclusion

The database design of the Integrated Vehicle Management System is based on five independent data sources covering vehicle capture, registration, insurance, incidents, and ministry reporting.

Phase 3 expands these databases into five separate schemas containing 25 tables and 20 foreign-key relationships.

The expanded structure supports relational context discovery and provides a foundation for retrieving more comprehensive vehicle-related information.

The design combines independent data ownership, federated search, approximate matching, and relational context retrieval to support the overall vehicle management application.