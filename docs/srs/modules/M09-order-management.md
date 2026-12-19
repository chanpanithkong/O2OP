# M09 Order management (WF-09, UI-09)

Phase 1 · depends on M07

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-053 | The system shall assign one immutable merchant order number and channel reference. | An identical checkout retry creates no second ticket. |
| FR-054 | The system shall keep fulfillment, tender and exception status independent. | A delayed bot alert cannot undo a confirmed payment. |
| FR-055 | The system shall gate preparation by verified payment or approved deferred method. | A KHQR order awaiting verification stays off the actionable station queue. |
| FR-056 | The system shall let staff accept or reject eligible orders with a reason and promise. | Rejecting an already captured order opens a refund case. |
| FR-070 | The system shall preserve a sequence of order transitions and customer-safe history. | A client missing event 4 retrieves it before applying event 5. |
| FR-071 | The system shall cancel in accordance with progress and tender status. | Unstarted work releases holds. Prepared goods need disposition review. |
| FR-072 | The system shall protect final release against competing collection attempts. | Concurrent rider and counter actions yield at most one authorized handoff. |

## Business rules

- BR-09A: Financial status never substitutes for a fulfillment decision.
- BR-09B: A cancellation after capture creates a reviewable refund.

## API

| ID | Path | Contract |
|---|---|---|
| API-024 | GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| API-025 | POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| API-064 | POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |

## Report

- RPT-09 Order outcome: Count distinct orders by source and final disposition. Show cancellation reasons separately. (from orders, order_lines, order_events, work_issues)

## Data

### ERD-09. Order management


**Order management · parent references**

```mermaid
erDiagram
  outlets ||--o{ orders : outlet_id
  dining_tables |o--o{ orders : table_id
  orders ||--o{ order_lines : order_id
  skus ||--o{ order_lines : sku_id
  orders ||--o{ order_events : order_id
  orders ||--o{ work_issues : order_id
  tickets |o--o{ work_issues : ticket_id
  identities ||--o{ work_issues : owner_id
```


| Table | Principal constraint |
| --- | --- |
| orders | Unique shop and public number. Index outlet, state and promise. |
| order_lines | Fulfilled between zero and ordered. Include option and cost snapshot. |
| order_events | Append-only. Unique order and sequence. |
| work_issues | Holds block the affected transitions |

### DB-31. Orders


Table orders · Order management · WF-09

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| public_no | TEXT | Required | Public no |
| buyer_ref | TEXT | Required | Buyer ref |
| source | TEXT | Required | Source |
| mode | TEXT | Required | Mode |
| table_id | UUID | Optional | Reference to dining_tables |
| currency | CHAR(3) | Required | ISO currency code |
| total | NUMERIC(20,4) | Required | Amount in recorded currency |
| pay_state | TEXT | Required | Pay state |
| fulfillment | TEXT | Required | Fulfillment |
| promise_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Unique shop and public number. Index outlet, state and promise.

Domain rule. Financial status never substitutes for a fulfillment decision.

| Related operation | Caller and outcome |
| --- | --- |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |

### DB-32. Order lines


Table order_lines · Order management · WF-09

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| sku_id | UUID | Required | Reference to skus |
| snapshot | JSONB | Required | Versioned and validated structure |
| ordered | NUMERIC(20,6) | Required | Base quantity or multiplier |
| fulfilled | NUMERIC(20,6) | Required | Base quantity or multiplier |
| gross | NUMERIC(20,4) | Required | Amount in recorded currency |
| discount | NUMERIC(20,4) | Required | Amount in recorded currency |
| tax | NUMERIC(20,4) | Required | Amount in recorded currency |
| net | NUMERIC(20,4) | Required | Amount in recorded currency |


Integrity. Fulfilled between zero and ordered. Include option and cost snapshot.

Domain rule. Financial status never substitutes for a fulfillment decision.

| Related operation | Caller and outcome |
| --- | --- |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |

### DB-33. Order events


Table order_events · Order management · WF-09

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| seq | BIGINT | Required | Integer value |
| actor_ref | TEXT | Required | Actor ref |
| previous | TEXT | Required | Previous |
| next | TEXT | Required | Next |
| reason | TEXT | Optional | Reason |
| occurred_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Append-only. Unique order and sequence.

Domain rule. Financial status never substitutes for a fulfillment decision.

| Related operation | Caller and outcome |
| --- | --- |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |

### DB-34. Work issues


Table work_issues · Order management · WF-09

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| ticket_id | UUID | Optional | Reference to tickets |
| owner_id | UUID | Required | Reference to identities |
| reason | TEXT | Required | Reason |
| remedy | TEXT | Optional | Remedy |
| closed_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. Holds block the affected transitions

Domain rule. Financial status never substitutes for a fulfillment decision.

| Related operation | Caller and outcome |
| --- | --- |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |

## Workflow

### WF-09. Order management


Financial status never substitutes for a fulfillment decision.

**Order management · normal sequence**

```mermaid
flowchart TB
  N0["Receive"]
  N1["Check tender"]
  N2["Accept"]
  N3["Prepare"]
  N4["Complete"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. An adjusted scope requires explicit approval. A cancellation after capture creates a reviewable refund.

| Operation | Primary contract |
| --- | --- |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |

## Screen

### UI-09. Accept order


**UI-09 · Order management — Accept order**

| Field | Example |
|---|---|
| Order | O17 |
| Payment | Verified |
| Promise | Due 12:25 |
| Workspace | Order management |
| **Primary action** | **Accept order** |


An adjusted scope requires explicit approval.

Relevant operations. API-024, API-025, API-064.
