import 'dart:convert';

import 'package:http/http.dart' as http;

import '../../features/cart/data/models/cart_validation.dart';
import '../../features/cart/domain/cart_store.dart';
import '../../features/checkout/data/models/order.dart';
import '../../features/products/data/models/catalog_category.dart';
import '../../features/products/data/models/catalog_product.dart';

class ApiException implements Exception {
  final String message;

  const ApiException(this.message);

  @override
  String toString() => message;
}

class ApiClient {
  final http.Client _client;
  final String baseUrl;

  ApiClient({http.Client? client, String? baseUrl})
      : _client = client ?? http.Client(),
        baseUrl = baseUrl ??
            const String.fromEnvironment(
              'API_BASE_URL',
              defaultValue: 'http://localhost:8000/api/v1',
            );

  Uri _uri(String path, [Map<String, String>? query]) {
    return Uri.parse('$baseUrl$path').replace(queryParameters: query);
  }

  Future<dynamic> _get(String path, [Map<String, String>? query]) async {
    final response = await _client.get(_uri(path, query));
    if (response.statusCode != 200) {
      throw ApiException('Falha ao consultar a API (${response.statusCode}).');
    }
    return jsonDecode(response.body);
  }

  Future<List<CatalogCategory>> fetchCategories() async {
    final body = await _get('/store/categories') as Map<String, dynamic>;
    final items = body['items'] as List<dynamic>;
    return items
        .map((item) => CatalogCategory.fromJson(item as Map<String, dynamic>))
        .toList();
  }

  Future<List<CatalogProduct>> fetchProducts({
    String? categoryId,
    String? search,
  }) async {
    final query = <String, String>{
      'page_size': '50',
      'category_id': categoryId ?? '',
      'search': search ?? '',
    }..removeWhere((key, value) => value.isEmpty);
    final body = await _get('/store/products', query) as Map<String, dynamic>;
    final items = body['items'] as List<dynamic>;
    return items
        .map((item) => CatalogProduct.fromJson(item as Map<String, dynamic>))
        .toList();
  }

  Future<CatalogProduct> fetchProduct(String productId) async {
    final body = await _get('/store/products/$productId') as Map<String, dynamic>;
    return CatalogProduct.fromJson(body);
  }

  Future<CartValidation> validateCart(
    List<CartItemPayload> items, {
    String? couponCode,
  }) async {
    final response = await _client.post(
      _uri('/store/cart/validate'),
      headers: const {'Content-Type': 'application/json'},
      body: jsonEncode({
        'items': items
            .map(
              (item) => {
                'variant_id': item.variantId,
                'quantity': item.quantity,
              },
            )
            .toList(),
        if (couponCode != null && couponCode.trim().isNotEmpty)
          'coupon_code': couponCode.trim().toUpperCase(),
      }),
    );
    if (response.statusCode != 200) {
      throw ApiException(_errorMessage(response.body, response.statusCode));
    }
    return CartValidation.fromJson(jsonDecode(response.body) as Map<String, dynamic>);
  }

  Future<ClientOrder> fetchOrder(
    String orderId, {
    required String accessToken,
  }) async {
    final response = await _client.get(
      _uri('/store/orders/$orderId'),
      headers: {'X-Order-Token': accessToken},
    );
    if (response.statusCode != 200) {
      throw ApiException(_errorMessage(response.body, response.statusCode));
    }
    return ClientOrder.fromJson(
      jsonDecode(response.body) as Map<String, dynamic>,
    );
  }

  Future<CheckoutResponse> checkout({
    required String idempotencyKey,
    required String customerName,
    required String customerEmail,
    required List<CartItemPayload> items,
    String? couponCode,
    String paymentMethod = 'pix',
  }) async {
    final response = await _client.post(
      _uri('/store/checkout'),
      headers: {
        'Content-Type': 'application/json',
        'Idempotency-Key': idempotencyKey,
      },
      body: jsonEncode({
        'customer_name': customerName.trim(),
        'customer_email': customerEmail.trim().toLowerCase(),
        'payment_method': paymentMethod,
        'items': items
            .map(
              (item) => {
                'variant_id': item.variantId,
                'quantity': item.quantity,
              },
            )
            .toList(),
        if (couponCode != null && couponCode.trim().isNotEmpty)
          'coupon_code': couponCode.trim().toUpperCase(),
      }),
    );
    if (response.statusCode != 201) {
      throw ApiException(_errorMessage(response.body, response.statusCode));
    }
    return CheckoutResponse.fromJson(
      jsonDecode(response.body) as Map<String, dynamic>,
    );
  }

  String _errorMessage(String body, int statusCode) {
    try {
      final decoded = jsonDecode(body) as Map<String, dynamic>;
      final error = decoded['error'] as Map<String, dynamic>?;
      final code = error?['code'] as String?;
      final details = error?['details'] as Map<String, dynamic>?;
      final items = details?['items'] as List<dynamic>?;
      if (items != null && items.isNotEmpty) {
        final first = items.first as Map<String, dynamic>;
        return 'Carrinho invalido: ${first['code']}.';
      }
      return 'Erro da API: $code.';
    } catch (_) {
      return 'Falha ao validar o carrinho ($statusCode).';
    }
  }
}
