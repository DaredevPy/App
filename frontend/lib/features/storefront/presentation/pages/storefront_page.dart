import 'package:flutter/material.dart';

import '../../../../app/router.dart';
import '../../../cart/domain/cart_store.dart';
import '../../../cart/presentation/pages/cart_page.dart';
import '../../../products/data/models/catalog_category.dart';
import '../../../products/data/models/catalog_product.dart';
import '../../../products/data/repositories/catalog_repository.dart';
import '../../../products/presentation/pages/product_detail_page.dart';

class StorefrontPage extends StatefulWidget {
  final CatalogRepository repository;
  final CartStore cart;

  const StorefrontPage({
    super.key,
    required this.repository,
    required this.cart,
  });

  @override
  State<StorefrontPage> createState() => _StorefrontPageState();
}

class _StorefrontPageState extends State<StorefrontPage> {
  final TextEditingController _searchController = TextEditingController();
  List<CatalogCategory> _categories = const [];
  List<CatalogProduct> _products = const [];
  String? _selectedCategoryId;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final results = await Future.wait([
        widget.repository.categories(),
        widget.repository.products(
          categoryId: _selectedCategoryId,
          search: _searchController.text.trim(),
        ),
      ]);
      if (!mounted) return;
      setState(() {
        _categories = results[0] as List<CatalogCategory>;
        _products = results[1] as List<CatalogProduct>;
        _loading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _error = error.toString();
        _loading = false;
      });
    }
  }

  void _openProduct(CatalogProduct product) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => ProductDetailPage(
          productId: product.id,
          repository: widget.repository,
          cart: widget.cart,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Loja Virtual'),
        actions: [
          IconButton(
            tooltip: 'Carrinho (${widget.cart.itemCount})',
            onPressed: () => Navigator.of(context).pushNamed(AppRoutes.cart),
            icon: const Icon(Icons.shopping_cart),
          ),
          TextButton(
            onPressed: () => Navigator.of(context).pushNamed(AppRoutes.adminLogin),
            child: const Text('Area administrativa'),
          ),
        ],
      ),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            TextField(
              controller: _searchController,
              decoration: const InputDecoration(
                labelText: 'Buscar produto',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: DropdownButtonFormField<String?>(
                    initialValue: _selectedCategoryId,
                    decoration: const InputDecoration(labelText: 'Categoria'),
                    items: [
                      const DropdownMenuItem<String?>(
                        value: null,
                        child: Text('Todas as categorias'),
                      ),
                      ..._categories.map(
                        (category) => DropdownMenuItem<String?>(
                          value: category.id,
                          child: Text(category.name),
                        ),
                      ),
                    ],
                    onChanged: (value) {
                      setState(() => _selectedCategoryId = value);
                    },
                  ),
                ),
                const SizedBox(width: 8),
                FilledButton(
                  onPressed: _load,
                  child: const Text('Buscar'),
                ),
              ],
            ),
            const SizedBox(height: 16),
            if (_loading)
              const CircularProgressIndicator()
            else if (_error != null)
              Text('Erro: $_error')
            else if (_products.isEmpty)
              const Text('Nenhum produto disponivel.')
            else
              Expanded(
                child: ListView.builder(
                  itemCount: _products.length,
                  itemBuilder: (context, index) {
                    final product = _products[index];
                    final prices = product.variants
                        .map((variant) => variant.formattedPrice)
                        .join(' / ');
                    return ListTile(
                      title: Text(product.name),
                      subtitle: Text(prices),
                      onTap: () => _openProduct(product),
                      trailing: product.variants.isEmpty
                          ? null
                          : IconButton(
                              tooltip: 'Adicionar ao carrinho',
                              onPressed: () => addToCart(
                                widget.cart,
                                product,
                                product.variants.first,
                              ),
                              icon: const Icon(Icons.add_shopping_cart),
                            ),
                    );
                  },
                ),
              ),
          ],
        ),
      ),
    );
  }
}
