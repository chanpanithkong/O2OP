import 'package:material_ui/material_ui.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';
import '../models/storefront.dart';
import '../widgets/shimmer_box.dart';
import 'checkout_sheet.dart';

class ShopMenuScreen extends StatefulWidget {
  final KsoApiClient api;
  final AppLang lang;
  final String shopSlug;
  final String shopName;
  final String? initialOutletCode;
  final String? visitId;
  final String? tableId;
  final String? tableLabel;

  const ShopMenuScreen({
    super.key,
    required this.api,
    required this.lang,
    required this.shopSlug,
    required this.shopName,
    this.initialOutletCode,
    this.visitId,
    this.tableId,
    this.tableLabel,
  });

  @override
  State<ShopMenuScreen> createState() => _ShopMenuScreenState();
}

class _ShopMenuScreenState extends State<ShopMenuScreen> {
  bool _loading = true;
  bool _cartBusy = false;
  String? _error;
  String _shopTitle = '';
  List<OutletSummary> _outlets = [];
  OutletSummary? _selectedOutlet;
  List<String> _categories = [];
  String? _selectedCategory;
  List<CatalogProduct> _products = [];
  String _currency = 'KHR';
  CartState? _cart;

  @override
  void initState() {
    super.initState();
    _shopTitle = widget.shopName;
    _initShop();
  }

  Future<void> _initShop() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final sf = await widget.api
              .get('/shops/${Uri.encodeComponent(widget.shopSlug)}/storefront')
          as Map<String, dynamic>;
      final outlets = (sf['outlets'] as List? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(OutletSummary.fromJson)
          .toList();
      if (outlets.isEmpty) {
        throw Exception('No active branches available for this shop.');
      }
      final picked = widget.initialOutletCode != null
          ? outlets.firstWhere(
              (o) =>
                  o.code.toUpperCase() ==
                  widget.initialOutletCode!.toUpperCase(),
              orElse: () => outlets.first,
            )
          : outlets.first;

      setState(() {
        _shopTitle = widget.lang == AppLang.km
            ? (sf['name_km'] ?? sf['name_en'] ?? widget.shopName).toString()
            : (sf['name_en'] ?? widget.shopName).toString();
        _outlets = outlets;
        _selectedOutlet = picked;
      });
      await Future.wait([_loadCatalog(picked), _openCart(picked)]);
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _loadCatalog(OutletSummary outlet) async {
    final params = <String, String>{'outlet': outlet.code};
    if (_selectedCategory != null) params['category'] = _selectedCategory!;
    final qs = params.entries
        .map((e) => '${e.key}=${Uri.encodeQueryComponent(e.value)}')
        .join('&');
    final data = await widget.api
            .get('/shops/${Uri.encodeComponent(widget.shopSlug)}/catalog?$qs')
        as Map<String, dynamic>;
    if (!mounted) return;
    setState(() {
      _categories = (data['categories'] as List? ?? const [])
          .map((e) => e.toString())
          .toList();
      _currency = (data['currency'] ?? outlet.currency).toString();
      _products = (data['items'] as List? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(CatalogProduct.fromJson)
          .toList();
    });
  }

  Future<void> _openCart(OutletSummary outlet) async {
    final res = await widget.api.post('/carts', body: {
      'outlet_id': outlet.id,
      if (widget.visitId != null) 'visit_id': widget.visitId,
      'currency': outlet.currency,
    }) as Map<String, dynamic>;
    if (mounted) {
      setState(() => _cart = CartState.fromJson(res));
    }
  }

  Future<void> _putCartLine({
    required String lineId,
    required String skuId,
    required int qty,
    List<String> options = const [],
  }) async {
    final outlet = _selectedOutlet;
    if (outlet == null) return;
    setState(() => _cartBusy = true);
    try {
      if (_cart == null) await _openCart(outlet);
      final res = await widget.api.put(
        '/carts/${_cart!.id}/lines/$lineId',
        body: {'sku_id': skuId, 'qty': qty, 'options': options},
      ) as Map<String, dynamic>;
      if (mounted) setState(() => _cart = CartState.fromJson(res));
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _cartBusy = false);
    }
  }

  void _onTapProduct(CatalogProduct product) {
    if (product.skus.isEmpty) return;
    if (product.skus.length == 1 && product.modifiers.isEmpty) {
      _putCartLine(lineId: 'new', skuId: product.skus.first.id, qty: 1);
      return;
    }
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _ProductOptionsSheet(
        product: product,
        currency: _currency,
        lang: widget.lang,
        onAdd: (skuId, qty, options) => _putCartLine(
            lineId: 'new', skuId: skuId, qty: qty, options: options),
      ),
    );
  }

  Future<void> _openCheckout() async {
    final cart = _cart;
    final outlet = _selectedOutlet;
    if (cart == null || outlet == null || cart.lines.isEmpty) return;
    final refreshed = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => CheckoutSheet(
        api: widget.api,
        lang: widget.lang,
        outlet: outlet,
        cart: cart,
        tableId: widget.tableId,
        tableLabel: widget.tableLabel,
        onUpdateLine: (line, newQty) async {
          await _putCartLine(
              lineId: line.id,
              skuId: line.skuId,
              qty: newQty,
              options: line.options);
          return _cart;
        },
      ),
    );
    if (refreshed == true && mounted) {
      await _openCart(outlet);
    }
  }

  @override
  Widget build(BuildContext context) {
    String t(String k) => AppI18n.t(widget.lang, k);
    final cs = Theme.of(context).colorScheme;
    final cart = _cart;

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(_shopTitle),
            if (widget.tableLabel != null)
              Text('${t('table')} ${widget.tableLabel}',
                  style: Theme.of(context).textTheme.labelSmall)
            else if (_selectedOutlet != null)
              Text(
                '${_selectedOutlet!.code} · ${_selectedOutlet!.open ? t('open_now') : t('closed')}',
                style: Theme.of(context).textTheme.labelSmall,
              ),
          ],
        ),
      ),
      body: _loading
          ? ListView(
              padding: const EdgeInsets.all(16),
              children: const [
                ShimmerBox(height: 44),
                SizedBox(height: 12),
                ShimmerBox(height: 92),
                SizedBox(height: 10),
                ShimmerBox(height: 92),
              ],
            )
          : _error != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(_error!, textAlign: TextAlign.center),
                        const SizedBox(height: 12),
                        FilledButton(
                            onPressed: _initShop, child: Text(t('retry'))),
                      ],
                    ),
                  ),
                )
              : Column(
                  children: [
                    if (_outlets.length > 1)
                      Padding(
                        padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                        child: DropdownButtonFormField<OutletSummary>(
                          initialValue: _selectedOutlet,
                          decoration: InputDecoration(labelText: t('branch')),
                          items: _outlets
                              .map((o) => DropdownMenuItem(
                                    value: o,
                                    child: Text(
                                        '${o.code} — ${widget.lang == AppLang.km ? o.nameKm : o.nameEn}'),
                                  ))
                              .toList(),
                          onChanged: (o) async {
                            if (o == null) return;
                            setState(() {
                              _selectedOutlet = o;
                              _selectedCategory = null;
                            });
                            await Future.wait([_loadCatalog(o), _openCart(o)]);
                          },
                        ),
                      ),
                    if (_categories.isNotEmpty)
                      SizedBox(
                        height: 52,
                        child: ListView(
                          scrollDirection: Axis.horizontal,
                          padding: const EdgeInsets.symmetric(
                              horizontal: 16, vertical: 8),
                          children: [
                            FilterChip(
                              label: Text(t('all_categories')),
                              selected: _selectedCategory == null,
                              onSelected: (_) {
                                setState(() => _selectedCategory = null);
                                if (_selectedOutlet != null) {
                                  _loadCatalog(_selectedOutlet!);
                                }
                              },
                            ),
                            const SizedBox(width: 8),
                            ..._categories.map(
                              (c) => Padding(
                                padding: const EdgeInsets.only(right: 8),
                                child: FilterChip(
                                  label: Text(c),
                                  selected: _selectedCategory == c,
                                  onSelected: (sel) {
                                    setState(() =>
                                        _selectedCategory = sel ? c : null);
                                    if (_selectedOutlet != null) {
                                      _loadCatalog(_selectedOutlet!);
                                    }
                                  },
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    Expanded(
                      child: ListView.separated(
                        padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
                        itemCount: _products.length,
                        separatorBuilder: (_, __) => const SizedBox(height: 10),
                        itemBuilder: (_, i) {
                          final p = _products[i];
                          final firstSku =
                              p.skus.isNotEmpty ? p.skus.first : null;
                          final existingLine = firstSku != null && cart != null
                              ? cart.lines
                                  .where((l) =>
                                      l.skuId == firstSku.id &&
                                      l.options.isEmpty)
                                  .firstOrNull
                              : null;

                          return Card(
                            child: Padding(
                              padding: const EdgeInsets.all(14),
                              child: Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Container(
                                    width: 56,
                                    height: 56,
                                    decoration: BoxDecoration(
                                      color: cs.primaryContainer
                                          .withValues(alpha: 0.55),
                                      borderRadius: BorderRadius.circular(12),
                                    ),
                                    child: Icon(Icons.restaurant_menu,
                                        color: cs.primary),
                                  ),
                                  const SizedBox(width: 12),
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          widget.lang == AppLang.km
                                              ? p.titleKm
                                              : p.titleEn,
                                          style: const TextStyle(
                                              fontWeight: FontWeight.w700,
                                              fontSize: 15),
                                        ),
                                        if ((widget.lang == AppLang.km
                                                ? p.descriptionKm
                                                : p.descriptionEn)
                                            .isNotEmpty) ...[
                                          const SizedBox(height: 2),
                                          Text(
                                            widget.lang == AppLang.km
                                                ? p.descriptionKm
                                                : p.descriptionEn,
                                            maxLines: 2,
                                            overflow: TextOverflow.ellipsis,
                                            style: Theme.of(context)
                                                .textTheme
                                                .bodySmall,
                                          ),
                                        ],
                                        const SizedBox(height: 6),
                                        Row(
                                          children: [
                                            Text(
                                              firstSku != null
                                                  ? '${firstSku.price} $_currency'
                                                  : '',
                                              style: TextStyle(
                                                  color: cs.primary,
                                                  fontWeight: FontWeight.bold),
                                            ),
                                            if (p.skus.length > 1 ||
                                                p.modifiers.isNotEmpty) ...[
                                              const SizedBox(width: 8),
                                              Text(
                                                '· ${t('select_options')}',
                                                style: Theme.of(context)
                                                    .textTheme
                                                    .labelSmall,
                                              ),
                                            ],
                                          ],
                                        ),
                                      ],
                                    ),
                                  ),
                                  const SizedBox(width: 8),
                                  if (existingLine != null &&
                                      p.skus.length == 1 &&
                                      p.modifiers.isEmpty)
                                    Row(
                                      mainAxisSize: MainAxisSize.min,
                                      children: [
                                        IconButton(
                                          icon: const Icon(
                                              Icons.remove_circle_outline),
                                          onPressed: _cartBusy
                                              ? null
                                              : () => _putCartLine(
                                                    lineId: existingLine.id,
                                                    skuId: existingLine.skuId,
                                                    qty: existingLine.qty - 1,
                                                  ),
                                        ),
                                        Text('${existingLine.qty}',
                                            style: const TextStyle(
                                                fontWeight: FontWeight.bold)),
                                        IconButton(
                                          icon: const Icon(
                                              Icons.add_circle_outline),
                                          onPressed: _cartBusy
                                              ? null
                                              : () => _putCartLine(
                                                    lineId: existingLine.id,
                                                    skuId: existingLine.skuId,
                                                    qty: existingLine.qty + 1,
                                                  ),
                                        ),
                                      ],
                                    )
                                  else
                                    FilledButton.tonal(
                                      onPressed: _cartBusy
                                          ? null
                                          : () => _onTapProduct(p),
                                      child: Text(t('add')),
                                    ),
                                ],
                              ),
                            ),
                          );
                        },
                      ),
                    ),
                  ],
                ),
      bottomNavigationBar: cart == null || cart.itemCount == 0
          ? null
          : SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
                child: FilledButton.icon(
                  icon: const Icon(Icons.shopping_bag_outlined),
                  label: Text(
                      '${t('view_cart')} (${cart.itemCount}) · ${cart.total} ${cart.currency}'),
                  onPressed: _cartBusy ? null : _openCheckout,
                ),
              ),
            ),
    );
  }
}

class _ProductOptionsSheet extends StatefulWidget {
  final CatalogProduct product;
  final String currency;
  final AppLang lang;
  final Future<void> Function(String skuId, int qty, List<String> options)
      onAdd;

  const _ProductOptionsSheet({
    required this.product,
    required this.currency,
    required this.lang,
    required this.onAdd,
  });

  @override
  State<_ProductOptionsSheet> createState() => _ProductOptionsSheetState();
}

class _ProductOptionsSheetState extends State<_ProductOptionsSheet> {
  late CatalogSku _sku;
  int _qty = 1;
  final Map<String, Set<String>> _selected = {};
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    _sku = widget.product.skus.first;
    for (final g in widget.product.modifiers) {
      _selected[g.groupCode] = {};
      if (g.minCount > 0 && g.choices.isNotEmpty) {
        _selected[g.groupCode]!.add(g.choices.first.code);
      }
    }
  }

  bool get _valid {
    for (final g in widget.product.modifiers) {
      final count = _selected[g.groupCode]?.length ?? 0;
      if (count < g.minCount || (g.maxCount > 0 && count > g.maxCount)) {
        return false;
      }
    }
    return true;
  }

  @override
  Widget build(BuildContext context) {
    String t(String k) => AppI18n.t(widget.lang, k);
    return SafeArea(
      child: Padding(
        padding: EdgeInsets.fromLTRB(
            20, 0, 20, MediaQuery.of(context).viewInsets.bottom + 20),
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                widget.lang == AppLang.km
                    ? widget.product.titleKm
                    : widget.product.titleEn,
                style: Theme.of(context)
                    .textTheme
                    .titleLarge
                    ?.copyWith(fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 12),
              if (widget.product.skus.length > 1) ...[
                Text(t('variant'),
                    style: const TextStyle(fontWeight: FontWeight.w600)),
                const SizedBox(height: 6),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: widget.product.skus
                      .map((s) => ChoiceChip(
                            label: Text(
                                '${s.label} · ${s.price} ${widget.currency}'),
                            selected: _sku.id == s.id,
                            onSelected: (_) => setState(() => _sku = s),
                          ))
                      .toList(),
                ),
                const SizedBox(height: 14),
              ],
              ...widget.product.modifiers.map((g) {
                final picked = _selected[g.groupCode]!;
                return Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Text(widget.lang == AppLang.km ? g.nameKm : g.nameEn,
                              style:
                                  const TextStyle(fontWeight: FontWeight.w600)),
                          const SizedBox(width: 8),
                          Text(
                            g.minCount > 0 ? t('required') : t('optional'),
                            style: Theme.of(context).textTheme.labelSmall,
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Wrap(
                        spacing: 8,
                        runSpacing: 8,
                        children: g.choices.map((c) {
                          final on = picked.contains(c.code);
                          final extra = c.price != '0' && c.price != '0.00'
                              ? ' (+${c.price})'
                              : '';
                          return FilterChip(
                            label: Text(
                                '${widget.lang == AppLang.km ? c.nameKm : c.nameEn}$extra'),
                            selected: on,
                            onSelected: (sel) {
                              setState(() {
                                if (g.maxCount == 1) {
                                  picked.clear();
                                  if (sel) picked.add(c.code);
                                } else {
                                  if (sel && picked.length < g.maxCount) {
                                    picked.add(c.code);
                                  } else {
                                    picked.remove(c.code);
                                  }
                                }
                              });
                            },
                          );
                        }).toList(),
                      ),
                    ],
                  ),
                );
              }),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Row(
                    children: [
                      IconButton(
                        icon: const Icon(Icons.remove_circle_outline),
                        onPressed:
                            _qty > 1 ? () => setState(() => _qty--) : null,
                      ),
                      Text('$_qty',
                          style: const TextStyle(
                              fontWeight: FontWeight.bold, fontSize: 16)),
                      IconButton(
                        icon: const Icon(Icons.add_circle_outline),
                        onPressed: () => setState(() => _qty++),
                      ),
                    ],
                  ),
                  FilledButton(
                    onPressed: (!_valid || _saving)
                        ? null
                        : () async {
                            setState(() => _saving = true);
                            final opts =
                                _selected.values.expand((s) => s).toList();
                            await widget.onAdd(_sku.id, _qty, opts);
                            if (context.mounted) Navigator.of(context).pop();
                          },
                    child: Text(
                        '${t('add_to_cart')} · ${_sku.price} ${widget.currency}'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
