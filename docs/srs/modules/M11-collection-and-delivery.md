# M11 Collection and delivery (WF-11, UI-11)

Phase 1 · depends on M09

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-064 | The system shall validate a scoped one-time pickup token and clearance. | Two scans produce exactly one collection and no duplicate points. |
| FR-065 | The system shall record table handoff against the confirmed table. | An order assigned to T07 cannot be served to T08 without an audited change. |
| FR-066 | The system shall dispatch to an internal rider or approved third party using one external job key. | A courier timeout triggers lookup before another booking. |
| FR-067 | The system shall revoke prior access on rider reassignment. | The former rider cannot retrieve the next destination view. |
| FR-068 | The system shall capture proof and actual tender at handoff. | A COD shortage prevents ordinary completion and opens a case. |
| FR-069 | The system shall record failed attempts and return custody. | An absent recipient creates no false delivery or cash collection. |

## Business rules

- BR-11A: One order has at most one successful handoff.
- BR-11B: A failed COD attempt cannot produce cash collected.

## API

| ID | Path | Contract |
|---|---|---|
| API-029 | POST /orders/{id}/release | Staff. Mode, proof and expected state → one handoff |
| API-030 | POST /deliveries | Dispatcher. Order, accepted quote and provider → dispatch ID |
| API-031 | POST /deliveries/{id}/attempts | Assigned rider. Proof, outcome, amount and currency → pending or verified attempt |
| API-032 | POST /webhooks/courier | Approved partner. Authenticated external event → durable acknowledgment |

## Report

- RPT-11 Delivery completion: Divide completed jobs by dispatched jobs and group failed attempts by cause. (from pickups, deliveries, proofs)

## Data

### ERD-11. Collection and delivery


**Collection and delivery · parent references**

```mermaid
erDiagram
  orders ||--o{ pickups : order_id
  identities |o--o{ pickups : verified_by
  orders ||--o{ deliveries : order_id
  identities |o--o{ deliveries : rider_id
  deliveries ||--o{ proofs : delivery_id
```


| Table | Principal constraint |
| --- | --- |
| pickups | One successful collection per order |
| deliveries | One active dispatch per order. Unique courier reference. |
| proofs | One final proof, separate failed attempt history |

### DB-38. Pickups


Table pickups · Collection and delivery · WF-11

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| code_hash | TEXT | Required | Code hash |
| expires_at | TIMESTAMPTZ | Required | UTC instant |
| verified_by | UUID | Optional | Reference to identities |
| released_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. One successful collection per order

Domain rule. One order has at most one successful handoff.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/release | Staff. Mode, proof and expected state → one handoff |
| POST /deliveries | Dispatcher. Order, accepted quote and provider → dispatch ID |
| POST /deliveries/{id}/attempts | Assigned rider. Proof, outcome, amount and currency → pending or verified attempt |

### DB-39. Deliveries


Table deliveries · Collection and delivery · WF-11

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| accepted_location | JSONB | Required | Versioned and validated structure |
| rider_id | UUID | Optional | Reference to identities |
| provider_ref | TEXT | Optional | Provider ref |
| attempt | BIGINT | Required | Integer value |
| state | TEXT | Required | State |
| fee | NUMERIC(20,4) | Required | Amount in recorded currency |


Integrity. One active dispatch per order. Unique courier reference.

Domain rule. One order has at most one successful handoff.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/release | Staff. Mode, proof and expected state → one handoff |
| POST /deliveries | Dispatcher. Order, accepted quote and provider → dispatch ID |
| POST /deliveries/{id}/attempts | Assigned rider. Proof, outcome, amount and currency → pending or verified attempt |

### DB-40. Proofs


Table proofs · Collection and delivery · WF-11

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| delivery_id | UUID | Required | Reference to deliveries |
| method | TEXT | Required | Method |
| evidence_ref | TEXT | Required | Evidence ref |
| received_at | TIMESTAMPTZ | Required | UTC instant |
| actual_money | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |


Integrity. One final proof, separate failed attempt history

Domain rule. One order has at most one successful handoff.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/release | Staff. Mode, proof and expected state → one handoff |
| POST /deliveries | Dispatcher. Order, accepted quote and provider → dispatch ID |
| POST /deliveries/{id}/attempts | Assigned rider. Proof, outcome, amount and currency → pending or verified attempt |

## Workflow

### WF-11. Collection and delivery


One order has at most one successful handoff.

**Collection and delivery · normal sequence**

```mermaid
flowchart TB
  N0["Assign"]
  N1["Collect"]
  N2["Verify recipient"]
  N3["Record proof"]
  N4["Release"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. A missing proof leaves custody with the assigned operator. A failed COD attempt cannot produce cash collected.

| Operation | Primary contract |
| --- | --- |
| POST /orders/{id}/release | Staff. Mode, proof and expected state → one handoff |
| POST /deliveries | Dispatcher. Order, accepted quote and provider → dispatch ID |
| POST /deliveries/{id}/attempts | Assigned rider. Proof, outcome, amount and currency → pending or verified attempt |
| POST /webhooks/courier | Approved partner. Authenticated external event → durable acknowledgment |

## Screen

### UI-11. Release order


**UI-11 · Collection and delivery — Release order**

| Field | Example |
|---|---|
| Order | O17 |
| Identity | Recipient verified |
| Evidence | Proof pending |
| Workspace | Collection and delivery |
| **Primary action** | **Verify proof** |


A missing proof leaves custody with the assigned operator.

Relevant operations. API-029, API-030, API-031, API-032.
