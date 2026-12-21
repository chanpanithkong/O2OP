# KampuShop O2O — Flutter Mobile Companion (`mobile/`)

Trilingual (**EN / KM / ZH**) Flutter companion app with Light & Dark themes, wired directly to the KampuShop O2O `/api/v1` FastAPI backend:

- **Discover & Storefront**: Live shop search, Khan & category filters, active combo bundles, vouchers, trending items, and verified ratings (`GET /api/v1/public/storefront`).
- **Menu, Options & Server-Backed Cart**: Branch switcher, category filters, SKU variants + required/optional modifiers bottom sheet, and live cart sync (`GET /api/v1/shops/{slug}/storefront`, `GET /api/v1/shops/{slug}/catalog`, `POST /api/v1/carts`, `PUT /api/v1/carts/{id}/lines/{line}`).
- **Atomic Checkout & Live KHQR**: Server quote (`POST /api/v1/quotes`), delivery fee estimator (`POST /api/v1/delivery/quotes`), idempotent checkout (`POST /api/v1/checkout`), native scannable KHQR (`qr_flutter`) with countdown & auto-polling (`GET /api/v1/payments/{id}/status`), plus 1-tap dev sandbox payment (`POST /api/v1/sandbox/payments/{id}`).
- **Camera & Manual Table/Shop QR Entry**: Real camera QR scanner (`mobile_scanner`) + manual token/URL fallback resolving `GET /api/v1/entry/{token}` directly into the bound branch & table menu.
- **Buyer Account**: Cambodian phone OTP sign-in (`POST /api/v1/auth/otp`, `POST /api/v1/auth/verify`), loyalty point wallets (`GET /api/v1/customer/overview`), and order history (`GET /api/v1/my/orders`).
- **Rider / Staff Mode**: Staff sign-in (`POST /api/v1/auth/login`), live dispatches (`GET /api/v1/delivery/dispatches`), Confirm Handoff + COD capture (`POST /api/v1/delivery/dispatches/{id}/handoff`), and Report Failed Attempt (`POST /api/v1/delivery/dispatches/{id}/fail`).

## Setup & Run

```bash
cd mobile
# Generate native android/ and ios/ runner folders once (if not present)
flutter create --platforms=android,ios .
flutter pub get

# Run against local Docker backend (Android emulator uses 10.0.2.2)
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8082/api/v1

# Build release APK against production HTTPS domain
flutter build apk --release --dart-define=API_BASE_URL=https://shop.yourdomain.com/api/v1

# Static analysis & unit tests
flutter analyze
flutter test
```
