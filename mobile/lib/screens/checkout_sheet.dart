import 'package:material_ui/material_ui.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';
import '../models/storefront.dart';
import 'khqr_order_screen.dart';

class CheckoutSheet extends StatefulWidget {
  final KsoApiClient api;
  final AppLang lang;
  final OutletSummary outlet;
  final CartState cart;
  final String? tableId;
  final String? tableLabel;
  final Future<CartState?> Function(CartLineItem line, int newQty) onUpdateLine;

  const CheckoutSheet({
    super.key,
    required this.api,
    required this.lang,
    required this.outlet,
    required this.cart,
    this.tableId,
    this.tableLabel,
    required this.onUpdateLine,
  });

  @override
  State<CheckoutSheet> createState() => _CheckoutSheetState();
}

class _CheckoutSheetState extends State<CheckoutSheet> {
  late CartState _cart;
  late String _mode;
  late String _tender;
  final _nameCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController();
  final _noteCtrl = TextEditingController();
  final _landmarkCtrl = TextEditingController();
  bool _busy = false;
  String? _error;
  String? _deliveryFeeNote;

  @override
  void initState() {
    super.initState();
    _cart = widget.cart;
    final hasTable =
        widget.tableId != null && widget.outlet.modes.contains('TABLE');
    _mode = hasTable
        ? 'TABLE'
        : (widget.outlet.modes.contains('PICKUP')
            ? 'PICKUP'
            : (widget.outlet.modes.isNotEmpty
                ? widget.outlet.modes.first
                : 'PICKUP'));
    _tender = widget.outlet.tenders.contains('KHQR')
        ? 'KHQR'
        : (widget.outlet.tenders.isNotEmpty
            ? widget.outlet.tenders.first
            : 'COUNTER');
  }

  Future<void> _estimateDelivery() async {
    setState(() {
      _busy = true;
      _error = null;
      _deliveryFeeNote = null;
    });
    try {
      final res = await widget.api.post('/delivery/quotes', body: {
        'outlet_id': widget.outlet.id,
        'mode': 'DELIVERY',
        'distance_m': 2500,
        'landmark': _landmarkCtrl.text.trim().isEmpty
            ? 'Phnom Penh'
            : _landmarkCtrl.text.trim(),
        'merchandise_subtotal':
            double.tryParse(_cart.total.replaceAll(',', '')) ?? 0,
      }) as Map<String, dynamic>;
      setState(() {
        if (res['eligible'] == true) {
          _deliveryFeeNote =
              'Zone ${res['zone_code'] ?? 'DIST'} · Fee: ${res['fee']} ${res['currency']}';
        } else {
          _deliveryFeeNote =
              'Delivery unavailable (${res['reason'] ?? 'OUT_OF_RANGE'}) — use Pickup.';
        }
      });
    } catch (e) {
      setState(() => _deliveryFeeNote = e.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _placeOrder() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final quote = await widget.api.post('/quotes', body: {
        'cart_id': _cart.id,
        'version': _cart.version,
        'mode': _mode,
      }) as Map<String, dynamic>;

      final dueStr =
          (quote['due'] ?? _cart.total).toString().replaceAll(',', '');
      final acceptedTotal = double.tryParse(dueStr) ?? 0;

      final checkout = await widget.api.post(
        '/checkout',
        idempotencyKey: widget.api.newIdempotencyKey('chk'),
        body: {
          'quote_id': quote['id'],
          'tender': _tender,
          'accepted_total': acceptedTotal,
          if (_mode == 'TABLE' && widget.tableId != null)
            'table_id': widget.tableId,
          if (_nameCtrl.text.trim().isNotEmpty)
            'contact_name': _nameCtrl.text.trim(),
          if (_phoneCtrl.text.trim().isNotEmpty)
            'contact_phone': _phoneCtrl.text.trim(),
          if (_noteCtrl.text.trim().isNotEmpty) 'note': _noteCtrl.text.trim(),
        },
      ) as Map<String, dynamic>;

      if (!mounted) return;
      final orderId = checkout['order_id'].toString();
      final orderNo = (checkout['order_no'] ?? '').toString();
      final intentId = checkout['intent_id']?.toString();

      Navigator.of(context).pop(true);
      Navigator.of(context).push(
        MaterialPageRoute(
          builder: (_) => KhqrOrderScreen(
            api: widget.api,
            lang: widget.lang,
            orderId: orderId,
            orderNo: orderNo,
            initialIntentId: intentId,
          ),
        ),
      );
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _nameCtrl.dispose();
    _phoneCtrl.dispose();
    _noteCtrl.dispose();
    _landmarkCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    String t(String k) => AppI18n.t(widget.lang, k);
    final cs = Theme.of(context).colorScheme;
    final availableModes = <String>[
      if (widget.tableId != null && widget.outlet.modes.contains('TABLE'))
        'TABLE',
      if (widget.outlet.modes.contains('PICKUP')) 'PICKUP',
    ];
    if (availableModes.isEmpty) availableModes.add('PICKUP');

    return SafeArea(
      child: Padding(
        padding: EdgeInsets.fromLTRB(
            20, 0, 20, MediaQuery.of(context).viewInsets.bottom + 20),
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(t('checkout'),
                  style: Theme.of(context)
                      .textTheme
                      .titleLarge
                      ?.copyWith(fontWeight: FontWeight.bold)),
              const SizedBox(height: 12),
              ..._cart.lines.map(
                (l) => Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                                widget.lang == AppLang.km
                                    ? l.titleKm
                                    : l.titleEn,
                                style: const TextStyle(
                                    fontWeight: FontWeight.w600)),
                            Text('${l.lineTotal} ${_cart.currency}',
                                style: Theme.of(context).textTheme.bodySmall),
                          ],
                        ),
                      ),
                      IconButton(
                        icon: const Icon(Icons.remove_circle_outline, size: 20),
                        onPressed: _busy
                            ? null
                            : () async {
                                final next =
                                    await widget.onUpdateLine(l, l.qty - 1);
                                if (!context.mounted) return;
                                if (next != null) {
                                  setState(() => _cart = next);
                                  if (_cart.lines.isEmpty) {
                                    Navigator.of(context).pop(false);
                                  }
                                }
                              },
                      ),
                      Text('${l.qty}',
                          style: const TextStyle(fontWeight: FontWeight.bold)),
                      IconButton(
                        icon: const Icon(Icons.add_circle_outline, size: 20),
                        onPressed: _busy
                            ? null
                            : () async {
                                final next =
                                    await widget.onUpdateLine(l, l.qty + 1);
                                if (next != null && mounted) {
                                  setState(() => _cart = next);
                                }
                              },
                      ),
                    ],
                  ),
                ),
              ),
              const Divider(height: 20),
              Text(t('fulfillment_mode'),
                  style: const TextStyle(fontWeight: FontWeight.w600)),
              const SizedBox(height: 6),
              Wrap(
                spacing: 8,
                children: availableModes
                    .map((m) => ChoiceChip(
                          label: Text(m == 'TABLE'
                              ? '${t('mode_table')}${widget.tableLabel != null ? ' (${widget.tableLabel})' : ''}'
                              : t('mode_pickup')),
                          selected: _mode == m,
                          onSelected: (_) => setState(() => _mode = m),
                        ))
                    .toList(),
              ),
              const SizedBox(height: 12),
              Text(t('payment_method'),
                  style: const TextStyle(fontWeight: FontWeight.w600)),
              const SizedBox(height: 6),
              Wrap(
                spacing: 8,
                children: (widget.outlet.tenders.isEmpty
                        ? ['COUNTER']
                        : widget.outlet.tenders)
                    .map((td) => ChoiceChip(
                          label: Text(td == 'KHQR'
                              ? t('tender_khqr')
                              : t('tender_counter')),
                          selected: _tender == td,
                          onSelected: (_) => setState(() => _tender = td),
                        ))
                    .toList(),
              ),
              const SizedBox(height: 12),
              TextField(
                  controller: _nameCtrl,
                  decoration: InputDecoration(labelText: t('contact_name'))),
              const SizedBox(height: 8),
              TextField(
                controller: _phoneCtrl,
                keyboardType: TextInputType.phone,
                decoration: InputDecoration(labelText: t('contact_phone')),
              ),
              const SizedBox(height: 8),
              TextField(
                  controller: _noteCtrl,
                  decoration: InputDecoration(labelText: t('order_note'))),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _landmarkCtrl,
                      decoration:
                          InputDecoration(labelText: t('delivery_landmark')),
                    ),
                  ),
                  const SizedBox(width: 8),
                  OutlinedButton(
                    onPressed: _busy ? null : _estimateDelivery,
                    child: Text(t('check_delivery_fee')),
                  ),
                ],
              ),
              if (_deliveryFeeNote != null) ...[
                const SizedBox(height: 6),
                Text(_deliveryFeeNote!,
                    style: Theme.of(context).textTheme.bodySmall),
              ],
              const SizedBox(height: 14),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(t('total'),
                      style: Theme.of(context)
                          .textTheme
                          .titleMedium
                          ?.copyWith(fontWeight: FontWeight.bold)),
                  Text('${_cart.total} ${_cart.currency}',
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.bold, color: cs.primary)),
                ],
              ),
              if (_error != null) ...[
                const SizedBox(height: 8),
                Text(_error!, style: TextStyle(color: cs.error, fontSize: 13)),
              ],
              const SizedBox(height: 12),
              FilledButton.icon(
                icon: const Icon(Icons.check_circle_outline),
                label: Text(_busy ? '...' : t('place_order')),
                onPressed: _busy ? null : _placeOrder,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
