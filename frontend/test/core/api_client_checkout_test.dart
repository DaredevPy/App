import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:loja_estatica/core/network/api_client.dart';
import 'package:loja_estatica/features/cart/domain/cart_store.dart';

const String checkoutResponse = '{"order":{"id":"44444444-4444-4444-4444-444444444444",'
    '"status":"aguardando_pagamento",'
    '"subtotal_cents":1990,"discount_cents":0,"total_cents":1990,'
    '"coupon_code":null,"created_at":"2026-11-26T12:00:00Z",'
    '"updated_at":"2026-11-26T12:00:00Z",'
    '"items":[{"product_name":"Camiseta Azul","variant_sku":"AZUL-P","color":"Azul",'
    '"size":"P","unit_price_cents":1990,"quantity":1,'
    '"line_total_cents":1990}]},"access_token":"token-de-teste"}';

void main() {
  test('checkout envia a Idempotency-Key recebida', () async {
    String? sentKey;
    String? sentContentType;
    String? sentBody;
    final client = MockClient((request) async {
      sentKey = request.headers['Idempotency-Key'];
      sentContentType = request.headers['Content-Type'];
      sentBody = request.body;
      return http.Response(checkoutResponse, 201);
    });
    final api = ApiClient(
      client: client,
      baseUrl: 'http://localhost:8000/api/v1',
    );

    await api.checkout(
      idempotencyKey: '11111111-1111-4111-8111-111111111111',
      customerName: 'Cliente Teste',
      customerEmail: 'cliente@example.com',
      paymentMethod: 'pix',
      items: const [
        CartItemPayload(
          variantId: '33333333-3333-3333-3333-333333333333',
          quantity: 1,
        ),
      ],
    );

    expect(sentKey, '11111111-1111-4111-8111-111111111111');
    expect(sentContentType, contains('application/json'));
    expect(sentBody, contains('"payment_method":"pix"'));
  });

  test('checkout propaga erro da API sem expor a chave', () async {
    String? sentKey;
    final client = MockClient((request) async {
      sentKey = request.headers['Idempotency-Key'];
      return http.Response('{"error":{"code":"INTERNAL"}}', 500);
    });
    final api = ApiClient(
      client: client,
      baseUrl: 'http://localhost:8000/api/v1',
    );

    await expectLater(
      api.checkout(
        idempotencyKey: '22222222-2222-4222-8222-222222222222',
        customerName: 'Cliente Teste',
        customerEmail: 'cliente@example.com',
        items: const [
          CartItemPayload(
            variantId: '33333333-3333-3333-3333-333333333333',
            quantity: 1,
          ),
        ],
      ),
      throwsA(
        isA<ApiException>().having(
          (error) => error.message,
          'message',
          isNot(contains('22222222-2222-4222-8222-222222222222')),
        ),
      ),
    );
    expect(sentKey, '22222222-2222-4222-8222-222222222222');
  });
}
