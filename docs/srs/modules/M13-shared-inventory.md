# M13 Shared inventory (WF-13, UI-13)

Phase 1 · depends on M03

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-076 | The system shall commit POS sales against the same locked balances as online sales. | When both request the final unit exactly one wins. |
| FR-077 | The system shall calculate ATP as on hand less active holds, blocked units and buffer. | Ten minus two held, one blocked and one buffer yields six available. |
| FR-078 | The system shall lock affected components in deterministic order. | Two reversed-order baskets cannot leave a partial reservation. |
| FR-079 | The system shall convert holds to physical issues exactly once at the approved issue point. | Issuing two held units from ten leaves eight on hand and zero held for that order. |
| FR-080 | The system shall release unconverted holds once on eligible cancellation or expiry. | Two expiry workers cannot produce negative held quantities. |
| FR-081 | The system shall warn staff at the low threshold and optionally hide low items. | At two available, threshold two triggers the configured warning and hide policy. |
| FR-082 | The system shall hide zero-ATP variants automatically across all surfaces. | A zero variant disappears from new sale choices and stays flagged in existing carts. |
| FR-083 | The system shall republish eligible stock after receipts or reversals. | A manual suspension survives replenishment. |
| FR-084 | The system shall append one ordered stock outbox event per committed balance revision. | A failed commit emits no new stock event. |
| FR-085 | The system shall repair event gaps with a current snapshot. | Revision 44 after 42 triggers recovery. A delayed 43 cannot overwrite 44. |
| FR-086 | The system shall recover a sale after print or connection failure. | A marked receipt copy leaves sales, cash and stock unchanged. |
| FR-088 | The system shall preserve reason and approval for count differences and shrinkage. | A count below committed holds triggers an allocation case without erasing holds. |

## Business rules

- BR-13A: Holds reduce availability without creating a physical issue.
- BR-13B: A second expiry worker cannot release twice.

## API

| ID | Path | Contract |
|---|---|---|
| API-034 | POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| API-035 | POST /inventory/movements | Authorized stock duty. SKU, signed delta, reason and evidence → balance revision |
| API-036 | GET /inventory/sync | Assigned staff. Outlet and cursor → ordered deltas or snapshot_required |
| API-037 | GET /availability/stream | Storefront. Public outlet and cursor → sanitized server-sent events |

## Report

- RPT-13 Stock movement: Opening on hand plus signed movements gives closing on hand. Compare holds separately. (from balances, holds, movements, stock_events)

## Data

### ERD-13. Shared inventory


**Shared inventory · parent references**

```mermaid
erDiagram
  outlets ||--o{ balances : outlet_id
  skus ||--o{ balances : sku_id
  orders ||--o{ holds : order_id
  balances ||--o{ holds : balance_id
  balances ||--o{ movements : balance_id
  orders |o--o{ movements : order_id
  balances ||--o{ stock_events : balance_id
```


| Table | Principal constraint |
| --- | --- |
| balances | Unique outlet and SKU. Serialize mutations. Check nonnegative physical quantities. |
| holds | Unique order, component and revision. Index active expiry. |
| movements | Append-only. Unique source and movement kind. |
| stock_events | Unique balance and sequence plus ordered outlet cursor |

### DB-45. Balances


Table balances · Shared inventory · WF-13

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| sku_id | UUID | Required | Reference to skus |
| on_hand | NUMERIC(20,6) | Required | Base quantity or multiplier |
| held | NUMERIC(20,6) | Required | Base quantity or multiplier |
| blocked | NUMERIC(20,6) | Required | Base quantity or multiplier |
| buffer | NUMERIC(20,6) | Required | Base quantity or multiplier |
| low_at | NUMERIC(20,6) | Required | Base quantity or multiplier |
| seq | BIGINT | Required | Integer value |


Integrity. Unique outlet and SKU. Serialize mutations. Check nonnegative physical quantities.

Domain rule. Holds reduce availability without creating a physical issue.

| Related operation | Caller and outcome |
| --- | --- |
| POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| POST /inventory/movements | Authorized stock duty. SKU, signed delta, reason and evidence → balance revision |
| GET /inventory/sync | Assigned staff. Outlet and cursor → ordered deltas or snapshot_required |

### DB-46. Holds


Table holds · Shared inventory · WF-13

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| balance_id | UUID | Required | Reference to balances |
| qty | NUMERIC(20,6) | Required | Base quantity or multiplier |
| expires_at | TIMESTAMPTZ | Required | UTC instant |
| state | TEXT | Required | State |
| revision | BIGINT | Required | Integer value |


Integrity. Unique order, component and revision. Index active expiry.

Domain rule. Holds reduce availability without creating a physical issue.

| Related operation | Caller and outcome |
| --- | --- |
| POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| POST /inventory/movements | Authorized stock duty. SKU, signed delta, reason and evidence → balance revision |
| GET /inventory/sync | Assigned staff. Outlet and cursor → ordered deltas or snapshot_required |

### DB-47. Movements


Table movements · Shared inventory · WF-13

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| balance_id | UUID | Required | Reference to balances |
| order_id | UUID | Optional | Reference to orders |
| delta | NUMERIC(20,6) | Required | Base quantity or multiplier |
| reason | TEXT | Required | Reason |
| source_ref | TEXT | Required | Source ref |
| reversed_id | UUID | Optional | Reference to movements |


Integrity. Append-only. Unique source and movement kind.

Domain rule. Holds reduce availability without creating a physical issue.

| Related operation | Caller and outcome |
| --- | --- |
| POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| POST /inventory/movements | Authorized stock duty. SKU, signed delta, reason and evidence → balance revision |
| GET /inventory/sync | Assigned staff. Outlet and cursor → ordered deltas or snapshot_required |

### DB-48. Stock events


Table stock_events · Shared inventory · WF-13

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| balance_id | UUID | Required | Reference to balances |
| seq | BIGINT | Required | Integer value |
| available | NUMERIC(20,6) | Required | Base quantity or multiplier |
| visible | BOOLEAN | Required | Visible |
| cursor | BIGINT | Required | Integer value |


Integrity. Unique balance and sequence plus ordered outlet cursor

Domain rule. Holds reduce availability without creating a physical issue.

| Related operation | Caller and outcome |
| --- | --- |
| POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| POST /inventory/movements | Authorized stock duty. SKU, signed delta, reason and evidence → balance revision |
| GET /inventory/sync | Assigned staff. Outlet and cursor → ordered deltas or snapshot_required |

## Workflow

### WF-13. Shared inventory


Holds reduce availability without creating a physical issue.

**Shared inventory · normal sequence**

```mermaid
flowchart TB
  N0["Aggregate demand"]
  N1["Lock balances"]
  N2["Hold"]
  N3["Issue"]
  N4["Broadcast"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Stale snapshots trigger refresh before committing. A second expiry worker cannot release twice.

| Operation | Primary contract |
| --- | --- |
| POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| POST /inventory/movements | Authorized stock duty. SKU, signed delta, reason and evidence → balance revision |
| GET /inventory/sync | Assigned staff. Outlet and cursor → ordered deltas or snapshot_required |
| GET /availability/stream | Storefront. Public outlet and cursor → sanitized server-sent events |

## Screen

### UI-13. Check availability


**UI-13 · Shared inventory — Check availability**

| Field | Example |
|---|---|
| Physical stock | On hand 10 |
| Reserved | Held 2 |
| Available | Available 6 |
| Workspace | Shared inventory |
| **Primary action** | **Refresh balance** |


Stale snapshots trigger refresh before committing.

Relevant operations. API-034, API-035, API-036, API-037.
