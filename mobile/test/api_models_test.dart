import 'package:flutter_test/flutter_test.dart';
import 'package:kampushop_mobile/core/i18n.dart';
import 'package:kampushop_mobile/models/storefront.dart';

void main() {
  test('ShopSummary parses KSO storefront JSON', () {
    final shop = ShopSummary.fromJson({
      'id': 'shop-1',
      'slug': 'chan-cafe',
      'name_en': 'Chan Cafe',
      'name_km': 'ចាន់ កាហ្វេ',
      'category': 'CAFE',
      'khan': 'Chamkar Mon',
      'avg_rating': 4.8,
      'review_count': 12,
    });
    expect(shop.slug, 'chan-cafe');
    expect(shop.avgRating, 4.8);
    expect(shop.reviewCount, 12);
  });

  test('AppI18n provides EN, KM, and ZH translations', () {
    expect(AppI18n.t(AppLang.en, 'discover'), 'Discover');
    expect(AppI18n.t(AppLang.km, 'discover'), 'រុករក');
    expect(AppI18n.t(AppLang.zh, 'discover'), '发现');
  });
}
