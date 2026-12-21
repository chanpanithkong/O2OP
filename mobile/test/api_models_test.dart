import 'package:flutter_test/flutter_test.dart';
import 'package:kampushop_mobile/core/i18n.dart';
import 'package:kampushop_mobile/models/storefront.dart';

void main() {
  test('ShopSummary parses backend storefront payload with outlets and rating_avg', () {
    final s = ShopSummary.fromJson({
      'id': 'shop-1',
      'slug': 'phnom-penh-brew',
      'name_en': 'Phnom Penh Brew',
      'name_km': 'ភ្នំពេញប្រ៊ូ',
      'rating_avg': 4.8,
      'review_count': 12,
      'outlets': [
        {
          'id': 'out-1',
          'code': 'BKK1',
          'name_en': 'BKK1 Flagship',
          'name_km': 'សាខា បឹងកេងកង១',
          'khan': 'Chamkar Mon',
          'currency': 'KHR',
          'modes': ['TABLE', 'PICKUP'],
          'tenders': ['KHQR', 'COUNTER'],
        }
      ],
    });
    expect(s.slug, 'phnom-penh-brew');
    expect(s.avgRating, 4.8);
    expect(s.primaryKhan, 'Chamkar Mon');
    expect(s.outlets.first.tenders, contains('KHQR'));
  });

  test('CatalogProduct parses nested skus and modifiers', () {
    final p = CatalogProduct.fromJson({
      'id': 'prod-1',
      'title_en': 'Iced Latte',
      'title_km': 'ឡាតេទឹកកក',
      'category': 'Coffee',
      'skus': [
        {
          'id': 'sku-1',
          'code': 'LAT-M',
          'unit': 'EA',
          'price': '12,000',
          'attributes': {'size': 'Medium'},
        }
      ],
      'modifiers': [
        {
          'group_code': 'SWEET',
          'name_en': 'Sweetness',
          'name_km': 'កម្រិតផ្អែម',
          'min_count': 1,
          'max_count': 1,
          'choices': [
            {'code': 'LESS', 'name_en': 'Less Sweet', 'name_km': 'ផ្អែមតិច', 'price': '0'}
          ],
        }
      ],
    });
    expect(p.skus.first.label, 'Medium');
    expect(p.modifiers.first.choices.first.code, 'LESS');
  });

  test('extractQrToken handles raw tokens and full /q/{token} URLs', () {
    expect(extractQrToken('abc123token'), 'abc123token');
    expect(extractQrToken('http://localhost:8082/q/tbl_9988'), 'tbl_9988');
    expect(extractQrToken('https://shop.example.com/q/shop_xyz?ref=1'), 'shop_xyz');
  });

  test('KhqrIntent and DispatchRow parse live backend payloads', () {
    final intent = KhqrIntent.fromJson({
      'id': 'int-1',
      'order_id': 'ord-1',
      'state': 'PENDING',
      'amount': '12,000',
      'currency': 'KHR',
      'payee': 'KampuShop Cafe',
      'reference': 'REF-001',
      'qr': '000201010212...',
      'seconds_left': 115,
      'sandbox': true,
    });
    expect(intent.isPaid, isFalse);
    expect(intent.sandbox, isTrue);

    final d = DispatchRow.fromJson({
      'id': 'dsp-1',
      'order_id': 'ord-123456789',
      'state': 'ASSIGNED',
      'provider': 'INTERNAL',
      'cod_due': '24,000',
      'cod_collected': '0',
      'currency': 'KHR',
    });
    expect(d.status, 'ASSIGNED');
    expect(d.isCompleted, isFalse);
  });

  test('Trilingual i18n dictionaries have matching keys across EN, KM, and ZH', () {
    final enKeys = AppI18n.keysFor(AppLang.en);
    expect(AppI18n.keysFor(AppLang.km), containsAll(enKeys));
    expect(AppI18n.keysFor(AppLang.zh), containsAll(enKeys));
  });
}
