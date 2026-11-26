import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:loja_estatica/app/app.dart';
import 'package:loja_estatica/app/router.dart';
import 'package:loja_estatica/core/network/api_client.dart';
import 'package:loja_estatica/features/cart/domain/cart_store.dart';
import 'package:loja_estatica/features/checkout/presentation/pages/order_confirmation_page.dart';
import 'package:loja_estatica/features/products/data/repositories/catalog_repository.dart';
import 'package:loja_estatica/features/storefront/presentation/pages/storefront_page.dart';

const String productId = '11111111-1111-1111-1111-111111111111';
const String orderId = '44444444-4444-4444-4444-444444444444';

class FakeCatalogApi {
  final List<Uri> requests = [];
  final List<Map<String, dynamic>> checkoutBodies = [];
  final List<String> orderTokens = [];

  String orderJson(int quantity, String? coupon) {
    final discount = coupon == 'DEZ' ? 199 : 0;
    final couponJson =
        coupon == null ? 'null' : '"${coupon.toUpperCase()}"';
    return '{"id":"$orderId","customer_name":"Cliente Teste","customer_email":"cliente@example.com","subtotal_cents":${1990 * quantity},"discount_cents":$discount,"total_cents":${1990 * quantity - discount},"coupon_code":$couponJson,"created_at":"2026-11-26T12:00:00Z","items":[{"id":"55555555-5555-5555-5555-555555555555","product_name":"Camiseta Azul","variant_sku":"AZUL-P","color":"Azul","size":"P","unit_price_cents":1990,"quantity":$quantity,"line_total_cents":${1990 * quantity}}]}';
  }

  CatalogRepository get repository {
    final client = MockClient((request) async {
      requests.add(request.url);
      if (request.method == 'POST' &&
          request.url.path.endsWith('/store/checkout')) {
        final decoded = jsonDecode(request.body) as Map<String, dynamic>;
        checkoutBodies.add(decoded);
        final first = (decoded['items'] as List<dynamic>).first
            as Map<String, dynamic>;
        final quantity = first['quantity'] as int;
        final coupon = decoded['coupon_code'] as String?;
        return http.Response(
          '{"order":${orderJson(quantity, coupon)},"access_token":"token-de-teste"}',
          201,
        );
      }
      if (request.method == 'GET' &&
          RegExp(r'/store/orders/[^/]+$').hasMatch(request.url.path)) {
        orderTokens.add(request.headers['X-Order-Token'] ?? '');
        return http.Response(orderJson(1, 'DEZ'), 200);
      }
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

  testWidgets('checkout envia dados do cliente e limpa o carrinho', (tester) async {
    final cart = CartStore();
    await tester.pumpWidget(
      LojaApp(catalogRepository: fake.repository, cart: cart),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.byTooltip('Adicionar ao carrinho').first);
    await tester.pumpAndSettle();
    await tester.tap(find.byIcon(Icons.shopping_cart));
    await tester.pumpAndSettle();

    TextField field(String label) => tester.widget<TextField>(
          find.byWidgetPredicate(
            (widget) => widget is TextField && widget.decoration?.labelText == label,
          ),
        );

    await tester.enterText(
      find.byWidgetPredicate(
        (widget) =>
            widget is TextField && widget.decoration?.labelText == 'Nome do cliente',
      ),
      'Cliente Teste',
    );
    await tester.enterText(
      find.byWidgetPredicate(
        (widget) =>
            widget is TextField && widget.decoration?.labelText == 'E-mail do cliente',
      ),
      'CLIENTE@EXAMPLE.COM',
    );
    await tester.enterText(
      find.byWidgetPredicate(
        (widget) => widget is TextField && widget.decoration?.labelText == 'Cupom',
      ),
      'dez',
    );
    expect(field('Cupom').controller!.text, 'dez');

    await tester.scrollUntilVisible(
      find.text('Finalizar pedido'),
      100,
      scrollable: find.byType(Scrollable).last,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Finalizar pedido'));
    await tester.pumpAndSettle();

    expect(
      fake.requests.any((uri) => uri.path.endsWith('/store/checkout')),
      isTrue,
    );
    expect(fake.checkoutBodies.single['customer_email'], 'cliente@example.com');
    expect(fake.checkoutBodies.single['coupon_code'], 'DEZ');
    expect(cart.isEmpty, isTrue);
    expect(find.text('Confirmação do pedido'), findsOneWidget);
    expect(find.textContaining('Pedido $orderId criado.'), findsOneWidget);
    expect(find.text('Total: R\$ 17,91'), findsOneWidget);
    expect(fake.orderTokens.single, 'token-de-teste');
  });

  testWidgets('confirmacao consulta pedido pelo token', (tester) async {
    await tester.pumpWidget(
      LojaApp(catalogRepository: fake.repository),
    );
    await tester.pumpAndSettle();

    final context = tester.element(find.byType(StorefrontPage));
    Navigator.of(context).pushNamed(
      AppRoutes.orderConfirmation,
      arguments: const OrderConfirmationArgs(
        orderId: orderId,
        accessToken: 'token-de-teste',
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Confirmação do pedido'), findsOneWidget);
    expect(find.text('Cliente: Cliente Teste'), findsOneWidget);
    expect(find.text('AZUL-P - 1 x R\$ 19,90'), findsOneWidget);
    expect(fake.orderTokens.single, 'token-de-teste');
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
