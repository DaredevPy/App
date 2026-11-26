class CatalogVariant {
  final String id;
  final String sku;
  final int priceCents;
  final String? color;
  final String? size;

  const CatalogVariant({
    required this.id,
    required this.sku,
    required this.priceCents,
    required this.color,
    required this.size,
  });

  factory CatalogVariant.fromJson(Map<String, dynamic> json) {
    return CatalogVariant(
      id: json['id'] as String,
      sku: json['sku'] as String,
      priceCents: json['price_cents'] as int,
      color: json['color'] as String?,
      size: json['size'] as String?,
    );
  }

  String get displayName {
    final attributes = [color, size].where((value) => value != null && value.isNotEmpty);
    final suffix = attributes.join(' / ');
    return suffix.isEmpty ? sku : '$sku - $suffix';
  }

  String get formattedPrice {
    final reais = priceCents ~/ 100;
    final centavos = (priceCents % 100).toString().padLeft(2, '0');
    return 'R\$ $reais,$centavos';
  }
}
