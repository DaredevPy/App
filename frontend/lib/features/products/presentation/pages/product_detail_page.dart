import 'package:flutter/material.dart';

import '../../../cart/domain/cart_store.dart';
import '../../../cart/presentation/pages/cart_page.dart';
import '../../data/models/catalog_product.dart';
import '../../data/repositories/catalog_repository.dart';

class ProductDetailPage extends StatefulWidget {
  final String productId;
  final CatalogRepository repository;
  final CartStore cart;

  const ProductDetailPage({
    super.key,
    required this.productId,
    required this.repository,
    required this.cart,
  });

  @override
  State<ProductDetailPage> createState() => _ProductDetailPageState();
}

class _ProductDetailPageState extends State<ProductDetailPage> {
  CatalogProduct? _product;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final product = await widget.repository.product(widget.productId);
      if (!mounted) return;
      setState(() {
        _product = product;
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

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Detalhe do produto')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
                ? Center(child: Text('Erro: $_error'))
                : Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        _product!.name,
                        style: Theme.of(context).textTheme.headlineSmall,
                      ),
                      if (_product!.description != null)
                        Text(_product!.description!),
                      const SizedBox(height: 16),
                      const Text('Variacoes disponiveis'),
                      const SizedBox(height: 8),
                      Expanded(
                        child: ListView.builder(
                          itemCount: _product!.variants.length,
                          itemBuilder: (context, index) {
                            final variant = _product!.variants[index];
                            return ListTile(
                              title: Text(variant.displayName),
                              subtitle: Text(variant.formattedPrice),
                              trailing: IconButton(
                                tooltip: 'Adicionar ao carrinho',
                                onPressed: () => addToCart(
                                  widget.cart,
                                  _product!,
                                  variant,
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
