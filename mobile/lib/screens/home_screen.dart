import 'package:flutter/material.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';
import '../models/storefront.dart';
import 'shop_menu_screen.dart';

class HomeScreen extends StatefulWidget {
  final KsoApiClient api;
  final AppLang lang;

  const HomeScreen({super.key, required this.api, required this.lang});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _searchCtrl = TextEditingController();
  bool _loading = true;
  String? _error;
  List<ShopSummary> _shops = [];
  List<BundleDeal> _bundles = [];

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final q = _searchCtrl.text.trim();
      final query = q.isEmpty ? '' : '?q=${Uri.encodeQueryComponent(q)}';
      final data = await widget.api.get('/public/storefront$query') as Map<String, dynamic>;
      final rawShops = (data['shops'] as List? ?? []).cast<Map<String, dynamic>>();
      final rawBundles = (data['bundles'] as List? ?? []).cast<Map<String, dynamic>>();
      setState(() {
        _shops = rawShops.map(ShopSummary.fromJson).toList();
        _bundles = rawBundles.map(BundleDeal.fromJson).toList();
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = (String k) => AppI18n.t(widget.lang, k);
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextField(
            controller: _searchCtrl,
            decoration: InputDecoration(
              hintText: t('search_shops'),
              prefixIcon: const Icon(Icons.search),
              suffixIcon: IconButton(icon: const Icon(Icons.arrow_forward), onPressed: _load),
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
            ),
            onSubmitted: (_) => _load(),
          ),
          const SizedBox(height: 16),
          if (_loading) const Center(child: Padding(padding: EdgeInsets.all(32), child: CircularProgressIndicator())),
          if (_error != null)
            Card(
              color: Theme.of(context).colorScheme.errorContainer,
              child: Padding(padding: const EdgeInsets.all(12), child: Text(_error!)),
            ),
          if (!_loading && _bundles.isNotEmpty) ...[
            Text(t('bundles'), style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            SizedBox(
              height: 112,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: _bundles.length,
                separatorBuilder: (_, __) => const SizedBox(width: 10),
                itemBuilder: (_, i) {
                  final b = _bundles[i];
                  return SizedBox(
                    width: 220,
                    child: Card(
                      child: Padding(
                        padding: const EdgeInsets.all(12),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text(widget.lang == AppLang.km ? b.titleKm : b.titleEn,
                                maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600)),
                            Text(b.code, style: Theme.of(context).textTheme.labelSmall),
                            Text('${b.bundlePrice} ${b.currency}',
                                style: TextStyle(color: Theme.of(context).colorScheme.primary, fontWeight: FontWeight.bold)),
                          ],
                        ),
                      ),
                    ),
                  );
                },
              ),
            ),
            const SizedBox(height: 16),
          ],
          if (!_loading) ...[
            Text(t('shops'), style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            ..._shops.map(
              (s) => Card(
                margin: const EdgeInsets.only(bottom: 10),
                child: ListTile(
                  leading: CircleAvatar(
                    backgroundColor: Theme.of(context).colorScheme.primaryContainer,
                    child: const Icon(Icons.storefront),
                  ),
                  title: Text(widget.lang == AppLang.km ? s.nameKm : s.nameEn, style: const TextStyle(fontWeight: FontWeight.w600)),
                  subtitle: Text('${s.category} · ${s.khan} · ★ ${s.avgRating.toStringAsFixed(1)} (${s.reviewCount})'),
                  trailing: FilledButton.tonal(
                    onPressed: () => Navigator.of(context).push(
                      MaterialPageRoute(builder: (_) => ShopMenuScreen(api: widget.api, lang: widget.lang, shopSlug: s.slug, shopName: s.nameEn)),
                    ),
                    child: Text(t('open_menu')),
                  ),
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
