# KampuShop O2O | Software Requirements Specification

**ICT BMC · Enterprise Software Engineering Division · Cambodia**  
ICTBMC-KSO-SRS-2026-001 · Version 1.0 · 17 December 2026 · Draft for stakeholder review

## Table of Contents

- [1. Introduction](#1-introduction)
  - [1.1 Purpose and scope](#11-purpose-and-scope)
  - [1.2 Definitions, acronyms and local terms](#12-definitions-acronyms-and-local-terms)
  - [1.3 Target audience](#13-target-audience)
- [2. Overall system description](#2-overall-system-description)
  - [2.1 Product perspective and system architecture overview](#21-product-perspective-and-system-architecture-overview)
  - [2.2 User roles and permissions](#22-user-roles-and-permissions)
  - [2.3 Operating environment, assumptions and constraints](#23-operating-environment-assumptions-and-constraints)
- [3. Functional requirements](#3-functional-requirements)
  - [3.1 Authentication and merchant onboarding](#31-authentication-and-merchant-onboarding)
  - [3.2 Product catalog, variants and QR code generator](#32-product-catalog-variants-and-qr-code-generator)
  - [3.3 Customer storefront, cart and checkout flow](#33-customer-storefront-cart-and-checkout-flow)
  - [3.4 Order management system and kitchen or packing display](#34-order-management-system-and-kitchen-or-packing-display)
  - [3.5 In-store POS and real-time inventory synchronization](#35-in-store-pos-and-real-time-inventory-synchronization)
  - [3.6 Payment processing, KHQR webhooks, COD and settlement](#36-payment-processing-khqr-webhooks-cod-and-settlement)
  - [3.7 Customer loyalty, vouchers and Telegram bot integration](#37-customer-loyalty-vouchers-and-telegram-bot-integration)
  - [3.8 Reporting, analytics and tax or sales export](#38-reporting-analytics-and-tax-or-sales-export)
- [4. External interface requirements](#4-external-interface-requirements)
  - [4.1 Payment gateway API — Bakong KHQR and ABA PayWay](#41-payment-gateway-api--bakong-khqr-and-aba-payway)
  - [4.2 Messaging API — Telegram Bot API and Mini App SDK](#42-messaging-api--telegram-bot-api-and-mini-app-sdk)
  - [4.3 Maps and geolocation API](#43-maps-and-geolocation-api)
- [5. Non-functional requirements](#5-non-functional-requirements)
  - [5.1 Performance and concurrency](#51-performance-and-concurrency)
  - [5.2 Security, data privacy and payment integrity](#52-security-data-privacy-and-payment-integrity)
  - [5.3 Reliability, offline resilience and disaster recovery](#53-reliability-offline-resilience-and-disaster-recovery)
  - [5.4 Localization and UX accessibility](#54-localization-and-ux-accessibility)
- [6. Database schema and API endpoint summary](#6-database-schema-and-api-endpoint-summary)
  - [6.1 Core entities and relationships](#61-core-entities-and-relationships)
  - [6.2 REST API endpoint summary and contracts](#62-rest-api-endpoint-summary-and-contracts)
  - [6.3 Transaction examples and failure responses](#63-transaction-examples-and-failure-responses)
- [Implementation and verification appendices](#implementation-and-verification-appendices)
  - [Appendix A. Deployment and configuration](#appendix-a-deployment-and-configuration)
  - [Appendix B. Requirements traceability](#appendix-b-requirements-traceability)
  - [Appendix C. Physical data dictionary and relationships](#appendix-c-physical-data-dictionary-and-relationships)
  - [Appendix D. Workflow and exception register](#appendix-d-workflow-and-exception-register)
  - [Appendix E. Screen and interaction specifications](#appendix-e-screen-and-interaction-specifications)
  - [Appendix F. Accounting and shift reconciliation](#appendix-f-accounting-and-shift-reconciliation)
  - [Appendix G. Numbering and business rules](#appendix-g-numbering-and-business-rules)
  - [Appendix H. Lifecycle and transition guards](#appendix-h-lifecycle-and-transition-guards)
  - [Appendix I. Synthetic acceptance dataset and test register](#appendix-i-synthetic-acceptance-dataset-and-test-register)
  - [Appendix J. Integration and environment readiness](#appendix-j-integration-and-environment-readiness)
  - [Appendix K. Receipt, alert and reporting requirements](#appendix-k-receipt-alert-and-reporting-requirements)
  - [Appendix L. Migration and operational recovery](#appendix-l-migration-and-operational-recovery)
  - [Appendix M. Decisions and assumptions awaiting approval](#appendix-m-decisions-and-assumptions-awaiting-approval)
  - [Appendix N. Release plan and verification gates](#appendix-n-release-plan-and-verification-gates)
  - [Appendix O. Reference documents and integration evidence](#appendix-o-reference-documents-and-integration-evidence)

## 1. Introduction

A merchant can turn a photographed menu into a store that customers reach from the street, a browser or Telegram. The design keeps one stock ledger and one payment history across those channels. An operator should be able to trace a purchase from the printed table code through the bank statement without asking a buyer for a screenshot.

| Review path | Decision | Evidence |
| --- | --- | --- |
| Product | Confirm storefront model and verticals | Sections 1 and 2 |
| Engineering | Approve services, transaction boundaries and data model | Sections 2, 4 and 6 |
| Merchant operations | Agree exception authority and shift procedure | Section 3 and Appendices D to H |
| Acceptance team | Execute per-requirement tests and workload targets | Section 5 and Appendices I and N |
| Sponsor | Approve unresolved assumptions before release | Appendix M |


### 1.1 Purpose and scope


KampuShop O2O gives each merchant a branded online store, Telegram entry point and connected point of sale. A buyer can order remotely and collect in person, or start at a physical shop and continue online through receipts, rewards and repeat purchases. All channels draw from the same stock and order records.

| Decision | Proposed baseline |
|---|---|
| Product | White-label storefront SaaS. A shop has its own link and one or more outlets. One order belongs to exactly one outlet, currency and merchant. Each merchant receives its own funds. |
| Consumer sales | Guest browsing, verified customer accounts, table service, pickup, delivery, returns by approval and merchant-specific rewards |
| Business sales | Company memberships, contracted prices, case sizes, minimum orders, purchase approvals, trade credit, invoices and statements |
| Verticals | Restaurants and cafés with options and kitchen tickets, mini-marts with barcodes, apparel with size and colour, and pharmacy shops limited to reviewed unrestricted goods |
| Geography | Launch in Phnom Penh, Siem Reap and Banteay Meanchey. Permit nationwide registration and enable delivery only in published outlet zones. |
| Boundaries | No shared marketplace, split seller payout, consumer lending, prescription sales, clinical advice, autonomous tax filing or platform subscription billing in this baseline |
| Delivery | Khmer-first interface, English option, bilingual receipts, KHR and USD. Hosted multi-tenant service with an optional dedicated installation. |


This SRS follows the organization and requirements-quality principles of IEEE 830 and ISO/IEC/IEEE 29148:2018. It specifies observable behavior and evidence for acceptance. It makes no claim of certification. The word “shall” is mandatory for the enabled scope. Values marked as pilot assumptions require the approvals in Appendix M.

### 1.2 Definitions, acronyms and local terms


| Term | Meaning |
|---|---|
| O2O | Online-to-offline fulfillment and offline-to-online customer engagement |
| B2B / B2C | Business purchasing on approved terms / consumer purchasing |
| SaaS | Software operated as a service for isolated merchants |
| Tenant / shop / outlet | Contracting merchant / branded storefront / physical selling or fulfillment location |
| KHQR | Cambodian payment QR format. This design uses a dynamic, fixed-amount reference with limited validity. |
| Bakong / ABA PayWay | Payment ecosystem and proposed acquiring gateway respectively. Their integration requirements differ. |
| COD | Cash on delivery, collected by a rider and subsequently remitted |
| POS | Point of sale at a cashier station |
| OMS / KDS | Order management system / kitchen or packing display system |
| Mini App | Web experience launched within Telegram using server-validated launch data |
| SKU | Stock-keeping unit for a concrete sellable variant or tracked component |
| Khan / Sangkat | District and commune-level designations used in urban delivery pricing |
| ATP | Available to promise after active reservations, blocked quantities and safety buffer |
| OTP / MFA | One-time passcode / multifactor authentication |
| PO | Company purchase order with a unique buyer reference |
| Idempotency | Returning the original authorized outcome when an identical operation is retried |
| Inbox / outbox | Durable incoming provider evidence / delivery tasks recorded with business changes |
| RPO / RTO | Maximum tolerated data loss interval / service restoration target |
| p95 / p99 | 95th and 99th percentiles of observations in a specified test run |


### 1.3 Target audience


Product owners approve scope and commercial terms. Merchant owners validate catalog, pricing and authority. Cashiers, kitchen teams and dispatchers exercise daily workflows. Finance verifies payment, tax and settlement evidence. Engineering owns API compatibility and data integrity. QA retains reproducible tests. Security, privacy and local advisers review data handling, products, retention and contracts before activation.

## 2. Overall system description

A browser order and a physical sale can compete for the same stock. A phone can lose its connection immediately after committing an order. A provider may confirm a payment after the checkout timer expires. The design separates each durable decision from what the client last displayed.

| Decision | Source of truth | Recovery path |
| --- | --- | --- |
| Can I buy this item? | Locked outlet and SKU balance | Refresh quantity and offer alternatives |
| Was the order placed? | Checkout operation record | Look up the original key |
| Did money arrive? | Verified transfer and allocation | Inquire with provider and reconcile |
| May staff prepare it? | Order state and tender gate | Review held or disputed transactions |
| Who holds the cash? | Drawer movements and rider ledger | Reconcile physical handoffs |


### 2.1 Product perspective and system architecture overview


Use Flutter for the Android buyer and rider applications, Next.js and TypeScript for the browser storefront, staff console and Telegram Mini App, and NestJS for the modular backend. PostgreSQL with row-level security owns transactions and history. Redis accelerates public reads and event delivery. Private S3-compatible storage holds original catalog material, receipts and exports. A separate worker handles OCR, status inquiries, notifications, expiry and reconciliation. Neither cached quantities nor a client screen is authoritative.

**Text-based data flow diagram**

```text
F01  Phone or Telegram → identity → merchant review → shop and outlet
F02  Menu photos → private storage → OCR draft → owner review → catalog
F03  Link or table QR → web / Flutter / Mini App → verified shop context
F04  Buyer or cashier → cart → pricing and delivery quote → checkout
F05  Checkout → PostgreSQL transaction → stock, voucher and credit holds
F06  Commit → order, payment attempt and durable outbox → QR gateway
F07  Signed callback → verified inbox → transaction inquiry → allocation
F08  Verified or approved deferred order → OMS → kitchen / packing
F09  OMS → pickup, table handoff or courier → proof and COD record
F10  Stock changes → versioned event stream → storefront and POS
F11  Order events → Telegram group, buyer status and digital receipt
F12  Paid + fulfilled → reward ledger → customer repeat visit
F13  Cash, rider funds, QR and refunds → shift close → bank matching
```

F05 and the local portion of F06 are one database transaction. External providers run after commit. Each consumer deduplicates the source event before applying a side effect. A merchant receives a unique storefront address such as https://shop.example/s/chan-cafe and a Telegram launch parameter resolving to the same shop. These are illustrative references.

### 2.2 User roles and permissions


| Actor | Authorized activity | Enforced boundary |
|---|---|---|
| Super Admin | Review merchants, suspend service, inspect platform health, request temporary support access | No routine private order browsing or merchant payout authority |
| Merchant Owner | Manage own outlets, prices, vouchers, staff, station routing and business terms | No other tenant and no self-approval of controlled adjustments |
| Cashier / Staff | Sell, accept, prepare, pack, dispatch or release by assigned duty | An assigned station operator has no drawer authority without cashier duty |
| Delivery Rider | View current assigned contacts, navigate, record proof and COD | No unrelated customer addresses, price edits or refund approval |
| End Customer | Browse, order, pay, receive notices and access owned history | No other buyer's receipts or private price tiers |
| Business Buyer | Request or approve company orders within grants and download permitted statements | Cannot raise own credit limit or approve a restricted self-initiated purchase |
| Finance Officer | Reconcile assigned outlets, investigate payments, process approved credits and exports | Cannot edit original transfer evidence |
| Worker / provider | Execute only a registered event, adapter or job within its assigned context | No interactive sign-in, human approvals or arbitrary merchant selection |


Evaluate principal, active session, merchant membership, outlet duty, object ownership, allowed transition, amount ceiling and separation of duties in that order. Reject on the first failed condition. Support access needs purpose, reviewed fields, merchant approval and expiry. Log denied access without leaking another tenant's private fields.

### 2.3 Operating environment, assumptions and constraints


The reference buyer device has 2 GB RAM and a 360 × 640 viewport. Test Android, a mobile browser and the Telegram WebView on intermittent 4G/5G. Constrained tests use 1 Mbps downstream, 256 kbps upstream, 300 ms round-trip delay and 2% packet loss. The reference outlet has a browser workstation or managed tablet, optional barcode reader, 80 mm receipt printer and a kitchen display.

Cache only public catalog revisions and minimal non-sensitive basket drafts. Show the last refresh and offline status. Disable final checkout, shared-stock sales, points spending and release while offline. Preserve a pending command reference after a lost response. Recover it before requesting new commitment. Protect pending rider proofs until upload. Clear private local data on logout or reassignment. Emergency paper sales require separate approval and reconciliation of affected stock before reopening.

Use UTC timestamps and Asia/Phnom_Penh local dates. Business days include the opening midnight and exclude the next. Each order uses one currency. An outlet must have valid credentials, active fulfillment rules and an approved merchant account before accepting the corresponding tender.

## 3. Functional requirements

The acceptance criteria cover observable behavior across shop operations. Exercise the same purchase through all applicable entry channels and compare price, reserved quantity and settlement references.

| Path | Entry | Completion condition |
| --- | --- | --- |
| Online to counter | Web or mobile storefront | Verified pickup with one inventory issue |
| Counter to online | Receipt claim or in-store code | One wallet binding and private receipt |
| Table ordering | T07 QR | Correct kitchen station, payment and table |
| Local delivery | Pin and zone quote | Proof and cleared tender or assigned COD balance |
| Commercial sale | Authorized PO | Invoice and reconciled company exposure |


Each criterion is an executable acceptance condition for its row. AC and AT identifiers inherit the same three-digit suffix as the FR. For example, AC-001 and AT-001 verify FR-001. Test with the fixtures in Appendix I and capture the initial state, actor, input, response, durable effects and relevant device view.

### 3.1 Authentication and merchant onboarding


| ID | Mandatory behavior | Acceptance criterion |
|---|---|---|
| FR-001 | The system shall verify Cambodian phone possession using a purpose-bound OTP. | Two retries for one verified number resolve to one identity. |
| FR-002 | The system shall limit OTP requests and consume codes once. | Request four within 60 seconds. The fourth returns 429. A code at 180 seconds fails. |
| FR-003 | The system shall validate Telegram Mini App launch data on the server. | A modified payload or a launch older than 300 seconds creates no session. |
| FR-004 | The system shall require proof of both identities before linking channels. | A matching username alone never links accounts. |
| FR-005 | The system shall revoke device sessions and refresh families when access ends. | The first protected request after removal fails. |
| FR-006 | The system shall save resumable owner applications with legal and display names. | After interruption the applicant sees the original draft and completed fields. |
| FR-007 | The system shall record the reviewer, outcome, time and reason of business screening. | Rejected applications cannot publish and previous decisions survive resubmission. |
| FR-008 | The system shall allocate a unique branded shop slug and Telegram reference. | Concurrent claims for one slug produce only one owner. |
| FR-009 | The system shall configure branch hours, supported fulfillment modes and service cutoffs. | Disabling SR01 delivery leaves PP01 pickup available. |
| FR-010 | The system shall bind cashier, kitchen and rider duties to authorized outlets and periods. | An expired PP01 cashier cannot read SR01 receipts. |
| FR-011 | The system shall take smartphone menu or product photos into private storage. | A two-page upload resumes after the second image fails without duplicating the first. |
| FR-012 | The system shall extract editable candidates with low-confidence flags and manual fallback. | An unreadable price blocks that row and manual correction enables review. |
| FR-013 | The system shall require owner approval before publishing imported rows. | Replaying approval creates no duplicate products. |
| FR-014 | The system shall gate store activation on merchant approval, outlet, valid items and tender configuration. | Missing receiving details keep KHQR disabled while approved cash modes remain available. |
| FR-015 | The system shall support outlet pause and controlled reopening. | A paused shop rejects new orders and preserves the five accepted tickets. |
| FR-016 | The system shall require independent approval for settlement destination changes. | The requesting owner cannot activate a new receiver using their own second role. |


### 3.2 Product catalog, variants and QR code generator


| ID | Mandatory behavior | Acceptance criterion |
|---|---|---|
| FR-017 | The system shall maintain Khmer and English item names, categories, photos and descriptions. | Changing language retains SKU, cart and outlet. |
| FR-018 | The system shall assign unique merchant SKU codes and active barcodes. | A duplicate barcode for two active variants fails. |
| FR-019 | The system shall track sizes, colours and sale units separately. | Black M can sell out while black L stays visible. |
| FR-020 | The system shall configure required and optional modifier groups. | A drink requiring one size rejects both zero and two sizes. |
| FR-021 | The system shall map each recipe or pack to versioned stock components. | Two six-unit packs demand twelve base units. |
| FR-022 | The system shall maintain effective outlet prices with currency and revision. | Overlapping active rates for the same outlet, SKU, currency and tier fail. |
| FR-023 | The system shall retain the purchased product and price snapshot. | Retiring an item leaves its historical receipt unchanged. |
| FR-024 | The system shall restrict unapproved pharmacy merchandise from browsing and checkout. | A direct request for a restricted SKU cannot add it to a cart. |
| FR-025 | The system shall generate unique revocable shop QR codes for printing. | Two outlets scan to their own storefronts with the correct branding. |
| FR-026 | The system shall generate table QR codes bound to one outlet and table. | T07 at PP01 resolves to PP01 even when SR01 also has T07. |
| FR-027 | The system shall show the resolved shop, branch and table before confirmation. | A substituted table identifier is rejected at checkout. |
| FR-028 | The system shall rotate or revoke printed codes without changing accepted orders. | An old code displays a rescan instruction after rotation. |
| FR-029 | The system shall separate shop entry codes from fixed-amount payment QR codes. | Scanning a storefront link cannot initiate a financial allocation. |
| FR-030 | The system shall support product visibility overrides and scheduled availability. | A breakfast item disappears at cutoff without removing its historical sales. |
| FR-031 | The system shall validate catalog imports for duplicates and invalid units. | Two rows sharing a SKU require a decision before publication. |
| FR-032 | The system shall let owners preview the customer page before activation. | An incomplete draft remains inaccessible through its public URL. |


### 3.3 Customer storefront, cart and checkout flow


| ID | Mandatory behavior | Acceptance criterion |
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
| FR-042 | The system shall offer table service, pickup or delivery only where enabled. | A pickup quote includes no delivery fee. |
| FR-043 | The system shall capture a Google Maps pin and a delivery landmark. | A buyer refusing GPS can place a pin manually. |
| FR-044 | The system shall resolve eligible zone and fee on the server. | A Z1 pin costs KHR 3,000. An unsupported pin offers pickup instead. |
| FR-045 | The system shall invalidate an accepted fee when the pin changes. | Moving from Z1 to Z2 changes KHR 21,000 to KHR 23,000 and needs fresh acceptance. |
| FR-046 | The system shall calculate a signed or server-held quote with a bounded lifetime. | A 120-second-old quote must be refreshed under the pilot profile. |
| FR-047 | The system shall atomically commit order, stock, voucher and credit reservations. | An unavailable add-on leaves no partial holds or order. |
| FR-048 | The system shall recover checkout by operation key. | Two identical retries return the same order. A different body under that key returns 409. |
| FR-049 | The system shall maintain verified company accounts and restricted price lists. | A consumer cannot read a company rate through a copied URL. |
| FR-050 | The system shall enforce case minimums and base-unit conversion. | Ten cases of six require 60 units and fail with 59 available. |
| FR-051 | The system shall validate purchase references and company approval ceilings. | A USD 120 request above a USD 100 personal limit needs a different authorized approver. |
| FR-052 | The system shall serialize available trade credit with checkout. | USD 80 open plus USD 120 meets a USD 200 limit. A simultaneous additional dollar fails. |


### 3.4 Order management system and kitchen or packing display


| ID | Mandatory behavior | Acceptance criterion |
|---|---|---|
| FR-053 | The system shall assign one immutable merchant order number and channel reference. | An identical checkout retry creates no second ticket. |
| FR-054 | The system shall keep fulfillment, tender and exception status independent. | A delayed bot alert cannot undo a confirmed payment. |
| FR-055 | The system shall gate preparation by verified payment or approved deferred method. | A KHQR order awaiting verification stays off the actionable station queue. |
| FR-056 | The system shall let staff accept or reject eligible orders with a reason and promise. | Rejecting an already captured order opens a refund case. |
| FR-057 | The system shall split one order into station-specific kitchen, bar and packing work. | A drink and snack assigned to separate stations yield two linked tickets. |
| FR-058 | The system shall show quantities, buyer-approved options, table and preparation deadline. | The kitchen sees less sugar and T07 without a private address. |
| FR-059 | The system shall claim a station ticket with version control. | Two operators tapping Start produce one responsible operator. |
| FR-060 | The system shall verify retail picks by SKU or barcode. | Scanning size L cannot fulfill a size M order. |
| FR-061 | The system shall hold readiness until every required line and station is complete. | An unfinished packing ticket blocks the ready transition. |
| FR-062 | The system shall record shortages and obtain consent for changed scope. | An absent snack never causes a silent substitution or additional charge. |
| FR-063 | The system shall record promised-time changes and send a revised ETA. | The original promise remains visible in performance reporting. |
| FR-064 | The system shall validate a scoped one-time pickup token and clearance. | Two scans produce exactly one collection and no duplicate points. |
| FR-065 | The system shall record table handoff against the confirmed table. | An order assigned to T07 cannot be served to T08 without an audited change. |
| FR-066 | The system shall dispatch to an internal rider or approved third party using one external job key. | A courier timeout triggers lookup before another booking. |
| FR-067 | The system shall revoke prior access on rider reassignment. | The former rider cannot retrieve the next destination view. |
| FR-068 | The system shall capture proof and actual tender at handoff. | A COD shortage prevents ordinary completion and opens a case. |
| FR-069 | The system shall record failed attempts and return custody. | An absent recipient creates no false delivery or cash collection. |
| FR-070 | The system shall preserve a sequence of order transitions and customer-safe history. | A client missing event 4 retrieves it before applying event 5. |
| FR-071 | The system shall cancel in accordance with progress and tender status. | Unstarted work releases holds. Prepared goods need disposition review. |
| FR-072 | The system shall protect final release against competing collection attempts. | Concurrent rider and counter actions yield at most one authorized handoff. |


### 3.5 In-store POS and real-time inventory synchronization


| ID | Mandatory behavior | Acceptance criterion |
|---|---|---|
| FR-073 | The system shall pair the terminal to one branch and printer profile. | A revoked terminal cannot submit its next sale. |
| FR-074 | The system shall open one drawer shift per terminal and currency with an opening float. | A second simultaneous opening is rejected. |
| FR-075 | The system shall support barcode lookup, touch selection and validated counter discounts. | A cashier lacking override authority cannot change the tariff. |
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
| FR-087 | The system shall allow disconnected drafts but prevent final shared-stock commitments offline. | Two isolated devices cannot both mark the last unit sold. |
| FR-088 | The system shall preserve reason and approval for count differences and shrinkage. | A count below committed holds triggers an allocation case without erasing holds. |


### 3.6 Payment processing, KHQR webhooks, COD and settlement


| ID | Mandatory behavior | Acceptance criterion |
|---|---|---|
| FR-089 | The system shall generate a dynamic KHQR from the server-calculated amount, currency, receiver and unique intent. | O17 produces a fixed KHR 21,000 request for the configured merchant. |
| FR-090 | The system shall reuse an existing valid intent on identical retry. | Refreshing the screen never extends the original payment deadline. |
| FR-091 | The system shall show payee, amount, currency and countdown with same-device fallback where approved. | Returning from a bank app leaves the intent pending until trusted verification. |
| FR-092 | The system shall authenticate the contracted payment callback before acknowledging it. | A tampered signature creates no allocation. |
| FR-093 | The system shall persist a deduplicated callback inbox and inquiry task before success acknowledgment. | A crash after acknowledgment leaves a recoverable task. |
| FR-094 | The system shall confirm terminal payment using provider transaction inquiry. | A callback indicating success but an inquiry still pending cannot mark paid. |
| FR-095 | The system shall match receiver, reference, amount and currency exactly. | KHR 20,000 against KHR 21,000 is quarantined. |
| FR-096 | The system shall apply a verified transfer only once and emit the receipt and OMS events in the same commit. | Two concurrent workers create one allocation and one receipt event. |
| FR-097 | The system shall prohibit screenshots and client redirects as payment evidence. | A screenshot alone leaves the full amount outstanding. |
| FR-098 | The system shall poll for missing notifications through the approved inquiry adapter. | A successful lookup can settle the order even when the callback is delayed. |
| FR-099 | The system shall expire the QR display at the server deadline and apply the reconciliation grace policy. | At second 120 the QR hides. At 150 unresolved unconverted holds release once. |
| FR-100 | The system shall route late or duplicate captured funds to independent review. | If the unit was resold the earlier order remains unfulfilled and receives one case. |
| FR-101 | The system shall prevent a competing tender while electronic funds are unresolved. | A switch to cash cannot create an unreviewed second payment. |
| FR-102 | The system shall track pay-at-counter receipts, change and operator. | KHR 25,000 received less KHR 4,000 change adds KHR 21,000 to the drawer. |
| FR-103 | The system shall track COD by rider and order independently of drawer cash. | KHR 21,000 collected creates a rider liability with no immediate drawer increase. |
| FR-104 | The system shall record a counted remittance against a named shift. | KHR 20,000 handed in leaves KHR 1,000 rider liability. |
| FR-105 | The system shall require an independent approver and cumulative refund cap. | KHR 3,000 cannot be refunded if only KHR 2,000 remains eligible. |
| FR-106 | The system shall reserve the refundable balance during uncertain payouts. | A timed-out refund stays pending until inquiry and cannot be duplicated. |
| FR-107 | The system shall match provider gross payments, refunds, fees and bank deposits. | KHR 50,000 less 2,000 and 500 produces KHR 47,500 expected credit. |
| FR-108 | The system shall calculate drawer variance and freeze the approved shift cutoff. | KHR 146,000 counted against KHR 147,000 expected records minus KHR 1,000. |


### 3.7 Customer loyalty, vouchers and Telegram bot integration


| ID | Mandatory behavior | Acceptance criterion |
|---|---|---|
| FR-109 | The system shall bind a wallet to one merchant and verified buyer with explicit permission. | Web and Telegram linked to one subject show one wallet. |
| FR-110 | The system shall issue an expiring guest receipt claim after a paid walk-in sale. | Two users racing to redeem one reference produce a single owner. |
| FR-111 | The system shall reward eligible merchandise only after payment and completed handoff. | KHR 18,000 eligible earns 18 points at the pilot rate. |
| FR-112 | The system shall reverse only the affected rewards following a confirmed refund. | A KHR 3,000 eligible refund leaves 15 of the original 18 points. |
| FR-113 | The system shall prevent concurrent double spending of wallet points. | Two requests spending the final 10 points yield one authorized hold. |
| FR-114 | The system shall configure voucher period, quota, eligible lines, minimum and stacking. | The KHR 2,000 example voucher excludes delivery and cannot stack with another exclusive offer. |
| FR-115 | The system shall reserve the last available voucher use in the checkout transaction. | Two concurrent claims produce one hold and one explicit conflict. |
| FR-116 | The system shall release or finalize benefit holds according to the order outcome. | An expired unpaid checkout restores one voucher use once. |
| FR-117 | The system shall verify staff group control with a short-lived binding challenge. | An expired forwarded link cannot bind another shop. |
| FR-118 | The system shall verify Telegram webhook origin and deduplicate bot updates. | Two deliveries of one update produce one command. |
| FR-119 | The system shall send structured group alerts for actionable orders. | The staff group sees branch, order, items, mode, tender state and deadline without the buyer's phone. |
| FR-120 | The system shall authorize every staff action independently of group membership. | A forwarded button fails for an unassigned actor. |
| FR-121 | The system shall send private buyer updates after confirmed transitions. | An opted-in buyer receives the ready event once per logical revision. |
| FR-122 | The system shall suppress obsolete messages and handle blocked bots. | A delayed preparing event cannot supersede delivered status. Order history remains available. |
| FR-123 | The system shall provide bilingual digital receipts through Telegram and authenticated history. | A paid table order shows both languages, order number, totals and masked tender. |
| FR-124 | The system shall require ownership and expiry checks for receipt retrieval. | A forwarded link cannot disclose a receipt to another buyer. |


### 3.8 Reporting, analytics and tax or sales export


| ID | Mandatory behavior | Acceptance criterion |
|---|---|---|
| FR-125 | The system shall report gross sales, discounts, fees, refunds and net by channel and outlet. | A PP01 report omits SR01 and reconciles to posted lines. |
| FR-126 | The system shall report order funnel, fulfillment mode and elapsed time. | One completed pickup appears once in both source and mode views. |
| FR-127 | The system shall show stockouts, low stock and count differences by SKU. | A hidden variant appears on the authorized exception report. |
| FR-128 | The system shall separate shift cash, rider balances, verified KHQR and bank settlements. | A rider remittance never increases revenue. |
| FR-129 | The system shall retain effective tax basis, rate, exemption decision and rounding per line. | An illustrative exclusive 10% on KHR 10,000 yields KHR 1,000 tax. |
| FR-130 | The system shall export UTF-8 sales and tax detail with safe text fields and immutable source IDs. | Imported totals equal the filtered report and Khmer descriptions survive. |
| FR-131 | The system shall create a receivable when approved business goods are fulfilled. | A USD 120 commitment converts to USD 120 outstanding without double counting. |
| FR-132 | The system shall allocate partial company receipts and generate statements by period. | USD 80 opening plus 120 billed less 70 paid closes at USD 130. |
| FR-133 | The system shall restrict report generation and retrieval to current assignments. | A revoked employee cannot use an older export link. |
| FR-134 | The system shall preserve audit evidence for approvals, overrides, denials and corrections. | A prohibited cross-shop request leaves a denial without private content. |
| FR-135 | The system shall use local business cutoff and currency-specific totals. | A transfer at local midnight falls into the next day and USD is never summed directly with KHR. |
| FR-136 | The system shall link post-close corrections to their original entries. | A later refund appears as a new dated adjustment and the frozen report remains reproducible. |


## 4. External interface requirements

The merchant enables each partner independently. Staff require an alternative operational path when the partner is unavailable. Outage behavior is part of connector acceptance.

| Dependency | Durable evidence | Safe fallback |
| --- | --- | --- |
| Payment gateway | Provider transfer and inquiry result | Pending case with original reference |
| Telegram | Destination, revision and result | Protected in-app status |
| Maps | Accepted zone and fee snapshot | Confirmed manual quote or pickup |
| Courier | Partner job reference and proof | Supervised reassignment after lookup |
| POS printer | Original sale and copy number | Reprint previously committed receipt |


All paths beginning with /api/v1 are KampuShop contracts. External endpoint paths, signing profiles, callback response bodies and currencies must come from the approved partner product. Merchant onboarding must record the exact sandbox and production profiles, credential owner and rotation procedure.

### 4.1 Payment gateway API — Bakong KHQR and ABA PayWay


**IF-P01 · Merchant provisioning.** Use a merchant-specific ABA PayWay QR product approved for KHQR, or an acquiring partner supporting authenticated pushbacks, status inquiries and settlement reconciliation. Bind merchant, outlet, receiving account, allowed currencies, key version and callback policy. A missing or unverified receiver disables the electronic tender. Never route one merchant's sale through a different shop's credentials.

**IF-P02 · Dynamic QR.** Submit the committed amount, ISO currency, unique merchant reference, receiver and provider-supported expiration from the server. Persist the provider reference before returning the display payload. Permit at most one live attempt against an obligation. If QR issuance is uncertain, first query the existing reference. Present amount, branch, payee, remaining time, a provider-approved same-device option when available and an action to check status.

**IF-P03 · Pushback.** Accept HTTPS POST /api/v1/webhooks/payway. Limit body size, enforce media type, select the contracted credential profile and validate the signature using the provider-prescribed byte sequence and key. Check freshness when the product provides signed time. Persist verified event identity, transaction reference, body digest and inquiry task in a single commit. Return the provider-required acknowledgment after durable storage. Return the same acknowledgment to a valid identical replay. Quarantine changed data under an existing event identity. If durable ingestion fails, signal retry per the provider contract.

**IF-P04 · Transaction inquiry.** Trigger Check Transaction immediately on an authenticated notification. Validate the provider's final paid state, receiver, original order reference, transfer reference, currency and amount. Map statuses using the contracted product version. Never infer success from browser return, screenshot, client assertion, QR generation or hash possession. With a missing callback, inquire at 5, 15, 30, 60 and 110 seconds from display subject to negotiated rate limits. Coalesce concurrent lookups. Late evidence must still be reconciled.

**IF-P05 · Bakong profile.** A direct KHQR SDK profile may provide generation and transaction lookup using an SDK reference such as QR MD5. This reference locates a transaction and conveys no authorization. Do not assume an SDK supplies bank callbacks. An inquiry-only configuration cannot satisfy the required instant webhook capability. Keep production activation blocked until the acquiring partner demonstrates verified callbacks and status recovery.

| Situation | Buyer behavior | Server action |
|---|---|---|
| QR displayed | Show remaining time from the server | Deadline is the earlier of provider validity and the local checkout deadline. QR generation consumes part of the hold time. |
| Callback plus verified success | Show paid and the order number | Lock order, attempt, transfer, holds and voucher. Commit allocation, receipt and fulfillment eligibility once. |
| No final status at 120 seconds from hold creation | Hide the QR and show verification pending | Stop initiating new payment attempts. Perform an inquiry during a 30-second grace period. |
| No allocation at 150 seconds | Show checkout expired with a case reference for late funds | Expire for fulfillment and release stock and benefits once. Continue finance inquiry independently. |
| Payment and expiry race | Show the durable outcome | A serialized winner converts or expires the hold. A later success after release becomes unapplied funds even if the provider timestamp is earlier. |
| Mismatch or second captured payment | Show review pending | Isolate funds, alert finance and prevent another sale. Obtain agreement for a new order or arrange verified refund. |
| Bank outage | Keep existing attempts pending | Disable new QR creation when unhealthy. Offer cash or COD before commitment where allowed. |
| Refund timeout | Show unresolved payout | Keep refundable capacity reserved. Query the original payout before repeating any disbursement. |


**IF-P06 · Settlement evidence.** Finance imports approved detail by merchant, currency and batch. Match each transfer to the ledger, then the net amount to bank credit. Show missing, duplicated, unmatched and timing-difference rows separately. Closing the cashier shift must not imply bank settlement.

### 4.2 Messaging API — Telegram Bot API and Mini App SDK


**IF-T01 · Identity.** Pass the original Telegram initData to the server. Validate using the documented algorithm for the selected bot, compare the authentication result in constant time and check auth_date against a 300-second pilot window with bounded clock skew. Exchange once per launch, returning the original result for an identical authorized retry. Reject initDataUnsafe, nicknames, user-entered IDs and URL parameters as identity evidence. Validate the shop or table reference independently.

**IF-T02 · Consent and pairing.** Require explicit private-bot activation or permission. Keep private and group chat references encrypted and independent. A merchant owner pairs a staff group using a one-use five-minute challenge and confirms outlet and destination in the console. Bot removal, migration or owner revocation invalidates prior bindings until reverified.

**IF-T03 · Inbound updates.** Receive POST /api/v1/webhooks/telegram over HTTPS and verify X-Telegram-Bot-Api-Secret-Token before processing. Deduplicate by bot and update_id. Treat every action as a request associated with a specific order, outlet, actor, intended transition, current version and expiry. Recheck staff privileges before acceptance. A forwarded button conveys no authority.

**IF-T04 · Staff alert fixture.** Send via Bot API sendMessage using escaped text. The template is localized for the receiving group. A table order substitutes its table code for delivery details. COD must read COD DUE until collected.

```text
NEW ORDER   O17   PP01   DELIVERY   12:05
2 × Iced latte   less sugar   /   1 × Snack
KHQR VERIFIED   KHR 21,000   /   Prepare by 12:25
Open protected ticket   /   Acknowledge
```

**IF-T05 · Buyer updates.** Privately send received, payment verified, accepted, preparing, ready, dispatched, completed, cancelled and refund updates as applicable. Include merchant, order reference, current promise, remaining amount, support entry and private receipt link. Staff groups must never contain raw credentials, personal addresses, full contact numbers, bank details or private artifact links.

**IF-T06 · Recovery.** Store one logical message per destination, order revision and purpose. Retry temporary failures after 5, 30, 120 and 600 seconds with jitter. Honor longer provider retry_after values. Suppress stale progress messages, retain financial alerts, stop private retries on permanent block and expose delivery exceptions in the merchant console. Provider acceptance is distinct from human receipt. Network timeouts can cause duplicate external messages, so action buttons must be idempotent.

### 4.3 Maps and geolocation API


| Contract | Mandatory rule | Acceptance fixture |
|---|---|---|
| IF-G01 | Support Google Maps click, drag and explicit pin confirmation. Ask before device location. Allow administrative address, village, landmark and contact when GPS is denied. | A buyer denying GPS can submit a manual pin or request pickup. |
| IF-G02 | Validate latitude from −90 to 90 and longitude from −180 to 180. Bind coordinates to the outlet and address revision. | Invalid or swapped local coordinates fail service-area checks. |
| IF-G03 | Resolve approved polygons on the server using boundary-inclusive coverage and highest configured priority. Require manual confirmation for unresolved equal-priority ties. | Z1 yields KHR 3,000 and Z2 yields KHR 5,000. No zone means no automatic delivery. |
| IF-G04 | Select exactly one strategy per quote, either zone, approved route distance or courier quotation. Add only disclosed surcharges. | KHR 2,000 for up to 2 km plus KHR 500 per additional started km yields 2,500 at 2,001 m and 3,500 at 4,200 m. |
| IF-G05 | Store fee revision, accepted pin, delivery window and consented contact. Restrict access to assigned personnel. | A reassigned rider loses access on the next request. |
| IF-G06 | Fall back to approved zone pricing, a manual confirmed quote or pickup during map outages. | A routing error cannot create free delivery. |


**IF-C01 · Courier contract.** Submit one dispatch reference, collection location, consented destination, package summary, window, amount due and currency. Require a stable external job ID. Query on uncertainty before reassignment. Verify courier event authenticity, job mapping and monotonic transition. Record every failed attempt and goods custodian. A carrier rejection may trigger a new quote or an approved internal rider. Never silently change an accepted customer fee.

**IF-D01 · Hardware and files.** The local print bridge accepts a committed sale reference, printer profile and copy flag. A scanner resolves SKU barcodes within the active merchant. Export jobs deliver private UTF-8 CSV and PDF with checksum, generation time, local cutoff, scope and expiring grant. Reprinting and downloading are audited read operations.

## 5. Non-functional requirements

Run the quality tests against the same build intended for release. Preserve test configuration and failure evidence alongside the result. Report any differences between the test environment and pilot hardware.

| Test family | Owner | Evidence |
| --- | --- | --- |
| Performance | Platform engineering | Latency histograms, concurrency results and stock invariants |
| Security | Security lead | Cross-tenant denial tests and callback authentication |
| Recovery | Operations | Replay, backup and outage drill records |
| Localization | Product and merchant staff | Khmer device and paper receipt samples |


Targets below are proposed production acceptance thresholds. Use production-equivalent infrastructure, masked or synthetic data for 100 merchants, 500 outlets, 100,000 active SKUs, one million orders, three million lines and five million stock events. Measure server latency from ingress to durable response. Report payment network and courier delays separately. Exclude intended validation rejections from server-error rates, but report them separately. Save builds, device profiles, raw timing distributions and test evidence.

### 5.1 Performance and concurrency


| ID | Mandatory target | Verification |
|---|---|---|
| NFR-001 | The system shall sustain 300 requests/s for 30 minutes with under 0.5% unexpected errors. | Run 70% catalog reads, 15% cart mutations, 10% checkout and 5% status requests. |
| NFR-002 | The system shall support 2,000 shoppers, 100 cashier terminals and 50 station views with 30 commits/s for 15 minutes. | Measure lunch-rush response times and reconcile all confirmed orders. |
| NFR-003 | The system shall limit commitments to available units under contention. | For 1,000 simultaneous requests for 50 units without cancellations, require 50 winners and no oversell. |
| NFR-004 | The system shall return the first 20 products in 400 ms p95 and 900 ms p99. | Sample 10,000 outlet reads. |
| NFR-005 | The system shall price a ten-line basket and cached zone in 700 ms p95. | Measure with one voucher and separate remote routing latency. |
| NFR-006 | The system shall persist ten-line checkout in 1.5 s p95 and 3 s p99. | Include locks, holds, order and outbound tasks. |
| NFR-007 | The system shall commit an uncontested cash POS sale within 1 s p95. | Measure 1,000 five-line sales before printing. |
| NFR-008 | The system shall propagate connected stock changes within 2 s p95 and 5 s p99. | Trace 5,000 commits through visible POS and online updates. |
| NFR-009 | The system shall durably ingest 99% of valid callbacks in 2 s at 50 events/s. | Every successful acknowledgment must have an inbox record. |
| NFR-010 | The system shall start inquiry within 1 s p95 and reflect verified success within 2 s p95 after the provider result. | Measure both segments independently. |
| NFR-011 | The system shall attempt first staff and buyer sends within 2 s p95 of eligibility. | Compare event and worker timestamps. |
| NFR-012 | The system shall summarize 100,000 sales lines in 5 s p95 and export them within 120 s. | Run 30 filtered reports and reconcile export counts. |


### 5.2 Security, data privacy and payment integrity


| ID | Mandatory target | Verification |
|---|---|---|
| NFR-013 | The system shall enforce tenant and outlet scope at both service and database layers. | Try foreign object IDs on every private endpoint and require zero unauthorized disclosures. |
| NFR-014 | The system shall recheck role, ownership, state, limits and duty per sensitive action. | Execute allowed and denied tests for each role. |
| NFR-015 | The system shall expire access tokens within 15 minutes, rotate refresh tokens and revoke active sessions. | Test logout, employee removal and replay of a rotated token. |
| NFR-016 | The system shall require MFA for privileged access and step-up within five minutes for financial changes. | Test settlement configuration and staff elevation. |
| NFR-017 | The system shall lock a challenge after five invalid attempts and reject stale Telegram exchanges. | Use expiry boundaries, altered fields and replayed proof. |
| NFR-018 | The system shall verify each provider under its own authentication profile. | Reject incorrect keys, tampered signature inputs and unmatched receivers without business effects. |
| NFR-019 | The system shall prevent duplicate transfers and reversal events throughout retained financial history. | Replay 1,000 valid notifications and verify one effect per transfer. |
| NFR-020 | The system shall use decimal or integer currency arithmetic with explicit rounding. | Compare all examples to exact expected values and reject floating-point financial storage. |
| NFR-021 | The system shall exclude PINs, raw OTPs, payment credentials and bot secrets from clients, logs and exports. | Seed synthetic markers and require zero matches. |
| NFR-022 | The system shall protect posted events and audit rows against operational modification or deletion. | Attempt direct writes under each runtime role. |
| NFR-023 | The system shall encrypt external transports using TLS 1.2 or higher and encrypt private files, databases and backups at rest. | Inspect production-like endpoint, key and backup policies. |
| NFR-024 | The system shall limit exact locations, buyer contacts and contract prices by field-level authorization. | Review public, rider, group and merchant projections. |
| NFR-025 | The system shall apply approved retention schedules with legal and dispute holds. | Compare eligible and held synthetic records after cleanup. |
| NFR-026 | The system shall accept only validated JPEG, PNG or WebP images up to 8 MB each and strip unnecessary metadata. | Reject unsupported content and a 9 MB fixture. Verify removal of GPS metadata. |
| NFR-027 | The system shall expire private receipt and export grants after ten minutes with current ownership checks. | Test forwarding, expired access and account removal. |
| NFR-028 | The system shall rotate provider keys independently and prohibit self-approval of money exceptions. | Test retired keys and dual-role initiators. |


### 5.3 Reliability, offline resilience and disaster recovery


| ID | Mandatory target | Verification |
|---|---|---|
| NFR-029 | The system shall meet 99.9% monthly availability for core storefront and checkout including maintenance. | Probe every minute from two locations and separately report external degradation. |
| NFR-030 | The system shall show stale state and disable commitment within five seconds of detected connection loss. | Disconnect a buyer, POS and rider during writes. |
| NFR-031 | The system shall recover uncertain operations by original key. | Interrupt 100 responses after commit and require exactly 100 orders. |
| NFR-032 | The system shall repair a feed gap by replay or snapshot within ten seconds p95 of reconnection. | Drop, duplicate and reorder stock events in 100 trials. |
| NFR-033 | The system shall persist every committed outbound task across worker restart. | Restart with 1,000 pending rows and reconcile every disposition. |
| NFR-034 | The system shall isolate external outages from supported local transactions. | Complete 20 cash sales during a 15-minute bank or Telegram interruption. |
| NFR-035 | The system shall target database RPO of five minutes with independent payment reconciliation. | Compare restored log position and provider statements after simulated site loss. |
| NFR-036 | The system shall target RTO of 60 minutes for controlled trading. | Time declaration to validated restoration. Keep financial writes paused if reconciliation fails. |
| NFR-037 | The system shall perform daily encrypted backups and continuous log archiving. | Restore a random protected point monthly and verify 30 orders, receipts and stock chains. |
| NFR-038 | The system shall alert within two minutes on stuck payment queues, impossible stock or callback mismatch spikes. | Simulate each event and retain alert and acknowledgment times. |
| NFR-039 | The system shall support rollback to a compatible application release within 15 minutes. | Perform a canary rollback with in-flight keys and verify no duplicate effect. |
| NFR-040 | The system shall correlate every transaction across API, worker and ledger. | Trace 100 orders with no missing durable reference. |


### 5.4 Localization and UX accessibility


| ID | Mandatory target | Verification |
|---|---|---|
| NFR-041 | The system shall open new sessions in Khmer and preserve an explicit English choice. | Test 20 fresh launches and 20 switches without losing cart lines. |
| NFR-042 | The system shall render Khmer Unicode clusters with an approved Khmer font and fallback. | Native reviewer checks 50 item names on browser, Flutter, Telegram and print. |
| NFR-043 | The system shall support 360 CSS pixel width without horizontal scrolling for checkout. | Complete the full flow on the reference low-end device. |
| NFR-044 | The system shall permit reorder of a simple available item without free-text entry using a saved address. | Require explicit confirmation while minimizing typing. |
| NFR-045 | The system shall provide primary touch areas of at least 44 by 44 CSS pixels and keyboard navigation. | Check focus order, item controls and tender selection. |
| NFR-046 | The system shall use text status alongside color, 4.5 to 1 contrast for normal text and announced errors. | Test checkout, stock and payment states with keyboard and screen reader. |
| NFR-047 | The system shall display actionable initial content in five seconds p75 under the constrained network profile. | Run 30 cold starts targeting no more than 350 KB compressed initial transfer. |
| NFR-048 | The system shall print Khmer-first and English receipt labels with legible aligned totals. | Compare 30 printed and 30 digital receipts with committed source values. |
| NFR-049 | The system shall group transactions by branch time regardless of device clock. | Test ten local midnight cases and a device offset by one hour. |


## 6. Database schema and API endpoint summary

Use the logical records and key REST operations to plan migrations and service contracts. Appendix C gives the proposed physical field types. Appendix B indexes coverage by requirement range and workflow.

| Boundary | Authoritative write | Required follow-up |
| --- | --- | --- |
| Catalog | Approve a versioned import | Refresh published product views |
| Checkout | Commit order, holds and outbox | Issue payment reference when needed |
| Payment | Verify then allocate | Enable ticket and receipt projection |
| Fulfillment | Record proof and physical issue | Reconcile custody and loyalty |
| Finance | Freeze cutoff and compare settlements | Record compensating changes |


### 6.1 Core entities and relationships


PostgreSQL uses UUID primary keys, UTC timestamptz, ISO currency codes, NUMERIC(20,4) stored monetary values, NUMERIC(20,6) quantities and NUMERIC(20,10) conversion rates. Validate KHR at whole riel and USD at cents for this pilot. Use integer quantities for discrete products. Store rates and tax versions on the sale. The application must never combine currencies without an approved recorded conversion.

All tables carry id and created_at. Mutable rows include version, updated_at and actor. Tenant-owned tables carry tenant_id with composite tenant-qualified foreign keys. Outlet records also carry outlet_id directly or through validated parentage. Global identity data uses a separate access policy. Unless marked optional with ?, fields are required when the corresponding record reaches its effective state. JSON is limited to versioned snapshots, localized configuration and evidence, with schema validation. The lists below name key logical fields in addition to shared columns.

| Identity and catalog table | Keys and principal fields | Relationship and integrity |
|---|---|---|
| identities | subject_hash, provider, phone_cipher?, language, active | Unique verified provider subject. One identity may have many shop grants. |
| challenges | destination_hash, verifier_hash, purpose, expires_at, tries, used_at? | One successful consumption by atomic conditional update |
| sessions | identity_id, device_hash, family, expires_at, revoked_at? | One identity to many sessions. Rotate refresh family. |
| merchants | owner_id, legal_name, application_state, reviewer_id?, decision_at? | One merchant is a tenant root. Preserve application revisions. |
| shops | merchant_id, slug, name_km, name_en, theme, publication | Unique normalized slug. One merchant may own several stores. |
| outlets | shop_id, code, province, khan, sangkat, hours, timezone, modes | Unique shop and code. One outlet serves many orders. |
| grants | identity_id, shop_id, outlet_id?, role, start_at, end_at? | Index active merchant, subject and duty interval |
| catalog_imports | outlet_id, blob_key, checksum, candidates, reviewer_id?, status | Unique upload operation and page. Hold unreviewed suggestions privately. |
| products | shop_id, title_km, title_en, category, image_ref?, visibility | Parent of concrete variants. Keep purchased descriptions on lines. |
| skus | product_id, code, barcode?, attributes, unit, tracking | Unique tenant SKU and non-null active barcode |
| modifiers | product_id, group_code, choices, min_count, max_count | Validate selections and allowed size or add-on combinations |
| components | sku_id, component_sku_id, option_ref?, factor, revision | Positive factor. Reject circular recipes and overlapping revisions. |
| prices | outlet_id, sku_id, tier, currency, amount, effective_range, tax_code | Exclude overlapping active price intervals for identical dimensions |
| dining_tables | outlet_id, label, active | Unique label per outlet |
| qr_links | outlet_id, table_id?, kind, token_hash, revision, revoked_at? | Unique token hash. Table and outlet must correspond. |
| visits | qr_id?, outlet_id, channel, owner_ref, expires_at | Hold scan context separately from staff identity |


| Checkout and fulfillment table | Keys and principal fields | Relationship and integrity |
|---|---|---|
| carts | owner_ref, outlet_id, visit_id?, currency, expires_at | One active cart per outlet, owner and context |
| cart_lines | cart_id, sku_id, qty, options, price_version | Positive qty. No inventory effect until commitment. |
| zones | outlet_id, khan, sangkat, polygon, priority, fee, currency, revision | Index spatial coverage. Validate geometry before publication. |
| addresses | buyer_ref, latitude, longitude, landmark?, contact_cipher, consent_at | Restrict exact location to eligible users |
| quotes | cart_id, mode, zone_id?, address_rev?, snapshot, due, expires_at | Immutable priced snapshot. Bind destination and version. |
| checkouts | quote_id, operation_key, request_hash, order_id?, state | One committed order per accepted quote revision |
| orders | outlet_id, public_no, buyer_ref, source, mode, table_id?, currency, total, pay_state, fulfillment, promise_at | Unique shop and public number. Index outlet, state and promise. |
| order_lines | order_id, sku_id, snapshot, ordered, fulfilled, gross, discount, tax, net | Fulfilled between zero and ordered. Include option and cost snapshot. |
| order_events | order_id, seq, actor_ref, previous, next, reason?, occurred_at | Append-only. Unique order and sequence. |
| stations | outlet_id, code, kind, routing_rules, active | Unique outlet and station |
| tickets | order_id, station_id, revision, assigned_to?, state, due_at | Unique order, station and revision |
| ticket_lines | ticket_id, order_line_id, assigned_qty, checked_qty, instructions | Prevent checking above assigned amount |
| pickups | order_id, code_hash, expires_at, verified_by?, released_at? | One successful collection per order |
| deliveries | order_id, accepted_location, rider_id?, provider_ref?, attempt, state, fee | One active dispatch per order. Unique courier reference. |
| proofs | delivery_id, method, evidence_ref, received_at, actual_money, currency | One final proof, separate failed attempt history |
| work_issues | order_id, ticket_id?, owner_id, reason, remedy?, closed_at? | Holds block the affected transitions |


| Inventory and finance table | Keys and principal fields | Relationship and integrity |
|---|---|---|
| terminals | outlet_id, device_ref, printer_profile, revoked_at? | One active outlet pairing per terminal |
| shifts | terminal_id, cashier_id, currency, opening, opened_at, counted?, closed_at? | Unique open shift per drawer and currency |
| sales | shift_id, order_id, operation_key, method, total, status | Unique committed POS sale per order |
| cash_moves | shift_id, order_id?, direction, amount, kind, source_ref, reversal_id? | Positive amount with direction. Source event posts once. |
| balances | outlet_id, sku_id, on_hand, held, blocked, buffer, low_at, seq | Unique outlet and SKU. Serialize mutations. Check nonnegative physical quantities. |
| holds | order_id, balance_id, qty, expires_at, state, revision | Unique order, component and revision. Index active expiry. |
| movements | balance_id, order_id?, delta, reason, source_ref, reversed_id? | Append-only. Unique source and movement kind. |
| stock_events | balance_id, seq, available, visible, cursor | Unique balance and sequence plus ordered outlet cursor |
| intents | order_id, provider, receiver_ref, merchant_ref, amount, currency, expires_at, status | Unique merchant reference and one active intent per obligation |
| callbacks | provider, account_ref, event_ref, digest, received_at, state | Unique provider, account and stable event identity |
| payments | order_id, intent_id?, method, transfer_ref, amount, currency, verified_at, status | Unique provider-account-transfer. Sum allocations within obligation. |
| payment_cases | order_id, intent_id?, type, amount, owner_id?, status, decision? | One open case per discrepancy source |
| cod_entries | delivery_id, rider_id, due, collected, remitted, currency | Remittance references confirmed cash handoffs |
| refunds | payment_id, requester, approver?, amount, provider_ref?, state | Unique payout key. Completed plus reserved refunds never exceed allowed balance. |
| settlements | provider, batch_ref, line_ref, gross, fees, reversals, net, bank_ref? | Unique merchant, provider, batch, currency and line |
| closings | shift_id, cutoff_seq, expected, counted, variance, approved_by? | Immutable approved cutoff. Adjust through subsequent events. |
| tax_lines | order_line_id, code, rate, basis, amount, currency, event_ref | Immutable original and linked adjustment rows |
| journal_lines | batch_ref, event_ref, account, side, amount, currency | Require equal debits and credits per currency before export |


| B2B, rewards and integration table | Keys and principal fields | Relationship and integrity |
|---|---|---|
| business_accounts | shop_id, company, tier, credit_limit, currency, terms_days, state | Lock account before reserving available credit |
| company_members | account_id, identity_id, duty, spend_limit, expires_at? | Active approval authority by account and identity |
| contract_prices | account_id, sku_id, case_size, min_cases, price, effective_range | Prevent overlap for the same tier and threshold |
| purchase_orders | account_id, po_no, requester, approver?, version_hash, order_id?, amount | Unique company reference and approved revision |
| receivables | account_id, order_id, original, outstanding, due_on, currency | Unique invoice per credit order |
| allocations | payment_id, receivable_id, amount, event_key | One verified receipt may reduce multiple company invoices within its confirmed amount |
| statements | account_id, period, currency, opening, billed, paid, credits, closing | Unique account, period, currency and version |
| wallets | shop_id, buyer_id, available, held, debt | Unique shop and verified buyer |
| point_events | wallet_id, order_id, delta, reason, event_key, prior_id? | Append-only. Unique reward event and revision. |
| vouchers | shop_id, code_hash, eligibility, quota, discount, valid_range | One effective rule per normalized code |
| redemptions | voucher_id, order_id, buyer_ref, expires_at, state | Limit one eligible reservation per buyer rule and order |
| receipt_claims | order_id, token_hash, expires_at, redeemed_by? | One successful customer binding |
| bot_bindings | shop_id, outlet_id?, identity_id?, purpose, chat_cipher, verified_at, disabled_at? | Distinguish each private or group destination |
| bot_updates | bot_ref, update_no, digest, outcome | Unique bot and update number |
| receipts | order_id, payment_id?, locale, version, object_ref, checksum | One original with linked adjustment versions |
| messages | order_id, binding_id, purpose, revision, state, next_at | Unique destination, purpose and event revision |
| operation_keys | principal_ref, scope, key_hash, request_hash, result_ref?, expires_at | Unique tenant, principal, operation and key |
| outbox | aggregate_ref, sequence, topic, destination, payload_ref, attempts, next_at, state | One logical emission per event and destination. Index due work. |
| report_runs | shop_id, actor_id, filters, cutoff, state, artifact_ref?, expires_at? | Validate permission at request and download |
| audits | actor_ref, request_id, target_ref, action, outcome, reason?, occurred_at | Immutable protected audit history by actor and branch |


#### Transaction and concurrency rules


For commitment lock the quote, company account if any, affected balance rows sorted by outlet and SKU, voucher and wallet records. Resolve components and aggregate repeated SKUs before checking quantities. Use a conditional update that succeeds only if available quantity covers required demand. If any line fails, roll back every reservation. Enforce unique operation keys and bounded retry for database deadlocks. Return the stored result on replay after authorization.

For payment versus expiry lock the order and attempt first, then affected balances and benefits in the same order. Recheck state under the lock. Convert held units exactly once at the accepted physical issue point. Release unconverted units only. The outbox commits with stock and order events. Workers use leases and retry after lease expiry. Snapshots and ledger totals must reconcile before reopening after recovery.

### 6.2 REST API endpoint summary and contracts


Use HTTPS and JSON under /api/v1 unless an approved partner specifies another format. REST is the release interface. GraphQL is outside the baseline. Private requests carry a bearer session or secure same-site session with anti-forgery protection. Provider endpoints use their own authentication. Resolve tenant from trusted context and verify any outlet reference. Never accept client authority over totals, discounts, rewards, stock or payment success.

Send Idempotency-Key on each workflow POST except provider callbacks, which use authenticated provider identity. Send If-Match for edits to existing business versions. Identical committed retries return the original outcome and a replay indicator. Different input under the same key yields 409 KEY_CONFLICT. Return 202 with an operation reference while still processing. Retain normal keys for at least 24 hours and preserve permanent uniqueness of business and financial event IDs. Use RFC 3339 timestamps, decimal strings, request IDs, cursor pagination with 50 default and 100 maximum, and an explicit next_cursor.

| ID | Method and path after /api/v1 | Caller and contract |
|---|---|---|
| API-001 | POST /auth/otp | Public. Phone and purpose → 202 challenge_id, expires_at |
| API-002 | POST /auth/verify | Public. Challenge and code → session or 401 |
| API-003 | POST /auth/telegram | Mini App. Original initData → validated subject and session |
| API-004 | POST /auth/link | Verified subject. Proof of second channel → one linked identity |
| API-005 | POST /sessions/{id}/revoke | Owner of session or authorized administrator → revoked |
| API-006 | POST /merchants | Verified owner. Business details → draft application |
| API-007 | POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| API-008 | POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |
| API-009 | POST /outlets | Owner. Address, schedule, modes → scoped outlet |
| API-010 | POST /catalog/imports | Owner. Private image references → 202 review job |
| API-011 | POST /catalog/imports/{id}/approve | Owner. Corrected rows and revision → committed products and rejected reasons |
| API-012 | POST /outlets/{id}/qr-links | Owner. Kind and optional table ID → printable reference |
| API-013 | POST /qr-links/{id}/rotate | Owner. Reason → new token and revoked predecessor |
| API-014 | GET /entry/{token} | Public. Opaque code → sanitized merchant, outlet and table context |
| API-015 | GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |
| API-016 | PATCH /skus/{id} | Owner. Allowed changed fields and version → next revision |
| API-017 | POST /prices | Owner. Tariff scope and effective interval → validated price revision |
| API-018 | POST /carts | Buyer. Outlet, visit and currency → scoped cart |
| API-019 | PUT /carts/{id}/lines/{line} | Cart owner. SKU, quantity, options → recalculated basket |
| API-020 | POST /delivery/quotes | Buyer. Outlet, pin and mode → eligibility, zone, fee and version |
| API-021 | POST /quotes | Buyer. Cart revision, mode, location, voucher → immutable quote and expiry |
| API-022 | POST /checkout | Buyer or cashier. Accepted quote and tender → order, holds and payment state |
| API-023 | GET /operations/{key} | Original authorized caller → accepted, in progress or committed result |
| API-024 | GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |


| ID | Method and path after /api/v1 | Caller and contract |
|---|---|---|
| API-025 | POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| API-026 | GET /stations/{id}/tickets | Station staff. Cursor → assigned worklist |
| API-027 | POST /tickets/{id}/claim | Assigned staff. Version → operator and start time |
| API-028 | POST /tickets/{id}/complete | Operator. Checked lines and options → ticket and aggregate readiness |
| API-029 | POST /orders/{id}/release | Staff. Mode, proof and expected state → one handoff |
| API-030 | POST /deliveries | Dispatcher. Order, accepted quote and provider → dispatch ID |
| API-031 | POST /deliveries/{id}/attempts | Assigned rider. Proof, outcome, amount and currency → pending or verified attempt |
| API-032 | POST /webhooks/courier | Approved partner. Authenticated external event → durable acknowledgment |
| API-033 | POST /shifts | Cashier. Terminal, currency and opening → shift |
| API-034 | POST /pos/sales | Cashier. Shift, cart, accepted quote, received tender → committed sale or pending QR |
| API-035 | POST /inventory/movements | Authorized stock duty. SKU, signed delta, reason and evidence → balance revision |
| API-036 | GET /inventory/sync | Assigned staff. Outlet and cursor → ordered deltas or snapshot_required |
| API-037 | GET /availability/stream | Storefront. Public outlet and cursor → sanitized server-sent events |
| API-038 | POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| API-039 | POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| API-040 | GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |
| API-041 | POST /payments/{id}/inquire | Authorized worker or finance. Reference → queued status inquiry |
| API-042 | POST /orders/{id}/cash | Cashier. Shift, received, currency → applied and change |
| API-043 | POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| API-044 | POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| API-045 | POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |
| API-046 | POST /shifts/{id}/close | Cashier. Blind count and cutoff → variance report |
| API-047 | POST /closings/{id}/approve | Owner or finance. Explanation and verified cutoff → frozen statement |
| API-048 | POST /settlements/import | Finance. Approved batch and checksum → matching results |


| ID | Method and path after /api/v1 | Caller and contract |
|---|---|---|
| API-049 | POST /wallets | Verified buyer. Shop and consent → scoped wallet |
| API-050 | POST /receipt-claims/redeem | Buyer. Opaque claim and possession proof → bound sale |
| API-051 | POST /vouchers/validate | Buyer. Code and cart → eligibility, no commitment |
| API-052 | POST /webhooks/telegram | Bot. Secret header and update → durable acknowledgment |
| API-053 | POST /telegram/bindings | Buyer or owner. Purpose and verified challenge → private or staff destination |
| API-054 | GET /orders/{id}/receipt | Authorized buyer or cashier → expiring artifact grant |
| API-055 | POST /business/accounts | Owner. Company evidence, credit terms and currency → reviewed account |
| API-056 | POST /business/purchase-orders | Company requester. PO number, quote and requested terms → pending or approved |
| API-057 | POST /business/purchase-orders/{id}/approve | Independent approver. Revision hash → approved scope awaiting checkout |
| API-058 | POST /receivables/{id}/allocations | Finance. Confirmed receipt reference and amount → remaining receivable |
| API-059 | GET /business/accounts/{id}/statement | Authorized company member. Period, currency → controlled statement |
| API-060 | POST /reports | Authorized staff. Report, scope, cutoff and filters → 202 run ID |
| API-061 | GET /reports/{id}/download | Scoped requester. Format → private file or pending state |
| API-062 | POST /grants | Owner. Subject, role, outlet and term → bounded assignment |
| API-063 | POST /grants/{id}/revoke | Owner. Revocation reason → immediate policy refresh |
| API-064 | POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |


### 6.3 Transaction examples and failure responses


**Checkout.** POST /api/v1/checkout with Idempotency-Key k-17 and If-Match "7". The references are short synthetic aliases. The client provides the accepted quote and method. The server computes the amount.

```json
{"cart_id":"C17","quote_id":"Q17","revision":7,"mode":"delivery","tender":"KHQR","address_version":3}
```

**201 Created** after the database commit. QR issuance uses API-038 against the existing intent. The example clock is local to Cambodia.

```json
{"order_id":"O17","state":"awaiting_payment","amount":"21000","currency":"KHR","intent_id":"P17","qr_deadline":"2026-12-14T12:02:00+07:00","hold_until":"2026-12-14T12:02:30+07:00"}
```

**409 Conflict** if another sale took the last snack first. No partial order or benefit reservation survives.

```json
{"code":"STOCK_CHANGED","request_id":"R17","retryable":false,"details":[{"sku":"S1","requested":"1","available":"0"}],"action":"refresh_cart"}
```

**Payment event.** API-039 accepts only the actual partner format. The sample below is the internal normalized event after authentication and inquiry. It is not a bank signature recipe or a public payload that can mark an order paid.

```json
{"provider":"payway","account_ref":"MA17","event_ref":"E17","merchant_ref":"O17-A1","transfer_ref":"TR17","amount":"21000","currency":"KHR","result":"verified_paid"}
```

**Inventory recovery.** GET /api/v1/inventory/sync?outlet=PP01&after=42 returns ordered authorized changes and the next cursor. If outside retention, require a complete snapshot with a watermark and resume after it. Public events omit on-hand counts, margins, costs and internal holds.

```json
{"outlet":"PP01","after":42,"changes":[{"seq":43,"sku":"S1","available":"0","visible":false},{"seq":44,"sku":"C1","available":"6","visible":true}],"next":44,"snapshot_required":false}
```

| Response | Meaning and required client behavior |
|---|---|
| 400 INVALID_INPUT / 422 INVALID_MODE | Show field errors and preserve unaffected input. No automatic retry. |
| 401 SESSION_EXPIRED | Reauthenticate and recover prior operation before repeating it. |
| 403 FORBIDDEN / 404 NOT_FOUND | Deny access and conceal out-of-scope objects. |
| 409 PRICE_CHANGED / QUOTE_EXPIRED | Show revised price and obtain fresh consent. |
| 409 KEY_CONFLICT / STALE_VERSION | Retrieve original operation or current resource. Never submit blindly. |
| 409 STOCK_CHANGED / CREDIT_LIMIT | Identify affected lines or account. Release no other customer's holds. |
| 429 RATE_LIMITED | Honor Retry-After and keep a pending operation reference. |
| 503 DEPENDENCY_UNAVAILABLE | Distinguish known non-commit from an uncertain outcome. Keep original key and check status. |


Partner webhooks use the response contract approved for that provider. Standard buyer API errors must never be echoed as proof of a bank payment.

## Implementation and verification appendices

The following registers are part of the baseline. Read the mandatory requirements together with the applicable acceptance tests and interface controls. Local approval of a pilot value is recorded separately from implementation evidence.

### Appendix A. Deployment and configuration

Separate development, sandbox, staging and production networks, credentials, gateway profiles and object stores. Run the storefront, staff client, API, workers and scheduler behind HTTPS ingress. Use Docker Compose for the local pilot. Production requires monitored replicas, database failover and recovery drills. A dedicated deployment must satisfy the same controls as shared hosting.

| Setting | Proposed pilot baseline | Failure behavior |
|---|---|---|
| DEFAULT_LOCALE and BUSINESS_TZ | km-KH and Asia/Phnom_Penh | Fail startup on invalid defaults |
| QUOTE_TTL / PAYMENT_TTL / GRACE | 120 / 120 / 30 seconds | Start quote clock at pricing and payment clock at hold creation. Do not extend either on refresh. |
| CATALOG_TTL | 15 minutes of labeled stale browsing | Require live validation to purchase |
| OTP_TTL / LINK_TTL | 180 seconds / ten minutes for private artifacts | Deny expired grants |
| BANK_PROFILE / BOT_KEY / MAP_PROFILE | Protected partner settings | Disable affected features and alert owner |
| DATABASE / CACHE / OBJECT_STORE | Private endpoints and restricted service accounts | Database outage stops commitments. Cache loss falls back to authoritative reads. |

#### Release sequence

Run additive migrations first. Deploy compatible API and worker versions. Check schema compatibility, health and one synthetic transaction. Enable a single pilot shop, compare financial and stock records, then increase scope by region. On failure stop new work, preserve pending evidence and restore the last compatible release. Do not reverse a committed provider transfer by rolling back an application.

### Appendix B. Requirements traceability

The three-digit requirement number identifies the corresponding acceptance and executable case. API ranges identify principal dependencies. Identity, audit, failure and permission controls apply across modules.

| Domain | FR suffix | API suffix | Flow | Screen |
| --- | --- | --- | --- | --- |
| Identity and access | 1-5 | 1-5,62-63 | WF-01 | UI-01 |
| Merchant activation | 6-16 | 6-11 | WF-02 | UI-02 |
| Catalog and assortment | 17-24 | 15-17 | WF-03 | UI-03 |
| Printed QR entry | 25-32 | 12-15 | WF-04 | UI-04 |
| Storefront and basket | 33-41 | 15,18-19 | WF-05 | UI-05 |
| Delivery pricing | 42-46 | 20-21 | WF-06 | UI-06 |
| Atomic checkout | 47-48 | 22-24 | WF-07 | UI-07 |
| Company purchasing | 49-52,131-132 | 55-59 | WF-08 | UI-08 |
| Order management | 53-56,70-72 | 24-25,64 | WF-09 | UI-09 |
| Kitchen and retail picking | 57-63 | 26-28 | WF-10 | UI-10 |
| Collection and delivery | 64-69 | 29-32 | WF-11 | UI-11 |
| POS and drawers | 73-75,87,102 | 33-34,42 | WF-12 | UI-12 |
| Shared inventory | 76-86,88 | 34-37 | WF-13 | UI-13 |
| KHQR confirmation | 89-101 | 38-41 | WF-14 | UI-14 |
| COD and settlements | 103-108 | 43-48 | WF-15 | UI-15 |
| Loyalty and offers | 109-116 | 49-51 | WF-16 | UI-16 |
| Telegram operations | 117-124 | 52-54 | WF-17 | UI-17 |
| Finance and audit | 125-130,133-136 | 60-61 | WF-18 | UI-18 |

### Appendix C. Physical data dictionary and relationships

The field lists in Section 6.1 are extended here with proposed SQL types and key controls. ID is a UUID primary key on every table. A required foreign key enforces exactly one referenced parent. An optional key allows no parent. Uniqueness rules take precedence over general parent-to-child cardinalities. Common tenancy, version and audit fields follow Section 6.1.

#### ERD-01. Identity and access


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


#### DB-01. Identities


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


#### DB-02. Challenges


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


#### DB-03. Sessions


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


#### DB-04. Grants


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


#### ERD-02. Merchant activation


**Merchant activation · parent references**

```mermaid
erDiagram
  identities ||--o{ merchants : owner_id
  identities |o--o{ merchants : reviewer_id
  merchants ||--o{ shops : merchant_id
  shops ||--o{ outlets : shop_id
  outlets ||--o{ catalog_imports : outlet_id
  identities |o--o{ catalog_imports : reviewer_id
```


| Table | Principal constraint |
| --- | --- |
| merchants | One merchant is a tenant root. Preserve application revisions. |
| shops | Unique normalized slug. One merchant may own several stores. |
| outlets | Unique shop and code. One outlet serves many orders. |
| catalog_imports | Unique upload operation and page. Hold unreviewed suggestions privately. |


#### DB-05. Merchants


Table merchants · Merchant activation · WF-02

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| owner_id | UUID | Required | Reference to identities |
| legal_name | TEXT | Required | Legal name |
| application_state | TEXT | Required | Application state |
| reviewer_id | UUID | Optional | Reference to identities |
| decision_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. One merchant is a tenant root. Preserve application revisions.

Domain rule. Only reviewed merchant and catalog versions become public.

| Related operation | Caller and outcome |
| --- | --- |
| POST /merchants | Verified owner. Business details → draft application |
| POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |


#### DB-06. Shops


Table shops · Merchant activation · WF-02

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| merchant_id | UUID | Required | Reference to merchants |
| slug | TEXT | Required | Slug |
| name_km | TEXT | Required | Name km |
| name_en | TEXT | Required | Name en |
| theme | JSONB | Required | Versioned and validated structure |
| publication | TEXT | Required | Publication |


Integrity. Unique normalized slug. One merchant may own several stores.

Domain rule. Only reviewed merchant and catalog versions become public.

| Related operation | Caller and outcome |
| --- | --- |
| POST /merchants | Verified owner. Business details → draft application |
| POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |


#### DB-07. Outlets


Table outlets · Merchant activation · WF-02

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shop_id | UUID | Required | Reference to shops |
| code | TEXT | Required | Code |
| province | TEXT | Required | Province |
| khan | TEXT | Required | Khan |
| sangkat | TEXT | Required | Sangkat |
| hours | JSONB | Required | Versioned and validated structure |
| timezone | TEXT | Required | Timezone |
| modes | JSONB | Required | Versioned and validated structure |


Integrity. Unique shop and code. One outlet serves many orders.

Domain rule. Only reviewed merchant and catalog versions become public.

| Related operation | Caller and outcome |
| --- | --- |
| POST /merchants | Verified owner. Business details → draft application |
| POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |


#### DB-08. Catalog imports


Table catalog_imports · Merchant activation · WF-02

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| blob_key | TEXT | Required | Blob key |
| checksum | TEXT | Required | Checksum |
| candidates | JSONB | Required | Versioned and validated structure |
| reviewer_id | UUID | Optional | Reference to identities |
| status | TEXT | Required | Status |


Integrity. Unique upload operation and page. Hold unreviewed suggestions privately.

Domain rule. Only reviewed merchant and catalog versions become public.

| Related operation | Caller and outcome |
| --- | --- |
| POST /merchants | Verified owner. Business details → draft application |
| POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |


#### ERD-03. Catalog and assortment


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


#### DB-09. Products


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


#### DB-10. Skus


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


#### DB-11. Modifiers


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


#### DB-12. Components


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


#### DB-13. Prices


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


#### ERD-04. Printed QR entry


**Printed QR entry · parent references**

```mermaid
erDiagram
  outlets ||--o{ dining_tables : outlet_id
  outlets ||--o{ qr_links : outlet_id
  dining_tables |o--o{ qr_links : table_id
  qr_links |o--o{ visits : qr_id
  outlets ||--o{ visits : outlet_id
```


| Table | Principal constraint |
| --- | --- |
| dining_tables | Unique label per outlet |
| qr_links | Unique token hash. Table and outlet must correspond. |
| visits | Hold scan context separately from staff identity |


#### DB-14. Dining tables


Table dining_tables · Printed QR entry · WF-04

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| label | TEXT | Required | Label |
| active | BOOLEAN | Required | Active |


Integrity. Unique label per outlet

Domain rule. A printed entry code carries no authority to move funds.

| Related operation | Caller and outcome |
| --- | --- |
| POST /outlets/{id}/qr-links | Owner. Kind and optional table ID → printable reference |
| POST /qr-links/{id}/rotate | Owner. Reason → new token and revoked predecessor |
| GET /entry/{token} | Public. Opaque code → sanitized merchant, outlet and table context |


#### DB-15. Qr links


Table qr_links · Printed QR entry · WF-04

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| table_id | UUID | Optional | Reference to dining_tables |
| kind | TEXT | Required | Kind |
| token_hash | TEXT | Required | Token hash |
| revision | BIGINT | Required | Integer value |
| revoked_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. Unique token hash. Table and outlet must correspond.

Domain rule. A printed entry code carries no authority to move funds.

| Related operation | Caller and outcome |
| --- | --- |
| POST /outlets/{id}/qr-links | Owner. Kind and optional table ID → printable reference |
| POST /qr-links/{id}/rotate | Owner. Reason → new token and revoked predecessor |
| GET /entry/{token} | Public. Opaque code → sanitized merchant, outlet and table context |


#### DB-16. Visits


Table visits · Printed QR entry · WF-04

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| qr_id | UUID | Optional | Reference to qr_links |
| outlet_id | UUID | Required | Reference to outlets |
| channel | TEXT | Required | Channel |
| owner_ref | TEXT | Required | Owner ref |
| expires_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Hold scan context separately from staff identity

Domain rule. A printed entry code carries no authority to move funds.

| Related operation | Caller and outcome |
| --- | --- |
| POST /outlets/{id}/qr-links | Owner. Kind and optional table ID → printable reference |
| POST /qr-links/{id}/rotate | Owner. Reason → new token and revoked predecessor |
| GET /entry/{token} | Public. Opaque code → sanitized merchant, outlet and table context |


#### ERD-05. Storefront and basket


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


#### DB-17. Carts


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


#### DB-18. Cart lines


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


#### ERD-06. Delivery pricing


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


#### DB-19. Zones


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


#### DB-20. Addresses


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


#### DB-21. Quotes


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


#### ERD-07. Atomic checkout


**Atomic checkout · parent references**

```mermaid
erDiagram
  quotes ||--o{ checkouts : quote_id
  orders |o--o{ checkouts : order_id
```


| Table | Principal constraint |
| --- | --- |
| checkouts | One committed order per accepted quote revision |
| operation_keys | Unique tenant, principal, operation and key |


#### DB-22. Checkouts


Table checkouts · Atomic checkout · WF-07

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| quote_id | UUID | Required | Reference to quotes |
| operation_key | TEXT | Required | Operation key |
| request_hash | TEXT | Required | Request hash |
| order_id | UUID | Optional | Reference to orders |
| state | TEXT | Required | State |


Integrity. One committed order per accepted quote revision

Domain rule. The checkout key is bound to the authorized caller and canonical request.

| Related operation | Caller and outcome |
| --- | --- |
| POST /checkout | Buyer or cashier. Accepted quote and tender → order, holds and payment state |
| GET /operations/{key} | Original authorized caller → accepted, in progress or committed result |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |


#### DB-23. Operation keys


Table operation_keys · Atomic checkout · WF-07

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| principal_ref | TEXT | Required | Principal ref |
| scope | TEXT | Required | Scope |
| key_hash | TEXT | Required | Key hash |
| request_hash | TEXT | Required | Request hash |
| result_ref | TEXT | Optional | Result ref |
| expires_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Unique tenant, principal, operation and key

Domain rule. The checkout key is bound to the authorized caller and canonical request.

| Related operation | Caller and outcome |
| --- | --- |
| POST /checkout | Buyer or cashier. Accepted quote and tender → order, holds and payment state |
| GET /operations/{key} | Original authorized caller → accepted, in progress or committed result |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |


#### ERD-08. Company purchasing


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


#### DB-24. Business accounts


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


#### DB-25. Company members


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


#### DB-26. Contract prices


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


#### DB-27. Purchase orders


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


#### DB-28. Receivables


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


#### DB-29. Allocations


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


#### DB-30. Statements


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


#### ERD-09. Order management


**Order management · parent references**

```mermaid
erDiagram
  outlets ||--o{ orders : outlet_id
  dining_tables |o--o{ orders : table_id
  orders ||--o{ order_lines : order_id
  skus ||--o{ order_lines : sku_id
  orders ||--o{ order_events : order_id
  orders ||--o{ work_issues : order_id
  tickets |o--o{ work_issues : ticket_id
  identities ||--o{ work_issues : owner_id
```


| Table | Principal constraint |
| --- | --- |
| orders | Unique shop and public number. Index outlet, state and promise. |
| order_lines | Fulfilled between zero and ordered. Include option and cost snapshot. |
| order_events | Append-only. Unique order and sequence. |
| work_issues | Holds block the affected transitions |


#### DB-31. Orders


Table orders · Order management · WF-09

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| outlet_id | UUID | Required | Reference to outlets |
| public_no | TEXT | Required | Public no |
| buyer_ref | TEXT | Required | Buyer ref |
| source | TEXT | Required | Source |
| mode | TEXT | Required | Mode |
| table_id | UUID | Optional | Reference to dining_tables |
| currency | CHAR(3) | Required | ISO currency code |
| total | NUMERIC(20,4) | Required | Amount in recorded currency |
| pay_state | TEXT | Required | Pay state |
| fulfillment | TEXT | Required | Fulfillment |
| promise_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Unique shop and public number. Index outlet, state and promise.

Domain rule. Financial status never substitutes for a fulfillment decision.

| Related operation | Caller and outcome |
| --- | --- |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |


#### DB-32. Order lines


Table order_lines · Order management · WF-09

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| sku_id | UUID | Required | Reference to skus |
| snapshot | JSONB | Required | Versioned and validated structure |
| ordered | NUMERIC(20,6) | Required | Base quantity or multiplier |
| fulfilled | NUMERIC(20,6) | Required | Base quantity or multiplier |
| gross | NUMERIC(20,4) | Required | Amount in recorded currency |
| discount | NUMERIC(20,4) | Required | Amount in recorded currency |
| tax | NUMERIC(20,4) | Required | Amount in recorded currency |
| net | NUMERIC(20,4) | Required | Amount in recorded currency |


Integrity. Fulfilled between zero and ordered. Include option and cost snapshot.

Domain rule. Financial status never substitutes for a fulfillment decision.

| Related operation | Caller and outcome |
| --- | --- |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |


#### DB-33. Order events


Table order_events · Order management · WF-09

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| seq | BIGINT | Required | Integer value |
| actor_ref | TEXT | Required | Actor ref |
| previous | TEXT | Required | Previous |
| next | TEXT | Required | Next |
| reason | TEXT | Optional | Reason |
| occurred_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Append-only. Unique order and sequence.

Domain rule. Financial status never substitutes for a fulfillment decision.

| Related operation | Caller and outcome |
| --- | --- |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |


#### DB-34. Work issues


Table work_issues · Order management · WF-09

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| ticket_id | UUID | Optional | Reference to tickets |
| owner_id | UUID | Required | Reference to identities |
| reason | TEXT | Required | Reason |
| remedy | TEXT | Optional | Remedy |
| closed_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. Holds block the affected transitions

Domain rule. Financial status never substitutes for a fulfillment decision.

| Related operation | Caller and outcome |
| --- | --- |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |


#### ERD-10. Kitchen and retail picking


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


#### DB-35. Stations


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


#### DB-36. Tickets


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


#### DB-37. Ticket lines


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


#### ERD-11. Collection and delivery


**Collection and delivery · parent references**

```mermaid
erDiagram
  orders ||--o{ pickups : order_id
  identities |o--o{ pickups : verified_by
  orders ||--o{ deliveries : order_id
  identities |o--o{ deliveries : rider_id
  deliveries ||--o{ proofs : delivery_id
```


| Table | Principal constraint |
| --- | --- |
| pickups | One successful collection per order |
| deliveries | One active dispatch per order. Unique courier reference. |
| proofs | One final proof, separate failed attempt history |


#### DB-38. Pickups


Table pickups · Collection and delivery · WF-11

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| code_hash | TEXT | Required | Code hash |
| expires_at | TIMESTAMPTZ | Required | UTC instant |
| verified_by | UUID | Optional | Reference to identities |
| released_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. One successful collection per order

Domain rule. One order has at most one successful handoff.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/release | Staff. Mode, proof and expected state → one handoff |
| POST /deliveries | Dispatcher. Order, accepted quote and provider → dispatch ID |
| POST /deliveries/{id}/attempts | Assigned rider. Proof, outcome, amount and currency → pending or verified attempt |


#### DB-39. Deliveries


Table deliveries · Collection and delivery · WF-11

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| accepted_location | JSONB | Required | Versioned and validated structure |
| rider_id | UUID | Optional | Reference to identities |
| provider_ref | TEXT | Optional | Provider ref |
| attempt | BIGINT | Required | Integer value |
| state | TEXT | Required | State |
| fee | NUMERIC(20,4) | Required | Amount in recorded currency |


Integrity. One active dispatch per order. Unique courier reference.

Domain rule. One order has at most one successful handoff.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/release | Staff. Mode, proof and expected state → one handoff |
| POST /deliveries | Dispatcher. Order, accepted quote and provider → dispatch ID |
| POST /deliveries/{id}/attempts | Assigned rider. Proof, outcome, amount and currency → pending or verified attempt |


#### DB-40. Proofs


Table proofs · Collection and delivery · WF-11

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| delivery_id | UUID | Required | Reference to deliveries |
| method | TEXT | Required | Method |
| evidence_ref | TEXT | Required | Evidence ref |
| received_at | TIMESTAMPTZ | Required | UTC instant |
| actual_money | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |


Integrity. One final proof, separate failed attempt history

Domain rule. One order has at most one successful handoff.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/release | Staff. Mode, proof and expected state → one handoff |
| POST /deliveries | Dispatcher. Order, accepted quote and provider → dispatch ID |
| POST /deliveries/{id}/attempts | Assigned rider. Proof, outcome, amount and currency → pending or verified attempt |


#### ERD-12. POS and drawers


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


#### DB-41. Terminals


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


#### DB-42. Shifts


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


#### DB-43. Sales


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


#### DB-44. Cash moves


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


#### ERD-13. Shared inventory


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


#### DB-45. Balances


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


#### DB-46. Holds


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


#### DB-47. Movements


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


#### DB-48. Stock events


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


#### ERD-14. KHQR confirmation


**KHQR confirmation · parent references**

```mermaid
erDiagram
  orders ||--o{ intents : order_id
  orders ||--o{ payments : order_id
  intents |o--o{ payments : intent_id
  orders ||--o{ payment_cases : order_id
  intents |o--o{ payment_cases : intent_id
  identities |o--o{ payment_cases : owner_id
```


| Table | Principal constraint |
| --- | --- |
| intents | Unique merchant reference and one active intent per obligation |
| callbacks | Unique provider, account and stable event identity |
| payments | Unique provider-account-transfer. Sum allocations within obligation. |
| payment_cases | One open case per discrepancy source |


#### DB-49. Intents


Table intents · KHQR confirmation · WF-14

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| provider | TEXT | Required | Provider |
| receiver_ref | TEXT | Required | Receiver ref |
| merchant_ref | TEXT | Required | Merchant ref |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |
| expires_at | TIMESTAMPTZ | Required | UTC instant |
| status | TEXT | Required | Status |


Integrity. Unique merchant reference and one active intent per obligation

Domain rule. A hash or redirect cannot authorize settlement.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |


#### DB-50. Callbacks


Table callbacks · KHQR confirmation · WF-14

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| provider | TEXT | Required | Provider |
| account_ref | TEXT | Required | Account ref |
| event_ref | TEXT | Required | Event ref |
| digest | TEXT | Required | Digest |
| received_at | TIMESTAMPTZ | Required | UTC instant |
| state | TEXT | Required | State |


Integrity. Unique provider, account and stable event identity

Domain rule. A hash or redirect cannot authorize settlement.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |


#### DB-51. Payments


Table payments · KHQR confirmation · WF-14

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| intent_id | UUID | Optional | Reference to intents |
| method | TEXT | Required | Method |
| transfer_ref | TEXT | Required | Transfer ref |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |
| verified_at | TIMESTAMPTZ | Required | UTC instant |
| status | TEXT | Required | Status |


Integrity. Unique provider-account-transfer. Sum allocations within obligation.

Domain rule. A hash or redirect cannot authorize settlement.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |


#### DB-52. Payment cases


Table payment_cases · KHQR confirmation · WF-14

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_id | UUID | Required | Reference to orders |
| intent_id | UUID | Optional | Reference to intents |
| type | TEXT | Required | Type |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| owner_id | UUID | Optional | Reference to identities |
| status | TEXT | Required | Status |
| decision | TEXT | Optional | Decision |


Integrity. One open case per discrepancy source

Domain rule. A hash or redirect cannot authorize settlement.

| Related operation | Caller and outcome |
| --- | --- |
| POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |


#### ERD-15. COD and settlements


**COD and settlements · parent references**

```mermaid
erDiagram
  deliveries ||--o{ cod_entries : delivery_id
  identities ||--o{ cod_entries : rider_id
  payments ||--o{ refunds : payment_id
  identities ||--o{ refunds : requester
  identities |o--o{ refunds : approver
  shifts ||--o{ closings : shift_id
  identities |o--o{ closings : approved_by
```


| Table | Principal constraint |
| --- | --- |
| cod_entries | Remittance references confirmed cash handoffs |
| refunds | Unique payout key. Completed plus reserved refunds never exceed allowed balance. |
| settlements | Unique merchant, provider, batch, currency and line |
| closings | Immutable approved cutoff. Adjust through subsequent events. |
| journal_lines | Require equal debits and credits per currency before export |


#### DB-53. Cod entries


Table cod_entries · COD and settlements · WF-15

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| delivery_id | UUID | Required | Reference to deliveries |
| rider_id | UUID | Required | Reference to identities |
| due | NUMERIC(20,4) | Required | Amount in recorded currency |
| collected | NUMERIC(20,4) | Required | Amount in recorded currency |
| remitted | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |


Integrity. Remittance references confirmed cash handoffs

Domain rule. A rider handoff changes custody of cash without adding sales.

| Related operation | Caller and outcome |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |


#### DB-54. Refunds


Table refunds · COD and settlements · WF-15

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| payment_id | UUID | Required | Reference to payments |
| requester | UUID | Required | Reference to identities |
| approver | UUID | Optional | Reference to identities |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| provider_ref | TEXT | Optional | Provider ref |
| state | TEXT | Required | State |


Integrity. Unique payout key. Completed plus reserved refunds never exceed allowed balance.

Domain rule. A rider handoff changes custody of cash without adding sales.

| Related operation | Caller and outcome |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |


#### DB-55. Settlements


Table settlements · COD and settlements · WF-15

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| provider | TEXT | Required | Provider |
| batch_ref | TEXT | Required | Batch ref |
| line_ref | TEXT | Required | Line ref |
| gross | NUMERIC(20,4) | Required | Amount in recorded currency |
| fees | NUMERIC(20,4) | Required | Amount in recorded currency |
| reversals | NUMERIC(20,4) | Required | Amount in recorded currency |
| net | NUMERIC(20,4) | Required | Amount in recorded currency |
| bank_ref | TEXT | Optional | Bank ref |


Integrity. Unique merchant, provider, batch, currency and line

Domain rule. A rider handoff changes custody of cash without adding sales.

| Related operation | Caller and outcome |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |


#### DB-56. Closings


Table closings · COD and settlements · WF-15

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shift_id | UUID | Required | Reference to shifts |
| cutoff_seq | BIGINT | Required | Integer value |
| expected | NUMERIC(20,4) | Required | Amount in recorded currency |
| counted | NUMERIC(20,4) | Required | Amount in recorded currency |
| variance | NUMERIC(20,4) | Required | Amount in recorded currency |
| approved_by | UUID | Optional | Reference to identities |


Integrity. Immutable approved cutoff. Adjust through subsequent events.

Domain rule. A rider handoff changes custody of cash without adding sales.

| Related operation | Caller and outcome |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |


#### DB-57. Journal lines


Table journal_lines · COD and settlements · WF-15

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| batch_ref | TEXT | Required | Batch ref |
| event_ref | TEXT | Required | Event ref |
| account | TEXT | Required | Account |
| side | TEXT | Required | Side |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |


Integrity. Require equal debits and credits per currency before export

Domain rule. A rider handoff changes custody of cash without adding sales.

| Related operation | Caller and outcome |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |


#### ERD-16. Loyalty and offers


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


#### DB-58. Wallets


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


#### DB-59. Point events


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


#### DB-60. Vouchers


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


#### DB-61. Redemptions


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


#### DB-62. Receipt claims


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


#### ERD-17. Telegram operations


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


#### DB-63. Bot bindings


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


#### DB-64. Bot updates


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


#### DB-65. Receipts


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


#### DB-66. Messages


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


#### DB-67. Outbox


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


#### ERD-18. Finance and audit


**Finance and audit · parent references**

```mermaid
erDiagram
  order_lines ||--o{ tax_lines : order_line_id
  shops ||--o{ report_runs : shop_id
  identities ||--o{ report_runs : actor_id
```


| Table | Principal constraint |
| --- | --- |
| tax_lines | Immutable original and linked adjustment rows |
| report_runs | Validate permission at request and download |
| audits | Immutable protected audit history by actor and branch |


#### DB-68. Tax lines


Table tax_lines · Finance and audit · WF-18

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| order_line_id | UUID | Required | Reference to order_lines |
| code | TEXT | Required | Code |
| rate | NUMERIC(20,10) | Required | Rate |
| basis | NUMERIC(20,4) | Required | Amount in recorded currency |
| amount | NUMERIC(20,4) | Required | Amount in recorded currency |
| currency | CHAR(3) | Required | ISO currency code |
| event_ref | TEXT | Required | Event ref |


Integrity. Immutable original and linked adjustment rows

Domain rule. Frozen exports preserve the original cutoff and scope.

| Related operation | Caller and outcome |
| --- | --- |
| POST /reports | Authorized staff. Report, scope, cutoff and filters → 202 run ID |
| GET /reports/{id}/download | Scoped requester. Format → private file or pending state |


#### DB-69. Report runs


Table report_runs · Finance and audit · WF-18

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| shop_id | UUID | Required | Reference to shops |
| actor_id | UUID | Required | Reference to identities |
| filters | JSONB | Required | Versioned and validated structure |
| cutoff | TIMESTAMPTZ | Required | UTC instant |
| state | TEXT | Required | State |
| artifact_ref | TEXT | Optional | Artifact ref |
| expires_at | TIMESTAMPTZ | Optional | UTC instant |


Integrity. Validate permission at request and download

Domain rule. Frozen exports preserve the original cutoff and scope.

| Related operation | Caller and outcome |
| --- | --- |
| POST /reports | Authorized staff. Report, scope, cutoff and filters → 202 run ID |
| GET /reports/{id}/download | Scoped requester. Format → private file or pending state |


#### DB-70. Audits


Table audits · Finance and audit · WF-18

| Column | PostgreSQL type | Presence | Meaning or reference |
| --- | --- | --- | --- |
| id | UUID | Required | Primary key |
| actor_ref | TEXT | Required | Actor ref |
| request_id | TEXT | Required | Request id |
| target_ref | TEXT | Required | Target ref |
| action | TEXT | Required | Action |
| outcome | TEXT | Required | Outcome |
| reason | TEXT | Optional | Reason |
| occurred_at | TIMESTAMPTZ | Required | UTC instant |


Integrity. Immutable protected audit history by actor and branch

Domain rule. Frozen exports preserve the original cutoff and scope.

| Related operation | Caller and outcome |
| --- | --- |
| POST /reports | Authorized staff. Report, scope, cutoff and filters → 202 run ID |
| GET /reports/{id}/download | Scoped requester. Format → private file or pending state |

### Appendix D. Workflow and exception register

| Workflow | Start | End |
| --- | --- | --- |
| Identity and access | Challenge | Duty check |
| Merchant activation | Apply | Publish |
| Catalog and assortment | Select SKU | Price |
| Printed QR entry | Scan | Start basket |
| Storefront and basket | Browse | Confirm basket |
| Delivery pricing | Locate | Accept |
| Atomic checkout | Validate | Respond |
| Company purchasing | Verify membership | Allocate |
| Order management | Receive | Complete |
| Kitchen and retail picking | Route | Aggregate |
| Collection and delivery | Assign | Release |
| POS and drawers | Validate shift | Print |
| Shared inventory | Aggregate demand | Broadcast |
| KHQR confirmation | Create intent | Publish |
| COD and settlements | Count | Freeze |
| Loyalty and offers | Verify buyer | Reconcile |
| Telegram operations | Bind | Track |
| Finance and audit | Select scope | Download |

#### WF-01. Identity and access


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


#### WF-02. Merchant activation


Only reviewed merchant and catalog versions become public.

**Merchant activation · normal sequence**

```mermaid
flowchart TB
  N0["Apply"]
  N1["Review"]
  N2["Import"]
  N3["Approve"]
  N4["Publish"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Correct the unreadable price before publication. Identical upload retries retain the first page.

| Operation | Primary contract |
| --- | --- |
| POST /merchants | Verified owner. Business details → draft application |
| POST /merchants/{id}/decision | Super Admin. Reviewed version, decision, reason → audited outcome |
| POST /shops | Approved owner. Slug and branding → storefront URL and Telegram reference |
| POST /outlets | Owner. Address, schedule, modes → scoped outlet |
| POST /catalog/imports | Owner. Private image references → 202 review job |
| POST /catalog/imports/{id}/approve | Owner. Corrected rows and revision → committed products and rejected reasons |


#### WF-03. Catalog and assortment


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


#### WF-04. Printed QR entry


A printed entry code carries no authority to move funds.

**Printed QR entry · normal sequence**

```mermaid
flowchart TB
  N0["Scan"]
  N1["Resolve token"]
  N2["Confirm table"]
  N3["Start basket"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
```


Recovery and exceptions. A retired code shows a rescan action. Rotating one table token does not invalidate other tables.

| Operation | Primary contract |
| --- | --- |
| POST /outlets/{id}/qr-links | Owner. Kind and optional table ID → printable reference |
| POST /qr-links/{id}/rotate | Owner. Reason → new token and revoked predecessor |
| GET /entry/{token} | Public. Opaque code → sanitized merchant, outlet and table context |
| GET /shops/{slug}/catalog | Public. Outlet, locale, category, search, cursor → authorized available listings |


#### WF-05. Storefront and basket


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


#### WF-06. Delivery pricing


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


#### WF-07. Atomic checkout


The checkout key is bound to the authorized caller and canonical request.

**Atomic checkout · normal sequence**

```mermaid
flowchart TB
  N0["Validate"]
  N1["Lock rows"]
  N2["Reserve"]
  N3["Commit"]
  N4["Respond"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Look up uncertain operations before another attempt. Different content under the same key is rejected.

| Operation | Primary contract |
| --- | --- |
| POST /checkout | Buyer or cashier. Accepted quote and tender → order, holds and payment state |
| GET /operations/{key} | Original authorized caller → accepted, in progress or committed result |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |


#### WF-08. Company purchasing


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


#### WF-09. Order management


Financial status never substitutes for a fulfillment decision.

**Order management · normal sequence**

```mermaid
flowchart TB
  N0["Receive"]
  N1["Check tender"]
  N2["Accept"]
  N3["Prepare"]
  N4["Complete"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. An adjusted scope requires explicit approval. A cancellation after capture creates a reviewable refund.

| Operation | Primary contract |
| --- | --- |
| GET /orders/{id} | Owner or assigned staff → role-filtered timeline and current state |
| POST /orders/{id}/transitions | Assigned actor. Event, version and reason → next valid state |
| POST /orders/{id}/issues | Staff or buyer. Affected lines and reason → case with assigned owner |


#### WF-10. Kitchen and retail picking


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


#### WF-11. Collection and delivery


One order has at most one successful handoff.

**Collection and delivery · normal sequence**

```mermaid
flowchart TB
  N0["Assign"]
  N1["Collect"]
  N2["Verify recipient"]
  N3["Record proof"]
  N4["Release"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. A missing proof leaves custody with the assigned operator. A failed COD attempt cannot produce cash collected.

| Operation | Primary contract |
| --- | --- |
| POST /orders/{id}/release | Staff. Mode, proof and expected state → one handoff |
| POST /deliveries | Dispatcher. Order, accepted quote and provider → dispatch ID |
| POST /deliveries/{id}/attempts | Assigned rider. Proof, outcome, amount and currency → pending or verified attempt |
| POST /webhooks/courier | Approved partner. Authenticated external event → durable acknowledgment |


#### WF-12. POS and drawers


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


#### WF-13. Shared inventory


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


#### WF-14. KHQR confirmation


A hash or redirect cannot authorize settlement.

**KHQR confirmation · normal sequence**

```mermaid
flowchart TB
  N0["Create intent"]
  N1["Notify"]
  N2["Verify"]
  N3["Allocate"]
  N4["Publish"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Expired attempts leave late funds under review. A paid result for another merchant is quarantined.

| Operation | Primary contract |
| --- | --- |
| POST /orders/{id}/khqr | Buyer or cashier. Active obligation → intent, QR reference, expiry |
| POST /webhooks/payway | Partner. Authenticated pushback → contractual acknowledgment after inbox commit |
| GET /payments/{id}/status | Order owner or scoped staff. Attempt ID → safe verified state |
| POST /payments/{id}/inquire | Authorized worker or finance. Reference → queued status inquiry |


#### WF-15. COD and settlements


A rider handoff changes custody of cash without adding sales.

**COD and settlements · normal sequence**

```mermaid
flowchart TB
  N0["Count"]
  N1["Compare"]
  N2["Investigate"]
  N3["Approve"]
  N4["Freeze"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Independent review is required for a variance. Partial remittance retains the unremitted balance.

| Operation | Primary contract |
| --- | --- |
| POST /cod/remittances | Cashier. Rider, collection references, counted cash → posted handoff and shortage |
| POST /payments/{id}/refunds | Authorized requester. Amount, lines, reason → pending approval |
| POST /refunds/{id}/approve | Independent reviewer. Evidence and version → reserved payout task |
| POST /shifts/{id}/close | Cashier. Blind count and cutoff → variance report |
| POST /closings/{id}/approve | Owner or finance. Explanation and verified cutoff → frozen statement |
| POST /settlements/import | Finance. Approved batch and checksum → matching results |


#### WF-16. Loyalty and offers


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


#### WF-17. Telegram operations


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


#### WF-18. Finance and audit


Frozen exports preserve the original cutoff and scope.

**Finance and audit · normal sequence**

```mermaid
flowchart TB
  N0["Select scope"]
  N1["Set cutoff"]
  N2["Generate"]
  N3["Verify"]
  N4["Download"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
```


Recovery and exceptions. Revalidate active assignment on download. An exported CSV matches ledger totals and protects formula-like text.

| Operation | Primary contract |
| --- | --- |
| POST /reports | Authorized staff. Report, scope, cutoff and filters → 202 run ID |
| GET /reports/{id}/download | Scoped requester. Format → private file or pending state |

### Appendix E. Screen and interaction specifications

The following wireframes show data hierarchy and the primary action in the English review locale. The production default is Khmer. All amount labels and action text must support translation. The bilingual acceptance tests apply independently of these layouts.

#### UI-01. Sign in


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

#### UI-02. Review menu


**UI-02 · Merchant activation — Review menu**

| Field | Example |
|---|---|
| Upload | Two photos |
| Extracted | 12 rows |
| Review | 1 needs review |
| Workspace | Merchant activation |
| **Primary action** | **Review draft** |


Correct the unreadable price before publication.

Relevant operations. API-006, API-007, API-008, API-009, API-010, API-011.

#### UI-03. Choose a drink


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

#### UI-04. Confirm location


**UI-04 · Printed QR entry — Confirm location**

| Field | Example |
|---|---|
| Store | Chan Cafe |
| Outlet | PP01 |
| Location | Table T07 |
| Workspace | Printed QR entry |
| **Primary action** | **Confirm table** |


A retired code shows a rescan action.

Relevant operations. API-012, API-013, API-014, API-015.

#### UI-05. Review basket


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

#### UI-06. Confirm delivery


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

#### UI-07. Place order


**UI-07 · Atomic checkout — Place order**

| Field | Example |
|---|---|
| Quote | Quote Q17 |
| Tender | KHQR |
| Amount due | KHR 21,000 |
| Workspace | Atomic checkout |
| **Primary action** | **Place order** |


Look up uncertain operations before another attempt.

Relevant operations. API-022, API-023, API-024.

#### UI-08. Review purchase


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

#### UI-09. Accept order


**UI-09 · Order management — Accept order**

| Field | Example |
|---|---|
| Order | O17 |
| Payment | Verified |
| Promise | Due 12:25 |
| Workspace | Order management |
| **Primary action** | **Accept order** |


An adjusted scope requires explicit approval.

Relevant operations. API-024, API-025, API-064.

#### UI-10. Station queue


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

#### UI-11. Release order


**UI-11 · Collection and delivery — Release order**

| Field | Example |
|---|---|
| Order | O17 |
| Identity | Recipient verified |
| Evidence | Proof pending |
| Workspace | Collection and delivery |
| **Primary action** | **Verify proof** |


A missing proof leaves custody with the assigned operator.

Relevant operations. API-029, API-030, API-031, API-032.

#### UI-12. Record cash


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

#### UI-13. Check availability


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

#### UI-14. Check KHQR


**UI-14 · KHQR confirmation — Check KHQR**

| Field | Example |
|---|---|
| Attempt | P17 |
| Total | KHR 21,000 |
| Provider status | Pending inquiry |
| Workspace | KHQR confirmation |
| **Primary action** | **Check status** |


Expired attempts leave late funds under review.

Relevant operations. API-038, API-039, API-040, API-041.

#### UI-15. Close shift


**UI-15 · COD and settlements — Close shift**

| Field | Example |
|---|---|
| Expected | Expected 147,000 |
| Counted | Counted 146,000 |
| Variance | Short 1,000 |
| Workspace | COD and settlements |
| **Primary action** | **Review variance** |


Independent review is required for a variance.

Relevant operations. API-043, API-044, API-045, API-046, API-047, API-048.

#### UI-16. Rewards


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

#### UI-17. Notice history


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

#### UI-18. Export sales


**UI-18 · Finance and audit — Export sales**

| Field | Example |
|---|---|
| Outlet | PP01 |
| Currency | KHR |
| Period | Local day |
| Workspace | Finance and audit |
| **Primary action** | **Request export** |


Revalidate active assignment on download.

Relevant operations. API-060, API-061.

### Appendix F. Accounting and shift reconciliation

Examples are proposed control mappings pending accountant approval. Recognize each service once. Preserve separate tax or courier liabilities where applicable.

| Event | Debit | Credit |
|---|---|---|
| O17 verified QR prepayment | Provider clearing KHR 21,000 | Customer advances KHR 21,000 |
| O17 fulfilled with illustrative zero tax and merchant delivery | Customer advances KHR 21,000 | Merchandise KHR 18,000 plus delivery KHR 3,000 |
| Separate COD delivery | Rider receivable KHR 21,000 | Sales and delivery KHR 21,000 |
| Partial remittance | Drawer KHR 20,000 | Rider receivable KHR 20,000 |
| Settlement after recorded refunds | Bank KHR 47,500 and fee expense KHR 500 | Provider clearing KHR 48,000 |
| Company invoice | Company receivable USD 120 | Wholesale revenue USD 120 |
| Partial receipt | Bank USD 70 | Company receivable USD 70 |

Shift KK17 starts with KHR 100,000. Customers tender 35,000 cash, receive 5,000 change and receive 3,000 in cash refunds. A rider remits 20,000 against 21,000 collected. Expected cash is 100,000 + 35,000 − 5,000 − 3,000 + 20,000 = 147,000. Counted cash of 146,000 produces a 1,000 shortage. The rider separately owes 1,000. Neither variance offsets the other. A QR batch of 50,000 gross less 2,000 refunds and 500 fees produces 47,500 expected bank credit and zero drawer cash.

### Appendix G. Numbering and business rules

Use permanent UUIDs internally and opaque public access tokens. PP01-ORD-20261214-000017 is abbreviated O17. Keep quotes, station tickets, transfers, refunds, shifts, dispatches and receipts distinct. Copies retain the source number and carry a copy sequence. Never recycle revoked table tokens or voided receipts.

| Rule | Scope | Decision or test |
| --- | --- | --- |
| BR-01A | Identity and access | One verified subject may hold several grants. Revoke only the designated session family. |
| BR-01B | Identity and access | An expired code must never be consumed. |
| BR-02A | Merchant activation | Only reviewed merchant and catalog versions become public. |
| BR-02B | Merchant activation | Identical upload retries retain the first page. |
| BR-03A | Catalog and assortment | A component revision expands to positive base units before stock checks. |
| BR-03B | Catalog and assortment | A retired SKU remains on historical receipts. |
| BR-04A | Printed QR entry | A printed entry code carries no authority to move funds. |
| BR-04B | Printed QR entry | Rotating one table token does not invalidate other tables. |
| BR-05A | Storefront and basket | An uncommitted cart has no inventory reservation. |
| BR-05B | Storefront and basket | Moving a basket never changes its merchant silently. |
| BR-06A | Delivery pricing | A valid quote includes exactly one delivery strategy. |
| BR-06B | Delivery pricing | At 4,200 metres the independent distance fixture costs KHR 3,500. |
| BR-07A | Atomic checkout | The checkout key is bound to the authorized caller and canonical request. |
| BR-07B | Atomic checkout | Different content under the same key is rejected. |
| BR-08A | Company purchasing | Lock credit exposure and stock in the same commitment. |
| BR-08B | Company purchasing | Ten cases of six require sixty available units. |
| BR-09A | Order management | Financial status never substitutes for a fulfillment decision. |
| BR-09B | Order management | A cancellation after capture creates a reviewable refund. |
| BR-10A | Kitchen and retail picking | A worker cannot complete an unchecked mandatory line. |
| BR-10B | Kitchen and retail picking | A duplicate claim returns the current operator. |
| BR-11A | Collection and delivery | One order has at most one successful handoff. |
| BR-11B | Collection and delivery | A failed COD attempt cannot produce cash collected. |
| BR-12A | POS and drawers | A reprint has zero accounting effect. |
| BR-12B | POS and drawers | Cash after change adds KHR 21,000. |
| BR-13A | Shared inventory | Holds reduce availability without creating a physical issue. |
| BR-13B | Shared inventory | A second expiry worker cannot release twice. |
| BR-14A | KHQR confirmation | A hash or redirect cannot authorize settlement. |
| BR-14B | KHQR confirmation | A paid result for another merchant is quarantined. |
| BR-15A | COD and settlements | A rider handoff changes custody of cash without adding sales. |
| BR-15B | COD and settlements | Partial remittance retains the unremitted balance. |
| BR-16A | Loyalty and offers | Apply the points floor to net eligible merchandise. |
| BR-16B | Loyalty and offers | A confirmed partial refund reverses only affected points. |
| BR-17A | Telegram operations | Chat membership alone cannot grant an order action. |
| BR-17B | Telegram operations | A repeated Telegram update performs one action. |
| BR-18A | Finance and audit | Frozen exports preserve the original cutoff and scope. |
| BR-18B | Finance and audit | An exported CSV matches ledger totals and protects formula-like text. |

### Appendix H. Lifecycle and transition guards

| Record | Normal path | Exception control |
|---|---|---|
| Merchant | Draft → submitted → approved → active | Rejected applications can be revised. Suspension blocks new orders. |
| Quote | Priced → accepted → committed | Pin changes, expiry or changed terms require fresh approval |
| Reservation | Held → allocated → consumed | Uncommitted expiry releases once. Allocated stock no longer expires on the checkout timer. |
| Payment | Created → pending → verified → applied | Late evidence opens a separate case. Refunds have independent states. |
| Order | Submitted → accepted → preparing → ready → handed off → completed | Cancellation requires stage and tender checks. Commercial orders may physically complete with approved receivables. |
| Ticket | Queued → claimed → working → checked → complete | Blocked work requires a recorded remedy |
| Delivery | Requested → assigned → collected → in transit → delivered | Failed attempt leads to authorized retry or return with custody evidence |
| COD | Due → collected → partially remitted → reconciled | Retain rider, order and finance owner on discrepancy |
| Refund | Requested → approved → submitted → confirmed | Unknown outcomes retain reserved funds. Release only on definitive failure. |
| Shift | Open → counted → reviewed → closed | Post later differences as linked adjustments |

#### Physical issue points

For a confirmed prepaid order, allocate stock when payment verifies within the hold. For allowed COD or counter payment, allocate at merchant acceptance within the hold. For pre-approved company credit, allocate only after the account and PO are validated. Issue recipe components at preparation start, retail items at confirmed pick and direct counter goods at committed sale. A cancellation after issue requires a disposition record. Restore only inspected saleable units through a linked movement.

### Appendix I. Synthetic acceptance dataset and test register

All examples are fictional. Reset independent cases. At PP01 Chan Lina selects two C1 iced lattes at KHR 8,000 and one S1 snack at KHR 4,000. Voucher V2 removes 2,000 from merchandise. Z1 adds 3,000 delivery. O17 totals 21,000 at illustrative zero tax. Pickup totals 18,000. Z2 gives 23,000. A separate T07 guest can claim the paid receipt once.
Company B2 has USD 200 credit, USD 80 already open, ten-case minimum, six units per case and USD 12 case price. PO17 requests ten cases. Stock demand is 60 units and commitment is USD 120. After a USD 70 payment, exposure is USD 130 and remaining credit USD 70. A 59-unit opening balance must fail without reserving credit.

#### AT group 01. Identity and access


Exercise WF-01 with the actor scopes in Section 2.2. One verified subject may hold several grants. Revoke only the designated session family.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-001 | The system shall verify Cambodian phone possession using a purpose-bound OTP. | Two retries for one verified number resolve to one identity. |
| AT-002 | The system shall limit OTP requests and consume codes once. | Request four within 60 seconds. The fourth returns 429. A code at 180 seconds fails. |
| AT-003 | The system shall validate Telegram Mini App launch data on the server. | A modified payload or a launch older than 300 seconds creates no session. |
| AT-004 | The system shall require proof of both identities before linking channels. | A matching username alone never links accounts. |
| AT-005 | The system shall revoke device sessions and refresh families when access ends. | The first protected request after removal fails. |


Exception check. A forwarded login or stale code grants no access. An expired code must never be consumed.

#### AT group 02. Merchant activation


Exercise WF-02 with the actor scopes in Section 2.2. Only reviewed merchant and catalog versions become public.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-006 | The system shall save resumable owner applications with legal and display names. | After interruption the applicant sees the original draft and completed fields. |
| AT-007 | The system shall record the reviewer, outcome, time and reason of business screening. | Rejected applications cannot publish and previous decisions survive resubmission. |
| AT-008 | The system shall allocate a unique branded shop slug and Telegram reference. | Concurrent claims for one slug produce only one owner. |
| AT-009 | The system shall configure branch hours, supported fulfillment modes and service cutoffs. | Disabling SR01 delivery leaves PP01 pickup available. |
| AT-010 | The system shall bind cashier, kitchen and rider duties to authorized outlets and periods. | An expired PP01 cashier cannot read SR01 receipts. |
| AT-011 | The system shall take smartphone menu or product photos into private storage. | A two-page upload resumes after the second image fails without duplicating the first. |
| AT-012 | The system shall extract editable candidates with low-confidence flags and manual fallback. | An unreadable price blocks that row and manual correction enables review. |
| AT-013 | The system shall require owner approval before publishing imported rows. | Replaying approval creates no duplicate products. |
| AT-014 | The system shall gate store activation on merchant approval, outlet, valid items and tender configuration. | Missing receiving details keep KHQR disabled while approved cash modes remain available. |
| AT-015 | The system shall support outlet pause and controlled reopening. | A paused shop rejects new orders and preserves the five accepted tickets. |
| AT-016 | The system shall require independent approval for settlement destination changes. | The requesting owner cannot activate a new receiver using their own second role. |


Exception check. Correct the unreadable price before publication. Identical upload retries retain the first page.

#### AT group 03. Catalog and assortment


Exercise WF-03 with the actor scopes in Section 2.2. A component revision expands to positive base units before stock checks.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-017 | The system shall maintain Khmer and English item names, categories, photos and descriptions. | Changing language retains SKU, cart and outlet. |
| AT-018 | The system shall assign unique merchant SKU codes and active barcodes. | A duplicate barcode for two active variants fails. |
| AT-019 | The system shall track sizes, colours and sale units separately. | Black M can sell out while black L stays visible. |
| AT-020 | The system shall configure required and optional modifier groups. | A drink requiring one size rejects both zero and two sizes. |
| AT-021 | The system shall map each recipe or pack to versioned stock components. | Two six-unit packs demand twelve base units. |
| AT-022 | The system shall maintain effective outlet prices with currency and revision. | Overlapping active rates for the same outlet, SKU, currency and tier fail. |
| AT-023 | The system shall retain the purchased product and price snapshot. | Retiring an item leaves its historical receipt unchanged. |
| AT-024 | The system shall restrict unapproved pharmacy merchandise from browsing and checkout. | A direct request for a restricted SKU cannot add it to a cart. |


Exception check. Disable unavailable modifier combinations. A retired SKU remains on historical receipts.

#### AT group 04. Printed QR entry


Exercise WF-04 with the actor scopes in Section 2.2. A printed entry code carries no authority to move funds.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-025 | The system shall generate unique revocable shop QR codes for printing. | Two outlets scan to their own storefronts with the correct branding. |
| AT-026 | The system shall generate table QR codes bound to one outlet and table. | T07 at PP01 resolves to PP01 even when SR01 also has T07. |
| AT-027 | The system shall show the resolved shop, branch and table before confirmation. | A substituted table identifier is rejected at checkout. |
| AT-028 | The system shall rotate or revoke printed codes without changing accepted orders. | An old code displays a rescan instruction after rotation. |
| AT-029 | The system shall separate shop entry codes from fixed-amount payment QR codes. | Scanning a storefront link cannot initiate a financial allocation. |
| AT-030 | The system shall support product visibility overrides and scheduled availability. | A breakfast item disappears at cutoff without removing its historical sales. |
| AT-031 | The system shall validate catalog imports for duplicates and invalid units. | Two rows sharing a SKU require a decision before publication. |
| AT-032 | The system shall let owners preview the customer page before activation. | An incomplete draft remains inaccessible through its public URL. |


Exception check. A retired code shows a rescan action. Rotating one table token does not invalidate other tables.

#### AT group 05. Storefront and basket


Exercise WF-05 with the actor scopes in Section 2.2. An uncommitted cart has no inventory reservation.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-033 | The system shall serve the same shop on browser, Flutter and Telegram Mini App. | Each surface returns matching active SKU IDs and price revisions. |
| AT-034 | The system shall allow a visitor to order without installing the branded application. | A QR opens a browser storefront and can reach checkout. |
| AT-035 | The system shall support Khmer and English search with category filters. | Configured synonyms return the same eligible outlet SKU. |
| AT-036 | The system shall limit each cart to one merchant outlet and currency. | A new shop prompts a separate cart and preserves the prior one. |
| AT-037 | The system shall retain a cart under an opaque guest scope or verified account. | A different guest session cannot retrieve it by cart ID. |
| AT-038 | The system shall save selected modifiers and enforce allowed quantities. | A tampered option value fails server validation. |
| AT-039 | The system shall leave inventory unreserved until checkout commitment. | Adding the last unit to three carts leaves ATP unchanged. |
| AT-040 | The system shall identify unavailable items in an existing basket. | A sold-out line stays marked unavailable with a remove action. Other lines survive. |
| AT-041 | The system shall require explicit acceptance after repricing. | A changed price returns PRICE_CHANGED and the new total before any charge. |


Exception check. Preserve available lines after a stock conflict. Moving a basket never changes its merchant silently.

#### AT group 06. Delivery pricing


Exercise WF-06 with the actor scopes in Section 2.2. A valid quote includes exactly one delivery strategy.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-042 | The system shall offer table service, pickup or delivery only where enabled. | A pickup quote includes no delivery fee. |
| AT-043 | The system shall capture a Google Maps pin and a delivery landmark. | A buyer refusing GPS can place a pin manually. |
| AT-044 | The system shall resolve eligible zone and fee on the server. | A Z1 pin costs KHR 3,000. An unsupported pin offers pickup instead. |
| AT-045 | The system shall invalidate an accepted fee when the pin changes. | Moving from Z1 to Z2 changes KHR 21,000 to KHR 23,000 and needs fresh acceptance. |
| AT-046 | The system shall calculate a signed or server-held quote with a bounded lifetime. | A 120-second-old quote must be refreshed under the pilot profile. |


Exception check. A changed pin requires renewed acceptance. At 4,200 metres the independent distance fixture costs KHR 3,500.

#### AT group 07. Atomic checkout


Exercise WF-07 with the actor scopes in Section 2.2. The checkout key is bound to the authorized caller and canonical request.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-047 | The system shall atomically commit order, stock, voucher and credit reservations. | An unavailable add-on leaves no partial holds or order. |
| AT-048 | The system shall recover checkout by operation key. | Two identical retries return the same order. A different body under that key returns 409. |


Exception check. Look up uncertain operations before another attempt. Different content under the same key is rejected.

#### AT group 08. Company purchasing


Exercise WF-08 with the actor scopes in Section 2.2. Lock credit exposure and stock in the same commitment.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-049 | The system shall maintain verified company accounts and restricted price lists. | A consumer cannot read a company rate through a copied URL. |
| AT-050 | The system shall enforce case minimums and base-unit conversion. | Ten cases of six require 60 units and fail with 59 available. |
| AT-051 | The system shall validate purchase references and company approval ceilings. | A USD 120 request above a USD 100 personal limit needs a different authorized approver. |
| AT-052 | The system shall serialize available trade credit with checkout. | USD 80 open plus USD 120 meets a USD 200 limit. A simultaneous additional dollar fails. |
| AT-131 | The system shall create a receivable when approved business goods are fulfilled. | A USD 120 commitment converts to USD 120 outstanding without double counting. |
| AT-132 | The system shall allocate partial company receipts and generate statements by period. | USD 80 opening plus 120 billed less 70 paid closes at USD 130. |


Exception check. Do not reveal company pricing to consumer accounts. Ten cases of six require sixty available units.

#### AT group 09. Order management


Exercise WF-09 with the actor scopes in Section 2.2. Financial status never substitutes for a fulfillment decision.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-053 | The system shall assign one immutable merchant order number and channel reference. | An identical checkout retry creates no second ticket. |
| AT-054 | The system shall keep fulfillment, tender and exception status independent. | A delayed bot alert cannot undo a confirmed payment. |
| AT-055 | The system shall gate preparation by verified payment or approved deferred method. | A KHQR order awaiting verification stays off the actionable station queue. |
| AT-056 | The system shall let staff accept or reject eligible orders with a reason and promise. | Rejecting an already captured order opens a refund case. |
| AT-070 | The system shall preserve a sequence of order transitions and customer-safe history. | A client missing event 4 retrieves it before applying event 5. |
| AT-071 | The system shall cancel in accordance with progress and tender status. | Unstarted work releases holds. Prepared goods need disposition review. |
| AT-072 | The system shall protect final release against competing collection attempts. | Concurrent rider and counter actions yield at most one authorized handoff. |


Exception check. An adjusted scope requires explicit approval. A cancellation after capture creates a reviewable refund.

#### AT group 10. Kitchen and retail picking


Exercise WF-10 with the actor scopes in Section 2.2. A worker cannot complete an unchecked mandatory line.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-057 | The system shall split one order into station-specific kitchen, bar and packing work. | A drink and snack assigned to separate stations yield two linked tickets. |
| AT-058 | The system shall show quantities, buyer-approved options, table and preparation deadline. | The kitchen sees less sugar and T07 without a private address. |
| AT-059 | The system shall claim a station ticket with version control. | Two operators tapping Start produce one responsible operator. |
| AT-060 | The system shall verify retail picks by SKU or barcode. | Scanning size L cannot fulfill a size M order. |
| AT-061 | The system shall hold readiness until every required line and station is complete. | An unfinished packing ticket blocks the ready transition. |
| AT-062 | The system shall record shortages and obtain consent for changed scope. | An absent snack never causes a silent substitution or additional charge. |
| AT-063 | The system shall record promised-time changes and send a revised ETA. | The original promise remains visible in performance reporting. |


Exception check. One incomplete ticket blocks readiness. A duplicate claim returns the current operator.

#### AT group 11. Collection and delivery


Exercise WF-11 with the actor scopes in Section 2.2. One order has at most one successful handoff.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-064 | The system shall validate a scoped one-time pickup token and clearance. | Two scans produce exactly one collection and no duplicate points. |
| AT-065 | The system shall record table handoff against the confirmed table. | An order assigned to T07 cannot be served to T08 without an audited change. |
| AT-066 | The system shall dispatch to an internal rider or approved third party using one external job key. | A courier timeout triggers lookup before another booking. |
| AT-067 | The system shall revoke prior access on rider reassignment. | The former rider cannot retrieve the next destination view. |
| AT-068 | The system shall capture proof and actual tender at handoff. | A COD shortage prevents ordinary completion and opens a case. |
| AT-069 | The system shall record failed attempts and return custody. | An absent recipient creates no false delivery or cash collection. |


Exception check. A missing proof leaves custody with the assigned operator. A failed COD attempt cannot produce cash collected.

#### AT group 12. POS and drawers


Exercise WF-12 with the actor scopes in Section 2.2. A reprint has zero accounting effect.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-073 | The system shall pair the terminal to one branch and printer profile. | A revoked terminal cannot submit its next sale. |
| AT-074 | The system shall open one drawer shift per terminal and currency with an opening float. | A second simultaneous opening is rejected. |
| AT-075 | The system shall support barcode lookup, touch selection and validated counter discounts. | A cashier lacking override authority cannot change the tariff. |
| AT-087 | The system shall allow disconnected drafts but prevent final shared-stock commitments offline. | Two isolated devices cannot both mark the last unit sold. |
| AT-102 | The system shall track pay-at-counter receipts, change and operator. | KHR 25,000 received less KHR 4,000 change adds KHR 21,000 to the drawer. |


Exception check. A print failure offers a copy of the existing sale. Cash after change adds KHR 21,000.

#### AT group 13. Shared inventory


Exercise WF-13 with the actor scopes in Section 2.2. Holds reduce availability without creating a physical issue.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-076 | The system shall commit POS sales against the same locked balances as online sales. | When both request the final unit exactly one wins. |
| AT-077 | The system shall calculate ATP as on hand less active holds, blocked units and buffer. | Ten minus two held, one blocked and one buffer yields six available. |
| AT-078 | The system shall lock affected components in deterministic order. | Two reversed-order baskets cannot leave a partial reservation. |
| AT-079 | The system shall convert holds to physical issues exactly once at the approved issue point. | Issuing two held units from ten leaves eight on hand and zero held for that order. |
| AT-080 | The system shall release unconverted holds once on eligible cancellation or expiry. | Two expiry workers cannot produce negative held quantities. |
| AT-081 | The system shall warn staff at the low threshold and optionally hide low items. | At two available, threshold two triggers the configured warning and hide policy. |
| AT-082 | The system shall hide zero-ATP variants automatically across all surfaces. | A zero variant disappears from new sale choices and stays flagged in existing carts. |
| AT-083 | The system shall republish eligible stock after receipts or reversals. | A manual suspension survives replenishment. |
| AT-084 | The system shall append one ordered stock outbox event per committed balance revision. | A failed commit emits no new stock event. |
| AT-085 | The system shall repair event gaps with a current snapshot. | Revision 44 after 42 triggers recovery. A delayed 43 cannot overwrite 44. |
| AT-086 | The system shall recover a sale after print or connection failure. | A marked receipt copy leaves sales, cash and stock unchanged. |
| AT-088 | The system shall preserve reason and approval for count differences and shrinkage. | A count below committed holds triggers an allocation case without erasing holds. |


Exception check. Stale snapshots trigger refresh before committing. A second expiry worker cannot release twice.

#### AT group 14. KHQR confirmation


Exercise WF-14 with the actor scopes in Section 2.2. A hash or redirect cannot authorize settlement.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-089 | The system shall generate a dynamic KHQR from the server-calculated amount, currency, receiver and unique intent. | O17 produces a fixed KHR 21,000 request for the configured merchant. |
| AT-090 | The system shall reuse an existing valid intent on identical retry. | Refreshing the screen never extends the original payment deadline. |
| AT-091 | The system shall show payee, amount, currency and countdown with same-device fallback where approved. | Returning from a bank app leaves the intent pending until trusted verification. |
| AT-092 | The system shall authenticate the contracted payment callback before acknowledging it. | A tampered signature creates no allocation. |
| AT-093 | The system shall persist a deduplicated callback inbox and inquiry task before success acknowledgment. | A crash after acknowledgment leaves a recoverable task. |
| AT-094 | The system shall confirm terminal payment using provider transaction inquiry. | A callback indicating success but an inquiry still pending cannot mark paid. |
| AT-095 | The system shall match receiver, reference, amount and currency exactly. | KHR 20,000 against KHR 21,000 is quarantined. |
| AT-096 | The system shall apply a verified transfer only once and emit the receipt and OMS events in the same commit. | Two concurrent workers create one allocation and one receipt event. |
| AT-097 | The system shall prohibit screenshots and client redirects as payment evidence. | A screenshot alone leaves the full amount outstanding. |
| AT-098 | The system shall poll for missing notifications through the approved inquiry adapter. | A successful lookup can settle the order even when the callback is delayed. |
| AT-099 | The system shall expire the QR display at the server deadline and apply the reconciliation grace policy. | At second 120 the QR hides. At 150 unresolved unconverted holds release once. |
| AT-100 | The system shall route late or duplicate captured funds to independent review. | If the unit was resold the earlier order remains unfulfilled and receives one case. |
| AT-101 | The system shall prevent a competing tender while electronic funds are unresolved. | A switch to cash cannot create an unreviewed second payment. |


Exception check. Expired attempts leave late funds under review. A paid result for another merchant is quarantined.

#### AT group 15. COD and settlements


Exercise WF-15 with the actor scopes in Section 2.2. A rider handoff changes custody of cash without adding sales.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-103 | The system shall track COD by rider and order independently of drawer cash. | KHR 21,000 collected creates a rider liability with no immediate drawer increase. |
| AT-104 | The system shall record a counted remittance against a named shift. | KHR 20,000 handed in leaves KHR 1,000 rider liability. |
| AT-105 | The system shall require an independent approver and cumulative refund cap. | KHR 3,000 cannot be refunded if only KHR 2,000 remains eligible. |
| AT-106 | The system shall reserve the refundable balance during uncertain payouts. | A timed-out refund stays pending until inquiry and cannot be duplicated. |
| AT-107 | The system shall match provider gross payments, refunds, fees and bank deposits. | KHR 50,000 less 2,000 and 500 produces KHR 47,500 expected credit. |
| AT-108 | The system shall calculate drawer variance and freeze the approved shift cutoff. | KHR 146,000 counted against KHR 147,000 expected records minus KHR 1,000. |


Exception check. Independent review is required for a variance. Partial remittance retains the unremitted balance.

#### AT group 16. Loyalty and offers


Exercise WF-16 with the actor scopes in Section 2.2. Apply the points floor to net eligible merchandise.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-109 | The system shall bind a wallet to one merchant and verified buyer with explicit permission. | Web and Telegram linked to one subject show one wallet. |
| AT-110 | The system shall issue an expiring guest receipt claim after a paid walk-in sale. | Two users racing to redeem one reference produce a single owner. |
| AT-111 | The system shall reward eligible merchandise only after payment and completed handoff. | KHR 18,000 eligible earns 18 points at the pilot rate. |
| AT-112 | The system shall reverse only the affected rewards following a confirmed refund. | A KHR 3,000 eligible refund leaves 15 of the original 18 points. |
| AT-113 | The system shall prevent concurrent double spending of wallet points. | Two requests spending the final 10 points yield one authorized hold. |
| AT-114 | The system shall configure voucher period, quota, eligible lines, minimum and stacking. | The KHR 2,000 example voucher excludes delivery and cannot stack with another exclusive offer. |
| AT-115 | The system shall reserve the last available voucher use in the checkout transaction. | Two concurrent claims produce one hold and one explicit conflict. |
| AT-116 | The system shall release or finalize benefit holds according to the order outcome. | An expired unpaid checkout restores one voucher use once. |


Exception check. A claimed receipt cannot earn a second award. A confirmed partial refund reverses only affected points.

#### AT group 17. Telegram operations


Exercise WF-17 with the actor scopes in Section 2.2. Chat membership alone cannot grant an order action.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-117 | The system shall verify staff group control with a short-lived binding challenge. | An expired forwarded link cannot bind another shop. |
| AT-118 | The system shall verify Telegram webhook origin and deduplicate bot updates. | Two deliveries of one update produce one command. |
| AT-119 | The system shall send structured group alerts for actionable orders. | The staff group sees branch, order, items, mode, tender state and deadline without the buyer's phone. |
| AT-120 | The system shall authorize every staff action independently of group membership. | A forwarded button fails for an unassigned actor. |
| AT-121 | The system shall send private buyer updates after confirmed transitions. | An opted-in buyer receives the ready event once per logical revision. |
| AT-122 | The system shall suppress obsolete messages and handle blocked bots. | A delayed preparing event cannot supersede delivered status. Order history remains available. |
| AT-123 | The system shall provide bilingual digital receipts through Telegram and authenticated history. | A paid table order shows both languages, order number, totals and masked tender. |
| AT-124 | The system shall require ownership and expiry checks for receipt retrieval. | A forwarded link cannot disclose a receipt to another buyer. |


Exception check. A blocked bot leaves private web retrieval available. A repeated Telegram update performs one action.

#### AT group 18. Finance and audit


Exercise WF-18 with the actor scopes in Section 2.2. Frozen exports preserve the original cutoff and scope.

| Test | Action or constraint | Required observation |
| --- | --- | --- |
| AT-125 | The system shall report gross sales, discounts, fees, refunds and net by channel and outlet. | A PP01 report omits SR01 and reconciles to posted lines. |
| AT-126 | The system shall report order funnel, fulfillment mode and elapsed time. | One completed pickup appears once in both source and mode views. |
| AT-127 | The system shall show stockouts, low stock and count differences by SKU. | A hidden variant appears on the authorized exception report. |
| AT-128 | The system shall separate shift cash, rider balances, verified KHQR and bank settlements. | A rider remittance never increases revenue. |
| AT-129 | The system shall retain effective tax basis, rate, exemption decision and rounding per line. | An illustrative exclusive 10% on KHR 10,000 yields KHR 1,000 tax. |
| AT-130 | The system shall export UTF-8 sales and tax detail with safe text fields and immutable source IDs. | Imported totals equal the filtered report and Khmer descriptions survive. |
| AT-133 | The system shall restrict report generation and retrieval to current assignments. | A revoked employee cannot use an older export link. |
| AT-134 | The system shall preserve audit evidence for approvals, overrides, denials and corrections. | A prohibited cross-shop request leaves a denial without private content. |
| AT-135 | The system shall use local business cutoff and currency-specific totals. | A transfer at local midnight falls into the next day and USD is never summed directly with KHR. |
| AT-136 | The system shall link post-close corrections to their original entries. | A later refund appears as a new dated adjustment and the frozen report remains reproducible. |


Exception check. Revalidate active assignment on download. An exported CSV matches ledger totals and protects formula-like text.

### Appendix J. Integration and environment readiness

| Gate | Evidence required before activation | Owner |
|---|---|---|
| Payments | Merchant entitlement, exact product version, callback signature fixtures, inquiry access, limits, replay tests, refund and settlement files | Finance and integration lead |
| Telegram | Bot ownership, allowed origins, Mini App launch, validated secrets, group pairing and private opt-in | Product and security |
| Maps | Approved key restrictions, billing quota, zone polygons, boundary tests and partner display terms | Dispatch |
| Courier | Reference lookup, state map, proof requirements, COD rules and escalation contact | Operations |
| Hardware | Scanner profiles, Khmer font proof, receipt copies and device revocation | Branch manager |
| Privacy | Data inventory, consent wording, approved retention, access reviews and incident contact | Privacy lead |

### Appendix K. Receipt, alert and reporting requirements

Each receipt displays Khmer first and English second. Include merchant identity, branch, transaction number, time, quantity, options, per-line price, offer, fee, tax, total, tender, masked payment reference, balance and support channel. Mark copies, reversals and open COD balances clearly. For Telegram show only an authorized link in private chat.

| ID | Report | Derivation | Source records |
| --- | --- | --- | --- |
| RPT-01 | Authentication health | Count challenges and successful consumption separately by channel and outcome. | identities, challenges, sessions, grants |
| RPT-02 | Onboarding conversion | Approved merchants divided by submitted merchants in the cohort, excluding repeat applications. | merchants, shops, outlets, catalog_imports |
| RPT-03 | Assortment exceptions | Count inactive, zero-ATP and policy-hidden variants separately per outlet. | products, skus, modifiers, components, prices |
| RPT-04 | Table conversion | Completed table visits divided by valid visits. Exclude revoked scans. | dining_tables, qr_links, visits |
| RPT-05 | Cart conversion | Distinct committed baskets divided by distinct started baskets for the same merchant and period. | carts, cart_lines |
| RPT-06 | Zone performance | Count accepted quotes and completed deliveries per zone revision with fee totals. | zones, addresses, quotes |
| RPT-07 | Checkout conflicts | Count failed commitments by reason and distinguish recovered retries. | checkouts, operation_keys |
| RPT-08 | Receivable aging | Group remaining invoice balances by currency and due-date bucket. Credits are separate adjustments. | business_accounts, company_members, contract_prices, purchase_orders, receivables, allocations, statements |
| RPT-09 | Order outcome | Count distinct orders by source and final disposition. Show cancellation reasons separately. | orders, order_lines, order_events, work_issues |
| RPT-10 | Kitchen performance | Measure accepted to ready duration using median and p95 by station. | stations, tickets, ticket_lines |
| RPT-11 | Delivery completion | Divide completed jobs by dispatched jobs and group failed attempts by cause. | pickups, deliveries, proofs |
| RPT-12 | Drawer variance | Counted cash less expected drawer cash per shift and currency. | terminals, shifts, sales, cash_moves |
| RPT-13 | Stock movement | Opening on hand plus signed movements gives closing on hand. Compare holds separately. | balances, holds, movements, stock_events |
| RPT-14 | Payment exceptions | List pending, mismatched and late payments by age and receiver. | intents, callbacks, payments, payment_cases |
| RPT-15 | Provider matching | Gross transferred less refunds and fees gives expected bank credit. Report missing lines separately. | cod_entries, refunds, settlements, closings, journal_lines |
| RPT-16 | Rewards liability | Opening points plus confirmed awards less spend, expiry and reversal gives closing points. | wallets, point_events, vouchers, redemptions, receipt_claims |
| RPT-17 | Message delivery | Count sent, failed and suppressed logical events per destination and revision. | bot_bindings, bot_updates, receipts, messages, outbox |
| RPT-18 | Daily sales and tax | Group posted net amounts and signed corrections by date, branch, tax code and currency. | tax_lines, report_runs, audits |

### Appendix L. Migration and operational recovery

Import approved businesses and outlets first. Validate merchant ownership and deduplicate linked identities. Stage bilingual catalogs, SKUs, option mappings, case factors and price histories. Import counted stock, unresolved orders, open company invoices, pending transfers and wallet balances using a source crosswalk. Quarantine duplicates and unmatched references.
Rehearse with masked records. Compare quantities per outlet and SKU, open liabilities per currency, every in-flight payment reference and the total of point events per wallet. Require zero unexplained differences. Freeze source writes for the final delta. Keep a read-only fallback and reconcile intervening events before any reversal of cutover.

#### Incident runbook

The incident lead isolates affected merchants and pauses uncertain commitments. Finance preserves bank reports and reconciles each uncertain reference. Restore database and object versions into isolation, verify prior event keys, reset consumer cursors and replay only missing effects. Recount critical SKUs and reconcile rider obligations. Allow read-only access before controlled checkout. Record actual RPO, RTO, exception owner, reopening decision and follow-up actions.

### Appendix M. Decisions and assumptions awaiting approval

| Decision | Proposed baseline | Decision owner |
|---|---|---|
| Product | KampuShop O2O, branded storefront SaaS, single-merchant checkout | Sponsor |
| Market | Phnom Penh, Siem Reap and Banteay Meanchey with nationwide expansion | Merchant operations |
| Vertical boundaries | Food, mini-marts, clothing and approved unrestricted pharmacy items only | Product and local advisers |
| Technology | Flutter, Next.js, NestJS, PostgreSQL, Redis, private S3-compatible storage and Docker | Engineering |
| Localization | Khmer default, English option, KHR and USD separately, local business date | Product and finance |
| Payment | Approved KHQR acquirer with signed callback and inquiry, 120-second pilot validity and 30-second grace | Acquirer and finance |
| Business policies | Approve stock buffers, credit terms, COD limits, refunds, reward expiry and point debt handling | Merchant owners |
| Tax | Illustrative zero and 10% test cases only. Confirm service, voucher, delivery and tax treatment before rollout. | Local tax adviser |
| Privacy | Confirm products, consent, exact location access, hosting, retention and disclosure | Local advisers |
| Operations | Validate device baseline, volumes, targets, recovery budget, support and partner agreements | IT and operations |

All approvals are pending. The application may enter build estimation using this baseline. Production use requires signed policies, vendor testing and release evidence.

### Appendix N. Release plan and verification gates

| Stage | Scope | Exit evidence |
|---|---|---|
| Discovery | Confirm assumptions and contracts, build test data and merchant profiles | Named owners sign the applicable policies |
| Pilot | One PP01 merchant, POS, browser, Mini App, kitchen, KHQR and counter | Close a full shift, test QR failures and last-stock contention |
| Expansion | Flutter, delivery, rider cash, company purchasing, rewards and reports | Reconcile settlement and delivery trials, verify company controls |
| Regional rollout | Siem Reap, Banteay Meanchey and approved new areas | Each site passes migration, connectivity, Khmer print and support checks |

For each FR retain input, principal, record versions, response, before and after state, audit IDs and any emitted events. For each NFR retain workload and test conditions. No release with unresolved cross-merchant disclosure, overselling, duplicate tender, incorrect delivery, lost settlement or untested restore. Document review alone provides no evidence that an implementation has passed.

#### Change management

Assign a version and owner to every proposed change. Record impacted FR, NFR, UI, data and API IDs, privacy impact, localization, test changes, compatibility and rollback procedure. Preserve retired IDs. The initial working draft was prepared on 13 December 2026. Version 1.0 was issued for review on 17 December 2026.

### Appendix O. Reference documents and integration evidence

IEEE 830 and ISO/IEC/IEEE 29148:2018 inform the requirements structure. Confirm the current contracted API version and save approved sandbox fixtures before implementation. The following primary documents identify the relevant external boundaries.

| Source | Application |
|---|---|
| National Bank of Cambodia, KHQR SDK document | Dynamic QR payload, expiration and transaction lookup |
| ABA PayWay, QR API overview | Gateway display, callback and transaction inquiry |
| Telegram Mini Apps | Initialization data validation and launch context |
| Telegram Bot API | Webhook secret and update transport |
| Google Maps JavaScript API, Events | Map interaction and coordinates |

- <https://bakong.nbc.gov.kh/en/download/KHQR/integration/KHQR%20SDK%20Document.pdf>
- <https://developer.payway.com.kh/aba-qr-api/overview>
- <https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app>
- <https://core.telegram.org/bots/api#setwebhook>
- <https://developers.google.com/maps/documentation/javascript/events>
