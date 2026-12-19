# M05 Storefront and basket (WF-05, UI-05)

Phase 1 · depends on M03, M04

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-033 | The system shall serve the same shop on browser, Flutter and Telegram Mini App. | Each surface returns matching active SKU IDs and price revisions. |
| FR-034 | The system shall allow a visitor to order without installing the branded application. | A QR opens a browser storefront and can reach checkout. |
| FR-035 | The system shall support Khmer and English search with category filters. | Configured synonyms return the same eligible outlet SKU. |
| FR-036 | The system shall limit each cart to one merchant outlet and currency. | A new shop prompts a separate cart and preserves the prior one. |
| FR-037 | The system shall retain a cart under an opaque guest scope or verified account. | A different guest session cannot retrieve it by cart ID. |
| FR-038 | The system shall save selected modifiers and enforce allowed quantities. | A tampered option value fails server validation. |
| FR-039 | The system shall leave inventory unreserved until checkout commitment. | Adding the last unit to three carts leaves ATP unchanged. |
| FR-040 | The system shall identify unavailable items in an existing basket. | A sold-out line stays marked unavailable with a remove action. Other lines survive. |
| FR-041 | The system shall require explicit acceptance after repricing. | A changed price returns PRICE_CHANGED and the new total before any charge. |

## Business rules

- BR-05A: An uncommitted cart has no inventory reservation.
- BR-05B: Moving a basket never changes its merchant silently.

## API

| ID | Path | Contract |
|---|---|---|
| API-015 | GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| API-018 | POST /carts | Buyer. Outlet, visit and currency → scoped cart |
| API-019 | PUT /carts/{id}/lines/{line} | Cart owner. SKU, quantity, options → recalculated basket |

## Report

- RPT-05 Cart conversion: Distinct committed baskets divided by distinct started baskets for the same merchant and period. (from carts, cart_lines)

## Data

### ERD-05. Storefront and basket


**Storefront and basket · parent references**

```mermaid
erDiagram
  outlets ||--o{ carts : outlet_id
  visits |o--o{ carts : visit_id
  carts ||--o{ cart_lines : cart_id
  skus ||--o{ cart_lines : sku_id
```


| Table | Principal constraint |
| --- | --- |
| carts | One active cart per outlet, owner and context |
| cart_lines | Positive qty. No inventory effect until commitment. |

### DB-17. Carts


Table carts · Storefront and basket · WF-05

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| owner_ref | TEXT | Required | Owner ref |
| outlet_id | UUID | Required | Reference to outlets |
| visit_id | UUID | Optional | Reference to visits |
| currency | CHAR(3) | Required | ISO currency code |
| expires_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. One active cart per outlet, owner and context

Domain rule. An uncommitted cart has no inventory reservation.

| Related operation | Caller and outcome |
| --- | --- |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| POST /carts | Buyer. Outlet, visit and currency → scoped cart |
| PUT /carts/{id}/lines/{line} | Cart owner. SKU, quantity, options → recalculated basket |

### DB-18. Cart lines


Table cart_lines · Storefront and basket · WF-05

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| cart_id | UUID | Required | Reference to carts |
| sku_id | UUID | Required | Reference to skus |
| qty | NUMERIC(20,6) | Required | Base quantity or multiplier |
| options | JSONB | Required | Versioned and validated structure |
| price_version | BIGINT | Required | Integer value |


Integrity. Positive qty. No inventory effect until commitment.

Domain rule. An uncommitted cart has no inventory reservation.

| Related operation | Caller and outcome |
| --- | --- |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| POST /carts | Buyer. Outlet, visit and currency → scoped cart |
| PUT /carts/{id}/lines/{line} | Cart owner. SKU, quantity, options → recalculated basket |

## Workflow

### WF-05. Storefront and basket


An uncommitted cart has no inventory reservation.

**Storefront and basket · normal sequence**

```mermaid
flowchart TB
  N0["Browse"]
  N1["Add items"]
  N2["Refresh"]
  N3["Confirm basket"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
```


Recovery and exceptions. Preserve available lines after a stock conflict. Moving a basket never changes its merchant silently.

| Operation | Primary contract |
| --- | --- |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| POST /carts | Buyer. Outlet, visit and currency → scoped cart |
| PUT /carts/{id}/lines/{line} | Cart owner. SKU, quantity, options → recalculated basket |

## Screen

### UI-05. Review basket


**UI-05 · Storefront and basket — Review basket**

| Field | Example |
|---|---|
| Drinks | 2 lattes |
| Food | 1 snack |
| Subtotal | KHR 20,000 |
| Workspace | Storefront and basket |
| **Primary action** | **Review changes** |


Preserve available lines after a stock conflict.

Relevant operations. API-015, API-018, API-019.
