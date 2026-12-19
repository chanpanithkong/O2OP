import 'package:flutter/material.dart';
import 'core/api_client.dart';
import 'core/config.dart';
import 'core/i18n.dart';
import 'screens/account_screen.dart';
import 'screens/home_screen.dart';
import 'screens/qr_entry_screen.dart';
import 'screens/rider_screen.dart';

void main() {
  runApp(const KampuShopApp());
}

class KampuShopApp extends StatefulWidget {
  const KampuShopApp({super.key});

  @override
  State<KampuShopApp> createState() => _KampuShopAppState();
}

class _KampuShopAppState extends State<KampuShopApp> {
  final KsoApiClient _api = KsoApiClient();
  AppLang _lang = AppLang.en;
  int _tab = 0;

  @override
  Widget build(BuildContext context) {
    final t = (String k) => AppI18n.t(_lang, k);
    final pages = [
      HomeScreen(api: _api, lang: _lang),
      QrEntryScreen(api: _api, lang: _lang),
      AccountScreen(api: _api, lang: _lang),
      RiderScreen(api: _api, lang: _lang),
    ];

    return MaterialApp(
      title: AppConfig.appName,
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorSchemeSeed: const Color(AppConfig.brandColorHex),
        useMaterial3: true,
      ),
      home: Scaffold(
        appBar: AppBar(
          title: const Text(AppConfig.appName),
          actions: [
            PopupMenuButton<AppLang>(
              initialValue: _lang,
              icon: const Icon(Icons.language),
              onSelected: (l) => setState(() => _lang = l),
              itemBuilder: (_) => const [
                PopupMenuItem(value: AppLang.en, child: Text('English (EN)')),
                PopupMenuItem(value: AppLang.km, child: Text('ភាសាខ្មែរ (KM)')),
                PopupMenuItem(value: AppLang.zh, child: Text('中文 (ZH)')),
              ],
            ),
          ],
        ),
        body: pages[_tab],
        bottomNavigationBar: NavigationBar(
          selectedIndex: _tab,
          onDestinationSelected: (idx) => setState(() => _tab = idx),
          destinations: [
            NavigationDestination(icon: const Icon(Icons.storefront), label: t('discover')),
            NavigationDestination(icon: const Icon(Icons.qr_code_scanner), label: t('scan_qr')),
            NavigationDestination(icon: const Icon(Icons.person_outline), label: t('account')),
            NavigationDestination(icon: const Icon(Icons.delivery_dining), label: t('rider')),
          ],
        ),
      ),
    );
  }
}
