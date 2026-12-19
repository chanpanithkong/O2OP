# Build plan — KampuShop O2O (KSO)

Order: platform foundation (done by the template) → modules phase by phase, respecting `Depends on`.
Inside a phase build master-data modules before transactional ones.

## Phase 1
- [x] **M01 Identity and access** — depends on: —; type: business; brief: `docs/srs/modules/M01-*.md`
- [x] **M02 Merchant activation** — depends on: M01; type: business; brief: `docs/srs/modules/M02-*.md`
- [x] **M03 Catalog and assortment** — depends on: M02; type: business; brief: `docs/srs/modules/M03-*.md`
- [x] **M04 Printed QR entry** — depends on: M02; type: business; brief: `docs/srs/modules/M04-*.md`
- [x] **M05 Storefront and basket** — depends on: M03, M04; type: business; brief: `docs/srs/modules/M05-*.md`
- [x] **M07 Atomic checkout** — depends on: M05, M13; type: business; brief: `docs/srs/modules/M07-*.md`
- [x] **M09 Order management** — depends on: M07; type: business; brief: `docs/srs/modules/M09-*.md`
- [x] **M10 Kitchen and retail picking** — depends on: M09; type: business; brief: `docs/srs/modules/M10-*.md`
- [x] **M11 Collection and delivery** — depends on: M09; type: business; brief: `docs/srs/modules/M11-*.md`
- [x] **M12 POS and drawers** — depends on: M07, M13; type: business; brief: `docs/srs/modules/M12-*.md`
- [x] **M13 Shared inventory** — depends on: M03; type: business; brief: `docs/srs/modules/M13-*.md`
- [x] **M14 KHQR confirmation** — depends on: M07; type: business; brief: `docs/srs/modules/M14-*.md`

## Phase 2
- [x] **M06 Delivery pricing** — depends on: M05; type: business; brief: `docs/srs/modules/M06-*.md`
- [x] **M08 Company purchasing** — depends on: M07; type: business; brief: `docs/srs/modules/M08-*.md`
- [x] **M15 COD and settlements** — depends on: M12, M14; type: business; brief: `docs/srs/modules/M15-*.md`
- [x] **M16 Loyalty and offers** — depends on: M07; type: business; brief: `docs/srs/modules/M16-*.md`
- [x] **M17 Telegram operations** — depends on: M09; type: business; brief: `docs/srs/modules/M17-*.md`
- [x] **M18 Finance and audit** — depends on: M12, M14; type: business; brief: `docs/srs/modules/M18-*.md`
