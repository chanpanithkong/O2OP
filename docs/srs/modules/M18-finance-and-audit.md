# M18 Finance and audit (WF-18, UI-18)

Phase 2 · depends on M12, M14

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-125 | The system shall report gross sales, discounts, fees, refunds and net by channel and outlet. | A PP01 report omits SR01 and reconciles to posted lines. |
| FR-126 | The system shall report order funnel, fulfillment mode and elapsed time. | One completed pickup appears once in both source and mode views. |
| FR-127 | The system shall show stockouts, low stock and count differences by SKU. | A hidden variant appears on the authorized exception report. |
| FR-128 | The system shall separate shift cash, rider balances, verified KHQR and bank settlements. | A rider remittance never increases revenue. |
| FR-129 | The system shall retain effective tax basis, rate, exemption decision and rounding per line. | An illustrative exclusive 10% on KHR 10,000 yields KHR 1,000 tax. |
| FR-130 | The system shall export UTF-8 sales and tax detail with safe text fields and immutable source IDs. | Imported totals equal the filtered report and Khmer descriptions survive. |
| FR-133 | The system shall restrict report generation and retrieval to current assignments. | A revoked employee cannot use an older export link. |
| FR-134 | The system shall preserve audit evidence for approvals, overrides, denials and corrections. | A prohibited cross-shop request leaves a denial without private content. |
| FR-135 | The system shall use local business cutoff and currency-specific totals. | A transfer at local midnight falls into the next day and USD is never summed directly with KHR. |
| FR-136 | The system shall link post-close corrections to their original entries. | A later refund appears as a new dated adjustment and the frozen report remains reproducible. |

## Business rules

- BR-18A: Frozen exports preserve the original cutoff and scope.
- BR-18B: An exported CSV matches ledger totals and protects formula-like text.

## API

| ID | Path | Contract |
|---|---|---|
| API-060 | POST /reports | Authorized staff. Report, scope, cutoff and filters → 202 run ID |
| API-061 | GET /reports/{id}/download | Scoped requester. Format → private file or pending state |

## Report

- RPT-18 Daily sales and tax: Group posted net amounts and signed corrections by date, branch, tax code and currency. (from tax_lines, report_runs, audits)

## Data

### ERD-18. Finance and audit


**Finance and audit · parent references**

```mermaid
erDiagram
  order_lines ||--o{ tax_lines : order_line_id
  shops ||--o{ report_runs : shop_id
  identities ||--o{ report_runs : actor_id
```


| Table | Principal constraint |
| --- | --- |
| tax_lines | Immutable original and linked adjustment rows |
| report_runs | Validate permission at request and download |
| audits | Immutable protected audit history by actor and branch |

### DB-68. Tax lines


Table tax_lines · Finance and audit · WF-18

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_line_id | UUID | Required | Reference to order_lines |
| code | TEXT | Required | Code |
| rate | NUMERIC(20,10) | Required | Rate |
| basis | NUMERIC(20,4) | Required | Amount in recorded currency |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |
| event_ref | TEXT | Required | Event ref |


Integrity. Immutable original and linked adjustment rows

Domain rule. Frozen exports preserve the original cutoff and scope.

| Related operation | Caller and outcome |
| --- | --- |
| POST /reports | Authorized staff. Report, scope, cutoff and filters → 202 run ID |
| GET /reports/{id}/download | Scoped requester. Format → private file or pending state |

### DB-69. Report runs


Table report_runs · Finance and audit · WF-18

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shop_id | UUID | Required | Reference to shops |
| actor_id | UUID | Required | Reference to identities |
| filters | JSONB | Required | Versioned and validated structure |
| cutoff | TIMESTAMPTZ | Required | UTC instant |
| state | TEXT | Required | State |
| artifact_ref | TEXT | Optional | Artifact ref |
| expires_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. Validate permission at request and download

Domain rule. Frozen exports preserve the original cutoff and scope.

| Related operation | Caller and outcome |
| --- | --- |
| POST /reports | Authorized staff. Report, scope, cutoff and filters → 202 run ID |
| GET /reports/{id}/download | Scoped requester. Format → private file or pending state |

### DB-70. Audits


Table audits · Finance and audit · WF-18

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| actor_ref | TEXT | Required | Actor ref |
| request_id | TEXT | Required | Request id |
| target_ref | TEXT | Required | Target ref |
| action | TEXT | Required | Action |
| outcome | TEXT | Required | Outcome |
| reason | TEXT | Optional | Reason |
| occurred_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Immutable protected audit history by actor and branch

Domain rule. Frozen exports preserve the original cutoff and scope.

| Related operation | Caller and outcome |
| --- | --- |
| POST /reports | Authorized staff. Report, scope, cutoff and filters → 202 run ID |
| GET /reports/{id}/download | Scoped requester. Format → private file or pending state |

## Workflow

### WF-18. Finance and audit


Frozen exports preserve the original cutoff and scope.

**Finance and audit · normal sequence**

```mermaid
flowchart TB
  N0["Select scope"]
  N1["Set cutoff"]
  N2["Generate"]
  N3["Verify"]
  N4["Download"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Revalidate active assignment on download. An exported CSV matches ledger totals and protects formula-like text.

| Operation | Primary contract |
| --- | --- |
| POST /reports | Authorized staff. Report, scope, cutoff and filters → 202 run ID |
| GET /reports/{id}/download | Scoped requester. Format → private file or pending state |

## Screen

### UI-18. Export sales


**UI-18 · Finance and audit — Export sales**

| Field | Example |
|---|---|
| Outlet | PP01 |
| Currency | KHR |
| Period | Local day |
| Workspace | Finance and audit |
| **Primary action** | **Request export** |


Revalidate active assignment on download.

Relevant operations. API-060, API-061.
