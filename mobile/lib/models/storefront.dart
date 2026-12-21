class OutletSummary {
  final String id;
  final String code;
  final String nameEn;
  final String nameKm;
  final String khan;
  final String currency;
  final bool open;
  final bool paused;
  final List<String> modes;
  final List<String> tenders;

  const OutletSummary({
    required this.id,
    required this.code,
    required this.nameEn,
    required this.nameKm,
    required this.khan,
    required this.currency,
    required this.open,
    required this.paused,
    required this.modes,
    required this.tenders,
  });

  factory OutletSummary.fromJson(Map<String, dynamic> j) => OutletSummary(
        id: (j['id'] ?? '').toString(),
        code: (j['code'] ?? '').toString(),
        nameEn: (j['name_en'] ?? j['code'] ?? '').toString(),
        nameKm: (j['name_km'] ?? j['name_en'] ?? '').toString(),
        khan: (j['khan'] ?? 'Phnom Penh').toString(),
        currency: (j['currency'] ?? 'KHR').toString(),
        open: j['open'] != false && j['paused'] != true,
        paused: j['paused'] == true,
        modes: (j['modes'] as List? ?? const []).map((e) => e.toString()).toList(),
        tenders: (j['tenders'] as List? ?? const []).map((e) => e.toString()).toList(),
      );
}

class ShopSummary {
  final String id;
  final String slug;
  final String nameEn;
  final String nameKm;
  final double avgRating;
  final int reviewCount;
  final List<OutletSummary> outlets;

  const ShopSummary({
    required this.id,
    required this.slug,
    required this.nameEn,
    required this.nameKm,
    required this.avgRating,
    required this.reviewCount,
    required this.outlets,
  });

  String get primaryKhan => outlets.isNotEmpty ? outlets.first.khan : 'Phnom Penh';
  String get primaryCurrency => outlets.isNotEmpty ? outlets.first.currency : 'KHR';

  factory ShopSummary.fromJson(Map<String, dynamic> j) => ShopSummary(
        id: (j['id'] ?? '').toString(),
        slug: (j['slug'] ?? '').toString(),
        nameEn: (j['name_en'] ?? j['name'] ?? '').toString(),
        nameKm: (j['name_km'] ?? j['name_en'] ?? '').toString(),
        avgRating: ((j['rating_avg'] ?? j['avg_rating']) as num?)?.toDouble() ?? 0.0,
        reviewCount: (j['review_count'] as num?)?.toInt() ?? 0,
        outlets: (j['outlets'] as List? ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(OutletSummary.fromJson)
            .toList(),
      );
}

class BundleDeal {
  final String id;
  final String code;
  final String shopSlug;
  final String titleEn;
  final String titleKm;
  final String itemsSummary;
  final String bundlePrice;
  final String regularPrice;
  final String savings;
  final String currency;
  final bool activeNow;

  const BundleDeal({
    required this.id,
    required this.code,
    required this.shopSlug,
    required this.titleEn,
    required this.titleKm,
    required this.itemsSummary,
    required this.bundlePrice,
    required this.regularPrice,
    required this.savings,
    required this.currency,
    required this.activeNow,
  });

  factory BundleDeal.fromJson(Map<String, dynamic> j) => BundleDeal(
        id: (j['id'] ?? '').toString(),
        code: (j['code'] ?? '').toString(),
        shopSlug: (j['shop_slug'] ?? '').toString(),
        titleEn: (j['title_en'] ?? '').toString(),
        titleKm: (j['title_km'] ?? j['title_en'] ?? '').toString(),
        itemsSummary: (j['items_summary'] ?? '').toString(),
        bundlePrice: (j['bundle_price'] ?? '0').toString(),
        regularPrice: (j['regular_price'] ?? '0').toString(),
        savings: (j['savings'] ?? '0').toString(),
        currency: (j['currency'] ?? 'KHR').toString(),
        activeNow: j['active_now'] != false,
      );
}

class OfferVoucher {
  final String code;
  final String titleEn;
  final String titleKm;
  final String discountType;
  final String discountValue;
  final String currency;
  final int remainingUses;

  const OfferVoucher({
    required this.code,
    required this.titleEn,
    required this.titleKm,
    required this.discountType,
    required this.discountValue,
    required this.currency,
    required this.remainingUses,
  });

  factory OfferVoucher.fromJson(Map<String, dynamic> j) => OfferVoucher(
        code: (j['code'] ?? '').toString(),
        titleEn: (j['title_en'] ?? '').toString(),
        titleKm: (j['title_km'] ?? j['title_en'] ?? '').toString(),
        discountType: (j['discount_type'] ?? 'FIXED').toString(),
        discountValue: (j['discount_value'] ?? '0').toString(),
        currency: (j['currency'] ?? 'KHR').toString(),
        remainingUses: (j['remaining_uses'] as num?)?.toInt() ?? 0,
      );
}

class TrendingItem {
  final String productId;
  final String skuId;
  final String shopSlug;
  final String shopNameEn;
  final String titleEn;
  final String titleKm;
  final String category;
  final String price;
  final String currency;
  final int ordersCount;

  const TrendingItem({
    required this.productId,
    required this.skuId,
    required this.shopSlug,
    required this.shopNameEn,
    required this.titleEn,
    required this.titleKm,
    required this.category,
    required this.price,
    required this.currency,
    required this.ordersCount,
  });

  factory TrendingItem.fromJson(Map<String, dynamic> j) => TrendingItem(
        productId: (j['product_id'] ?? '').toString(),
        skuId: (j['sku_id'] ?? '').toString(),
        shopSlug: (j['shop_slug'] ?? '').toString(),
        shopNameEn: (j['shop_name_en'] ?? '').toString(),
        titleEn: (j['title_en'] ?? '').toString(),
        titleKm: (j['title_km'] ?? j['title_en'] ?? '').toString(),
        category: (j['category'] ?? '').toString(),
        price: (j['price'] ?? '0').toString(),
        currency: (j['currency'] ?? 'KHR').toString(),
        ordersCount: (j['orders_count'] as num?)?.toInt() ?? 0,
      );
}

class CatalogSku {
  final String id;
  final String code;
  final String unit;
  final String price;
  final Map<String, dynamic> attributes;
  final String? left;

  const CatalogSku({
    required this.id,
    required this.code,
    required this.unit,
    required this.price,
    required this.attributes,
    this.left,
  });

  String get label {
    if (attributes.isEmpty) return code;
    return attributes.values.map((v) => v.toString()).join(' · ');
  }

  factory CatalogSku.fromJson(Map<String, dynamic> j) => CatalogSku(
        id: (j['id'] ?? '').toString(),
        code: (j['code'] ?? '').toString(),
        unit: (j['unit'] ?? 'EA').toString(),
        price: (j['price'] ?? '0').toString(),
        attributes: (j['attributes'] as Map?)?.cast<String, dynamic>() ?? const {},
        left: j['left']?.toString(),
      );
}

class ModifierChoice {
  final String code;
  final String nameEn;
  final String nameKm;
  final String price;

  const ModifierChoice({
    required this.code,
    required this.nameEn,
    required this.nameKm,
    required this.price,
  });

  factory ModifierChoice.fromJson(Map<String, dynamic> j) => ModifierChoice(
        code: (j['code'] ?? '').toString(),
        nameEn: (j['name_en'] ?? j['code'] ?? '').toString(),
        nameKm: (j['name_km'] ?? j['name_en'] ?? '').toString(),
        price: (j['price'] ?? '0').toString(),
      );
}

class ModifierGroup {
  final String groupCode;
  final String nameEn;
  final String nameKm;
  final int minCount;
  final int maxCount;
  final List<ModifierChoice> choices;

  const ModifierGroup({
    required this.groupCode,
    required this.nameEn,
    required this.nameKm,
    required this.minCount,
    required this.maxCount,
    required this.choices,
  });

  factory ModifierGroup.fromJson(Map<String, dynamic> j) => ModifierGroup(
        groupCode: (j['group_code'] ?? '').toString(),
        nameEn: (j['name_en'] ?? '').toString(),
        nameKm: (j['name_km'] ?? j['name_en'] ?? '').toString(),
        minCount: (j['min_count'] as num?)?.toInt() ?? 0,
        maxCount: (j['max_count'] as num?)?.toInt() ?? 1,
        choices: (j['choices'] as List? ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(ModifierChoice.fromJson)
            .toList(),
      );
}

class CatalogProduct {
  final String id;
  final String titleEn;
  final String titleKm;
  final String descriptionEn;
  final String descriptionKm;
  final String category;
  final String? imageRef;
  final List<CatalogSku> skus;
  final List<ModifierGroup> modifiers;

  const CatalogProduct({
    required this.id,
    required this.titleEn,
    required this.titleKm,
    required this.descriptionEn,
    required this.descriptionKm,
    required this.category,
    this.imageRef,
    required this.skus,
    required this.modifiers,
  });

  factory CatalogProduct.fromJson(Map<String, dynamic> j) => CatalogProduct(
        id: (j['id'] ?? '').toString(),
        titleEn: (j['title_en'] ?? j['name_en'] ?? '').toString(),
        titleKm: (j['title_km'] ?? j['title_en'] ?? '').toString(),
        descriptionEn: (j['description_en'] ?? '').toString(),
        descriptionKm: (j['description_km'] ?? j['description_en'] ?? '').toString(),
        category: (j['category'] ?? '').toString(),
        imageRef: j['image_ref']?.toString(),
        skus: (j['skus'] as List? ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(CatalogSku.fromJson)
            .toList(),
        modifiers: (j['modifiers'] as List? ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(ModifierGroup.fromJson)
            .toList(),
      );
}

class CartLineItem {
  final String id;
  final String skuId;
  final String titleEn;
  final String titleKm;
  final int qty;
  final List<String> options;
  final String unitPrice;
  final String lineTotal;

  const CartLineItem({
    required this.id,
    required this.skuId,
    required this.titleEn,
    required this.titleKm,
    required this.qty,
    required this.options,
    required this.unitPrice,
    required this.lineTotal,
  });

  factory CartLineItem.fromJson(Map<String, dynamic> j) => CartLineItem(
        id: (j['id'] ?? '').toString(),
        skuId: (j['sku_id'] ?? '').toString(),
        titleEn: (j['title_en'] ?? j['code'] ?? '').toString(),
        titleKm: (j['title_km'] ?? j['title_en'] ?? '').toString(),
        qty: ((j['qty'] is num) ? (j['qty'] as num).toInt() : int.tryParse((j['qty'] ?? '1').toString().split('.').first) ?? 1),
        options: (j['options'] as List? ?? const []).map((e) => e.toString()).toList(),
        unitPrice: (j['unit_price'] ?? '0').toString(),
        lineTotal: (j['line_total'] ?? '0').toString(),
      );
}

class CartState {
  final String id;
  final String outletId;
  final String? visitId;
  final int version;
  final String status;
  final String currency;
  final String total;
  final List<CartLineItem> lines;

  const CartState({
    required this.id,
    required this.outletId,
    this.visitId,
    required this.version,
    required this.status,
    required this.currency,
    required this.total,
    required this.lines,
  });

  int get itemCount => lines.fold(0, (sum, l) => sum + l.qty);

  factory CartState.fromJson(Map<String, dynamic> j) => CartState(
        id: (j['id'] ?? '').toString(),
        outletId: (j['outlet_id'] ?? '').toString(),
        visitId: j['visit_id']?.toString(),
        version: (j['version'] as num?)?.toInt() ?? 1,
        status: (j['status'] ?? 'ACTIVE').toString(),
        currency: (j['currency'] ?? 'KHR').toString(),
        total: (j['total'] ?? '0').toString(),
        lines: (j['lines'] as List? ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(CartLineItem.fromJson)
            .toList(),
      );
}

class KhqrIntent {
  final String id;
  final String orderId;
  final String state;
  final String amount;
  final String currency;
  final String payee;
  final String reference;
  final String? qr;
  final int secondsLeft;
  final bool sandbox;
  final String? payState;
  final String? fulfillment;

  const KhqrIntent({
    required this.id,
    required this.orderId,
    required this.state,
    required this.amount,
    required this.currency,
    required this.payee,
    required this.reference,
    this.qr,
    required this.secondsLeft,
    required this.sandbox,
    this.payState,
    this.fulfillment,
  });

  bool get isPaid => state == 'PAID' || payState == 'PAID';

  factory KhqrIntent.fromJson(Map<String, dynamic> j) => KhqrIntent(
        id: (j['id'] ?? '').toString(),
        orderId: (j['order_id'] ?? '').toString(),
        state: (j['state'] ?? 'PENDING').toString(),
        amount: (j['amount'] ?? '0').toString(),
        currency: (j['currency'] ?? 'KHR').toString(),
        payee: (j['payee'] ?? '').toString(),
        reference: (j['reference'] ?? '').toString(),
        qr: j['qr']?.toString(),
        secondsLeft: (j['seconds_left'] as num?)?.toInt() ?? 0,
        sandbox: j['sandbox'] == true,
        payState: j['pay_state']?.toString(),
        fulfillment: j['fulfillment']?.toString(),
      );
}

class BuyerOrderSummary {
  final String id;
  final String orderNo;
  final String shopSlug;
  final String shopEn;
  final String shopKm;
  final String total;
  final String currency;
  final String fulfillment;
  final String payState;
  final String placedAt;

  const BuyerOrderSummary({
    required this.id,
    required this.orderNo,
    required this.shopSlug,
    required this.shopEn,
    required this.shopKm,
    required this.total,
    required this.currency,
    required this.fulfillment,
    required this.payState,
    required this.placedAt,
  });

  factory BuyerOrderSummary.fromJson(Map<String, dynamic> j) => BuyerOrderSummary(
        id: (j['id'] ?? '').toString(),
        orderNo: (j['order_no'] ?? j['public_no'] ?? '').toString(),
        shopSlug: (j['shop_slug'] ?? '').toString(),
        shopEn: (j['shop_en'] ?? j['shop_name_en'] ?? '').toString(),
        shopKm: (j['shop_km'] ?? j['shop_name_km'] ?? j['shop_en'] ?? '').toString(),
        total: (j['total'] ?? '0').toString(),
        currency: (j['currency'] ?? 'KHR').toString(),
        fulfillment: (j['fulfillment'] ?? 'SUBMITTED').toString(),
        payState: (j['pay_state'] ?? 'AWAITING').toString(),
        placedAt: (j['placed_at'] ?? '').toString(),
      );
}

class LoyaltyWallet {
  final String id;
  final String shopNameEn;
  final String shopNameKm;
  final int available;
  final int held;

  const LoyaltyWallet({
    required this.id,
    required this.shopNameEn,
    required this.shopNameKm,
    required this.available,
    required this.held,
  });

  factory LoyaltyWallet.fromJson(Map<String, dynamic> j) => LoyaltyWallet(
        id: (j['id'] ?? '').toString(),
        shopNameEn: (j['shop_name_en'] ?? '').toString(),
        shopNameKm: (j['shop_name_km'] ?? j['shop_name_en'] ?? '').toString(),
        available: (j['available'] as num?)?.toInt() ?? 0,
        held: (j['held'] as num?)?.toInt() ?? 0,
      );
}

class DispatchRow {
  final String id;
  final String orderId;
  final String status;
  final String provider;
  final String codDue;
  final String codCollected;
  final String currency;
  final String? proofRef;
  final String? failedReason;
  final String? assignedAt;

  const DispatchRow({
    required this.id,
    required this.orderId,
    required this.status,
    required this.provider,
    required this.codDue,
    required this.codCollected,
    required this.currency,
    this.proofRef,
    this.failedReason,
    this.assignedAt,
  });

  bool get isCompleted => status == 'DELIVERED' || status == 'RETURNED';

  factory DispatchRow.fromJson(Map<String, dynamic> j) => DispatchRow(
        id: (j['id'] ?? '').toString(),
        orderId: (j['order_id'] ?? '').toString(),
        status: (j['state'] ?? j['status'] ?? 'ASSIGNED').toString(),
        provider: (j['provider'] ?? 'INTERNAL').toString(),
        codDue: (j['cod_due'] ?? '0').toString(),
        codCollected: (j['cod_collected'] ?? '0').toString(),
        currency: (j['currency'] ?? 'KHR').toString(),
        proofRef: j['proof_ref']?.toString(),
        failedReason: j['failed_reason']?.toString(),
        assignedAt: j['assigned_at']?.toString(),
      );
}

/// Extracts a QR entry token from either a raw token or a full `/q/{token}` URL.
String extractQrToken(String input) {
  final trimmed = input.trim();
  if (trimmed.isEmpty) return '';
  final uri = Uri.tryParse(trimmed);
  if (uri != null && uri.pathSegments.isNotEmpty) {
    final qIdx = uri.pathSegments.indexOf('q');
    if (qIdx >= 0 && qIdx + 1 < uri.pathSegments.length) {
      return uri.pathSegments[qIdx + 1].trim();
    }
  }
  return trimmed;
}
