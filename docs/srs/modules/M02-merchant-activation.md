# M02 Merchant activation (WF-02, UI-02)

Phase 1 · depends on M01

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-006 | The system shall save resumable owner applications with legal and display names. | After interruption the applicant sees the original draft and completed fields. |
| FR-007 | The system shall record the reviewer, outcome, time and reason of business screening. | Rejected applications cannot publish and previous decisions survive resubmission. |
| FR-008 | The system shall allocate a unique branded shop slug and Telegram reference. | Concurrent claims for one slug produce only one owner. |
| FR-009 | The system shall configure branch hours, supported fulfillment modes and service cutoffs. | Disabling SR01 delivery leaves PP01 pickup available. |
| FR-010 | The system shall bind cashier, kitchen and rider duties to authorized outlets and periods. | An expired PP01 cashier cannot read SR01 receipts. |
| FR-011 | The system shall take smartphone menu or product photos into private storage. | A two-page upload resumes after the second image fails without duplicating the first. |
| FR-012 | The system shall extract editable candidates with low-confidence flags and manual fallback. | An unreadable price blocks that row and manual correction enables review. |
| FR-013 | The system shall require owner approval before publishing imported rows. | Replaying approval creates no duplicate products. |
| FR-014 | The system shall gate store activation on merchant approval, outlet, valid items and tender configuration. | Missing receiving details keep KHQR disabled while approved cash modes remain available. |
| FR-015 | The system shall support outlet pause and controlled reopening. | A paused shop rejects new orders and preserves the five accepted tickets. |
| FR-016 | The system shall require independent approval for settlement destination changes. | The requesting owner cannot activate a new receiver using their own second role. |

## Business rules

- BR-02A: Only reviewed merchant and catalog versions become public.
- BR-02B: Identical upload retries retain the first page.

## API

| ID | Path | Contract |
|---|---|---|
| API-006 | POST /merchants | Verified owner. Business details → draft application |
| API-007 | POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| API-008 | POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |
| API-009 | POST /outlets | Owner. Address, schedule, modes → scoped outlet |
| API-010 | POST /catalog/imports | Owner. Private image references → 202 review job |
| API-011 | POST /catalog/imports/{id}/approve | Owner. Corrected rows and revision → committed products and rejected reasons |

## Report

- RPT-02 Onboarding conversion: Approved merchants divided by submitted merchants in the cohort, excluding repeat applications. (from merchants, shops, outlets, catalog_imports)

## Data

### ERD-02. Merchant activation


**Merchant activation · parent references**

```mermaid
erDiagram
  identities ||--o{ merchants : owner_id
  identities |o--o{ merchants : reviewer_id
  merchants ||--o{ shops : merchant_id
  shops ||--o{ outlets : shop_id
  outlets ||--o{ catalog_imports : outlet_id
  identities |o--o{ catalog_imports : reviewer_id
```


| Table | Principal constraint |
| --- | --- |
| merchants | One merchant is a tenant root. Preserve application revisions. |
| shops | Unique normalized slug. One merchant may own several stores. |
| outlets | Unique shop and code. One outlet serves many orders. |
| catalog_imports | Unique upload operation and page. Hold unreviewed suggestions privately. |

### DB-05. Merchants


Table merchants · Merchant activation · WF-02

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| owner_id | UUID | Required | Reference to identities |
| legal_name | TEXT | Required | Legal name |
| application_state | TEXT | Required | Application state |
| reviewer_id | UUID | Optional | Reference to identities |
| decision_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. One merchant is a tenant root. Preserve application revisions.

Domain rule. Only reviewed merchant and catalog versions become public.

| Related operation | Caller and outcome |
| --- | --- |
| POST /merchants | Verified owner. Business details → draft application |
| POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |

### DB-06. Shops


Table shops · Merchant activation · WF-02

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| merchant_id | UUID | Required | Reference to merchants |
| slug | TEXT | Required | Slug |
| name_km | TEXT | Required | Name km |
| name_en | TEXT | Required | Name en |
| theme | JSONB | Required | Versioned and validated structure |
| publication | TEXT | Required | Publication |


Integrity. Unique normalized slug. One merchant may own several stores.

Domain rule. Only reviewed merchant and catalog versions become public.

| Related operation | Caller and outcome |
| --- | --- |
| POST /merchants | Verified owner. Business details → draft application |
| POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |

### DB-07. Outlets


Table outlets · Merchant activation · WF-02

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shop_id | UUID | Required | Reference to shops |
| code | TEXT | Required | Code |
| province | TEXT | Required | Province |
| khan | TEXT | Required | Khan |
| sangkat | TEXT | Required | Sangkat |
| hours | JSONB | Required | Versioned and validated structure |
| timezone | TEXT | Required | Timezone |
| modes | JSONB | Required | Versioned and validated structure |


Integrity. Unique shop and code. One outlet serves many orders.

Domain rule. Only reviewed merchant and catalog versions become public.

| Related operation | Caller and outcome |
| --- | --- |
| POST /merchants | Verified owner. Business details → draft application |
| POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |

### DB-08. Catalog imports


Table catalog_imports · Merchant activation · WF-02

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| blob_key | TEXT | Required | Blob key |
| checksum | TEXT | Required | Checksum |
| candidates | JSONB | Required | Versioned and validated structure |
| reviewer_id | UUID | Optional | Reference to identities |
| status | TEXT | Required | Status |


Integrity. Unique upload operation and page. Hold unreviewed suggestions privately.

Domain rule. Only reviewed merchant and catalog versions become public.

| Related operation | Caller and outcome |
| --- | --- |
| POST /merchants | Verified owner. Business details → draft application |
| POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |

## Workflow

### WF-02. Merchant activation


Only reviewed merchant and catalog versions become public.

**Merchant activation · normal sequence**

```mermaid
flowchart TB
  N0["Apply"]
  N1["Review"]
  N2["Import"]
  N3["Approve"]
  N4["Publish"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Correct the unreadable price before publication. Identical upload retries retain the first page.

| Operation | Primary contract |
| --- | --- |
| POST /merchants | Verified owner. Business details → draft application |
| POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |
| POST /outlets | Owner. Address, schedule, modes → scoped outlet |
| POST /catalog/imports | Owner. Private image references → 202 review job |
| POST /catalog/imports/{id}/approve | Owner. Corrected rows and revision → committed products and rejected reasons |

## Screen

### UI-02. Review menu


**UI-02 · Merchant activation — Review menu**

| Field | Example |
|---|---|
| Upload | Two photos |
| Extracted | 12 rows |
| Review | 1 needs review |
| Workspace | Merchant activation |
| **Primary action** | **Review draft** |


Correct the unreadable price before publication.

Relevant operations. API-006, API-007, API-008, API-009, API-010, API-011.
