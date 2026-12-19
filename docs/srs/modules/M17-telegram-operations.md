# M17 Telegram operations (WF-17, UI-17)

Phase 2 · depends on M09

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-117 | The system shall verify staff group control with a short-lived binding challenge. | An expired forwarded link cannot bind another shop. |
| FR-118 | The system shall verify Telegram webhook origin and deduplicate bot updates. | Two deliveries of one update produce one command. |
| FR-119 | The system shall send structured group alerts for actionable orders. | The staff group sees branch, order, items, mode, tender state and deadline without the buyer's phone. |
| FR-120 | The system shall authorize every staff action independently of group membership. | A forwarded button fails for an unassigned actor. |
| FR-121 | The system shall send private buyer updates after confirmed transitions. | An opted-in buyer receives the ready event once per logical revision. |
| FR-122 | The system shall suppress obsolete messages and handle blocked bots. | A delayed preparing event cannot supersede delivered status. Order history remains available. |
| FR-123 | The system shall provide bilingual digital receipts through Telegram and authenticated history. | A paid table order shows both languages, order number, totals and masked tender. |
| FR-124 | The system shall require ownership and expiry checks for receipt retrieval. | A forwarded link cannot disclose a receipt to another buyer. |

## Business rules

- BR-17A: Chat membership alone cannot grant an order action.
- BR-17B: A repeated Telegram update performs one action.

## API

| ID | Path | Contract |
|---|---|---|
| API-052 | POST /webhooks/telegram | Bot. Secret header and update → durable acknowledgment |
| API-053 | POST /telegram/bindings | Buyer or owner. Purpose and verified challenge → private or staff destination |
| API-054 | GET /orders/{id}/receipt | Authorized buyer or cashier → expiring artifact grant |

## Report

- RPT-17 Message delivery: Count sent, failed and suppressed logical events per destination and revision. (from bot_bindings, bot_updates, receipts, messages, outbox)

## Data

### ERD-17. Telegram operations


**Telegram operations · parent references**

```mermaid
erDiagram
  shops ||--o{ bot_bindings : shop_id
  outlets |o--o{ bot_bindings : outlet_id
  identities |o--o{ bot_bindings : identity_id
  orders ||--o{ receipts : order_id
  payments |o--o{ receipts : payment_id
  orders ||--o{ messages : order_id
  bot_bindings ||--o{ messages : binding_id
```


| Table | Principal constraint |
| --- | --- |
| bot_bindings | Distinguish each private or group destination |
| bot_updates | Unique bot and update number |
| receipts | One original with linked adjustment versions |
| messages | Unique destination, purpose and event revision |
| outbox | One logical emission per event and destination. Index due work. |

### DB-63. Bot bindings


Table bot_bindings · Telegram operations · WF-17

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shop_id | UUID | Required | Reference to shops |
| outlet_id | UUID | Optional | Reference to outlets |
| identity_id | UUID | Optional | Reference to identities |
| purpose | TEXT | Required | Purpose |
| chat_cipher | TEXT | Required | Chat cipher |
| verified_at | TIMESTAMPTZ | Required | UTC instant |
| disabled_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. Distinguish each private or group destination

Domain rule. Chat membership alone cannot grant an order action.

| Related operation | Caller and outcome |
| --- | --- |
| POST /webhooks/telegram | Bot. Secret header and update → durable acknowledgment |
| POST /telegram/bindings | Buyer or owner. Purpose and verified challenge → private or staff destination |
| GET /orders/{id}/receipt | Authorized buyer or cashier → expiring artifact grant |

### DB-64. Bot updates


Table bot_updates · Telegram operations · WF-17

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| bot_ref | TEXT | Required | Bot ref |
| update_no | BIGINT | Required | Integer value |
| digest | TEXT | Required | Digest |
| outcome | TEXT | Required | Outcome |


Integrity. Unique bot and update number

Domain rule. Chat membership alone cannot grant an order action.

| Related operation | Caller and outcome |
| --- | --- |
| POST /webhooks/telegram | Bot. Secret header and update → durable acknowledgment |
| POST /telegram/bindings | Buyer or owner. Purpose and verified challenge → private or staff destination |
| GET /orders/{id}/receipt | Authorized buyer or cashier → expiring artifact grant |

### DB-65. Receipts


Table receipts · Telegram operations · WF-17

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| payment_id | UUID | Optional | Reference to payments |
| locale | TEXT | Required | Locale |
| version | BIGINT | Required | Integer value |
| object_ref | TEXT | Required | Object ref |
| checksum | TEXT | Required | Checksum |


Integrity. One original with linked adjustment versions

Domain rule. Chat membership alone cannot grant an order action.

| Related operation | Caller and outcome |
| --- | --- |
| POST /webhooks/telegram | Bot. Secret header and update → durable acknowledgment |
| POST /telegram/bindings | Buyer or owner. Purpose and verified challenge → private or staff destination |
| GET /orders/{id}/receipt | Authorized buyer or cashier → expiring artifact grant |

### DB-66. Messages


Table messages · Telegram operations · WF-17

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| binding_id | UUID | Required | Reference to bot_bindings |
| purpose | TEXT | Required | Purpose |
| revision | BIGINT | Required | Integer value |
| state | TEXT | Required | State |
| next_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Unique destination, purpose and event revision

Domain rule. Chat membership alone cannot grant an order action.

| Related operation | Caller and outcome |
| --- | --- |
| POST /webhooks/telegram | Bot. Secret header and update → durable acknowledgment |
| POST /telegram/bindings | Buyer or owner. Purpose and verified challenge → private or staff destination |
| GET /orders/{id}/receipt | Authorized buyer or cashier → expiring artifact grant |

### DB-67. Outbox


Table outbox · Telegram operations · WF-17

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| aggregate_ref | TEXT | Required | Aggregate ref |
| sequence | BIGINT | Required | Integer value |
| topic | TEXT | Required | Topic |
| destination | TEXT | Required | Destination |
| payload_ref | TEXT | Required | Payload ref |
| attempts | BIGINT | Required | Integer value |
| next_at | TIMESTAMPTZ | Required | UTC instant |
| state | TEXT | Required | State |


Integrity. One logical emission per event and destination. Index due work.

Domain rule. Chat membership alone cannot grant an order action.

| Related operation | Caller and outcome |
| --- | --- |
| POST /webhooks/telegram | Bot. Secret header and update → durable acknowledgment |
| POST /telegram/bindings | Buyer or owner. Purpose and verified challenge → private or staff destination |
| GET /orders/{id}/receipt | Authorized buyer or cashier → expiring artifact grant |

## Workflow

### WF-17. Telegram operations


Chat membership alone cannot grant an order action.

**Telegram operations · normal sequence**

```mermaid
flowchart TB
  N0["Bind"]
  N1["Enqueue"]
  N2["Authorize"]
  N3["Send"]
  N4["Track"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. A blocked bot leaves private web retrieval available. A repeated Telegram update performs one action.

| Operation | Primary contract |
| --- | --- |
| POST /webhooks/telegram | Bot. Secret header and update → durable acknowledgment |
| POST /telegram/bindings | Buyer or owner. Purpose and verified challenge → private or staff destination |
| GET /orders/{id}/receipt | Authorized buyer or cashier → expiring artifact grant |

## Screen

### UI-17. Notice history


**UI-17 · Telegram operations — Notice history**

| Field | Example |
|---|---|
| Reference | Order O17 |
| Destination | Buyer private |
| Status | Receipt ready |
| Workspace | Telegram operations |
| **Primary action** | **Open receipt** |


A blocked bot leaves private web retrieval available.

Relevant operations. API-052, API-053, API-054.
