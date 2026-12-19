# M12 POS and drawers (WF-12, UI-12)

Phase 1 · depends on M07, M13

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-073 | The system shall pair the terminal to one branch and printer profile. | A revoked terminal cannot submit its next sale. |
| FR-074 | The system shall open one drawer shift per terminal and currency with an opening float. | A second simultaneous opening is rejected. |
| FR-075 | The system shall support barcode lookup, touch selection and validated counter discounts. | A cashier lacking override authority cannot change the tariff. |
| FR-087 | The system shall allow disconnected drafts but prevent final shared-stock commitments offline. | Two isolated devices cannot both mark the last unit sold. |
| FR-102 | The system shall track pay-at-counter receipts, change and operator. | KHR 25,000 received less KHR 4,000 change adds KHR 21,000 to the drawer. |

## Business rules

- BR-12A: A reprint has zero accounting effect.
- BR-12B: Cash after change adds KHR 21,000.

## API

| ID | Path | Contract |
|---|---|---|
| API-033 | POST /shifts | Cashier. Terminal, currency and opening → shift |
| API-034 | POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| API-042 | POST /orders/{id}/cash | Cashier. Shift, received, currency → applied and change |

## Report

- RPT-12 Drawer variance: Counted cash less expected drawer cash per shift and currency. (from terminals, shifts, sales, cash_moves)

## Data

### ERD-12. POS and drawers


**POS and drawers · parent references**

```mermaid
erDiagram
  outlets ||--o{ terminals : outlet_id
  terminals ||--o{ shifts : terminal_id
  identities ||--o{ shifts : cashier_id
  shifts ||--o{ sales : shift_id
  orders ||--o{ sales : order_id
  shifts ||--o{ cash_moves : shift_id
  orders |o--o{ cash_moves : order_id
```


| Table | Principal constraint |
| --- | --- |
| terminals | One active outlet pairing per terminal |
| shifts | Unique open shift per drawer and currency |
| sales | Unique committed POS sale per order |
| cash_moves | Positive amount with direction. Source event posts once. |

### DB-41. Terminals


Table terminals · POS and drawers · WF-12

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| device_ref | TEXT | Required | Device ref |
| printer_profile | JSONB | Required | Versioned and validated structure |
| revoked_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. One active outlet pairing per terminal

Domain rule. A reprint has zero accounting effect.

| Related operation | Caller and outcome |
| --- | --- |
| POST /shifts | Cashier. Terminal, currency and opening → shift |
| POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| POST /orders/{id}/cash | Cashier. Shift, received, currency → applied and change |

### DB-42. Shifts


Table shifts · POS and drawers · WF-12

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| terminal_id | UUID | Required | Reference to terminals |
| cashier_id | UUID | Required | Reference to identities |
| currency | CHAR(3) | Required | ISO currency code |
| opening | NUMERIC(20,4) | Required | Amount in recorded currency |
| opened_at | TIMESTAMPTZ | Required | UTC instant |
| counted | NUMERIC(20,4) | Optional | Amount in recorded currency |
| closed_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. Unique open shift per drawer and currency

Domain rule. A reprint has zero accounting effect.

| Related operation | Caller and outcome |
| --- | --- |
| POST /shifts | Cashier. Terminal, currency and opening → shift |
| POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| POST /orders/{id}/cash | Cashier. Shift, received, currency → applied and change |

### DB-43. Sales


Table sales · POS and drawers · WF-12

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shift_id | UUID | Required | Reference to shifts |
| order_id | UUID | Required | Reference to orders |
| operation_key | TEXT | Required | Operation key |
| method | TEXT | Required | Method |
| total | NUMERIC(20,4) | Required | Amount in recorded currency |
| status | TEXT | Required | Status |


Integrity. Unique committed POS sale per order

Domain rule. A reprint has zero accounting effect.

| Related operation | Caller and outcome |
| --- | --- |
| POST /shifts | Cashier. Terminal, currency and opening → shift |
| POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| POST /orders/{id}/cash | Cashier. Shift, received, currency → applied and change |

### DB-44. Cash moves


Table cash_moves · POS and drawers · WF-12

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shift_id | UUID | Required | Reference to shifts |
| order_id | UUID | Optional | Reference to orders |
| direction | TEXT | Required | Direction |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| kind | TEXT | Required | Kind |
| source_ref | TEXT | Required | Source ref |
| reversal_id | UUID | Optional | Reference to cash_moves |


Integrity. Positive amount with direction. Source event posts once.

Domain rule. A reprint has zero accounting effect.

| Related operation | Caller and outcome |
| --- | --- |
| POST /shifts | Cashier. Terminal, currency and opening → shift |
| POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| POST /orders/{id}/cash | Cashier. Shift, received, currency → applied and change |

## Workflow

### WF-12. POS and drawers


A reprint has zero accounting effect.

**POS and drawers · normal sequence**

```mermaid
flowchart TB
  N0["Validate shift"]
  N1["Confirm basket"]
  N2["Post cash"]
  N3["Print"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
```


Recovery and exceptions. A print failure offers a copy of the existing sale. Cash after change adds KHR 21,000.

| Operation | Primary contract |
| --- | --- |
| POST /shifts | Cashier. Terminal, currency and opening → shift |
| POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| POST /orders/{id}/cash | Cashier. Shift, received, currency → applied and change |

## Screen

### UI-12. Record cash


**UI-12 · POS and drawers — Record cash**

| Field | Example |
|---|---|
| Amount | Due 21,000 |
| Received | Received 25,000 |
| Change | Change 4,000 |
| Workspace | POS and drawers |
| **Primary action** | **Confirm cash** |


A print failure offers a copy of the existing sale.

Relevant operations. API-033, API-034, API-042.
