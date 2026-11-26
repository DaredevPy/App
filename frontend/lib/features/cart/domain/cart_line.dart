import '../../products/data/models/catalog_variant.dart';

class CartLine {
  final String productId;
  final String productName;
  final CatalogVariant variant;
  int quantity;

  CartLine({
    required this.productId,
    required this.productName,
    required this.variant,
    this.quantity = 1,
  });
}
