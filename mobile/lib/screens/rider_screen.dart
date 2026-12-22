import 'package:material_ui/material_ui.dart';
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
      final res = await widget.api.post('/auth/login',
          body: {
            'username': _userCtrl.text.trim(),
            'password': _passCtrl.text,
          },
          staffAuth: true) as Map<String, dynamic>;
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
      final raw =
          await widget.api.get('/delivery/dispatches', staffAuth: true) as List;
      setState(() => _dispatches = raw
          .whereType<Map<String, dynamic>>()
          .map(DispatchRow.fromJson)
          .toList());
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _openHandoffDialog(DispatchRow d) async {
    String t(String k) => AppI18n.t(widget.lang, k);
    final proofCtrl = TextEditingController(
        text: 'POD-${DateTime.now().millisecondsSinceEpoch % 100000}');
    final codCtrl = TextEditingController(text: d.codDue.replaceAll(',', ''));

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(t('confirm_handoff')),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
                controller: proofCtrl,
                decoration: InputDecoration(labelText: t('proof_ref'))),
            const SizedBox(height: 10),
            TextField(
              controller: codCtrl,
              keyboardType:
                  const TextInputType.numberWithOptions(decimal: true),
              decoration: InputDecoration(
                  labelText: '${t('cod_collected')} (${d.currency})'),
            ),
          ],
        ),
        actions: [
          TextButton(
              onPressed: () => Navigator.of(ctx).pop(false),
              child: Text(t('cancel'))),
          FilledButton(
              onPressed: () => Navigator.of(ctx).pop(true),
              child: Text(t('submit'))),
        ],
      ),
    );

    if (confirmed == true) {
      try {
        await widget.api.post(
          '/delivery/dispatches/${d.id}/handoff',
          staffAuth: true,
          body: {
            'proof_ref': proofCtrl.text.trim(),
            'cod_collected': double.tryParse(codCtrl.text.trim()) ?? 0,
          },
        );
        await _loadDispatches();
      } catch (e) {
        if (mounted) {
          ScaffoldMessenger.of(context)
              .showSnackBar(SnackBar(content: Text(e.toString())));
        }
      }
    }
    proofCtrl.dispose();
    codCtrl.dispose();
  }

  Future<void> _openFailDialog(DispatchRow d) async {
    String t(String k) => AppI18n.t(widget.lang, k);
    final reasonCtrl = TextEditingController();
    bool returnToOutlet = true;

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) => AlertDialog(
          title: Text(t('report_failed')),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                  controller: reasonCtrl,
                  decoration: InputDecoration(labelText: t('fail_reason'))),
              const SizedBox(height: 8),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(t('return_to_outlet')),
                value: returnToOutlet,
                onChanged: (v) => setLocal(() => returnToOutlet = v),
              ),
            ],
          ),
          actions: [
            TextButton(
                onPressed: () => Navigator.of(ctx).pop(false),
                child: Text(t('cancel'))),
            FilledButton(
                onPressed: () => Navigator.of(ctx).pop(true),
                child: Text(t('submit'))),
          ],
        ),
      ),
    );

    if (confirmed == true && reasonCtrl.text.trim().length >= 2) {
      try {
        await widget.api.post(
          '/delivery/dispatches/${d.id}/fail',
          staffAuth: true,
          body: {
            'reason': reasonCtrl.text.trim(),
            'return_to_outlet': returnToOutlet
          },
        );
        await _loadDispatches();
      } catch (e) {
        if (mounted) {
          ScaffoldMessenger.of(context)
              .showSnackBar(SnackBar(content: Text(e.toString())));
        }
      }
    }
    reasonCtrl.dispose();
  }

  @override
  void dispose() {
    _userCtrl.dispose();
    _passCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    String t(String k) => AppI18n.t(widget.lang, k);
    final cs = Theme.of(context).colorScheme;

    if (!_signedIn) {
      return ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(t('rider_login'),
                      style: Theme.of(context)
                          .textTheme
                          .titleMedium
                          ?.copyWith(fontWeight: FontWeight.bold)),
                  const SizedBox(height: 12),
                  TextField(
                      controller: _userCtrl,
                      decoration: const InputDecoration(labelText: 'Username')),
                  const SizedBox(height: 10),
                  TextField(
                      controller: _passCtrl,
                      obscureText: true,
                      decoration: const InputDecoration(labelText: 'Password')),
                  const SizedBox(height: 12),
                  FilledButton(
                      onPressed: _loading ? null : _login,
                      child: Text(_loading ? '...' : t('rider_login'))),
                  if (_error != null) ...[
                    const SizedBox(height: 12),
                    Text(_error!, style: TextStyle(color: cs.error)),
                  ],
                ],
              ),
            ),
          ),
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
              Text(t('dispatches'),
                  style: Theme.of(context)
                      .textTheme
                      .titleMedium
                      ?.copyWith(fontWeight: FontWeight.bold)),
              TextButton.icon(
                icon: const Icon(Icons.logout, size: 18),
                label: Text(t('logout')),
                onPressed: () async {
                  await widget.api.clearStaffToken();
                  setState(() {
                    _signedIn = false;
                    _dispatches = [];
                  });
                },
              ),
            ],
          ),
          if (_loading)
            const Center(
                child: Padding(
                    padding: EdgeInsets.all(24),
                    child: CircularProgressIndicator())),
          if (_error != null) Text(_error!, style: TextStyle(color: cs.error)),
          if (!_loading && _dispatches.isEmpty)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Text(t('no_dispatches'),
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.bodySmall),
              ),
            ),
          ..._dispatches.map(
            (d) => Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Icon(Icons.delivery_dining, color: cs.primary),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            'Order ${d.orderId.substring(0, d.orderId.length > 8 ? 8 : d.orderId.length)} · ${d.provider}',
                            style: const TextStyle(fontWeight: FontWeight.w700),
                          ),
                        ),
                        Chip(label: Text(d.status)),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(
                        'COD Due: ${d.codDue} ${d.currency} · Collected: ${d.codCollected} ${d.currency}',
                        style: Theme.of(context).textTheme.bodySmall),
                    if (d.proofRef != null && d.proofRef!.isNotEmpty)
                      Text('Proof: ${d.proofRef}',
                          style: Theme.of(context).textTheme.bodySmall),
                    if (d.failedReason != null && d.failedReason!.isNotEmpty)
                      Text('Failed: ${d.failedReason}',
                          style: TextStyle(color: cs.error, fontSize: 12)),
                    if (!d.isCompleted) ...[
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Expanded(
                            child: FilledButton.icon(
                              icon: const Icon(Icons.check_circle_outline,
                                  size: 18),
                              label: Text(t('confirm_handoff')),
                              onPressed: () => _openHandoffDialog(d),
                            ),
                          ),
                          const SizedBox(width: 8),
                          OutlinedButton.icon(
                            icon: const Icon(Icons.report_problem_outlined,
                                size: 18),
                            label: Text(t('report_failed')),
                            onPressed: () => _openFailDialog(d),
                          ),
                        ],
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
