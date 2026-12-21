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
  static const int accentGoldHex = 0xFFD97706;

  /// Resolves relative backend asset paths (e.g. `/api/v1/catalog/images/...`) to full URLs.
  static String resolveMediaUrl(String? path) {
    if (path == null || path.isEmpty) return '';
    if (path.startsWith('http://') || path.startsWith('https://')) return path;
    final origin = apiBaseUrl.replaceFirst(RegExp(r'/api/v1/?$'), '');
    if (path.startsWith('/')) return '$origin$path';
    return '$apiBaseUrl/$path';
  }
}
