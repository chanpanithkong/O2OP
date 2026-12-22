import 'package:material_ui/material_ui.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';
import '../models/storefront.dart';
import 'khqr_order_screen.dart';

class AccountScreen extends StatefulWidget {
  final KsoApiClient api;
  final AppLang lang;

  const AccountScreen({super.key, required this.api, required this.lang});

  @override
  State<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends State<AccountScreen> {
  final _phoneCtrl = TextEditingController(text: '012345678');
  final _otpCtrl = TextEditingController();
  String? _challengeId;
  String? _devCode;
  String? _message;
  bool _busy = false;
  bool _signedIn = false;
  List<BuyerOrderSummary> _orders = [];
  List<LoyaltyWallet> _wallets = [];

  @override
  void initState() {
    super.initState();
    _loadAccount();
  }

  Future<void> _loadAccount() async {
    final tok = await widget.api.getBuyerToken();
    final subjectId = await widget.api.getBuyerSubjectId();
    if (mounted) setState(() => _signedIn = tok != null && tok.isNotEmpty);

    try {
      final rawOrders = await widget.api.get('/my/orders') as List;
      final parsedOrders = rawOrders
          .whereType<Map<String, dynamic>>()
          .map(BuyerOrderSummary.fromJson)
          .toList();

      List<LoyaltyWallet> parsedWallets = [];
      if (subjectId != null && subjectId.isNotEmpty) {
        try {
          final ov = await widget.api.get(
                  '/customer/overview?buyer_ref=${Uri.encodeQueryComponent('buyer:$subjectId')}')
              as Map<String, dynamic>;
          parsedWallets = (ov['wallets'] as List? ?? const [])
              .whereType<Map<String, dynamic>>()
              .map(LoyaltyWallet.fromJson)
              .toList();
        } catch (_) {
          // overview optional if no wallets yet
        }
      }

      if (mounted) {
        setState(() {
          _orders = parsedOrders;
          _wallets = parsedWallets;
        });
      }
    } catch (_) {
      // ignore initial guest errors
    }
  }

  Future<void> _sendOtp() async {
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      final res = await widget.api.post('/auth/otp', body: {
        'phone': _phoneCtrl.text.trim(),
        'purpose': 'LOGIN',
      }) as Map<String, dynamic>;
      setState(() {
        _challengeId = res['challenge_id']?.toString();
        _devCode = res['dev_code']?.toString();
        if (_devCode != null) _otpCtrl.text = _devCode!;
      });
    } catch (e) {
      setState(() => _message = e.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _verifyOtp() async {
    if (_challengeId == null) return;
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      final res = await widget.api.post('/auth/verify', body: {
        'challenge_id': _challengeId,
        'code': _otpCtrl.text.trim(),
      }) as Map<String, dynamic>;
      await widget.api.saveBuyerSession(
        res['access_token'].toString(),
        subjectId: res['subject_id']?.toString(),
      );
      setState(() {
        _signedIn = true;
        _challengeId = null;
      });
      await _loadAccount();
    } catch (e) {
      setState(() => _message = e.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _phoneCtrl.dispose();
    _otpCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    String t(String k) => AppI18n.t(widget.lang, k);
    final cs = Theme.of(context).colorScheme;

    return RefreshIndicator(
      onRefresh: _loadAccount,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (_signedIn)
            Card(
              child: ListTile(
                leading: CircleAvatar(
                  backgroundColor: cs.primaryContainer,
                  child: Icon(Icons.verified_user, color: cs.primary),
                ),
                title: const Text('Verified Buyer',
                    style: TextStyle(fontWeight: FontWeight.bold)),
                subtitle: Text('${_orders.length} ${t('my_orders')}'),
                trailing: OutlinedButton(
                  onPressed: () async {
                    await widget.api.clearBuyerSession();
                    setState(() {
                      _signedIn = false;
                      _wallets = [];
                    });
                    await _loadAccount();
                  },
                  child: Text(t('logout')),
                ),
              ),
            )
          else
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(t('phone_login'),
                        style: Theme.of(context)
                            .textTheme
                            .titleMedium
                            ?.copyWith(fontWeight: FontWeight.bold)),
                    const SizedBox(height: 12),
                    TextField(
                      controller: _phoneCtrl,
                      keyboardType: TextInputType.phone,
                      decoration:
                          InputDecoration(labelText: t('contact_phone')),
                    ),
                    const SizedBox(height: 10),
                    FilledButton(
                      onPressed: _busy ? null : _sendOtp,
                      child: Text(_busy ? '...' : t('send_otp')),
                    ),
                    if (_challengeId != null) ...[
                      const SizedBox(height: 14),
                      if (_devCode != null)
                        Text('Dev OTP: $_devCode',
                            style: TextStyle(
                                color: cs.primary,
                                fontWeight: FontWeight.bold)),
                      const SizedBox(height: 8),
                      TextField(
                        controller: _otpCtrl,
                        keyboardType: TextInputType.number,
                        decoration:
                            const InputDecoration(labelText: '6-digit OTP'),
                      ),
                      const SizedBox(height: 10),
                      FilledButton.tonal(
                        onPressed: _busy ? null : _verifyOtp,
                        child: Text(t('verify_otp')),
                      ),
                    ],
                    if (_message != null) ...[
                      const SizedBox(height: 10),
                      Text(_message!, style: TextStyle(color: cs.error)),
                    ],
                  ],
                ),
              ),
            ),
          if (_wallets.isNotEmpty) ...[
            const SizedBox(height: 16),
            Text(t('loyalty_wallets'),
                style: Theme.of(context)
                    .textTheme
                    .titleMedium
                    ?.copyWith(fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            ..._wallets.map(
              (w) => Card(
                margin: const EdgeInsets.only(bottom: 8),
                child: ListTile(
                  leading: Icon(Icons.stars_rounded, color: cs.secondary),
                  title: Text(
                      widget.lang == AppLang.km ? w.shopNameKm : w.shopNameEn),
                  trailing: Text('${w.available} ${t('points')}',
                      style: TextStyle(
                          color: cs.primary,
                          fontWeight: FontWeight.bold,
                          fontSize: 15)),
                ),
              ),
            ),
          ],
          const SizedBox(height: 16),
          Text(t('my_orders'),
              style: Theme.of(context)
                  .textTheme
                  .titleMedium
                  ?.copyWith(fontWeight: FontWeight.bold)),
          const SizedBox(height: 8),
          if (_orders.isEmpty)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Text(t('no_orders'),
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.bodySmall),
              ),
            )
          else
            ..._orders.map(
              (o) => Card(
                margin: const EdgeInsets.only(bottom: 8),
                child: ListTile(
                  leading: CircleAvatar(
                    backgroundColor: cs.primaryContainer,
                    child: Icon(Icons.receipt_long, color: cs.primary),
                  ),
                  title: Text(
                      '${o.orderNo} · ${widget.lang == AppLang.km ? o.shopKm : o.shopEn}',
                      style: const TextStyle(fontWeight: FontWeight.w600)),
                  subtitle: Text('${o.fulfillment} · ${o.payState}'),
                  trailing: Text('${o.total} ${o.currency}',
                      style: TextStyle(
                          color: cs.primary, fontWeight: FontWeight.bold)),
                  onTap: () => Navigator.of(context).push(
                    MaterialPageRoute(
                      builder: (_) => KhqrOrderScreen(
                        api: widget.api,
                        lang: widget.lang,
                        orderId: o.id,
                        orderNo: o.orderNo,
                      ),
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}
