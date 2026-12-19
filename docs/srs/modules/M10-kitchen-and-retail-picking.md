# M10 Kitchen and retail picking (WF-10, UI-10)

Phase 1 · depends on M09

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-057 | The system shall split one order into station-specific kitchen, bar and packing work. | A drink and snack assigned to separate stations yield two linked tickets. |
| FR-058 | The system shall show quantities, buyer-approved options, table and preparation deadline. | The kitchen sees less sugar and T07 without a private address. |
| FR-059 | The system shall claim a station ticket with version control. | Two operators tapping Start produce one responsible operator. |
| FR-060 | The system shall verify retail picks by SKU or barcode. | Scanning size L cannot fulfill a size M order. |
| FR-061 | The system shall hold readiness until every required line and station is complete. | An unfinished packing ticket blocks the ready transition. |
| FR-062 | The system shall record shortages and obtain consent for changed scope. | An absent snack never causes a silent substitution or additional charge. |
| FR-063 | The system shall record promised-time changes and send a revised ETA. | The original promise remains visible in performance reporting. |

## Business rules

- BR-10A: A worker cannot complete an unchecked mandatory line.
- BR-10B: A duplicate claim returns the current operator.

## API

| ID | Path | Contract |
|---|---|---|
| API-026 | GET /stations/{id}/tickets | Station staff. Cursor → assigned worklist |
| API-027 | POST /tickets/{id}/claim | Assigned staff. Version → operator and start time |
| API-028 | POST /tickets/{id}/complete | Operator. Checked lines and options → ticket and aggregate readiness |

## Report

- RPT-10 Kitchen performance: Measure accepted to ready duration using median and p95 by station. (from stations, tickets, ticket_lines)

## Data

### ERD-10. Kitchen and retail picking


**Kitchen and retail picking · parent references**

```mermaid
erDiagram
  outlets ||--o{ stations : outlet_id
  orders ||--o{ tickets : order_id
  stations ||--o{ tickets : station_id
  identities |o--o{ tickets : assigned_to
  tickets ||--o{ ticket_lines : ticket_id
  order_lines ||--o{ ticket_lines : order_line_id
```


| Table | Principal constraint |
| --- | --- |
| stations | Unique outlet and station |
| tickets | Unique order, station and revision |
| ticket_lines | Prevent checking above assigned amount |

### DB-35. Stations


Table stations · Kitchen and retail picking · WF-10

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| code | TEXT | Required | Code |
| kind | TEXT | Required | Kind |
| routing_rules | JSONB | Required | Versioned and validated structure |
| active | BOOLEAN | Required | Active |


Integrity. Unique outlet and station

Domain rule. A worker cannot complete an unchecked mandatory line.

| Related operation | Caller and outcome |
| --- | --- |
| GET /stations/{id}/tickets | Station staff. Cursor → assigned worklist |
| POST /tickets/{id}/claim | Assigned staff. Version → operator and start time |
| POST /tickets/{id}/complete | Operator. Checked lines and options → ticket and aggregate readiness |

### DB-36. Tickets


Table tickets · Kitchen and retail picking · WF-10

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| station_id | UUID | Required | Reference to stations |
| revision | BIGINT | Required | Integer value |
| assigned_to | UUID | Optional | Reference to identities |
| state | TEXT | Required | State |
| due_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Unique order, station and revision

Domain rule. A worker cannot complete an unchecked mandatory line.

| Related operation | Caller and outcome |
| --- | --- |
| GET /stations/{id}/tickets | Station staff. Cursor → assigned worklist |
| POST /tickets/{id}/claim | Assigned staff. Version → operator and start time |
| POST /tickets/{id}/complete | Operator. Checked lines and options → ticket and aggregate readiness |

### DB-37. Ticket lines


Table ticket_lines · Kitchen and retail picking · WF-10

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| ticket_id | UUID | Required | Reference to tickets |
| order_line_id | UUID | Required | Reference to order_lines |
| assigned_qty | NUMERIC(20,6) | Required | Base quantity or multiplier |
| checked_qty | NUMERIC(20,6) | Required | Base quantity or multiplier |
| instructions | JSONB | Required | Versioned and validated structure |


Integrity. Prevent checking above assigned amount

Domain rule. A worker cannot complete an unchecked mandatory line.

| Related operation | Caller and outcome |
| --- | --- |
| GET /stations/{id}/tickets | Station staff. Cursor → assigned worklist |
| POST /tickets/{id}/claim | Assigned staff. Version → operator and start time |
| POST /tickets/{id}/complete | Operator. Checked lines and options → ticket and aggregate readiness |

## Workflow

### WF-10. Kitchen and retail picking


A worker cannot complete an unchecked mandatory line.

**Kitchen and retail picking · normal sequence**

```mermaid
flowchart TB
  N0["Route"]
  N1["Claim"]
  N2["Check items"]
  N3["Complete"]
  N4["Aggregate"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. One incomplete ticket blocks readiness. A duplicate claim returns the current operator.

| Operation | Primary contract |
| --- | --- |
| GET /stations/{id}/tickets | Station staff. Cursor → assigned worklist |
| POST /tickets/{id}/claim | Assigned staff. Version → operator and start time |
| POST /tickets/{id}/complete | Operator. Checked lines and options → ticket and aggregate readiness |

## Screen

### UI-10. Station queue


**UI-10 · Kitchen and retail picking — Station queue**

| Field | Example |
|---|---|
| Station | Bar |
| Item | C1 x 2 |
| Option | Less sugar |
| Workspace | Kitchen and retail picking |
| **Primary action** | **Claim ticket** |


One incomplete ticket blocks readiness.

Relevant operations. API-026, API-027, API-028.
