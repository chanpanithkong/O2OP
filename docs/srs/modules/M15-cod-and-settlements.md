# M15 COD and settlements (WF-15, UI-15)

Phase 2 · depends on M12, M14

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-103 | The system shall track COD by rider and order independently of drawer cash. | KHR 21,000 collected creates a rider liability with no immediate drawer increase. |
| FR-104 | The system shall record a counted remittance against a named shift. | KHR 20,000 handed in leaves KHR 1,000 rider liability. |
| FR-105 | The system shall require an independent approver and cumulative refund cap. | KHR 3,000 cannot be refunded if only KHR 2,000 remains eligible. |
| FR-106 | The system shall reserve the refundable balance during uncertain payouts. | A timed-out refund stays pending until inquiry and cannot be duplicated. |
| FR-107 | The system shall match provider gross payments, refunds, fees and bank deposits. | KHR 50,000 less 2,000 and 500 produces KHR 47,500 expected credit. |
| FR-108 | The system shall calculate drawer variance and freeze the approved shift cutoff. | KHR 146,000 counted against KHR 147,000 expected records minus KHR 1,000. |

## Business rules

- BR-15A: A rider handoff changes custody of cash without adding sales.
- BR-15B: Partial remittance retains the unremitted balance.

## API

| ID | Path | Contract |
|---|---|---|
| API-043 | POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| API-044 | POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| API-045 | POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |
| API-046 | POST /shifts/{id}/close | Cashier. Blind count and cutoff → variance report |
| API-047 | POST /closings/{id}/approve | Owner or finance. Explanation and verified cutoff → frozen statement |
| API-048 | POST /settlements/import | Finance. Approved batch and checksum → matching results |

## Report

- RPT-15 Provider matching: Gross transferred less refunds and fees gives expected bank credit. Report missing lines separately. (from cod_entries, refunds, settlements, closings, journal_lines)

## Data

### ERD-15. COD and settlements


**COD and settlements · parent references**

```mermaid
erDiagram
  deliveries ||--o{ cod_entries : delivery_id
  identities ||--o{ cod_entries : rider_id
  payments ||--o{ refunds : payment_id
  identities ||--o{ refunds : requester
  identities |o--o{ refunds : approver
  shifts ||--o{ closings : shift_id
  identities |o--o{ closings : approved_by
```


| Table | Principal constraint |
| --- | --- |
| cod_entries | Remittance references confirmed cash handoffs |
| refunds | Unique payout key. Completed plus reserved refunds never exceed allowed balance. |
| settlements | Unique merchant, provider, batch, currency and line |
| closings | Immutable approved cutoff. Adjust through subsequent events. |
| journal_lines | Require equal debits and credits per currency before export |

### DB-53. Cod entries


Table cod_entries · COD and settlements · WF-15

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| delivery_id | UUID | Required | Reference to deliveries |
| rider_id | UUID | Required | Reference to identities |
| due | NUMERIC(20,4) | Required | Amount in recorded currency |
| collected | NUMERIC(20,4) | Required | Amount in recorded currency |
| remitted | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |


Integrity. Remittance references confirmed cash handoffs

Domain rule. A rider handoff changes custody of cash without adding sales.

| Related operation | Caller and outcome |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |

### DB-54. Refunds


Table refunds · COD and settlements · WF-15

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| payment_id | UUID | Required | Reference to payments |
| requester | UUID | Required | Reference to identities |
| approver | UUID | Optional | Reference to identities |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| provider_ref | TEXT | Optional | Provider ref |
| state | TEXT | Required | State |


Integrity. Unique payout key. Completed plus reserved refunds never exceed allowed balance.

Domain rule. A rider handoff changes custody of cash without adding sales.

| Related operation | Caller and outcome |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |

### DB-55. Settlements


Table settlements · COD and settlements · WF-15

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| provider | TEXT | Required | Provider |
| batch_ref | TEXT | Required | Batch ref |
| line_ref | TEXT | Required | Line ref |
| gross | NUMERIC(20,4) | Required | Amount in recorded currency |
| fees | NUMERIC(20,4) | Required | Amount in recorded currency |
| reversals | NUMERIC(20,4) | Required | Amount in recorded currency |
| net | NUMERIC(20,4) | Required | Amount in recorded currency |
| bank_ref | TEXT | Optional | Bank ref |


Integrity. Unique merchant, provider, batch, currency and line

Domain rule. A rider handoff changes custody of cash without adding sales.

| Related operation | Caller and outcome |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |

### DB-56. Closings


Table closings · COD and settlements · WF-15

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shift_id | UUID | Required | Reference to shifts |
| cutoff_seq | BIGINT | Required | Integer value |
| expected | NUMERIC(20,4) | Required | Amount in recorded currency |
| counted | NUMERIC(20,4) | Required | Amount in recorded currency |
| variance | NUMERIC(20,4) | Required | Amount in recorded currency |
| approved_by | UUID | Optional | Reference to identities |


Integrity. Immutable approved cutoff. Adjust through subsequent events.

Domain rule. A rider handoff changes custody of cash without adding sales.

| Related operation | Caller and outcome |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |

### DB-57. Journal lines


Table journal_lines · COD and settlements · WF-15

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| batch_ref | TEXT | Required | Batch ref |
| event_ref | TEXT | Required | Event ref |
| account | TEXT | Required | Account |
| side | TEXT | Required | Side |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |


Integrity. Require equal debits and credits per currency before export

Domain rule. A rider handoff changes custody of cash without adding sales.

| Related operation | Caller and outcome |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |

## Workflow

### WF-15. COD and settlements


A rider handoff changes custody of cash without adding sales.

**COD and settlements · normal sequence**

```mermaid
flowchart TB
  N0["Count"]
  N1["Compare"]
  N2["Investigate"]
  N3["Approve"]
  N4["Freeze"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Independent review is required for a variance. Partial remittance retains the unremitted balance.

| Operation | Primary contract |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |
| POST /shifts/{id}/close | Cashier. Blind count and cutoff → variance report |
| POST /closings/{id}/approve | Owner or finance. Explanation and verified cutoff → frozen statement |
| POST /settlements/import | Finance. Approved batch and checksum → matching results |

## Screen

### UI-15. Close shift


**UI-15 · COD and settlements — Close shift**

| Field | Example |
|---|---|
| Expected | Expected 147,000 |
| Counted | Counted 146,000 |
| Variance | Short 1,000 |
| Workspace | COD and settlements |
| **Primary action** | **Review variance** |


Independent review is required for a variance.

Relevant operations. API-043, API-044, API-045, API-046, API-047, API-048.
