# M16 Loyalty and offers (WF-16, UI-16)

Phase 2 · depends on M07

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-109 | The system shall bind a wallet to one merchant and verified buyer with explicit permission. | Web and Telegram linked to one subject show one wallet. |
| FR-110 | The system shall issue an expiring guest receipt claim after a paid walk-in sale. | Two users racing to redeem one reference produce a single owner. |
| FR-111 | The system shall reward eligible merchandise only after payment and completed handoff. | KHR 18,000 eligible earns 18 points at the pilot rate. |
| FR-112 | The system shall reverse only the affected rewards following a confirmed refund. | A KHR 3,000 eligible refund leaves 15 of the original 18 points. |
| FR-113 | The system shall prevent concurrent double spending of wallet points. | Two requests spending the final 10 points yield one authorized hold. |
| FR-114 | The system shall configure voucher period, quota, eligible lines, minimum and stacking. | The KHR 2,000 example voucher excludes delivery and cannot stack with another exclusive offer. |
| FR-115 | The system shall reserve the last available voucher use in the checkout transaction. | Two concurrent claims produce one hold and one explicit conflict. |
| FR-116 | The system shall release or finalize benefit holds according to the order outcome. | An expired unpaid checkout restores one voucher use once. |

## Business rules

- BR-16A: Apply the points floor to net eligible merchandise.
- BR-16B: A confirmed partial refund reverses only affected points.

## API

| ID | Path | Contract |
|---|---|---|
| API-049 | POST /wallets | Verified buyer. Shop and consent → scoped wallet |
| API-050 | POST /receipt-claims/redeem | Buyer. Opaque claim and possession proof → bound sale |
| API-051 | POST /vouchers/validate | Buyer. Code and cart → eligibility, no commitment |

## Report

- RPT-16 Rewards liability: Opening points plus confirmed awards less spend, expiry and reversal gives closing points. (from wallets, point_events, vouchers, redemptions, receipt_claims)

## Data

### ERD-16. Loyalty and offers


**Loyalty and offers · parent references**

```mermaid
erDiagram
  shops ||--o{ wallets : shop_id
  identities ||--o{ wallets : buyer_id
  wallets ||--o{ point_events : wallet_id
  orders ||--o{ point_events : order_id
  shops ||--o{ vouchers : shop_id
  vouchers ||--o{ redemptions : voucher_id
  orders ||--o{ redemptions : order_id
  orders ||--o{ receipt_claims : order_id
  identities |o--o{ receipt_claims : redeemed_by
```


| Table | Principal constraint |
| --- | --- |
| wallets | Unique shop and verified buyer |
| point_events | Append-only. Unique reward event and revision. |
| vouchers | One effective rule per normalized code |
| redemptions | Limit one eligible reservation per buyer rule and order |
| receipt_claims | One successful customer binding |

### DB-58. Wallets


Table wallets · Loyalty and offers · WF-16

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shop_id | UUID | Required | Reference to shops |
| buyer_id | UUID | Required | Reference to identities |
| available | INTEGER | Required | Available |
| held | INTEGER | Required | Held |
| debt | BIGINT | Required | Integer value |


Integrity. Unique shop and verified buyer

Domain rule. Apply the points floor to net eligible merchandise.

| Related operation | Caller and outcome |
| --- | --- |
| POST /wallets | Verified buyer. Shop and consent → scoped wallet |
| POST /receipt-claims/redeem | Buyer. Opaque claim and possession proof → bound sale |
| POST /vouchers/validate | Buyer. Code and cart → eligibility, no commitment |

### DB-59. Point events


Table point_events · Loyalty and offers · WF-16

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| wallet_id | UUID | Required | Reference to wallets |
| order_id | UUID | Required | Reference to orders |
| delta | INTEGER | Required | Delta |
| reason | TEXT | Required | Reason |
| event_key | TEXT | Required | Event key |
| prior_id | UUID | Optional | Reference to point_events |


Integrity. Append-only. Unique reward event and revision.

Domain rule. Apply the points floor to net eligible merchandise.

| Related operation | Caller and outcome |
| --- | --- |
| POST /wallets | Verified buyer. Shop and consent → scoped wallet |
| POST /receipt-claims/redeem | Buyer. Opaque claim and possession proof → bound sale |
| POST /vouchers/validate | Buyer. Code and cart → eligibility, no commitment |

### DB-60. Vouchers


Table vouchers · Loyalty and offers · WF-16

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shop_id | UUID | Required | Reference to shops |
| code_hash | TEXT | Required | Code hash |
| eligibility | JSONB | Required | Versioned and validated structure |
| quota | BIGINT | Required | Integer value |
| discount | NUMERIC(20,4) | Required | Amount in recorded currency |
| valid_range | TSTZRANGE | Required | Valid range |


Integrity. One effective rule per normalized code

Domain rule. Apply the points floor to net eligible merchandise.

| Related operation | Caller and outcome |
| --- | --- |
| POST /wallets | Verified buyer. Shop and consent → scoped wallet |
| POST /receipt-claims/redeem | Buyer. Opaque claim and possession proof → bound sale |
| POST /vouchers/validate | Buyer. Code and cart → eligibility, no commitment |

### DB-61. Redemptions


Table redemptions · Loyalty and offers · WF-16

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| voucher_id | UUID | Required | Reference to vouchers |
| order_id | UUID | Required | Reference to orders |
| buyer_ref | TEXT | Required | Buyer ref |
| expires_at | TIMESTAMPTZ | Required | UTC instant |
| state | TEXT | Required | State |


Integrity. Limit one eligible reservation per buyer rule and order

Domain rule. Apply the points floor to net eligible merchandise.

| Related operation | Caller and outcome |
| --- | --- |
| POST /wallets | Verified buyer. Shop and consent → scoped wallet |
| POST /receipt-claims/redeem | Buyer. Opaque claim and possession proof → bound sale |
| POST /vouchers/validate | Buyer. Code and cart → eligibility, no commitment |

### DB-62. Receipt claims


Table receipt_claims · Loyalty and offers · WF-16

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| token_hash | TEXT | Required | Token hash |
| expires_at | TIMESTAMPTZ | Required | UTC instant |
| redeemed_by | UUID | Optional | Reference to identities |


Integrity. One successful customer binding

Domain rule. Apply the points floor to net eligible merchandise.

| Related operation | Caller and outcome |
| --- | --- |
| POST /wallets | Verified buyer. Shop and consent → scoped wallet |
| POST /receipt-claims/redeem | Buyer. Opaque claim and possession proof → bound sale |
| POST /vouchers/validate | Buyer. Code and cart → eligibility, no commitment |

## Workflow

### WF-16. Loyalty and offers


Apply the points floor to net eligible merchandise.

**Loyalty and offers · normal sequence**

```mermaid
flowchart TB
  N0["Verify buyer"]
  N1["Reserve offer"]
  N2["Fulfill"]
  N3["Award"]
  N4["Reconcile"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. A claimed receipt cannot earn a second award. A confirmed partial refund reverses only affected points.

| Operation | Primary contract |
| --- | --- |
| POST /wallets | Verified buyer. Shop and consent → scoped wallet |
| POST /receipt-claims/redeem | Buyer. Opaque claim and possession proof → bound sale |
| POST /vouchers/validate | Buyer. Code and cart → eligibility, no commitment |

## Screen

### UI-16. Rewards


**UI-16 · Loyalty and offers — Rewards**

| Field | Example |
|---|---|
| Award | Earned 18 |
| Adjustment | Reversed 3 |
| Points | Remaining 15 |
| Workspace | Loyalty and offers |
| **Primary action** | **View activity** |


A claimed receipt cannot earn a second award.

Relevant operations. API-049, API-050, API-051.
