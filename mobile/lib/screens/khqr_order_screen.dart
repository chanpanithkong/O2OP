import 'dart:async';
import 'package:material_ui/material_ui.dart';
import 'package:qr_flutter/qr_flutter.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';
import '../models/storefront.dart';

class KhqrOrderScreen extends StatefulWidget {
  final KsoApiClient api;
  final AppLang lang;
  final String orderId;
  final String orderNo;
  final String? initialIntentId;

  const KhqrOrderScreen({
    super.key,
    required this.api,
    required this.lang,
    required this.orderId,
    required this.orderNo,
    this.initialIntentId,
  });

  @override
  State<KhqrOrderScreen> createState() => _KhqrOrderScreenState();
}

class _KhqrOrderScreenState extends State<KhqrOrderScreen> {
  bool _loading = true;
  bool _simulating = false;
  String? _error;
  Map<String, dynamic>? _order;
  KhqrIntent? _intent;
  Timer? _pollTimer;
  Timer? _tickTimer;
  int _secondsLeft = 0;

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
      final orderData = await widget.api.get('/orders/${widget.orderId}')
          as Map<String, dynamic>;
      KhqrIntent? intent;
      final payState = (orderData['pay_state'] ?? '').toString();
      if (widget.initialIntentId != null) {
        final st =
            await widget.api.get('/payments/${widget.initialIntentId}/status')
                as Map<String, dynamic>;
        intent = KhqrIntent.fromJson(st);
        if (intent.qr == null && !intent.isPaid && payState != 'PAID') {
          try {
            final fresh = await widget.api
                .post('/orders/${widget.orderId}/khqr') as Map<String, dynamic>;
            intent = KhqrIntent.fromJson(fresh);
          } catch (_) {
            // keep status view
          }
        }
      } else if (payState == 'AWAITING' || payState == 'DUE_AT_COUNTER') {
        try {
          final fresh = await widget.api.post('/orders/${widget.orderId}/khqr')
              as Map<String, dynamic>;
          intent = KhqrIntent.fromJson(fresh);
        } catch (_) {
          // counter-only order
        }
      }

      if (!mounted) return;
      setState(() {
        _order = orderData;
        _intent = intent;
        _secondsLeft = intent?.secondsLeft ?? 0;
      });
      _startTimers();
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _startTimers() {
    _pollTimer?.cancel();
    _tickTimer?.cancel();
    if (_intent == null || _intent!.isPaid || _intent!.state == 'EXPIRED') {
      return;
    }

    _tickTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) return;
      if (_secondsLeft > 0) setState(() => _secondsLeft--);
    });
    _pollTimer =
        Timer.periodic(const Duration(seconds: 3), (_) => _pollStatus());
  }

  Future<void> _pollStatus() async {
    final intent = _intent;
    if (intent == null || !mounted) return;
    try {
      final st = await widget.api.get('/payments/${intent.id}/status')
          as Map<String, dynamic>;
      final next = KhqrIntent.fromJson(st);
      final orderData = await widget.api.get('/orders/${widget.orderId}')
          as Map<String, dynamic>;
      if (!mounted) return;
      setState(() {
        _intent = next;
        _order = orderData;
        _secondsLeft = next.secondsLeft;
      });
      if (next.isPaid || next.state == 'EXPIRED') {
        _pollTimer?.cancel();
        _tickTimer?.cancel();
      }
    } catch (_) {
      // silent poll retry
    }
  }

  Future<void> _simulateSandboxPay() async {
    final intent = _intent;
    if (intent == null) return;
    setState(() => _simulating = true);
    try {
      await widget.api.post('/sandbox/payments/${intent.id}',
          body: {'outcome': 'EXACT', 'callback': true});
      await _pollStatus();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _simulating = false);
    }
  }

  String _formatSeconds(int s) {
    final m = (s ~/ 60).toString().padLeft(2, '0');
    final r = (s % 60).toString().padLeft(2, '0');
    return '$m:$r';
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    _tickTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    String t(String k) => AppI18n.t(widget.lang, k);
    final cs = Theme.of(context).colorScheme;
    final intent = _intent;
    final fulfillment =
        (_order?['fulfillment'] ?? intent?.fulfillment ?? 'SUBMITTED')
            .toString();
    final payState =
        (_order?['pay_state'] ?? intent?.payState ?? 'AWAITING').toString();
    final total = (_order?['total'] ?? intent?.amount ?? '0').toString();
    final currency =
        (_order?['currency'] ?? intent?.currency ?? 'KHR').toString();

    return Scaffold(
      appBar: AppBar(
        title: Text(
            '${t('order_no')} ${widget.orderNo.isEmpty ? widget.orderId.substring(0, 8) : widget.orderNo}'),
        actions: [
          IconButton(icon: const Icon(Icons.refresh), onPressed: _load),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(_error!, textAlign: TextAlign.center),
                        const SizedBox(height: 12),
                        FilledButton(onPressed: _load, child: Text(t('retry'))),
                      ],
                    ),
                  ),
                )
              : ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(t('order_status'),
                                style: Theme.of(context)
                                    .textTheme
                                    .titleMedium
                                    ?.copyWith(fontWeight: FontWeight.bold)),
                            const SizedBox(height: 10),
                            Wrap(
                              spacing: 8,
                              runSpacing: 8,
                              children: [
                                Chip(
                                    avatar: const Icon(Icons.receipt_long,
                                        size: 16),
                                    label: Text(fulfillment)),
                                Chip(
                                  avatar: Icon(
                                      payState == 'PAID'
                                          ? Icons.check_circle
                                          : Icons.payments_outlined,
                                      size: 16),
                                  label: Text(payState),
                                ),
                              ],
                            ),
                            const SizedBox(height: 10),
                            Text('${t('total')}: $total $currency',
                                style: TextStyle(
                                    color: cs.primary,
                                    fontWeight: FontWeight.bold,
                                    fontSize: 18)),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: 14),
                    if (intent != null) ...[
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(18),
                          child: Column(
                            children: [
                              Text(t('khqr_title'),
                                  style: Theme.of(context)
                                      .textTheme
                                      .titleMedium
                                      ?.copyWith(fontWeight: FontWeight.bold)),
                              const SizedBox(height: 6),
                              if (intent.isPaid) ...[
                                Icon(Icons.verified,
                                    size: 64, color: cs.primary),
                                const SizedBox(height: 8),
                                Text(t('payment_paid'),
                                    style: TextStyle(
                                        color: cs.primary,
                                        fontWeight: FontWeight.bold,
                                        fontSize: 18)),
                              ] else if (intent.qr != null &&
                                  _secondsLeft > 0) ...[
                                Text(t('khqr_scan_hint'),
                                    style:
                                        Theme.of(context).textTheme.bodySmall),
                                const SizedBox(height: 14),
                                Container(
                                  padding: const EdgeInsets.all(14),
                                  decoration: BoxDecoration(
                                    color: Colors.white,
                                    borderRadius: BorderRadius.circular(16),
                                  ),
                                  child: QrImageView(
                                    data: intent.qr!,
                                    size: 210,
                                    backgroundColor: Colors.white,
                                  ),
                                ),
                                const SizedBox(height: 12),
                                Text(
                                    '${t('expires_in')} ${_formatSeconds(_secondsLeft)}',
                                    style: TextStyle(
                                        color: cs.secondary,
                                        fontWeight: FontWeight.bold)),
                              ] else ...[
                                Icon(Icons.hourglass_empty,
                                    size: 52, color: cs.error),
                                const SizedBox(height: 8),
                                Text(
                                  intent.state == 'VERIFYING'
                                      ? t('payment_verifying')
                                      : t('payment_expired'),
                                  style: TextStyle(
                                      color: cs.error,
                                      fontWeight: FontWeight.bold),
                                ),
                              ],
                              const Divider(height: 24),
                              Row(
                                mainAxisAlignment:
                                    MainAxisAlignment.spaceBetween,
                                children: [
                                  Text(t('payee'),
                                      style: Theme.of(context)
                                          .textTheme
                                          .bodySmall),
                                  Text(intent.payee,
                                      style: const TextStyle(
                                          fontWeight: FontWeight.w600)),
                                ],
                              ),
                              const SizedBox(height: 4),
                              Row(
                                mainAxisAlignment:
                                    MainAxisAlignment.spaceBetween,
                                children: [
                                  Text(t('reference'),
                                      style: Theme.of(context)
                                          .textTheme
                                          .bodySmall),
                                  Text(intent.reference,
                                      style: const TextStyle(
                                          fontFamily: 'monospace',
                                          fontSize: 12)),
                                ],
                              ),
                              if (intent.sandbox && !intent.isPaid) ...[
                                const SizedBox(height: 16),
                                SizedBox(
                                  width: double.infinity,
                                  child: FilledButton.tonalIcon(
                                    icon: const Icon(Icons.bolt),
                                    label: Text(_simulating
                                        ? '...'
                                        : t('simulate_sandbox')),
                                    onPressed: _simulating
                                        ? null
                                        : _simulateSandboxPay,
                                  ),
                                ),
                              ],
                              const SizedBox(height: 8),
                              SizedBox(
                                width: double.infinity,
                                child: OutlinedButton.icon(
                                  icon: const Icon(Icons.sync),
                                  label: Text(t('check_status')),
                                  onPressed: _pollStatus,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ],
                ),
    );
  }
}
