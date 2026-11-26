import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:loja_estatica/app/app.dart';
import 'package:loja_estatica/app/router.dart';
import 'package:loja_estatica/core/network/api_client.dart';
import 'package:loja_estatica/features/products/data/repositories/catalog_repository.dart';
import 'package:loja_estatica/features/storefront/presentation/pages/storefront_page.dart';

const String productId = '11111111-1111-1111-1111-111111111111';

class FakeCatalogApi {
  final List<Uri> requests = [];

  CatalogRepository get repository {
    final client = MockClient((request) async {
      requests.add(request.url);
      if (request.method == 'POST' &&
          request.url.path.endsWith('/store/cart/validate')) {
        final decoded = jsonDecode(request.body) as Map<String, dynamic>;
        final items = decoded['items'] as List<dynamic>;
        final first = items.first as Map<String, dynamic>;
        final quantity = first['quantity'] as int;
        final coupon = decoded['coupon_code'] as String?;
        final discount = coupon == 'DEZ' ? 199 : 0;
        final couponJson = coupon == null ? 'null' : '"${coupon.toUpperCase()}"';
        return http.Response(
          '{"items":[{"variant_id":"33333333-3333-3333-3333-333333333333","sku":"AZUL-P","product_name":"Camiseta Azul","unit_price_cents":1990,"quantity":$quantity,"line_total_cents":${1990 * quantity}}],"subtotal_cents":${1990 * quantity},"discount_cents":$discount,"total_cents":${1990 * quantity - discount},"coupon_code":$couponJson}',
          200,
        );
      }
      if (request.url.path.endsWith('/store/categories')) {
        return http.Response(
          '{"items":[{"id":"22222222-2222-2222-2222-222222222222","name":"Roupas","slug":"roupas"}]}',
          200,
        );
      }
      if (request.url.path.endsWith('/store/products')) {
        final search = request.url.queryParameters['search'] ?? '';
        final items = search.isEmpty
            ? '[{"id":"$productId","category_id":"22222222-2222-2222-2222-222222222222","name":"Camiseta Azul","description":"Algodao","variants":[{"id":"33333333-3333-3333-3333-333333333333","sku":"AZUL-P","price_cents":1990,"color":"Azul","size":"P"}]}]'
            : '[]';
        return http.Response(
          '{"items":$items,"total":${search.isEmpty ? 1 : 0},"page":1,"page_size":50}',
          200,
        );
      }
      if (request.url.path.contains('/store/products/')) {
        return http.Response(
          '{"id":"$productId","category_id":"22222222-2222-2222-2222-222222222222","name":"Camiseta Azul","description":"Algodao","variants":[{"id":"33333333-3333-3333-3333-333333333333","sku":"AZUL-P","price_cents":1990,"color":"Azul","size":"P"}]}',
          200,
        );
      }
      return http.Response('{}', 404);
    });
    return CatalogRepository(ApiClient(client: client));
  }
}

void main() {
  late FakeCatalogApi fake;

  setUp(() {
    fake = FakeCatalogApi();
  });

  testWidgets('rota inicial mostra o catalogo', (tester) async {
    await tester.pumpWidget(LojaApp(catalogRepository: fake.repository));
    await tester.pumpAndSettle();

    expect(find.text('Loja Virtual'), findsOneWidget);
    expect(find.text('Camiseta Azul'), findsOneWidget);
    expect(find.text('R\$ 19,90'), findsOneWidget);
  });

  testWidgets('detalhe do produto mostra variacoes', (tester) async {
    await tester.pumpWidget(LojaApp(catalogRepository: fake.repository));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Camiseta Azul'));
    await tester.pumpAndSettle();

    expect(find.text('Detalhe do produto'), findsOneWidget);
    expect(find.text('AZUL-P - Azul / P'), findsOneWidget);
    expect(find.text('R\$ 19,90'), findsOneWidget);
  });

  testWidgets('busca envia filtro para a API', (tester) async {
    await tester.pumpWidget(LojaApp(catalogRepository: fake.repository));
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextField).first, 'Inexistente');
    await tester.tap(find.text('Buscar'));
    await tester.pumpAndSettle();

    expect(
      fake.requests.any((uri) => uri.queryParameters['search'] == 'Inexistente'),
      isTrue,
    );
    expect(find.text('Nenhum produto disponivel.'), findsOneWidget);
  });

  testWidgets('loja navega para o login administrativo', (tester) async {
    await tester.pumpWidget(LojaApp(catalogRepository: fake.repository));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Area administrativa'));
    await tester.pumpAndSettle();

    expect(find.text('Login administrativo'), findsOneWidget);
    expect(find.text('Autenticacao em breve.'), findsOneWidget);
  });

  testWidgets('carrinho adiciona item e valida no backend', (tester) async {
    await tester.pumpWidget(LojaApp(catalogRepository: fake.repository));
    await tester.pumpAndSettle();

    await tester.tap(find.byTooltip('Adicionar ao carrinho').first);
    await tester.pump();
    await tester.tap(find.byIcon(Icons.shopping_cart));
    await tester.pumpAndSettle();

    expect(find.text('Carrinho (1)'), findsOneWidget);
    expect(find.text('Camiseta Azul'), findsOneWidget);

    await tester.tap(find.text('Validar carrinho'));
    await tester.pumpAndSettle();

    expect(find.text('Subtotal validado: R\$ 19,90'), findsOneWidget);
    expect(
      fake.requests.any((uri) => uri.path.endsWith('/store/cart/validate')),
      isTrue,
    );
  });

  testWidgets('cupom é enviado e aplicado na validação', (tester) async {
    await tester.pumpWidget(LojaApp(catalogRepository: fake.repository));
    await tester.pumpAndSettle();

    await tester.tap(find.byTooltip('Adicionar ao carrinho').first);
    await tester.pumpAndSettle();
    await tester.tap(find.byIcon(Icons.shopping_cart));
    await tester.pumpAndSettle();

    await tester.enterText(
      find.byWidgetPredicate(
        (widget) =>
            widget is TextField && widget.decoration?.labelText == 'Cupom',
      ),
      'dez',
    );
    await tester.tap(find.text('Validar carrinho'));
    await tester.pumpAndSettle();

    expect(find.text('Desconto: R\$ 1,99'), findsOneWidget);
    expect(find.text('Total: R\$ 17,91'), findsOneWidget);
    expect(find.text('Cupom: DEZ'), findsOneWidget);
  });

  testWidgets('rota do painel mostra o painel', (tester) async {
    await tester.pumpWidget(LojaApp(catalogRepository: fake.repository));
    await tester.pumpAndSettle();

    final context = tester.element(find.byType(StorefrontPage));
    Navigator.of(context).pushNamed(AppRoutes.admin);
    await tester.pumpAndSettle();

    expect(find.text('Painel administrativo'), findsOneWidget);
    expect(find.text('Painel em breve.'), findsOneWidget);
  });
}
