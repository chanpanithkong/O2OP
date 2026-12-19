# M04 Printed QR entry (WF-04, UI-04)

Phase 1 · depends on M02

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-025 | The system shall generate unique revocable shop QR codes for printing. | Two outlets scan to their own storefronts with the correct branding. |
| FR-026 | The system shall generate table QR codes bound to one outlet and table. | T07 at PP01 resolves to PP01 even when SR01 also has T07. |
| FR-027 | The system shall show the resolved shop, branch and table before confirmation. | A substituted table identifier is rejected at checkout. |
| FR-028 | The system shall rotate or revoke printed codes without changing accepted orders. | An old code displays a rescan instruction after rotation. |
| FR-029 | The system shall separate shop entry codes from fixed-amount payment QR codes. | Scanning a storefront link cannot initiate a financial allocation. |
| FR-030 | The system shall support product visibility overrides and scheduled availability. | A breakfast item disappears at cutoff without removing its historical sales. |
| FR-031 | The system shall validate catalog imports for duplicates and invalid units. | Two rows sharing a SKU require a decision before publication. |
| FR-032 | The system shall let owners preview the customer page before activation. | An incomplete draft remains inaccessible through its public URL. |

## Business rules

- BR-04A: A printed entry code carries no authority to move funds.
- BR-04B: Rotating one table token does not invalidate other tables.

## API

| ID | Path | Contract |
|---|---|---|
| API-012 | POST /outlets/{id}/qr-links | Owner. Kind and optional table ID → printable reference |
| API-013 | POST /qr-links/{id}/rotate | Owner. Reason → new token and revoked predecessor |
| API-014 | GET /entry/{token} | Public. Opaque code → sanitized merchant, outlet and table context |
| API-015 | GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |

## Report

- RPT-04 Table conversion: Completed table visits divided by valid visits. Exclude revoked scans. (from dining_tables, qr_links, visits)

## Data

### ERD-04. Printed QR entry


**Printed QR entry · parent references**

```mermaid
erDiagram
  outlets ||--o{ dining_tables : outlet_id
  outlets ||--o{ qr_links : outlet_id
  dining_tables |o--o{ qr_links : table_id
  qr_links |o--o{ visits : qr_id
  outlets ||--o{ visits : outlet_id
```


| Table | Principal constraint |
| --- | --- |
| dining_tables | Unique label per outlet |
| qr_links | Unique token hash. Table and outlet must correspond. |
| visits | Hold scan context separately from staff identity |

### DB-14. Dining tables


Table dining_tables · Printed QR entry · WF-04

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| label | TEXT | Required | Label |
| active | BOOLEAN | Required | Active |


Integrity. Unique label per outlet

Domain rule. A printed entry code carries no authority to move funds.

| Related operation | Caller and outcome |
| --- | --- |
| POST /outlets/{id}/qr-links | Owner. Kind and optional table ID → printable reference |
| POST /qr-links/{id}/rotate | Owner. Reason → new token and revoked predecessor |
| GET /entry/{token} | Public. Opaque code → sanitized merchant, outlet and table context |

### DB-15. Qr links


Table qr_links · Printed QR entry · WF-04

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| table_id | UUID | Optional | Reference to dining_tables |
| kind | TEXT | Required | Kind |
| token_hash | TEXT | Required | Token hash |
| revision | BIGINT | Required | Integer value |
| revoked_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. Unique token hash. Table and outlet must correspond.

Domain rule. A printed entry code carries no authority to move funds.

| Related operation | Caller and outcome |
| --- | --- |
| POST /outlets/{id}/qr-links | Owner. Kind and optional table ID → printable reference |
| POST /qr-links/{id}/rotate | Owner. Reason → new token and revoked predecessor |
| GET /entry/{token} | Public. Opaque code → sanitized merchant, outlet and table context |

### DB-16. Visits


Table visits · Printed QR entry · WF-04

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| qr_id | UUID | Optional | Reference to qr_links |
| outlet_id | UUID | Required | Reference to outlets |
| channel | TEXT | Required | Channel |
| owner_ref | TEXT | Required | Owner ref |
| expires_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Hold scan context separately from staff identity

Domain rule. A printed entry code carries no authority to move funds.

| Related operation | Caller and outcome |
| --- | --- |
| POST /outlets/{id}/qr-links | Owner. Kind and optional table ID → printable reference |
| POST /qr-links/{id}/rotate | Owner. Reason → new token and revoked predecessor |
| GET /entry/{token} | Public. Opaque code → sanitized merchant, outlet and table context |

## Workflow

### WF-04. Printed QR entry


A printed entry code carries no authority to move funds.

**Printed QR entry · normal sequence**

```mermaid
flowchart TB
  N0["Scan"]
  N1["Resolve token"]
  N2["Confirm table"]
  N3["Start basket"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
```


Recovery and exceptions. A retired code shows a rescan action. Rotating one table token does not invalidate other tables.

| Operation | Primary contract |
| --- | --- |
| POST /outlets/{id}/qr-links | Owner. Kind and optional table ID → printable reference |
| POST /qr-links/{id}/rotate | Owner. Reason → new token and revoked predecessor |
| GET /entry/{token} | Public. Opaque code → sanitized merchant, outlet and table context |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |

## Screen

### UI-04. Confirm location


**UI-04 · Printed QR entry — Confirm location**

| Field | Example |
|---|---|
| Store | Chan Cafe |
| Outlet | PP01 |
| Location | Table T07 |
| Workspace | Printed QR entry |
| **Primary action** | **Confirm table** |


A retired code shows a rescan action.

Relevant operations. API-012, API-013, API-014, API-015.
