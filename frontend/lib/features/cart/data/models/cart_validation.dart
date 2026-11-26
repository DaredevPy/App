class ValidatedCartLine {
  final String variantId;
  final String sku;
  final String productName;
  final int unitPriceCents;
  final int quantity;
  final int lineTotalCents;

  const ValidatedCartLine({
    required this.variantId,
    required this.sku,
    required this.productName,
    required this.unitPriceCents,
    required this.quantity,
    required this.lineTotalCents,
  });

  factory ValidatedCartLine.fromJson(Map<String, dynamic> json) {
    return ValidatedCartLine(
      variantId: json['variant_id'] as String,
      sku: json['sku'] as String,
      productName: json['product_name'] as String,
      unitPriceCents: json['unit_price_cents'] as int,
      quantity: json['quantity'] as int,
      lineTotalCents: json['line_total_cents'] as int,
    );
  }

  String get formattedLineTotal {
    final reais = lineTotalCents ~/ 100;
    final centavos = (lineTotalCents % 100).toString().padLeft(2, '0');
    return 'R\$ $reais,$centavos';
  }
}

class CartValidation {
  final List<ValidatedCartLine> items;
  final int subtotalCents;
  final int discountCents;
  final int totalCents;
  final String? couponCode;

  const CartValidation({
    required this.items,
    required this.subtotalCents,
    required this.discountCents,
    required this.totalCents,
    required this.couponCode,
  });

  factory CartValidation.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'] as List<dynamic>;
    return CartValidation(
      items: rawItems
          .map((item) => ValidatedCartLine.fromJson(item as Map<String, dynamic>))
          .toList(),
      subtotalCents: json['subtotal_cents'] as int,
      discountCents: json['discount_cents'] as int,
      totalCents: json['total_cents'] as int,
      couponCode: json['coupon_code'] as String?,
    );
  }

  String get formattedSubtotal => _format(subtotalCents);

  String get formattedDiscount => _format(discountCents);

  String get formattedTotal => _format(totalCents);

  String _format(int cents) {
    final reais = cents ~/ 100;
    final centavos = (cents % 100).toString().padLeft(2, '0');
    return 'R\$ $reais,$centavos';
  }
}
