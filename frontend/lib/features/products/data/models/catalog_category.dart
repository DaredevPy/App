class CatalogCategory {
  final String id;
  final String name;
  final String slug;

  const CatalogCategory({
    required this.id,
    required this.name,
    required this.slug,
  });

  factory CatalogCategory.fromJson(Map<String, dynamic> json) {
    return CatalogCategory(
      id: json['id'] as String,
      name: json['name'] as String,
      slug: json['slug'] as String,
    );
  }
}
