# M03 Catalog and assortment (WF-03, UI-03)

Phase 1 · depends on M02

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-017 | The system shall maintain Khmer and English item names, categories, photos and descriptions. | Changing language retains SKU, cart and outlet. |
| FR-018 | The system shall assign unique merchant SKU codes and active barcodes. | A duplicate barcode for two active variants fails. |
| FR-019 | The system shall track sizes, colours and sale units separately. | Black M can sell out while black L stays visible. |
| FR-020 | The system shall configure required and optional modifier groups. | A drink requiring one size rejects both zero and two sizes. |
| FR-021 | The system shall map each recipe or pack to versioned stock components. | Two six-unit packs demand twelve base units. |
| FR-022 | The system shall maintain effective outlet prices with currency and revision. | Overlapping active rates for the same outlet, SKU, currency and tier fail. |
| FR-023 | The system shall retain the purchased product and price snapshot. | Retiring an item leaves its historical receipt unchanged. |
| FR-024 | The system shall restrict unapproved pharmacy merchandise from browsing and checkout. | A direct request for a restricted SKU cannot add it to a cart. |

## Business rules

- BR-03A: A component revision expands to positive base units before stock checks.
- BR-03B: A retired SKU remains on historical receipts.

## API

| ID | Path | Contract |
|---|---|---|
| API-015 | GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| API-016 | PATCH /skus/{id} | Owner. Allowed changed fields and version → next revision |
| API-017 | POST /prices | Owner. Tariff scope and effective interval → validated price revision |

## Report

- RPT-03 Assortment exceptions: Count inactive, zero-ATP and policy-hidden variants separately per outlet. (from products, skus, modifiers, components, prices)

## Data

### ERD-03. Catalog and assortment


**Catalog and assortment · parent references**

```mermaid
erDiagram
  shops ||--o{ products : shop_id
  products ||--o{ skus : product_id
  products ||--o{ modifiers : product_id
  skus ||--o{ components : sku_id
  skus ||--o{ components : component_sku_id
  outlets ||--o{ prices : outlet_id
  skus ||--o{ prices : sku_id
```


| Table | Principal constraint |
| --- | --- |
| products | Parent of concrete variants. Keep purchased descriptions on lines. |
| skus | Unique tenant SKU and non-null active barcode |
| modifiers | Validate selections and allowed size or add-on combinations |
| components | Positive factor. Reject circular recipes and overlapping revisions. |
| prices | Exclude overlapping active price intervals for identical dimensions |

### DB-09. Products


Table products · Catalog and assortment · WF-03

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shop_id | UUID | Required | Reference to shops |
| title_km | TEXT | Required | Title km |
| title_en | TEXT | Required | Title en |
| category | TEXT | Required | Category |
| image_ref | TEXT | Optional | Image ref |
| visibility | TEXT | Required | Visibility |


Integrity. Parent of concrete variants. Keep purchased descriptions on lines.

Domain rule. A component revision expands to positive base units before stock checks.

| Related operation | Caller and outcome |
| --- | --- |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| PATCH /skus/{id} | Owner. Allowed changed fields and version → next revision |
| POST /prices | Owner. Tariff scope and effective interval → validated price revision |

### DB-10. Skus


Table skus · Catalog and assortment · WF-03

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| product_id | UUID | Required | Reference to products |
| code | TEXT | Required | Code |
| barcode | TEXT | Optional | Barcode |
| attributes | JSONB | Required | Versioned and validated structure |
| unit | TEXT | Required | Unit |
| tracking | TEXT | Required | Tracking |


Integrity. Unique tenant SKU and non-null active barcode

Domain rule. A component revision expands to positive base units before stock checks.

| Related operation | Caller and outcome |
| --- | --- |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| PATCH /skus/{id} | Owner. Allowed changed fields and version → next revision |
| POST /prices | Owner. Tariff scope and effective interval → validated price revision |

### DB-11. Modifiers


Table modifiers · Catalog and assortment · WF-03

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| product_id | UUID | Required | Reference to products |
| group_code | TEXT | Required | Group code |
| choices | JSONB | Required | Versioned and validated structure |
| min_count | BIGINT | Required | Integer value |
| max_count | BIGINT | Required | Integer value |


Integrity. Validate selections and allowed size or add-on combinations

Domain rule. A component revision expands to positive base units before stock checks.

| Related operation | Caller and outcome |
| --- | --- |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| PATCH /skus/{id} | Owner. Allowed changed fields and version → next revision |
| POST /prices | Owner. Tariff scope and effective interval → validated price revision |

### DB-12. Components


Table components · Catalog and assortment · WF-03

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| sku_id | UUID | Required | Reference to skus |
| component_sku_id | UUID | Required | Reference to skus |
| option_ref | TEXT | Optional | Option ref |
| factor | NUMERIC(20,6) | Required | Base quantity or multiplier |
| revision | BIGINT | Required | Integer value |


Integrity. Positive factor. Reject circular recipes and overlapping revisions.

Domain rule. A component revision expands to positive base units before stock checks.

| Related operation | Caller and outcome |
| --- | --- |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| PATCH /skus/{id} | Owner. Allowed changed fields and version → next revision |
| POST /prices | Owner. Tariff scope and effective interval → validated price revision |

### DB-13. Prices


Table prices · Catalog and assortment · WF-03

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| sku_id | UUID | Required | Reference to skus |
| tier | TEXT | Required | Tier |
| currency | CHAR(3) | Required | ISO currency code |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| effective_range | TSTZRANGE | Required | Effective range |
| tax_code | TEXT | Required | Tax code |


Integrity. Exclude overlapping active price intervals for identical dimensions

Domain rule. A component revision expands to positive base units before stock checks.

| Related operation | Caller and outcome |
| --- | --- |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| PATCH /skus/{id} | Owner. Allowed changed fields and version → next revision |
| POST /prices | Owner. Tariff scope and effective interval → validated price revision |

## Workflow

### WF-03. Catalog and assortment


A component revision expands to positive base units before stock checks.

**Catalog and assortment · normal sequence**

```mermaid
flowchart TB
  N0["Select SKU"]
  N1["Resolve options"]
  N2["Check components"]
  N3["Price"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
```


Recovery and exceptions. Disable unavailable modifier combinations. A retired SKU remains on historical receipts.

| Operation | Primary contract |
| --- | --- |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| PATCH /skus/{id} | Owner. Allowed changed fields and version → next revision |
| POST /prices | Owner. Tariff scope and effective interval → validated price revision |

## Screen

### UI-03. Choose a drink


**UI-03 · Catalog and assortment — Choose a drink**

| Field | Example |
|---|---|
| Selection | C1 latte |
| Option | Less sugar |
| Price | KHR 8,000 |
| Workspace | Catalog and assortment |
| **Primary action** | **Add to basket** |


Disable unavailable modifier combinations.

Relevant operations. API-015, API-016, API-017.
