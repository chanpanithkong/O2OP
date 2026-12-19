# M06 Delivery pricing (WF-06, UI-06)

Phase 2 · depends on M05

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-042 | The system shall offer table service, pickup or delivery only where enabled. | A pickup quote includes no delivery fee. |
| FR-043 | The system shall capture a Google Maps pin and a delivery landmark. | A buyer refusing GPS can place a pin manually. |
| FR-044 | The system shall resolve eligible zone and fee on the server. | A Z1 pin costs KHR 3,000. An unsupported pin offers pickup instead. |
| FR-045 | The system shall invalidate an accepted fee when the pin changes. | Moving from Z1 to Z2 changes KHR 21,000 to KHR 23,000 and needs fresh acceptance. |
| FR-046 | The system shall calculate a signed or server-held quote with a bounded lifetime. | A 120-second-old quote must be refreshed under the pilot profile. |

## Business rules

- BR-06A: A valid quote includes exactly one delivery strategy.
- BR-06B: At 4,200 metres the independent distance fixture costs KHR 3,500.

## API

| ID | Path | Contract |
|---|---|---|
| API-020 | POST /delivery/quotes | Buyer. Outlet, pin and mode → eligibility, zone, fee and version |
| API-021 | POST /quotes | Buyer. Cart revision, mode, location, voucher → immutable quote and expiry |

## Report

- RPT-06 Zone performance: Count accepted quotes and completed deliveries per zone revision with fee totals. (from zones, addresses, quotes)

## Data

### ERD-06. Delivery pricing


**Delivery pricing · parent references**

```mermaid
erDiagram
  outlets ||--o{ zones : outlet_id
  carts ||--o{ quotes : cart_id
  zones |o--o{ quotes : zone_id
```


| Table | Principal constraint |
| --- | --- |
| zones | Index spatial coverage. Validate geometry before publication. |
| addresses | Restrict exact location to eligible users |
| quotes | Immutable priced snapshot. Bind destination and version. |

### DB-19. Zones


Table zones · Delivery pricing · WF-06

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| khan | TEXT | Required | Khan |
| sangkat | TEXT | Required | Sangkat |
| polygon | geometry, SRID 4326 | Required | Polygon |
| priority | BIGINT | Required | Integer value |
| fee | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |
| revision | BIGINT | Required | Integer value |


Integrity. Index spatial coverage. Validate geometry before publication.

Domain rule. A valid quote includes exactly one delivery strategy.

| Related operation | Caller and outcome |
| --- | --- |
| POST /delivery/quotes | Buyer. Outlet, pin and mode → eligibility, zone, fee and version |
| POST /quotes | Buyer. Cart revision, mode, location, voucher → immutable quote and expiry |

### DB-20. Addresses


Table addresses · Delivery pricing · WF-06

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| buyer_ref | TEXT | Required | Buyer ref |
| latitude | NUMERIC(9,6) | Required | Latitude |
| longitude | NUMERIC(9,6) | Required | Longitude |
| landmark | TEXT | Optional | Landmark |
| contact_cipher | TEXT | Required | Contact cipher |
| consent_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Restrict exact location to eligible users

Domain rule. A valid quote includes exactly one delivery strategy.

| Related operation | Caller and outcome |
| --- | --- |
| POST /delivery/quotes | Buyer. Outlet, pin and mode → eligibility, zone, fee and version |
| POST /quotes | Buyer. Cart revision, mode, location, voucher → immutable quote and expiry |

### DB-21. Quotes


Table quotes · Delivery pricing · WF-06

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| cart_id | UUID | Required | Reference to carts |
| mode | TEXT | Required | Mode |
| zone_id | UUID | Optional | Reference to zones |
| address_rev | BIGINT | Optional | Integer value |
| snapshot | JSONB | Required | Versioned and validated structure |
| due | NUMERIC(20,4) | Required | Amount in recorded currency |
| expires_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Immutable priced snapshot. Bind destination and version.

Domain rule. A valid quote includes exactly one delivery strategy.

| Related operation | Caller and outcome |
| --- | --- |
| POST /delivery/quotes | Buyer. Outlet, pin and mode → eligibility, zone, fee and version |
| POST /quotes | Buyer. Cart revision, mode, location, voucher → immutable quote and expiry |

## Workflow

### WF-06. Delivery pricing


A valid quote includes exactly one delivery strategy.

**Delivery pricing · normal sequence**

```mermaid
flowchart TB
  N0["Locate"]
  N1["Match zone"]
  N2["Quote"]
  N3["Accept"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
```


Recovery and exceptions. A changed pin requires renewed acceptance. At 4,200 metres the independent distance fixture costs KHR 3,500.

| Operation | Primary contract |
| --- | --- |
| POST /delivery/quotes | Buyer. Outlet, pin and mode → eligibility, zone, fee and version |
| POST /quotes | Buyer. Cart revision, mode, location, voucher → immutable quote and expiry |

## Screen

### UI-06. Confirm delivery


**UI-06 · Delivery pricing — Confirm delivery**

| Field | Example |
|---|---|
| Destination | Pin Z1 |
| Delivery | KHR 3,000 |
| Amount due | Total 21,000 |
| Workspace | Delivery pricing |
| **Primary action** | **Accept quote** |


A changed pin requires renewed acceptance.

Relevant operations. API-020, API-021.
