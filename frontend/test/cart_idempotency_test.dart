import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:loja_estatica/core/network/api_client.dart';
import 'package:loja_estatica/features/cart/domain/cart_store.dart';
import 'package:loja_estatica/features/cart/presentation/pages/cart_page.dart';
import 'package:loja_estatica/features/products/data/models/catalog_product.dart';
import 'package:loja_estatica/features/products/data/models/catalog_variant.dart';
import 'package:loja_estatica/features/products/data/repositories/catalog_repository.dart';

const CatalogVariant variant = CatalogVariant(
  id: '33333333-3333-3333-3333-333333333333',
  sku: 'AZUL-P',
  priceCents: 1990,
  color: 'Azul',
  size: 'P',
);

const CatalogProduct product = CatalogProduct(
  id: '11111111-1111-1111-1111-111111111111',
  categoryId: '22222222-2222-2222-2222-222222222222',
  name: 'Camiseta Azul',
  description: 'Algodao',
  variants: [variant],
);

void main() {
  testWidgets('retry reutiliza a chave e mudanca no conteudo gera chave nova',
      (tester) async {
    final sentKeys = <String>[];
    final client = MockClient((request) async {
      if (request.method == 'POST' &&
          request.url.path.endsWith('/store/checkout')) {
        sentKeys.add(request.headers['Idempotency-Key'] ?? '');
        return http.Response('{"error":{"code":"INTERNAL"}}', 500);
      }
      return http.Response('{}', 404);
    });
    final repository = CatalogRepository(
      ApiClient(client: client, baseUrl: 'http://localhost:8000/api/v1'),
    );
    final cart = CartStore()..add(product, variant);

    await tester.pumpWidget(
      MaterialApp(home: CartPage(cart: cart, repository: repository)),
    );

    await tester.enterText(fieldByLabel('Nome do cliente'), 'Cliente Teste');
    await tester.enterText(fieldByLabel('E-mail do cliente'), 'cliente@example.com');

    Future<void> checkout() async {
      final button = find.text('Finalizar pedido');
      await tester.scrollUntilVisible(
        button,
        200,
        scrollable: find.byType(Scrollable).last,
      );
      await tester.tap(button);
      await tester.pumpAndSettle();
    }

    await checkout();
    expect(sentKeys, hasLength(1));
    final firstKey = sentKeys.single;

    await checkout();
    expect(sentKeys, hasLength(2));
    expect(sentKeys.last, firstKey, reason: 'retry sem mudanca reutiliza a chave');

    await tester.enterText(
      fieldByLabel('Nome do cliente'),
      'Outro Cliente',
    );
    await checkout();
    expect(sentKeys, hasLength(3));
    expect(sentKeys.last, isNot(firstKey),
        reason: 'mudanca de nome gera chave nova');

    await tester.tap(find.byIcon(Icons.add));
    await tester.pumpAndSettle();
    await checkout();
    expect(sentKeys, hasLength(4));
    expect(sentKeys.last, isNot(sentKeys[2]),
        reason: 'mudanca de quantidade gera chave nova');
  });
}

Finder fieldByLabel(String label) {
  return find.byWidgetPredicate(
    (widget) => widget is TextField && widget.decoration?.labelText == label,
  );
}
