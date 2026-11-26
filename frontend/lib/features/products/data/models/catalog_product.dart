import 'catalog_variant.dart';

class CatalogProduct {
  final String id;
  final String categoryId;
  final String name;
  final String? description;
  final List<CatalogVariant> variants;

  const CatalogProduct({
    required this.id,
    required this.categoryId,
    required this.name,
    required this.description,
    required this.variants,
  });

  factory CatalogProduct.fromJson(Map<String, dynamic> json) {
    final rawVariants = json['variants'] as List<dynamic>? ?? const [];
    return CatalogProduct(
      id: json['id'] as String,
      categoryId: json['category_id'] as String,
      name: json['name'] as String,
      description: json['description'] as String?,
      variants: rawVariants
          .map((item) => CatalogVariant.fromJson(item as Map<String, dynamic>))
          .toList(),
    );
  }
}
