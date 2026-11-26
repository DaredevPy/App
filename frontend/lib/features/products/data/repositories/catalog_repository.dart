import '../../../../core/network/api_client.dart';
import '../../../cart/data/models/cart_validation.dart';
import '../../../cart/domain/cart_store.dart';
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
}
