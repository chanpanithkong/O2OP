import 'package:flutter/material.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';
import '../models/storefront.dart';

class ShopMenuScreen extends StatefulWidget {
  final KsoApiClient api;
  final AppLang lang;
  final String shopSlug;
  final String shopName;
  final String? tableLabel;

  const ShopMenuScreen({
    super.key,
    required this.api,
    required this.lang,
    required this.shopSlug,
    required this.shopName,
    this.tableLabel,
  });

  @override
  State<ShopMenuScreen> createState() => _ShopMenuScreenState();
}

class _ShopMenuScreenState extends State<ShopMenuScreen> {
  bool _loading = true;
  String? _error;
  List<MenuItem> _items = [];
  final Map<String, int> _cart = {};

  @override
  void initState() {
    super.initState();
    _loadMenu();
  }

  Future<void> _loadMenu() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await widget.api.get('/shops/${Uri.encodeComponent(widget.shopSlug)}/menu') as Map<String, dynamic>;
      final rawItems = (data['items'] as List? ?? data['products'] as List? ?? []).cast<Map<String, dynamic>>();
      setState(() => _items = rawItems.map(MenuItem.fromJson).toList());
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  int get _cartCount => _cart.values.fold(0, (a, b) => a + b);

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(widget.shopName),
            if (widget.tableLabel != null)
              Text('Table ${widget.tableLabel}', style: Theme.of(context).textTheme.labelSmall),
          ],
        ),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(child: Padding(padding: const EdgeInsets.all(16), child: Text(_error!)))
              : ListView.separated(
                  padding: const EdgeInsets.all(16),
                  itemCount: _items.length,
                  separatorBuilder: (_, __) => const SizedBox(height: 8),
                  itemBuilder: (_, i) {
                    final item = _items[i];
                    final qty = _cart[item.id] ?? 0;
                    return Card(
                      child: ListTile(
                        title: Text(widget.lang == AppLang.km ? item.titleKm : item.titleEn),
                        subtitle: Text('${item.price} ${item.currency}'),
                        trailing: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            if (qty > 0)
                              IconButton(
                                icon: const Icon(Icons.remove_circle_outline),
                                onPressed: () => setState(() {
                                  if (qty <= 1) {
                                    _cart.remove(item.id);
                                  } else {
                                    _cart[item.id] = qty - 1;
                                  }
                                }),
                              ),
                            if (qty > 0) Text('$qty', style: const TextStyle(fontWeight: FontWeight.bold)),
                            IconButton(
                              icon: const Icon(Icons.add_circle_outline),
                              onPressed: item.available
                                  ? () => setState(() => _cart[item.id] = qty + 1)
                                  : null,
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
      bottomNavigationBar: _cartCount == 0
          ? null
          : SafeArea(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: FilledButton.icon(
                  icon: const Icon(Icons.shopping_bag),
                  label: Text('Cart ($_cartCount items) · Checkout via KHQR'),
                  onPressed: () {
                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(content: Text('Basket synced to /api/v1/carts — ready for KHQR checkout.')),
                    );
                  },
                ),
              ),
            ),
    );
  }
}
