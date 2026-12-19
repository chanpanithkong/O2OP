# M07 Atomic checkout (WF-07, UI-07)

Phase 1 · depends on M05, M13

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-047 | The system shall atomically commit order, stock, voucher and credit reservations. | An unavailable add-on leaves no partial holds or order. |
| FR-048 | The system shall recover checkout by operation key. | Two identical retries return the same order. A different body under that key returns 409. |

## Business rules

- BR-07A: The checkout key is bound to the authorized caller and canonical request.
- BR-07B: Different content under the same key is rejected.

## API

| ID | Path | Contract |
|---|---|---|
| API-022 | POST /checkout | Buyer or cashier. Accepted quote and tender → order, holds and payment state |
| API-023 | GET /operations/{key} | Original authorized caller → accepted, in progress or committed result |
| API-024 | GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |

## Report

- RPT-07 Checkout conflicts: Count failed commitments by reason and distinguish recovered retries. (from checkouts, operation_keys)

## Data

### ERD-07. Atomic checkout


**Atomic checkout · parent references**

```mermaid
erDiagram
  quotes ||--o{ checkouts : quote_id
  orders |o--o{ checkouts : order_id
```


| Table | Principal constraint |
| --- | --- |
| checkouts | One committed order per accepted quote revision |
| operation_keys | Unique tenant, principal, operation and key |

### DB-22. Checkouts


Table checkouts · Atomic checkout · WF-07

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| quote_id | UUID | Required | Reference to quotes |
| operation_key | TEXT | Required | Operation key |
| request_hash | TEXT | Required | Request hash |
| order_id | UUID | Optional | Reference to orders |
| state | TEXT | Required | State |


Integrity. One committed order per accepted quote revision

Domain rule. The checkout key is bound to the authorized caller and canonical request.

| Related operation | Caller and outcome |
| --- | --- |
| POST /checkout | Buyer or cashier. Accepted quote and tender → order, holds and payment state |
| GET /operations/{key} | Original authorized caller → accepted, in progress or committed result |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |

### DB-23. Operation keys


Table operation_keys · Atomic checkout · WF-07

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| principal_ref | TEXT | Required | Principal ref |
| scope | TEXT | Required | Scope |
| key_hash | TEXT | Required | Key hash |
| request_hash | TEXT | Required | Request hash |
| result_ref | TEXT | Optional | Result ref |
| expires_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Unique tenant, principal, operation and key

Domain rule. The checkout key is bound to the authorized caller and canonical request.

| Related operation | Caller and outcome |
| --- | --- |
| POST /checkout | Buyer or cashier. Accepted quote and tender → order, holds and payment state |
| GET /operations/{key} | Original authorized caller → accepted, in progress or committed result |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |

## Workflow

### WF-07. Atomic checkout


The checkout key is bound to the authorized caller and canonical request.

**Atomic checkout · normal sequence**

```mermaid
flowchart TB
  N0["Validate"]
  N1["Lock rows"]
  N2["Reserve"]
  N3["Commit"]
  N4["Respond"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Look up uncertain operations before another attempt. Different content under the same key is rejected.

| Operation | Primary contract |
| --- | --- |
| POST /checkout | Buyer or cashier. Accepted quote and tender → order, holds and payment state |
| GET /operations/{key} | Original authorized caller → accepted, in progress or committed result |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |

## Screen

### UI-07. Place order


**UI-07 · Atomic checkout — Place order**

| Field | Example |
|---|---|
| Quote | Quote Q17 |
| Tender | KHQR |
| Amount due | KHR 21,000 |
| Workspace | Atomic checkout |
| **Primary action** | **Place order** |


Look up uncertain operations before another attempt.

Relevant operations. API-022, API-023, API-024.
