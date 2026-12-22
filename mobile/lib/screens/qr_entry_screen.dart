import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import '../core/api_client.dart';
import '../core/i18n.dart';
import '../models/storefront.dart';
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
  bool _cameraMode = false;
  String? _status;

  bool get _cameraSupported =>
      !kIsWeb &&
      (defaultTargetPlatform == TargetPlatform.android ||
          defaultTargetPlatform == TargetPlatform.iOS);

  Future<void> _resolve(String rawInput) async {
    final token = extractQrToken(rawInput);
    if (token.isEmpty || _busy) return;
    setState(() {
      _busy = true;
      _status = null;
      _cameraMode = false;
    });
    try {
      final res = await widget.api.get('/entry/${Uri.encodeComponent(token)}')
          as Map<String, dynamic>;
      final shop = (res['shop'] as Map<String, dynamic>?) ?? {};
      final outlet = (res['outlet'] as Map<String, dynamic>?) ?? {};
      final table = res['table'] as Map<String, dynamic>?;
      final visitId = res['visit_id']?.toString();
      final slug = (shop['slug'] ?? '').toString();
      final name = widget.lang == AppLang.km
          ? (shop['name_km'] ?? shop['name_en'] ?? slug).toString()
          : (shop['name_en'] ?? slug).toString();

      if (!mounted) return;
      if (slug.isNotEmpty) {
        Navigator.of(context).push(
          MaterialPageRoute(
            builder: (_) => ShopMenuScreen(
              api: widget.api,
              lang: widget.lang,
              shopSlug: slug,
              shopName: name,
              initialOutletCode: outlet['code']?.toString(),
              visitId: visitId,
              tableId: table?['id']?.toString(),
              tableLabel: table?['label']?.toString(),
            ),
          ),
        );
      } else {
        setState(() => _status =
            'Resolved QR token, but no active shop slug was returned.');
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
    String t(String k) => AppI18n.t(widget.lang, k);
    final cs = Theme.of(context).colorScheme;

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        if (_cameraMode && _cameraSupported) ...[
          ClipRRect(
            borderRadius: BorderRadius.circular(20),
            child: SizedBox(
              height: 280,
              child: MobileScanner(
                onDetect: (capture) {
                  final code = capture.barcodes.firstOrNull?.rawValue;
                  if (code != null && code.isNotEmpty) {
                    _tokenCtrl.text = code;
                    _resolve(code);
                  }
                },
              ),
            ),
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            icon: const Icon(Icons.keyboard),
            label: Text(t('manual_entry')),
            onPressed: () => setState(() => _cameraMode = false),
          ),
        ] else ...[
          Card(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                children: [
                  CircleAvatar(
                    radius: 34,
                    backgroundColor: cs.primaryContainer,
                    child: Icon(Icons.qr_code_scanner,
                        size: 36, color: cs.primary),
                  ),
                  const SizedBox(height: 12),
                  Text(t('qr_title'),
                      textAlign: TextAlign.center,
                      style: Theme.of(context)
                          .textTheme
                          .titleLarge
                          ?.copyWith(fontWeight: FontWeight.bold)),
                  const SizedBox(height: 6),
                  Text(t('qr_subtitle'),
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.bodySmall),
                  if (_cameraSupported) ...[
                    const SizedBox(height: 16),
                    SizedBox(
                      width: double.infinity,
                      child: FilledButton.icon(
                        icon: const Icon(Icons.camera_alt_outlined),
                        label: Text(t('camera_scan')),
                        onPressed: () => setState(() => _cameraMode = true),
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
        const SizedBox(height: 16),
        TextField(
          controller: _tokenCtrl,
          decoration: InputDecoration(
            labelText: t('qr_hint'),
            prefixIcon: const Icon(Icons.link),
          ),
          onSubmitted: _resolve,
        ),
        const SizedBox(height: 12),
        FilledButton.tonalIcon(
          onPressed: _busy ? null : () => _resolve(_tokenCtrl.text),
          icon: const Icon(Icons.open_in_new),
          label: Text(_busy ? '...' : t('resolve_qr')),
        ),
        if (_status != null) ...[
          const SizedBox(height: 12),
          Card(
            color: cs.errorContainer,
            child: Padding(
              padding: const EdgeInsets.all(12),
              child:
                  Text(_status!, style: TextStyle(color: cs.onErrorContainer)),
            ),
          ),
        ],
      ],
    );
  }
}
