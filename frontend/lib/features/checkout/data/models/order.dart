class ClientOrderItem {
  final String id;
  final String productName;
  final String variantSku;
  final String? color;
  final String? size;
  final int unitPriceCents;
  final int quantity;
  final int lineTotalCents;

  const ClientOrderItem({
    required this.id,
    required this.productName,
    required this.variantSku,
    required this.color,
    required this.size,
    required this.unitPriceCents,
    required this.quantity,
    required this.lineTotalCents,
  });

  factory ClientOrderItem.fromJson(Map<String, dynamic> json) {
    return ClientOrderItem(
      id: json['id'] as String,
      productName: json['product_name'] as String,
      variantSku: json['variant_sku'] as String,
      color: json['color'] as String?,
      size: json['size'] as String?,
      unitPriceCents: json['unit_price_cents'] as int,
      quantity: json['quantity'] as int,
      lineTotalCents: json['line_total_cents'] as int,
    );
  }
}

class ClientOrder {
  final String id;
  final String customerName;
  final String customerEmail;
  final int subtotalCents;
  final int discountCents;
  final int totalCents;
  final String? couponCode;
  final DateTime createdAt;
  final List<ClientOrderItem> items;

  const ClientOrder({
    required this.id,
    required this.customerName,
    required this.customerEmail,
    required this.subtotalCents,
    required this.discountCents,
    required this.totalCents,
    required this.couponCode,
    required this.createdAt,
    required this.items,
  });

  factory ClientOrder.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'] as List<dynamic>;
    return ClientOrder(
      id: json['id'] as String,
      customerName: json['customer_name'] as String,
      customerEmail: json['customer_email'] as String,
      subtotalCents: json['subtotal_cents'] as int,
      discountCents: json['discount_cents'] as int,
      totalCents: json['total_cents'] as int,
      couponCode: json['coupon_code'] as String?,
      createdAt: DateTime.parse(json['created_at'] as String),
      items: rawItems
          .map((item) => ClientOrderItem.fromJson(item as Map<String, dynamic>))
          .toList(),
    );
  }

  String get formattedTotal => _format(totalCents);

  String _format(int cents) {
    final reais = cents ~/ 100;
    final centavos = (cents % 100).toString().padLeft(2, '0');
    return 'R\$ $reais,$centavos';
  }
}

class CheckoutResponse {
  final ClientOrder order;
  final String accessToken;

  const CheckoutResponse({required this.order, required this.accessToken});

  factory CheckoutResponse.fromJson(Map<String, dynamic> json) {
    return CheckoutResponse(
      order: ClientOrder.fromJson(json['order'] as Map<String, dynamic>),
      accessToken: json['access_token'] as String,
    );
  }
}
