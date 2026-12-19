# M08 Company purchasing (WF-08, UI-08)

Phase 2 · depends on M07

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-049 | The system shall maintain verified company accounts and restricted price lists. | A consumer cannot read a company rate through a copied URL. |
| FR-050 | The system shall enforce case minimums and base-unit conversion. | Ten cases of six require 60 units and fail with 59 available. |
| FR-051 | The system shall validate purchase references and company approval ceilings. | A USD 120 request above a USD 100 personal limit needs a different authorized approver. |
| FR-052 | The system shall serialize available trade credit with checkout. | USD 80 open plus USD 120 meets a USD 200 limit. A simultaneous additional dollar fails. |
| FR-131 | The system shall create a receivable when approved business goods are fulfilled. | A USD 120 commitment converts to USD 120 outstanding without double counting. |
| FR-132 | The system shall allocate partial company receipts and generate statements by period. | USD 80 opening plus 120 billed less 70 paid closes at USD 130. |

## Business rules

- BR-08A: Lock credit exposure and stock in the same commitment.
- BR-08B: Ten cases of six require sixty available units.

## API

| ID | Path | Contract |
|---|---|---|
| API-055 | POST /business/accounts | Owner. Company evidence, credit terms and currency → reviewed account |
| API-056 | POST /business/purchase-orders | Company requester. PO number, quote and requested terms → pending or approved |
| API-057 | POST /business/purchase-orders/{id}/approve | Independent approver. Revision hash → approved scope awaiting checkout |
| API-058 | POST /receivables/{id}/allocations | Finance. Confirmed receipt reference and amount → remaining receivable |
| API-059 | GET /business/accounts/{id}/statement | Authorized company member. Period, currency → controlled statement |

## Report

- RPT-08 Receivable aging: Group remaining invoice balances by currency and due-date bucket. Credits are separate adjustments. (from business_accounts, company_members, contract_prices, purchase_orders, receivables, allocations, statements)

## Data

### ERD-08. Company purchasing


**Company purchasing · parent references**

```mermaid
erDiagram
  shops ||--o{ business_accounts : shop_id
  business_accounts ||--o{ company_members : account_id
  identities ||--o{ company_members : identity_id
  business_accounts ||--o{ contract_prices : account_id
  skus ||--o{ contract_prices : sku_id
  business_accounts ||--o{ purchase_orders : account_id
  identities ||--o{ purchase_orders : requester
  identities |o--o{ purchase_orders : approver
  orders |o--o{ purchase_orders : order_id
  business_accounts ||--o{ receivables : account_id
  orders ||--o{ receivables : order_id
  payments ||--o{ allocations : payment_id
  receivables ||--o{ allocations : receivable_id
  business_accounts ||--o{ statements : account_id
```


| Table | Principal constraint |
| --- | --- |
| business_accounts | Lock account before reserving available credit |
| company_members | Active approval authority by account and identity |
| contract_prices | Prevent overlap for the same tier and threshold |
| purchase_orders | Unique company reference and approved revision |
| receivables | Unique invoice per credit order |
| allocations | One verified receipt may reduce multiple company invoices within its confirmed amount |
| statements | Unique account, period, currency and version |

### DB-24. Business accounts


Table business_accounts · Company purchasing · WF-08

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shop_id | UUID | Required | Reference to shops |
| company | TEXT | Required | Company |
| tier | TEXT | Required | Tier |
| credit_limit | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |
| terms_days | BIGINT | Required | Integer value |
| state | TEXT | Required | State |


Integrity. Lock account before reserving available credit

Domain rule. Lock credit exposure and stock in the same commitment.

| Related operation | Caller and outcome |
| --- | --- |
| POST /business/accounts | Owner. Company evidence, credit terms and currency → reviewed account |
| POST /business/purchase-orders | Company requester. PO number, quote and requested terms → pending or approved |
| POST /business/purchase-orders/{id}/approve | Independent approver. Revision hash → approved scope awaiting checkout |

### DB-25. Company members


Table company_members · Company purchasing · WF-08

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| account_id | UUID | Required | Reference to business_accounts |
| identity_id | UUID | Required | Reference to identities |
| duty | TEXT | Required | Duty |
| spend_limit | NUMERIC(20,4) | Required | Amount in recorded currency |
| expires_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. Active approval authority by account and identity

Domain rule. Lock credit exposure and stock in the same commitment.

| Related operation | Caller and outcome |
| --- | --- |
| POST /business/accounts | Owner. Company evidence, credit terms and currency → reviewed account |
| POST /business/purchase-orders | Company requester. PO number, quote and requested terms → pending or approved |
| POST /business/purchase-orders/{id}/approve | Independent approver. Revision hash → approved scope awaiting checkout |

### DB-26. Contract prices


Table contract_prices · Company purchasing · WF-08

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| account_id | UUID | Required | Reference to business_accounts |
| sku_id | UUID | Required | Reference to skus |
| case_size | BIGINT | Required | Integer value |
| min_cases | BIGINT | Required | Integer value |
| price | NUMERIC(20,4) | Required | Amount in recorded currency |
| effective_range | TSTZRANGE | Required | Effective range |


Integrity. Prevent overlap for the same tier and threshold

Domain rule. Lock credit exposure and stock in the same commitment.

| Related operation | Caller and outcome |
| --- | --- |
| POST /business/accounts | Owner. Company evidence, credit terms and currency → reviewed account |
| POST /business/purchase-orders | Company requester. PO number, quote and requested terms → pending or approved |
| POST /business/purchase-orders/{id}/approve | Independent approver. Revision hash → approved scope awaiting checkout |

### DB-27. Purchase orders


Table purchase_orders · Company purchasing · WF-08

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| account_id | UUID | Required | Reference to business_accounts |
| po_no | TEXT | Required | Po no |
| requester | UUID | Required | Reference to identities |
| approver | UUID | Optional | Reference to identities |
| version_hash | TEXT | Required | Version hash |
| order_id | UUID | Optional | Reference to orders |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |


Integrity. Unique company reference and approved revision

Domain rule. Lock credit exposure and stock in the same commitment.

| Related operation | Caller and outcome |
| --- | --- |
| POST /business/accounts | Owner. Company evidence, credit terms and currency → reviewed account |
| POST /business/purchase-orders | Company requester. PO number, quote and requested terms → pending or approved |
| POST /business/purchase-orders/{id}/approve | Independent approver. Revision hash → approved scope awaiting checkout |

### DB-28. Receivables


Table receivables · Company purchasing · WF-08

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| account_id | UUID | Required | Reference to business_accounts |
| order_id | UUID | Required | Reference to orders |
| original | NUMERIC(20,4) | Required | Amount in recorded currency |
| outstanding | NUMERIC(20,4) | Required | Amount in recorded currency |
| due_on | DATE | Required | Due on |
| currency | CHAR(3) | Required | ISO currency code |


Integrity. Unique invoice per credit order

Domain rule. Lock credit exposure and stock in the same commitment.

| Related operation | Caller and outcome |
| --- | --- |
| POST /business/accounts | Owner. Company evidence, credit terms and currency → reviewed account |
| POST /business/purchase-orders | Company requester. PO number, quote and requested terms → pending or approved |
| POST /business/purchase-orders/{id}/approve | Independent approver. Revision hash → approved scope awaiting checkout |

### DB-29. Allocations


Table allocations · Company purchasing · WF-08

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| payment_id | UUID | Required | Reference to payments |
| receivable_id | UUID | Required | Reference to receivables |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| event_key | TEXT | Required | Event key |


Integrity. One verified receipt may reduce multiple company invoices within its confirmed amount

Domain rule. Lock credit exposure and stock in the same commitment.

| Related operation | Caller and outcome |
| --- | --- |
| POST /business/accounts | Owner. Company evidence, credit terms and currency → reviewed account |
| POST /business/purchase-orders | Company requester. PO number, quote and requested terms → pending or approved |
| POST /business/purchase-orders/{id}/approve | Independent approver. Revision hash → approved scope awaiting checkout |

### DB-30. Statements


Table statements · Company purchasing · WF-08

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| account_id | UUID | Required | Reference to business_accounts |
| period | DATERANGE | Required | Period |
| currency | CHAR(3) | Required | ISO currency code |
| opening | NUMERIC(20,4) | Required | Amount in recorded currency |
| billed | NUMERIC(20,4) | Required | Amount in recorded currency |
| paid | NUMERIC(20,4) | Required | Amount in recorded currency |
| credits | NUMERIC(20,4) | Required | Amount in recorded currency |
| closing | NUMERIC(20,4) | Required | Amount in recorded currency |


Integrity. Unique account, period, currency and version

Domain rule. Lock credit exposure and stock in the same commitment.

| Related operation | Caller and outcome |
| --- | --- |
| POST /business/accounts | Owner. Company evidence, credit terms and currency → reviewed account |
| POST /business/purchase-orders | Company requester. PO number, quote and requested terms → pending or approved |
| POST /business/purchase-orders/{id}/approve | Independent approver. Revision hash → approved scope awaiting checkout |

## Workflow

### WF-08. Company purchasing


Lock credit exposure and stock in the same commitment.

**Company purchasing · normal sequence**

```mermaid
flowchart TB
  N0["Verify membership"]
  N1["Approve PO"]
  N2["Reserve exposure"]
  N3["Invoice"]
  N4["Allocate"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Do not reveal company pricing to consumer accounts. Ten cases of six require sixty available units.

| Operation | Primary contract |
| --- | --- |
| POST /business/accounts | Owner. Company evidence, credit terms and currency → reviewed account |
| POST /business/purchase-orders | Company requester. PO number, quote and requested terms → pending or approved |
| POST /business/purchase-orders/{id}/approve | Independent approver. Revision hash → approved scope awaiting checkout |
| POST /receivables/{id}/allocations | Finance. Confirmed receipt reference and amount → remaining receivable |
| GET /business/accounts/{id}/statement | Authorized company member. Period, currency → controlled statement |

## Screen

### UI-08. Review purchase


**UI-08 · Company purchasing — Review purchase**

| Field | Example |
|---|---|
| Reference | PO17 |
| Quantity | 10 cases |
| Total | USD 120 |
| Workspace | Company purchasing |
| **Primary action** | **Submit for review** |


Do not reveal company pricing to consumer accounts.

Relevant operations. API-055, API-056, API-057, API-058, API-059.
