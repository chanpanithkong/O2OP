import 'package:flutter/material.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';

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
  bool _signedIn = false;
  Map<String, dynamic>? _summary;

  @override
  void initState() {
    super.initState();
    _checkSession();
  }

  Future<void> _checkSession() async {
    final tok = await widget.api.getBuyerToken();
    if (tok != null && tok.isNotEmpty) {
      setState(() => _signedIn = true);
      _loadPortal();
    }
  }

  Future<void> _loadPortal() async {
    try {
      final data = await widget.api.get('/customer/portal/summary') as Map<String, dynamic>;
      if (mounted) setState(() => _summary = data);
    } catch (_) {
      // ignore if guest
    }
  }

  Future<void> _sendOtp() async {
    setState(() => _message = null);
    try {
      final res = await widget.api.post('/auth/otp', body: {'phone': _phoneCtrl.text.trim(), 'purpose': 'LOGIN'})
          as Map<String, dynamic>;
      setState(() {
        _challengeId = res['challenge_id']?.toString();
        _devCode = res['dev_code']?.toString();
        if (_devCode != null) _otpCtrl.text = _devCode!;
      });
    } catch (e) {
      setState(() => _message = e.toString());
    }
  }

  Future<void> _verifyOtp() async {
    if (_challengeId == null) return;
    setState(() => _message = null);
    try {
      final res = await widget.api.post('/auth/verify', body: {
        'challenge_id': _challengeId,
        'code': _otpCtrl.text.trim(),
      }) as Map<String, dynamic>;
      await widget.api.saveBuyerToken(res['access_token'].toString());
      setState(() {
        _signedIn = true;
        _challengeId = null;
      });
      await _loadPortal();
    } catch (e) {
      setState(() => _message = e.toString());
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
    final t = (String k) => AppI18n.t(widget.lang, k);
    if (_signedIn) {
      final orders = (_summary?['orders'] as List?)?.length ?? 0;
      final points = _summary?['loyalty_points'] ?? 0;
      return ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Card(
            child: ListTile(
              leading: const CircleAvatar(child: Icon(Icons.person)),
              title: const Text('Verified Buyer Account'),
              subtitle: Text('Orders: $orders · Loyalty Points: $points'),
            ),
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            icon: const Icon(Icons.logout),
            label: Text(t('logout')),
            onPressed: () async {
              await widget.api.clearBuyerToken();
              setState(() {
                _signedIn = false;
                _summary = null;
              });
            },
          ),
        ],
      );
    }

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Text(t('phone_login'), style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.bold)),
        const SizedBox(height: 12),
        TextField(
          controller: _phoneCtrl,
          keyboardType: TextInputType.phone,
          decoration: const InputDecoration(labelText: 'Cambodian Phone (+855 / 0xx)', border: OutlineInputBorder()),
        ),
        const SizedBox(height: 10),
        FilledButton(onPressed: _sendOtp, child: Text(t('send_otp'))),
        if (_challengeId != null) ...[
          const SizedBox(height: 16),
          if (_devCode != null) Text('Dev OTP: $_devCode', style: const TextStyle(fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          TextField(
            controller: _otpCtrl,
            keyboardType: TextInputType.number,
            decoration: const InputDecoration(labelText: '6-digit OTP', border: OutlineInputBorder()),
          ),
          const SizedBox(height: 10),
          FilledButton.tonal(onPressed: _verifyOtp, child: Text(t('verify_otp'))),
        ],
        if (_message != null) ...[
          const SizedBox(height: 12),
          Text(_message!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
        ],
      ],
    );
  }
}
