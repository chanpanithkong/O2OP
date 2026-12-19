/// Runtime configuration for KampuShop O2O Mobile.
/// Override at build/run time:
///   flutter run --dart-define=API_BASE_URL=https://shop.yourdomain.com/api/v1
class AppConfig {
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8082/api/v1',
  );

  static const String appName = 'KampuShop O2O';
  static const int brandColorHex = 0xFF0F766E;
}
