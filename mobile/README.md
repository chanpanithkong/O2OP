# KampuShop O2O — Flutter Mobile Companion (`mobile/`)

Trilingual (**EN / KM / ZH**) Flutter 3.24+ companion app connecting directly to the KampuShop O2O `/api/v1` backend:

- **Discover & Storefront**: Live shop search, active combo bundles, ratings, and menu browsing (`GET /api/v1/public/storefront`, `GET /api/v1/shops/{slug}/menu`).
- **Table & Shop QR Entry**: Resolve printed shop/table QR tokens (`GET /api/v1/qr/{token}`) and open the bound branch menu directly.
- **Buyer Account**: Cambodian phone OTP login (`POST /api/v1/auth/otp`, `POST /api/v1/auth/verify`) with loyalty points and order history (`GET /api/v1/customer/portal/summary`).
- **Rider / Staff Mode**: Staff login (`POST /api/v1/auth/login`) and assigned delivery dispatches (`GET /api/v1/delivery/dispatches`).

## Setup & Run (on a machine with Flutter SDK installed)

```bash
cd mobile
# Generate native android/ and ios/ runner folders once
flutter create --platforms=android,ios .
flutter pub get

# Run against local Docker backend (Android emulator uses 10.0.2.2)
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8082/api/v1

# Build release APK against production HTTPS domain
flutter build apk --release --dart-define=API_BASE_URL=https://shop.yourdomain.com/api/v1

# Run unit tests & static analysis
flutter analyze
flutter test
```
