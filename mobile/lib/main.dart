import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'core/api_client.dart';
import 'core/config.dart';
import 'core/i18n.dart';
import 'core/theme.dart';
import 'screens/account_screen.dart';
import 'screens/home_screen.dart';
import 'screens/qr_entry_screen.dart';
import 'screens/rider_screen.dart';

void main() {
  runApp(const KampuShopApp());
}

class KampuShopApp extends StatefulWidget {
  final KsoApiClient? api;

  const KampuShopApp({super.key, this.api});

  @override
  State<KampuShopApp> createState() => _KampuShopAppState();
}

class _KampuShopAppState extends State<KampuShopApp> {
  static const _kLangKey = 'kso_mobile_lang';
  static const _kDarkKey = 'kso_mobile_dark';

  late final KsoApiClient _api = widget.api ?? KsoApiClient();
  AppLang _lang = AppLang.en;
  bool _darkMode = false;
  int _tab = 0;

  @override
  void initState() {
    super.initState();
    _restorePrefs();
  }

  Future<void> _restorePrefs() async {
    final prefs = await SharedPreferences.getInstance();
    final savedLang = prefs.getString(_kLangKey);
    final savedDark = prefs.getBool(_kDarkKey) ?? false;
    if (!mounted) return;
    setState(() {
      _darkMode = savedDark;
      if (savedLang == 'km') {
        _lang = AppLang.km;
      } else if (savedLang == 'zh') {
        _lang = AppLang.zh;
      }
    });
  }

  Future<void> _setLang(AppLang lang) async {
    setState(() => _lang = lang);
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kLangKey, lang.name);
  }

  Future<void> _toggleDark() async {
    setState(() => _darkMode = !_darkMode);
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_kDarkKey, _darkMode);
  }

  @override
  Widget build(BuildContext context) {
    String t(String k) => AppI18n.t(_lang, k);
    final pages = [
      HomeScreen(api: _api, lang: _lang),
      QrEntryScreen(api: _api, lang: _lang),
      AccountScreen(api: _api, lang: _lang),
      RiderScreen(api: _api, lang: _lang),
    ];

    return MaterialApp(
      title: AppConfig.appName,
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light(),
      darkTheme: AppTheme.dark(),
      themeMode: _darkMode ? ThemeMode.dark : ThemeMode.light,
      home: Scaffold(
        appBar: AppBar(
          title: const Text(AppConfig.appName,
              style: TextStyle(fontWeight: FontWeight.w700)),
          actions: [
            IconButton(
              tooltip: t('dark_mode'),
              icon: Icon(_darkMode
                  ? Icons.light_mode_outlined
                  : Icons.dark_mode_outlined),
              onPressed: _toggleDark,
            ),
            PopupMenuButton<AppLang>(
              initialValue: _lang,
              icon: const Icon(Icons.language),
              onSelected: _setLang,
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
            NavigationDestination(
                icon: const Icon(Icons.storefront_outlined),
                selectedIcon: const Icon(Icons.storefront),
                label: t('discover')),
            NavigationDestination(
                icon: const Icon(Icons.qr_code_scanner), label: t('scan_qr')),
            NavigationDestination(
                icon: const Icon(Icons.person_outline),
                selectedIcon: const Icon(Icons.person),
                label: t('account')),
            NavigationDestination(
                icon: const Icon(Icons.delivery_dining_outlined),
                selectedIcon: const Icon(Icons.delivery_dining),
                label: t('rider')),
          ],
        ),
      ),
    );
  }
}
