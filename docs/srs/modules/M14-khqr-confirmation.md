# M14 KHQR confirmation (WF-14, UI-14)

Phase 1 · depends on M07

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-089 | The system shall generate a dynamic KHQR from the server-calculated amount, currency, receiver and unique intent. | O17 produces a fixed KHR 21,000 request for the configured merchant. |
| FR-090 | The system shall reuse an existing valid intent on identical retry. | Refreshing the screen never extends the original payment deadline. |
| FR-091 | The system shall show payee, amount, currency and countdown with same-device fallback where approved. | Returning from a bank app leaves the intent pending until trusted verification. |
| FR-092 | The system shall authenticate the contracted payment callback before acknowledging it. | A tampered signature creates no allocation. |
| FR-093 | The system shall persist a deduplicated callback inbox and inquiry task before success acknowledgment. | A crash after acknowledgment leaves a recoverable task. |
| FR-094 | The system shall confirm terminal payment using provider transaction inquiry. | A callback indicating success but an inquiry still pending cannot mark paid. |
| FR-095 | The system shall match receiver, reference, amount and currency exactly. | KHR 20,000 against KHR 21,000 is quarantined. |
| FR-096 | The system shall apply a verified transfer only once and emit the receipt and OMS events in the same commit. | Two concurrent workers create one allocation and one receipt event. |
| FR-097 | The system shall prohibit screenshots and client redirects as payment evidence. | A screenshot alone leaves the full amount outstanding. |
| FR-098 | The system shall poll for missing notifications through the approved inquiry adapter. | A successful lookup can settle the order even when the callback is delayed. |
| FR-099 | The system shall expire the QR display at the server deadline and apply the reconciliation grace policy. | At second 120 the QR hides. At 150 unresolved unconverted holds release once. |
| FR-100 | The system shall route late or duplicate captured funds to independent review. | If the unit was resold the earlier order remains unfulfilled and receives one case. |
| FR-101 | The system shall prevent a competing tender while electronic funds are unresolved. | A switch to cash cannot create an unreviewed second payment. |

## Business rules

- BR-14A: A hash or redirect cannot authorize settlement.
- BR-14B: A paid result for another merchant is quarantined.

## API

| ID | Path | Contract |
|---|---|---|
| API-038 | POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| API-039 | POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| API-040 | GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |
| API-041 | POST /payments/{id}/inquire | Authorized worker or finance. Reference → queued status inquiry |

## Report

- RPT-14 Payment exceptions: List pending, mismatched and late payments by age and receiver. (from intents, callbacks, payments, payment_cases)

## Data

### ERD-14. KHQR confirmation


**KHQR confirmation · parent references**

```mermaid
erDiagram
  orders ||--o{ intents : order_id
  orders ||--o{ payments : order_id
  intents |o--o{ payments : intent_id
  orders ||--o{ payment_cases : order_id
  intents |o--o{ payment_cases : intent_id
  identities |o--o{ payment_cases : owner_id
```


| Table | Principal constraint |
| --- | --- |
| intents | Unique merchant reference and one active intent per obligation |
| callbacks | Unique provider, account and stable event identity |
| payments | Unique provider-account-transfer. Sum allocations within obligation. |
| payment_cases | One open case per discrepancy source |

### DB-49. Intents


Table intents · KHQR confirmation · WF-14

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| provider | TEXT | Required | Provider |
| receiver_ref | TEXT | Required | Receiver ref |
| merchant_ref | TEXT | Required | Merchant ref |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |
| expires_at | TIMESTAMPTZ | Required | UTC instant |
| status | TEXT | Required | Status |


Integrity. Unique merchant reference and one active intent per obligation

Domain rule. A hash or redirect cannot authorize settlement.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |

### DB-50. Callbacks


Table callbacks · KHQR confirmation · WF-14

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| provider | TEXT | Required | Provider |
| account_ref | TEXT | Required | Account ref |
| event_ref | TEXT | Required | Event ref |
| digest | TEXT | Required | Digest |
| received_at | TIMESTAMPTZ | Required | UTC instant |
| state | TEXT | Required | State |


Integrity. Unique provider, account and stable event identity

Domain rule. A hash or redirect cannot authorize settlement.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |

### DB-51. Payments


Table payments · KHQR confirmation · WF-14

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| intent_id | UUID | Optional | Reference to intents |
| method | TEXT | Required | Method |
| transfer_ref | TEXT | Required | Transfer ref |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |
| verified_at | TIMESTAMPTZ | Required | UTC instant |
| status | TEXT | Required | Status |


Integrity. Unique provider-account-transfer. Sum allocations within obligation.

Domain rule. A hash or redirect cannot authorize settlement.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |

### DB-52. Payment cases


Table payment_cases · KHQR confirmation · WF-14

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| intent_id | UUID | Optional | Reference to intents |
| type | TEXT | Required | Type |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| owner_id | UUID | Optional | Reference to identities |
| status | TEXT | Required | Status |
| decision | TEXT | Optional | Decision |


Integrity. One open case per discrepancy source

Domain rule. A hash or redirect cannot authorize settlement.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |

## Workflow

### WF-14. KHQR confirmation


A hash or redirect cannot authorize settlement.

**KHQR confirmation · normal sequence**

```mermaid
flowchart TB
  N0["Create intent"]
  N1["Notify"]
  N2["Verify"]
  N3["Allocate"]
  N4["Publish"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Expired attempts leave late funds under review. A paid result for another merchant is quarantined.

| Operation | Primary contract |
| --- | --- |
| POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |
| POST /payments/{id}/inquire | Authorized worker or finance. Reference → queued status inquiry |

## Screen

### UI-14. Check KHQR


**UI-14 · KHQR confirmation — Check KHQR**

| Field | Example |
|---|---|
| Attempt | P17 |
| Total | KHR 21,000 |
| Provider status | Pending inquiry |
| Workspace | KHQR confirmation |
| **Primary action** | **Check status** |


Expired attempts leave late funds under review.

Relevant operations. API-038, API-039, API-040, API-041.
