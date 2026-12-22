import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:kampushop_mobile/core/api_client.dart';
import 'package:kampushop_mobile/main.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  testWidgets('KampuShopApp renders bottom navigation shell', (WidgetTester tester) async {
    SharedPreferences.setMockInitialValues({'kso_guest_token': 'test-guest'});
    final mockClient = MockClient((req) async {
      return http.Response(
        jsonEncode({
          'data': {
            'filters': {'khans': [], 'categories': []},
            'shops': [],
            'bundles': [],
            'offers': [],
            'trending': [],
          },
        }),
        200,
      );
    });
    final api = KsoApiClient(client: mockClient, baseUrl: 'http://localhost:8082/api/v1');

    await tester.pumpWidget(KampuShopApp(api: api));
    await tester.pumpAndSettle();

    expect(find.text('KampuShop O2O'), findsOneWidget);
    expect(find.text('Discover'), findsOneWidget);
    expect(find.text('Scan QR'), findsOneWidget);
    expect(find.text('Account'), findsOneWidget);
    expect(find.text('Rider'), findsOneWidget);
  });
}
