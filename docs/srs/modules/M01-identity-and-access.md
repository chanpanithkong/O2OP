# M01 Identity and access (WF-01, UI-01)

Phase 1 · depends on —

## Functional requirements and acceptance

| ID | Behaviour | Acceptance criterion |
|---|---|---|
| FR-001 | The system shall verify Cambodian phone possession using a purpose-bound OTP. | Two retries for one verified number resolve to one identity. |
| FR-002 | The system shall limit OTP requests and consume codes once. | Request four within 60 seconds. The fourth returns 429. A code at 180 seconds fails. |
| FR-003 | The system shall validate Telegram Mini App launch data on the server. | A modified payload or a launch older than 300 seconds creates no session. |
| FR-004 | The system shall require proof of both identities before linking channels. | A matching username alone never links accounts. |
| FR-005 | The system shall revoke device sessions and refresh families when access ends. | The first protected request after removal fails. |

## Business rules

- BR-01A: One verified subject may hold several grants. Revoke only the designated session family.
- BR-01B: An expired code must never be consumed.

## API

| ID | Path | Contract |
|---|---|---|
| API-001 | POST /auth/otp | Public. Phone and purpose → 202 challenge_id, expires_at |
| API-002 | POST /auth/verify | Public. Challenge and code → session or 401 |
| API-003 | POST /auth/telegram | Mini App. Original initData → validated subject and session |
| API-004 | POST /auth/link | Verified subject. Proof of second channel → one linked identity |
| API-005 | POST /sessions/{id}/revoke | Owner of session or authorized administrator → revoked |
| API-062 | POST /grants | Owner. Subject, role, outlet and term → bounded assignment |
| API-063 | POST /grants/{id}/revoke | Owner. Revocation reason → immediate policy refresh |

## Report

- RPT-01 Authentication health: Count challenges and successful consumption separately by channel and outcome. (from identities, challenges, sessions, grants)

## Data

### ERD-01. Identity and access


**Identity and access · parent references**

```mermaid
erDiagram
  identities ||--o{ sessions : identity_id
  identities ||--o{ grants : identity_id
  shops ||--o{ grants : shop_id
  outlets |o--o{ grants : outlet_id
```


| Table | Principal constraint |
| --- | --- |
| identities | Unique verified provider subject. One identity may have many shop grants. |
| challenges | One successful consumption by atomic conditional update |
| sessions | One identity to many sessions. Rotate refresh family. |
| grants | Index active merchant, subject and duty interval |

### DB-01. Identities


Table identities · Identity and access · WF-01

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| subject_hash | TEXT | Required | Subject hash |
| provider | TEXT | Required | Provider |
| phone_cipher | TEXT | Optional | Phone cipher |
| language | TEXT | Required | Language |
| active | BOOLEAN | Required | Active |


Integrity. Unique verified provider subject. One identity may have many shop grants.

Domain rule. One verified subject may hold several grants. Revoke only the designated session family.

| Related operation | Caller and outcome |
| --- | --- |
| POST /auth/otp | Public. Phone and purpose → 202 challenge_id, expires_at |
| POST /auth/verify | Public. Challenge and code → session or 401 |
| POST /auth/telegram | Mini App. Original initData → validated subject and session |

### DB-02. Challenges


Table challenges · Identity and access · WF-01

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| destination_hash | TEXT | Required | Destination hash |
| verifier_hash | TEXT | Required | Verifier hash |
| purpose | TEXT | Required | Purpose |
| expires_at | TIMESTAMPTZ | Required | UTC instant |
| tries | BIGINT | Required | Integer value |
| used_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. One successful consumption by atomic conditional update

Domain rule. One verified subject may hold several grants. Revoke only the designated session family.

| Related operation | Caller and outcome |
| --- | --- |
| POST /auth/otp | Public. Phone and purpose → 202 challenge_id, expires_at |
| POST /auth/verify | Public. Challenge and code → session or 401 |
| POST /auth/telegram | Mini App. Original initData → validated subject and session |

### DB-03. Sessions


Table sessions · Identity and access · WF-01

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| identity_id | UUID | Required | Reference to identities |
| device_hash | TEXT | Required | Device hash |
| family | TEXT | Required | Family |
| expires_at | TIMESTAMPTZ | Required | UTC instant |
| revoked_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. One identity to many sessions. Rotate refresh family.

Domain rule. One verified subject may hold several grants. Revoke only the designated session family.

| Related operation | Caller and outcome |
| --- | --- |
| POST /auth/otp | Public. Phone and purpose → 202 challenge_id, expires_at |
| POST /auth/verify | Public. Challenge and code → session or 401 |
| POST /auth/telegram | Mini App. Original initData → validated subject and session |

### DB-04. Grants


Table grants · Identity and access · WF-01

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| identity_id | UUID | Required | Reference to identities |
| shop_id | UUID | Required | Reference to shops |
| outlet_id | UUID | Optional | Reference to outlets |
| role | TEXT | Required | Role |
| start_at | TIMESTAMPTZ | Required | UTC instant |
| end_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. Index active merchant, subject and duty interval

Domain rule. One verified subject may hold several grants. Revoke only the designated session family.

| Related operation | Caller and outcome |
| --- | --- |
| POST /auth/otp | Public. Phone and purpose → 202 challenge_id, expires_at |
| POST /auth/verify | Public. Challenge and code → session or 401 |
| POST /auth/telegram | Mini App. Original initData → validated subject and session |

## Workflow

### WF-01. Identity and access


One verified subject may hold several grants. Revoke only the designated session family.

**Identity and access · normal sequence**

```mermaid
flowchart TB
  N0["Challenge"]
  N1["Verify"]
  N2["Session"]
  N3["Duty check"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
```


Recovery and exceptions. A forwarded login or stale code grants no access. An expired code must never be consumed.

| Operation | Primary contract |
| --- | --- |
| POST /auth/otp | Public. Phone and purpose → 202 challenge_id, expires_at |
| POST /auth/verify | Public. Challenge and code → session or 401 |
| POST /auth/telegram | Mini App. Original initData → validated subject and session |
| POST /auth/link | Verified subject. Proof of second channel → one linked identity |
| POST /sessions/{id}/revoke | Owner of session or authorized administrator → revoked |
| POST /grants | Owner. Subject, role, outlet and term → bounded assignment |
| POST /grants/{id}/revoke | Owner. Revocation reason → immediate policy refresh |

## Screen

### UI-01. Sign in


**UI-01 · Identity and access — Sign in**

| Field | Example |
|---|---|
| Method | Phone or Telegram |
| Action | Verify |
| Session | Pending |
| Workspace | Identity and access |
| **Primary action** | **Verify identity** |


A forwarded login or stale code grants no access.

Relevant operations. API-001, API-002, API-003, API-004, API-005, API-062, API-063.
