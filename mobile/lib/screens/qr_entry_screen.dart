import 'package:flutter/material.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';
import 'shop_menu_screen.dart';

class QrEntryScreen extends StatefulWidget {
  final KsoApiClient api;
  final AppLang lang;

  const QrEntryScreen({super.key, required this.api, required this.lang});

  @override
  State<QrEntryScreen> createState() => _QrEntryScreenState();
}

class _QrEntryScreenState extends State<QrEntryScreen> {
  final _tokenCtrl = TextEditingController();
  bool _busy = false;
  String? _status;

  Future<void> _resolve() async {
    final token = _tokenCtrl.text.trim();
    if (token.isEmpty) return;
    setState(() {
      _busy = true;
      _status = null;
    });
    try {
      final res = await widget.api.get('/qr/${Uri.encodeComponent(token)}') as Map<String, dynamic>;
      final shop = (res['shop'] as Map<String, dynamic>?) ?? {};
      final table = res['table'] as Map<String, dynamic>?;
      final slug = (shop['slug'] ?? '').toString();
      final name = (shop['name_en'] ?? slug).toString();
      if (!mounted) return;
      if (slug.isNotEmpty) {
        Navigator.of(context).push(
          MaterialPageRoute(
            builder: (_) => ShopMenuScreen(
              api: widget.api,
              lang: widget.lang,
              shopSlug: slug,
              shopName: name,
              tableLabel: table?['label']?.toString(),
            ),
          ),
        );
      } else {
        setState(() => _status = 'Resolved QR token, but no active shop slug was returned.');
      }
    } catch (e) {
      setState(() => _status = e.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _tokenCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = (String k) => AppI18n.t(widget.lang, k);
    return Padding(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Icon(Icons.qr_code_scanner, size: 72, color: Color(0xFF0F766E)),
          const SizedBox(height: 12),
          Text(t('qr_title'), textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 16),
          TextField(
            controller: _tokenCtrl,
            decoration: InputDecoration(
              labelText: t('qr_hint'),
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
            ),
            onSubmitted: (_) => _resolve(),
          ),
          const SizedBox(height: 12),
          FilledButton.icon(
            onPressed: _busy ? null : _resolve,
            icon: const Icon(Icons.open_in_new),
            label: Text(_busy ? '...' : t('resolve_qr')),
          ),
          if (_status != null) ...[
            const SizedBox(height: 12),
            Text(_status!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ],
        ],
      ),
    );
  }
}
