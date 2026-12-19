class ShopSummary {
  final String id;
  final String slug;
  final String nameEn;
  final String nameKm;
  final String category;
  final String khan;
  final double avgRating;
  final int reviewCount;

  const ShopSummary({
    required this.id,
    required this.slug,
    required this.nameEn,
    required this.nameKm,
    required this.category,
    required this.khan,
    required this.avgRating,
    required this.reviewCount,
  });

  factory ShopSummary.fromJson(Map<String, dynamic> j) => ShopSummary(
        id: (j['id'] ?? '').toString(),
        slug: (j['slug'] ?? '').toString(),
        nameEn: (j['name_en'] ?? j['name'] ?? '').toString(),
        nameKm: (j['name_km'] ?? j['name_en'] ?? '').toString(),
        category: (j['category'] ?? 'CAFE').toString(),
        khan: (j['khan'] ?? 'Phnom Penh').toString(),
        avgRating: (j['avg_rating'] as num?)?.toDouble() ?? 0.0,
        reviewCount: (j['review_count'] as num?)?.toInt() ?? 0,
      );
}

class BundleDeal {
  final String id;
  final String code;
  final String titleEn;
  final String titleKm;
  final String bundlePrice;
  final String regularPrice;
  final String currency;

  const BundleDeal({
    required this.id,
    required this.code,
    required this.titleEn,
    required this.titleKm,
    required this.bundlePrice,
    required this.regularPrice,
    required this.currency,
  });

  factory BundleDeal.fromJson(Map<String, dynamic> j) => BundleDeal(
        id: (j['id'] ?? '').toString(),
        code: (j['code'] ?? '').toString(),
        titleEn: (j['title_en'] ?? '').toString(),
        titleKm: (j['title_km'] ?? j['title_en'] ?? '').toString(),
        bundlePrice: (j['bundle_price'] ?? '0').toString(),
        regularPrice: (j['regular_price'] ?? '0').toString(),
        currency: (j['currency'] ?? 'KHR').toString(),
      );
}

class MenuItem {
  final String id;
  final String titleEn;
  final String titleKm;
  final String price;
  final String currency;
  final bool available;

  const MenuItem({
    required this.id,
    required this.titleEn,
    required this.titleKm,
    required this.price,
    required this.currency,
    required this.available,
  });

  factory MenuItem.fromJson(Map<String, dynamic> j) => MenuItem(
        id: (j['variant_id'] ?? j['id'] ?? '').toString(),
        titleEn: (j['title_en'] ?? j['name_en'] ?? '').toString(),
        titleKm: (j['title_km'] ?? j['title_en'] ?? '').toString(),
        price: (j['price'] ?? '0').toString(),
        currency: (j['currency'] ?? 'KHR').toString(),
        available: j['available'] != false,
      );
}

class DispatchRow {
  final String id;
  final String orderId;
  final String status;
  final String? riderName;
  final String? destination;

  const DispatchRow({
    required this.id,
    required this.orderId,
    required this.status,
    this.riderName,
    this.destination,
  });

  factory DispatchRow.fromJson(Map<String, dynamic> j) => DispatchRow(
        id: (j['id'] ?? '').toString(),
        orderId: (j['order_id'] ?? '').toString(),
        status: (j['status'] ?? 'ASSIGNED').toString(),
        riderName: j['rider_name']?.toString(),
        destination: j['landmark']?.toString() ?? j['address']?.toString(),
      );
}
