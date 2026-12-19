# Traceability — ICTBMC-KSO-SRS-2026-001

Status: `todo` → `api` (backend + tests) → `ui` (page) → `done` (acceptance test passes).
Update this file as each requirement is implemented. `O` (optional) requirements may be `deferred`.

| Req ID | Prio | Module | Title | API | UI | AC / Tests | Status | Notes |
|---|---|---|---|---|---|---|---|---|
| FR-001 | M | M01 | Verify Cambodian phone possession using a purpose-bound OTP |  | UI-01 | AC-001 AT-001 | done | |
| FR-002 | M | M01 | Limit OTP requests and consume codes once |  | UI-01 | AC-002 AT-002 | done | |
| FR-003 | M | M01 | Validate Telegram Mini App launch data on the server |  | UI-01 | AC-003 AT-003 | done | |
| FR-004 | M | M01 | Require proof of both identities before linking channels |  | UI-01 | AC-004 AT-004 | done | |
| FR-005 | M | M01 | Revoke device sessions and refresh families when access ends |  | UI-01 | AC-005 AT-005 | done | |
| FR-006 | M | M02 | Save resumable owner applications with legal and display names |  | UI-02 | AC-006 AT-006 | done | |
| FR-007 | M | M02 | Record the reviewer, outcome, time and reason of business screening |  | UI-02 | AC-007 AT-007 | done | |
| FR-008 | M | M02 | Allocate a unique branded shop slug and Telegram reference |  | UI-02 | AC-008 AT-008 | done | |
| FR-009 | M | M02 | Configure branch hours, supported fulfillment modes and service cutoffs |  | UI-02 | AC-009 AT-009 | done | |
| FR-010 | M | M02 | Bind cashier, kitchen and rider duties to authorized outlets and periods |  | UI-02 | AC-010 AT-010 | done | |
| FR-011 | M | M02 | Take smartphone menu or product photos into private storage |  | UI-02 | AC-011 AT-011 | done | |
| FR-012 | M | M02 | Extract editable candidates with low-confidence flags and manual fallback |  | UI-02 | AC-012 AT-012 | done | |
| FR-013 | M | M02 | Require owner approval before publishing imported rows |  | UI-02 | AC-013 AT-013 | done | |
| FR-014 | M | M02 | Gate store activation on merchant approval, outlet, valid items and tender configuration |  | UI-02 | AC-014 AT-014 | done | |
| FR-015 | M | M02 | Support outlet pause and controlled reopening |  | UI-02 | AC-015 AT-015 | done | |
| FR-016 | M | M02 | Require independent approval for settlement destination changes |  | UI-02 | AC-016 AT-016 | done | |
| FR-017 | M | M03 | Maintain Khmer and English item names, categories, photos and descriptions |  | UI-03 | AC-017 AT-017 | done | |
| FR-018 | M | M03 | Assign unique merchant SKU codes and active barcodes |  | UI-03 | AC-018 AT-018 | done | |
| FR-019 | M | M03 | Track sizes, colours and sale units separately |  | UI-03 | AC-019 AT-019 | done | |
| FR-020 | M | M03 | Configure required and optional modifier groups |  | UI-03 | AC-020 AT-020 | done | |
| FR-021 | M | M03 | Map each recipe or pack to versioned stock components |  | UI-03 | AC-021 AT-021 | done | |
| FR-022 | M | M03 | Maintain effective outlet prices with currency and revision |  | UI-03 | AC-022 AT-022 | done | |
| FR-023 | M | M03 | Retain the purchased product and price snapshot |  | UI-03 | AC-023 AT-023 | done | |
| FR-024 | M | M03 | Restrict unapproved pharmacy merchandise from browsing and checkout |  | UI-03 | AC-024 AT-024 | done | |
| FR-025 | M | M04 | Generate unique revocable shop QR codes for printing |  | UI-04 | AC-025 AT-025 | done | |
| FR-026 | M | M04 | Generate table QR codes bound to one outlet and table |  | UI-04 | AC-026 AT-026 | done | |
| FR-027 | M | M04 | Show the resolved shop, branch and table before confirmation |  | UI-04 | AC-027 AT-027 | done | |
| FR-028 | M | M04 | Rotate or revoke printed codes without changing accepted orders |  | UI-04 | AC-028 AT-028 | done | |
| FR-029 | M | M04 | Separate shop entry codes from fixed-amount payment QR codes |  | UI-04 | AC-029 AT-029 | done | |
| FR-030 | M | M04 | Support product visibility overrides and scheduled availability |  | UI-04 | AC-030 AT-030 | done | |
| FR-031 | M | M04 | Validate catalog imports for duplicates and invalid units |  | UI-04 | AC-031 AT-031 | done | |
| FR-032 | M | M04 | Let owners preview the customer page before activation |  | UI-04 | AC-032 AT-032 | done | |
| FR-033 | M | M05 | Serve the same shop on browser, Flutter and Telegram Mini App |  | UI-05 | AC-033 AT-033 | done | |
| FR-034 | M | M05 | Allow a visitor to order without installing the branded application |  | UI-05 | AC-034 AT-034 | done | |
| FR-035 | M | M05 | Support Khmer and English search with category filters |  | UI-05 | AC-035 AT-035 | done | |
| FR-036 | M | M05 | Limit each cart to one merchant outlet and currency |  | UI-05 | AC-036 AT-036 | done | |
| FR-037 | M | M05 | Retain a cart under an opaque guest scope or verified account |  | UI-05 | AC-037 AT-037 | done | |
| FR-038 | M | M05 | Save selected modifiers and enforce allowed quantities |  | UI-05 | AC-038 AT-038 | done | |
| FR-039 | M | M05 | Leave inventory unreserved until checkout commitment |  | UI-05 | AC-039 AT-039 | done | |
| FR-040 | M | M05 | Identify unavailable items in an existing basket |  | UI-05 | AC-040 AT-040 | done | |
| FR-041 | M | M05 | Require explicit acceptance after repricing |  | UI-05 | AC-041 AT-041 | done | |
| FR-042 | M | M06 | Offer table service, pickup or delivery only where enabled |  | UI-06 | AC-042 AT-042 | done | |
| FR-043 | M | M06 | Capture a Google Maps pin and a delivery landmark |  | UI-06 | AC-043 AT-043 | done | |
| FR-044 | M | M06 | Resolve eligible zone and fee on the server |  | UI-06 | AC-044 AT-044 | done | |
| FR-045 | M | M06 | Invalidate an accepted fee when the pin changes |  | UI-06 | AC-045 AT-045 | done | |
| FR-046 | M | M06 | Calculate a signed or server-held quote with a bounded lifetime |  | UI-06 | AC-046 AT-046 | done | |
| FR-047 | M | M07 | Atomically commit order, stock, voucher and credit reservations |  | UI-07 | AC-047 AT-047 | done | |
| FR-048 | M | M07 | Recover checkout by operation key |  | UI-07 | AC-048 AT-048 | done | |
| FR-049 | M | M08 | Maintain verified company accounts and restricted price lists |  | UI-08 | AC-049 AT-049 | done | |
| FR-050 | M | M08 | Enforce case minimums and base-unit conversion |  | UI-08 | AC-050 AT-050 | done | |
| FR-051 | M | M08 | Validate purchase references and company approval ceilings |  | UI-08 | AC-051 AT-051 | done | |
| FR-052 | M | M08 | Serialize available trade credit with checkout |  | UI-08 | AC-052 AT-052 | done | |
| FR-053 | M | M09 | Assign one immutable merchant order number and channel reference |  | UI-09 | AC-053 AT-053 | done | |
| FR-054 | M | M09 | Keep fulfillment, tender and exception status independent |  | UI-09 | AC-054 AT-054 | done | |
| FR-055 | M | M09 | Gate preparation by verified payment or approved deferred method |  | UI-09 | AC-055 AT-055 | done | |
| FR-056 | M | M09 | Let staff accept or reject eligible orders with a reason and promise |  | UI-09 | AC-056 AT-056 | done | |
| FR-057 | M | M10 | Split one order into station-specific kitchen, bar and packing work |  | UI-10 | AC-057 AT-057 | done | |
| FR-058 | M | M10 | Show quantities, buyer-approved options, table and preparation deadline |  | UI-10 | AC-058 AT-058 | done | |
| FR-059 | M | M10 | Claim a station ticket with version control |  | UI-10 | AC-059 AT-059 | done | |
| FR-060 | M | M10 | Verify retail picks by SKU or barcode |  | UI-10 | AC-060 AT-060 | done | |
| FR-061 | M | M10 | Hold readiness until every required line and station is complete |  | UI-10 | AC-061 AT-061 | done | |
| FR-062 | M | M10 | Record shortages and obtain consent for changed scope |  | UI-10 | AC-062 AT-062 | done | |
| FR-063 | M | M10 | Record promised-time changes and send a revised ETA |  | UI-10 | AC-063 AT-063 | done | |
| FR-064 | M | M11 | Validate a scoped one-time pickup token and clearance |  | UI-11 | AC-064 AT-064 | done | |
| FR-065 | M | M11 | Record table handoff against the confirmed table |  | UI-11 | AC-065 AT-065 | done | |
| FR-066 | M | M11 | Dispatch to an internal rider or approved third party using one external job key |  | UI-11 | AC-066 AT-066 | done | |
| FR-067 | M | M11 | Revoke prior access on rider reassignment |  | UI-11 | AC-067 AT-067 | done | |
| FR-068 | M | M11 | Capture proof and actual tender at handoff |  | UI-11 | AC-068 AT-068 | done | |
| FR-069 | M | M11 | Record failed attempts and return custody |  | UI-11 | AC-069 AT-069 | done | |
| FR-070 | M | M09 | Preserve a sequence of order transitions and customer-safe history |  | UI-09 | AC-070 AT-070 | done | |
| FR-071 | M | M09 | Cancel in accordance with progress and tender status |  | UI-09 | AC-071 AT-071 | done | |
| FR-072 | M | M09 | Protect final release against competing collection attempts |  | UI-09 | AC-072 AT-072 | done | |
| FR-073 | M | M12 | Pair the terminal to one branch and printer profile |  | UI-12 | AC-073 AT-073 | done | |
| FR-074 | M | M12 | Open one drawer shift per terminal and currency with an opening float |  | UI-12 | AC-074 AT-074 | done | |
| FR-075 | M | M12 | Support barcode lookup, touch selection and validated counter discounts |  | UI-12 | AC-075 AT-075 | done | |
| FR-076 | M | M13 | Commit POS sales against the same locked balances as online sales |  | UI-13 | AC-076 AT-076 | done | |
| FR-077 | M | M13 | Calculate ATP as on hand less active holds, blocked units and buffer |  | UI-13 | AC-077 AT-077 | done | |
| FR-078 | M | M13 | Lock affected components in deterministic order |  | UI-13 | AC-078 AT-078 | done | |
| FR-079 | M | M13 | Convert holds to physical issues exactly once at the approved issue point |  | UI-13 | AC-079 AT-079 | done | |
| FR-080 | M | M13 | Release unconverted holds once on eligible cancellation or expiry |  | UI-13 | AC-080 AT-080 | done | |
| FR-081 | M | M13 | Warn staff at the low threshold and optionally hide low items |  | UI-13 | AC-081 AT-081 | done | |
| FR-082 | M | M13 | Hide zero-ATP variants automatically across all surfaces |  | UI-13 | AC-082 AT-082 | done | |
| FR-083 | M | M13 | Republish eligible stock after receipts or reversals |  | UI-13 | AC-083 AT-083 | done | |
| FR-084 | M | M13 | Append one ordered stock outbox event per committed balance revision |  | UI-13 | AC-084 AT-084 | done | |
| FR-085 | M | M13 | Repair event gaps with a current snapshot |  | UI-13 | AC-085 AT-085 | done | |
| FR-086 | M | M13 | Recover a sale after print or connection failure |  | UI-13 | AC-086 AT-086 | done | |
| FR-087 | M | M12 | Allow disconnected drafts but prevent final shared-stock commitments offline |  | UI-12 | AC-087 AT-087 | done | |
| FR-088 | M | M13 | Preserve reason and approval for count differences and shrinkage |  | UI-13 | AC-088 AT-088 | done | |
| FR-089 | M | M14 | Generate a dynamic KHQR from the server-calculated amount, currency, receiver and unique intent |  | UI-14 | AC-089 AT-089 | done | |
| FR-090 | M | M14 | Reuse an existing valid intent on identical retry |  | UI-14 | AC-090 AT-090 | done | |
| FR-091 | M | M14 | Show payee, amount, currency and countdown with same-device fallback where approved |  | UI-14 | AC-091 AT-091 | done | |
| FR-092 | M | M14 | Authenticate the contracted payment callback before acknowledging it |  | UI-14 | AC-092 AT-092 | done | |
| FR-093 | M | M14 | Persist a deduplicated callback inbox and inquiry task before success acknowledgment |  | UI-14 | AC-093 AT-093 | done | |
| FR-094 | M | M14 | Confirm terminal payment using provider transaction inquiry |  | UI-14 | AC-094 AT-094 | done | |
| FR-095 | M | M14 | Match receiver, reference, amount and currency exactly |  | UI-14 | AC-095 AT-095 | done | |
| FR-096 | M | M14 | Apply a verified transfer only once and emit the receipt and OMS events in the same commit |  | UI-14 | AC-096 AT-096 | done | |
| FR-097 | M | M14 | Prohibit screenshots and client redirects as payment evidence |  | UI-14 | AC-097 AT-097 | done | |
| FR-098 | M | M14 | Poll for missing notifications through the approved inquiry adapter |  | UI-14 | AC-098 AT-098 | done | |
| FR-099 | M | M14 | Expire the QR display at the server deadline and apply the reconciliation grace policy |  | UI-14 | AC-099 AT-099 | done | |
| FR-100 | M | M14 | Route late or duplicate captured funds to independent review |  | UI-14 | AC-100 AT-100 | done | |
| FR-101 | M | M14 | Prevent a competing tender while electronic funds are unresolved |  | UI-14 | AC-101 AT-101 | done | |
| FR-102 | M | M12 | Track pay-at-counter receipts, change and operator |  | UI-12 | AC-102 AT-102 | done | |
| FR-103 | M | M15 | Track COD by rider and order independently of drawer cash |  | UI-15 | AC-103 AT-103 | done | |
| FR-104 | M | M15 | Record a counted remittance against a named shift |  | UI-15 | AC-104 AT-104 | done | |
| FR-105 | M | M15 | Require an independent approver and cumulative refund cap |  | UI-15 | AC-105 AT-105 | done | |
| FR-106 | M | M15 | Reserve the refundable balance during uncertain payouts |  | UI-15 | AC-106 AT-106 | done | |
| FR-107 | M | M15 | Match provider gross payments, refunds, fees and bank deposits |  | UI-15 | AC-107 AT-107 | done | |
| FR-108 | M | M15 | Calculate drawer variance and freeze the approved shift cutoff |  | UI-15 | AC-108 AT-108 | done | |
| FR-109 | M | M16 | Bind a wallet to one merchant and verified buyer with explicit permission |  | UI-16 | AC-109 AT-109 | done | |
| FR-110 | M | M16 | Issue an expiring guest receipt claim after a paid walk-in sale |  | UI-16 | AC-110 AT-110 | done | |
| FR-111 | M | M16 | Reward eligible merchandise only after payment and completed handoff |  | UI-16 | AC-111 AT-111 | done | |
| FR-112 | M | M16 | Reverse only the affected rewards following a confirmed refund |  | UI-16 | AC-112 AT-112 | done | |
| FR-113 | M | M16 | Prevent concurrent double spending of wallet points |  | UI-16 | AC-113 AT-113 | done | |
| FR-114 | M | M16 | Configure voucher period, quota, eligible lines, minimum and stacking |  | UI-16 | AC-114 AT-114 | done | |
| FR-115 | M | M16 | Reserve the last available voucher use in the checkout transaction |  | UI-16 | AC-115 AT-115 | done | |
| FR-116 | M | M16 | Release or finalize benefit holds according to the order outcome |  | UI-16 | AC-116 AT-116 | done | |
| FR-117 | M | M17 | Verify staff group control with a short-lived binding challenge |  | UI-17 | AC-117 AT-117 | done | |
| FR-118 | M | M17 | Verify Telegram webhook origin and deduplicate bot updates |  | UI-17 | AC-118 AT-118 | done | |
| FR-119 | M | M17 | Send structured group alerts for actionable orders |  | UI-17 | AC-119 AT-119 | done | |
| FR-120 | M | M17 | Authorize every staff action independently of group membership |  | UI-17 | AC-120 AT-120 | done | |
| FR-121 | M | M17 | Send private buyer updates after confirmed transitions |  | UI-17 | AC-121 AT-121 | done | |
| FR-122 | M | M17 | Suppress obsolete messages and handle blocked bots |  | UI-17 | AC-122 AT-122 | done | |
| FR-123 | M | M17 | Provide bilingual digital receipts through Telegram and authenticated history |  | UI-17 | AC-123 AT-123 | done | |
| FR-124 | M | M17 | Require ownership and expiry checks for receipt retrieval |  | UI-17 | AC-124 AT-124 | done | |
| FR-125 | M | M18 | Report gross sales, discounts, fees, refunds and net by channel and outlet |  | UI-18 | AC-125 AT-125 | done | |
| FR-126 | M | M18 | Report order funnel, fulfillment mode and elapsed time |  | UI-18 | AC-126 AT-126 | done | |
| FR-127 | M | M18 | Show stockouts, low stock and count differences by SKU |  | UI-18 | AC-127 AT-127 | done | |
| FR-128 | M | M18 | Separate shift cash, rider balances, verified KHQR and bank settlements |  | UI-18 | AC-128 AT-128 | done | |
| FR-129 | M | M18 | Retain effective tax basis, rate, exemption decision and rounding per line |  | UI-18 | AC-129 AT-129 | done | |
| FR-130 | M | M18 | Export UTF-8 sales and tax detail with safe text fields and immutable source IDs |  | UI-18 | AC-130 AT-130 | done | |
| FR-131 | M | M08 | Create a receivable when approved business goods are fulfilled |  | UI-08 | AC-131 AT-131 | done | |
| FR-132 | M | M08 | Allocate partial company receipts and generate statements by period |  | UI-08 | AC-132 AT-132 | done | |
| FR-133 | M | M18 | Restrict report generation and retrieval to current assignments |  | UI-18 | AC-133 AT-133 | done | |
| FR-134 | M | M18 | Preserve audit evidence for approvals, overrides, denials and corrections |  | UI-18 | AC-134 AT-134 | done | |
| FR-135 | M | M18 | Use local business cutoff and currency-specific totals |  | UI-18 | AC-135 AT-135 | done | |
| FR-136 | M | M18 | Link post-close corrections to their original entries |  | UI-18 | AC-136 AT-136 | done | |
