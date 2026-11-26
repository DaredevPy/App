import '../../products/data/models/catalog_product.dart';
import '../../products/data/models/catalog_variant.dart';
import 'cart_line.dart';

class CartItemPayload {
  final String variantId;
  final int quantity;

  const CartItemPayload({required this.variantId, required this.quantity});
}

class CartStore {
  final Map<String, CartLine> _lines = <String, CartLine>{};

  List<CartLine> get lines => _lines.values.toList(growable: false);

  int get itemCount => _lines.values.fold(0, (sum, line) => sum + line.quantity);

  bool get isEmpty => _lines.isEmpty;

  void add(CatalogProduct product, CatalogVariant variant, {int quantity = 1}) {
    final existing = _lines[variant.id];
    if (existing != null) {
      existing.quantity += quantity;
      return;
    }
    _lines[variant.id] = CartLine(
      productId: product.id,
      productName: product.name,
      variant: variant,
      quantity: quantity,
    );
  }

  void increment(String variantId) {
    final line = _lines[variantId];
    if (line != null) line.quantity += 1;
  }

  void decrement(String variantId) {
    final line = _lines[variantId];
    if (line == null) return;
    if (line.quantity <= 1) {
      _lines.remove(variantId);
    } else {
      line.quantity -= 1;
    }
  }

  void clear() => _lines.clear();

  List<CartItemPayload> toPayload() {
    return _lines.entries
        .map(
          (entry) => CartItemPayload(
            variantId: entry.key,
            quantity: entry.value.quantity,
          ),
        )
        .toList(growable: false);
  }
}
