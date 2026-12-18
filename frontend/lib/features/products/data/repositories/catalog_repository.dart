import '../../../../core/network/api_client.dart';
import '../../../cart/data/models/cart_validation.dart';
import '../../../cart/domain/cart_store.dart';
import '../../../checkout/data/models/order.dart';
import '../models/catalog_category.dart';
import '../models/catalog_product.dart';

class CatalogRepository {
  final ApiClient _client;

  const CatalogRepository(this._client);

  Future<List<CatalogCategory>> categories() => _client.fetchCategories();

  Future<List<CatalogProduct>> products({String? categoryId, String? search}) {
    return _client.fetchProducts(categoryId: categoryId, search: search);
  }

  Future<CatalogProduct> product(String id) => _client.fetchProduct(id);

  Future<CartValidation> validateCart(
    List<CartItemPayload> items, {
    String? couponCode,
  }) {
    return _client.validateCart(items, couponCode: couponCode);
  }

  Future<ClientOrder> order(String id, {required String accessToken}) {
    return _client.fetchOrder(id, accessToken: accessToken);
  }

  Future<CheckoutResponse> checkout({
    required String idempotencyKey,
    required String customerName,
    required String customerEmail,
    required List<CartItemPayload> items,
    String? couponCode,
    String paymentMethod = 'pix',
  }) {
    return _client.checkout(
      idempotencyKey: idempotencyKey,
      customerName: customerName,
      customerEmail: customerEmail,
      items: items,
      couponCode: couponCode,
      paymentMethod: paymentMethod,
    );
  }
}
