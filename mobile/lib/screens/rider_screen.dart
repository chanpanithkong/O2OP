import 'package:flutter/material.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';
import '../models/storefront.dart';

class RiderScreen extends StatefulWidget {
  final KsoApiClient api;
  final AppLang lang;

  const RiderScreen({super.key, required this.api, required this.lang});

  @override
  State<RiderScreen> createState() => _RiderScreenState();
}

class _RiderScreenState extends State<RiderScreen> {
  final _userCtrl = TextEditingController(text: 'owner');
  final _passCtrl = TextEditingController(text: 'Owner@2026!');
  bool _signedIn = false;
  bool _loading = false;
  String? _error;
  List<DispatchRow> _dispatches = [];

  @override
  void initState() {
    super.initState();
    _check();
  }

  Future<void> _check() async {
    final tok = await widget.api.getStaffToken();
    if (tok != null && tok.isNotEmpty) {
      setState(() => _signedIn = true);
      _loadDispatches();
    }
  }

  Future<void> _login() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await widget.api.post('/auth/login', body: {
        'username': _userCtrl.text.trim(),
        'password': _passCtrl.text,
      }, staffAuth: true) as Map<String, dynamic>;
      await widget.api.saveStaffToken(res['access_token'].toString());
      setState(() => _signedIn = true);
      await _loadDispatches();
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _loadDispatches() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final raw = await widget.api.get('/delivery/dispatches', staffAuth: true) as List;
      setState(() => _dispatches = raw.cast<Map<String, dynamic>>().map(DispatchRow.fromJson).toList());
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _userCtrl.dispose();
    _passCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = (String k) => AppI18n.t(widget.lang, k);
    if (!_signedIn) {
      return ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Text(t('rider_login'), style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.bold)),
          const SizedBox(height: 12),
          TextField(controller: _userCtrl, decoration: const InputDecoration(labelText: 'Username', border: OutlineInputBorder())),
          const SizedBox(height: 10),
          TextField(
            controller: _passCtrl,
            obscureText: true,
            decoration: const InputDecoration(labelText: 'Password', border: OutlineInputBorder()),
          ),
          const SizedBox(height: 12),
          FilledButton(onPressed: _loading ? null : _login, child: Text(_loading ? '...' : t('rider_login'))),
          if (_error != null) ...[
            const SizedBox(height: 12),
            Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ],
        ],
      );
    }

    return RefreshIndicator(
      onRefresh: _loadDispatches,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(t('dispatches'), style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.bold)),
              TextButton(
                onPressed: () async {
                  await widget.api.clearStaffToken();
                  setState(() {
                    _signedIn = false;
                    _dispatches = [];
                  });
                },
                child: Text(t('logout')),
              ),
            ],
          ),
          if (_loading) const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator())),
          if (_error != null) Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ..._dispatches.map(
            (d) => Card(
              child: ListTile(
                leading: const Icon(Icons.delivery_dining),
                title: Text('Order ${d.orderId.substring(0, d.orderId.length > 8 ? 8 : d.orderId.length)} · ${d.status}'),
                subtitle: Text(d.destination ?? d.riderName ?? 'Ready for handoff'),
                trailing: Chip(label: Text(d.status)),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
