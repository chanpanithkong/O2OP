import 'package:material_ui/material_ui.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';
import '../models/storefront.dart';
import '../widgets/shimmer_box.dart';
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
  String? _selectedKhan;
  String? _selectedCategory;
  List<String> _khans = [];
  List<String> _categories = [];
  List<ShopSummary> _shops = [];
  List<BundleDeal> _bundles = [];
  List<OfferVoucher> _offers = [];
  List<TrendingItem> _trending = [];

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
      final params = <String, String>{};
      final q = _searchCtrl.text.trim();
      if (q.isNotEmpty) params['q'] = q;
      if (_selectedKhan != null) params['khan'] = _selectedKhan!;
      if (_selectedCategory != null) params['category'] = _selectedCategory!;
      final query = params.isEmpty
          ? ''
          : '?${params.entries.map((e) => '${e.key}=${Uri.encodeQueryComponent(e.value)}').join('&')}';

      final data = await widget.api.get('/public/storefront$query')
          as Map<String, dynamic>;
      final filters = (data['filters'] as Map<String, dynamic>?) ?? {};
      setState(() {
        _khans = (filters['khans'] as List? ?? const [])
            .map((e) => e.toString())
            .toList();
        _categories = (filters['categories'] as List? ?? const [])
            .map((e) => e.toString())
            .toList();
        _shops = (data['shops'] as List? ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(ShopSummary.fromJson)
            .toList();
        _bundles = (data['bundles'] as List? ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(BundleDeal.fromJson)
            .toList();
        _offers = (data['offers'] as List? ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(OfferVoucher.fromJson)
            .toList();
        _trending = (data['trending'] as List? ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(TrendingItem.fromJson)
            .toList();
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _openShop(String slug, String name) {
    if (slug.isEmpty) return;
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => ShopMenuScreen(
          api: widget.api,
          lang: widget.lang,
          shopSlug: slug,
          shopName: name,
        ),
      ),
    );
  }

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    String t(String k) => AppI18n.t(widget.lang, k);
    final cs = Theme.of(context).colorScheme;

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
        children: [
          TextField(
            controller: _searchCtrl,
            decoration: InputDecoration(
              hintText: t('search_shops'),
              prefixIcon: const Icon(Icons.search),
              suffixIcon: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  if (_searchCtrl.text.isNotEmpty)
                    IconButton(
                      icon: const Icon(Icons.clear, size: 18),
                      onPressed: () {
                        _searchCtrl.clear();
                        _load();
                      },
                    ),
                  IconButton(
                      icon: const Icon(Icons.arrow_forward), onPressed: _load),
                ],
              ),
            ),
            onSubmitted: (_) => _load(),
          ),
          if (_khans.isNotEmpty || _categories.isNotEmpty) ...[
            const SizedBox(height: 10),
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  FilterChip(
                    label: Text(t('all_khans')),
                    selected: _selectedKhan == null,
                    onSelected: (_) {
                      setState(() => _selectedKhan = null);
                      _load();
                    },
                  ),
                  const SizedBox(width: 8),
                  ..._khans.map(
                    (k) => Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: FilterChip(
                        label: Text(k),
                        selected: _selectedKhan == k,
                        onSelected: (sel) {
                          setState(() => _selectedKhan = sel ? k : null);
                          _load();
                        },
                      ),
                    ),
                  ),
                  ..._categories.map(
                    (c) => Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: FilterChip(
                        avatar:
                            const Icon(Icons.local_offer_outlined, size: 15),
                        label: Text(c),
                        selected: _selectedCategory == c,
                        onSelected: (sel) {
                          setState(() => _selectedCategory = sel ? c : null);
                          _load();
                        },
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
          const SizedBox(height: 16),
          if (_loading) ...[
            const ShimmerBox(height: 112),
            const SizedBox(height: 14),
            const ShimmerBox(height: 86),
            const SizedBox(height: 10),
            const ShimmerBox(height: 86),
          ],
          if (_error != null)
            Card(
              color: cs.errorContainer,
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Row(
                  children: [
                    Icon(Icons.error_outline, color: cs.onErrorContainer),
                    const SizedBox(width: 10),
                    Expanded(
                        child: Text(_error!,
                            style: TextStyle(color: cs.onErrorContainer))),
                    TextButton(onPressed: _load, child: Text(t('retry'))),
                  ],
                ),
              ),
            ),
          if (!_loading && _bundles.isNotEmpty) ...[
            Text(t('bundles'),
                style: Theme.of(context)
                    .textTheme
                    .titleMedium
                    ?.copyWith(fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            SizedBox(
              height: 126,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: _bundles.length,
                separatorBuilder: (_, __) => const SizedBox(width: 10),
                itemBuilder: (_, i) {
                  final b = _bundles[i];
                  return SizedBox(
                    width: 248,
                    child: Card(
                      clipBehavior: Clip.antiAlias,
                      child: InkWell(
                        onTap: () => _openShop(b.shopSlug,
                            widget.lang == AppLang.km ? b.titleKm : b.titleEn),
                        child: Container(
                          padding: const EdgeInsets.all(14),
                          decoration: BoxDecoration(
                            gradient: LinearGradient(
                              colors: [
                                cs.primaryContainer.withValues(alpha: 0.45),
                                cs.surface,
                              ],
                              begin: Alignment.topLeft,
                              end: Alignment.bottomRight,
                            ),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Row(
                                children: [
                                  Container(
                                    padding: const EdgeInsets.symmetric(
                                        horizontal: 8, vertical: 2),
                                    decoration: BoxDecoration(
                                      color: cs.primary,
                                      borderRadius: BorderRadius.circular(6),
                                    ),
                                    child: Text(b.code,
                                        style: TextStyle(
                                            color: cs.onPrimary,
                                            fontSize: 11,
                                            fontWeight: FontWeight.bold)),
                                  ),
                                  const Spacer(),
                                  if (b.savings != '0')
                                    Text('-${b.savings} ${b.currency}',
                                        style: TextStyle(
                                            color: cs.secondary,
                                            fontSize: 12,
                                            fontWeight: FontWeight.bold)),
                                ],
                              ),
                              Text(
                                widget.lang == AppLang.km
                                    ? b.titleKm
                                    : b.titleEn,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(
                                    fontWeight: FontWeight.w700, fontSize: 15),
                              ),
                              Row(
                                children: [
                                  Text('${b.bundlePrice} ${b.currency}',
                                      style: TextStyle(
                                          color: cs.primary,
                                          fontWeight: FontWeight.bold,
                                          fontSize: 15)),
                                  const SizedBox(width: 8),
                                  Text(
                                    b.regularPrice,
                                    style: TextStyle(
                                      color: cs.onSurfaceVariant,
                                      fontSize: 12,
                                      decoration: TextDecoration.lineThrough,
                                    ),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  );
                },
              ),
            ),
            const SizedBox(height: 16),
          ],
          if (!_loading && _offers.isNotEmpty) ...[
            Text(t('offers'),
                style: Theme.of(context)
                    .textTheme
                    .titleMedium
                    ?.copyWith(fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            SizedBox(
              height: 76,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: _offers.length,
                separatorBuilder: (_, __) => const SizedBox(width: 8),
                itemBuilder: (_, i) {
                  final o = _offers[i];
                  return Card(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 12, vertical: 10),
                      child: Row(
                        children: [
                          Icon(Icons.confirmation_num_outlined,
                              color: cs.secondary),
                          const SizedBox(width: 10),
                          Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              Text(o.code,
                                  style: const TextStyle(
                                      fontWeight: FontWeight.bold)),
                              Text(
                                widget.lang == AppLang.km
                                    ? o.titleKm
                                    : o.titleEn,
                                style: Theme.of(context).textTheme.bodySmall,
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                  );
                },
              ),
            ),
            const SizedBox(height: 16),
          ],
          if (!_loading && _trending.isNotEmpty) ...[
            Text(t('trending'),
                style: Theme.of(context)
                    .textTheme
                    .titleMedium
                    ?.copyWith(fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            SizedBox(
              height: 112,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: _trending.length,
                separatorBuilder: (_, __) => const SizedBox(width: 10),
                itemBuilder: (_, i) {
                  final item = _trending[i];
                  return SizedBox(
                    width: 185,
                    child: Card(
                      clipBehavior: Clip.antiAlias,
                      child: InkWell(
                        onTap: () => _openShop(item.shopSlug, item.shopNameEn),
                        child: Padding(
                          padding: const EdgeInsets.all(12),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(
                                widget.lang == AppLang.km
                                    ? item.titleKm
                                    : item.titleEn,
                                maxLines: 2,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(
                                    fontWeight: FontWeight.w600),
                              ),
                              Row(
                                children: [
                                  Expanded(
                                    child: Text(
                                      item.shopNameEn,
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: Theme.of(context)
                                          .textTheme
                                          .labelSmall,
                                    ),
                                  ),
                                  Text('${item.price} ${item.currency}',
                                      style: TextStyle(
                                          color: cs.primary,
                                          fontWeight: FontWeight.bold,
                                          fontSize: 12)),
                                ],
                              ),
                            ],
                          ),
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
            Text(t('shops'),
                style: Theme.of(context)
                    .textTheme
                    .titleMedium
                    ?.copyWith(fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            ..._shops.map(
              (s) => Card(
                margin: const EdgeInsets.only(bottom: 10),
                clipBehavior: Clip.antiAlias,
                child: InkWell(
                  onTap: () => _openShop(
                      s.slug, widget.lang == AppLang.km ? s.nameKm : s.nameEn),
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Row(
                      children: [
                        CircleAvatar(
                          radius: 24,
                          backgroundColor: cs.primaryContainer,
                          child: Icon(Icons.storefront,
                              color: cs.onPrimaryContainer),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                widget.lang == AppLang.km ? s.nameKm : s.nameEn,
                                style: const TextStyle(
                                    fontWeight: FontWeight.w700, fontSize: 15),
                              ),
                              const SizedBox(height: 4),
                              Wrap(
                                spacing: 8,
                                runSpacing: 4,
                                crossAxisAlignment: WrapCrossAlignment.center,
                                children: [
                                  Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      Icon(Icons.location_on_outlined,
                                          size: 14, color: cs.onSurfaceVariant),
                                      const SizedBox(width: 2),
                                      Text(s.primaryKhan,
                                          style: Theme.of(context)
                                              .textTheme
                                              .bodySmall),
                                    ],
                                  ),
                                  Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      const Icon(Icons.star,
                                          size: 14, color: Colors.amber),
                                      const SizedBox(width: 2),
                                      Text(
                                          '${s.avgRating.toStringAsFixed(1)} (${s.reviewCount})',
                                          style: Theme.of(context)
                                              .textTheme
                                              .bodySmall),
                                    ],
                                  ),
                                  Text(s.primaryCurrency,
                                      style: Theme.of(context)
                                          .textTheme
                                          .labelSmall),
                                ],
                              ),
                            ],
                          ),
                        ),
                        FilledButton.tonal(
                          onPressed: () => _openShop(s.slug,
                              widget.lang == AppLang.km ? s.nameKm : s.nameEn),
                          child: Text(t('open_menu')),
                        ),
                      ],
                    ),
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
