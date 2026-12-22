# Build plan — KampuShop O2O (KSO)

Order: platform foundation (done by the template) → modules phase by phase, respecting `Depends on`.
Inside a phase build master-data modules before transactional ones.
A module is ticked only when all its requirements are `done` in [TRACEABILITY.md](TRACEABILITY.md).

## Phase 1
- [ ] **M01 Identity and access** — depends on: —; type: business; brief: `docs/srs/modules/M01-*.md`; **partial:** FR-001
- [ ] **M02 Merchant activation** — depends on: M01; type: business; brief: `docs/srs/modules/M02-*.md`; **partial:** FR-010, FR-012
- [x] **M03 Catalog and assortment** — depends on: M02; type: business; brief: `docs/srs/modules/M03-*.md`
- [x] **M04 Printed QR entry** — depends on: M02; type: business; brief: `docs/srs/modules/M04-*.md`
- [x] **M05 Storefront and basket** — depends on: M03, M04; type: business; brief: `docs/srs/modules/M05-*.md`
- [ ] **M07 Atomic checkout** — depends on: M05, M13; type: business; brief: `docs/srs/modules/M07-*.md`; **partial:** FR-047
- [ ] **M09 Order management** — depends on: M07; type: business; brief: `docs/srs/modules/M09-*.md`; **partial:** FR-072
- [ ] **M10 Kitchen and retail picking** — depends on: M09; type: business; brief: `docs/srs/modules/M10-*.md`; **partial:** FR-063
- [ ] **M11 Collection and delivery** — depends on: M09; type: business; brief: `docs/srs/modules/M11-*.md`; **partial:** FR-066, FR-067, FR-068, FR-069
- [x] **M12 POS and drawers** — depends on: M07, M13; type: business; brief: `docs/srs/modules/M12-*.md`
- [x] **M13 Shared inventory** — depends on: M03; type: business; brief: `docs/srs/modules/M13-*.md`
- [ ] **M14 KHQR confirmation** — depends on: M07; type: business; brief: `docs/srs/modules/M14-*.md`; **partial:** FR-089, FR-092, FR-094, FR-098

## Phase 2
- [ ] **M06 Delivery pricing** — depends on: M05; type: business; brief: `docs/srs/modules/M06-*.md`; **partial:** FR-042, FR-043, FR-044, FR-045, FR-046
- [ ] **M08 Company purchasing** — depends on: M07; type: business; brief: `docs/srs/modules/M08-*.md`; **partial:** FR-049, FR-050, FR-051, FR-052, FR-131, FR-132
- [ ] **M15 COD and settlements** — depends on: M12, M14; type: business; brief: `docs/srs/modules/M15-*.md`; **partial:** FR-103, FR-104, FR-107
- [ ] **M16 Loyalty and offers** — depends on: M07; type: business; brief: `docs/srs/modules/M16-*.md`; **partial:** FR-109, FR-110, FR-111, FR-112, FR-113, FR-114, FR-115, FR-116
- [ ] **M17 Telegram operations** — depends on: M09; type: business; brief: `docs/srs/modules/M17-*.md`; **partial:** FR-117, FR-119, FR-120, FR-121, FR-122, FR-123
- [ ] **M18 Finance and audit** — depends on: M12, M14; type: business; brief: `docs/srs/modules/M18-*.md`; **partial:** FR-125, FR-126, FR-127, FR-128, FR-130, FR-135, FR-136
