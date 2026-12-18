import 'dart:convert';

import 'package:flutter/material.dart';

import '../../../../app/router.dart';
import '../../../../core/checkout_idempotency.dart';
import '../../../checkout/presentation/pages/order_confirmation_page.dart';
import '../../../products/data/models/catalog_product.dart';
import '../../../products/data/models/catalog_variant.dart';
import '../../../products/data/repositories/catalog_repository.dart';
import '../../data/models/cart_validation.dart';
import '../../domain/cart_store.dart';

class CartPage extends StatefulWidget {
  final CartStore cart;
  final CatalogRepository repository;

  const CartPage({super.key, required this.cart, required this.repository});

  @override
  State<CartPage> createState() => _CartPageState();
}

class _CartPageState extends State<CartPage> {
  final TextEditingController _nameController = TextEditingController();
  final TextEditingController _emailController = TextEditingController();
  final TextEditingController _couponController = TextEditingController();
  CartValidation? _validation;
  String? _error;
  bool _validating = false;
  bool _checkingOut = false;
  final CheckoutIdempotencyKey _idempotency = CheckoutIdempotencyKey();

  String _checkoutFingerprint() {
    final items = widget.cart
        .toPayload()
        .map((item) => '${item.variantId}:${item.quantity}')
        .toList()
      ..sort();
    final coupon = _couponController.text.trim().toUpperCase();
    return jsonEncode({
      'customer_name': _nameController.text.trim(),
      'customer_email': _emailController.text.trim().toLowerCase(),
      'coupon_code': coupon.isEmpty ? null : coupon,
      'items': items,
    });
  }

  Future<void> _validate() async {
    setState(() {
      _validating = true;
      _error = null;
      _validation = null;
    });
    try {
      final result = await widget.repository.validateCart(
        widget.cart.toPayload(),
        couponCode: _couponController.text.trim(),
      );
      if (!mounted) return;
      setState(() {
        _validation = result;
        _validating = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _error = error.toString();
        _validating = false;
      });
    }
  }

  Future<void> _checkout() async {
    final idempotencyKey = _idempotency.keyFor(_checkoutFingerprint());
    setState(() {
      _checkingOut = true;
      _error = null;
    });
    try {
      final result = await widget.repository.checkout(
        idempotencyKey: idempotencyKey,
        customerName: _nameController.text,
        customerEmail: _emailController.text,
        items: widget.cart.toPayload(),
        couponCode: _couponController.text.trim(),
        paymentMethod: 'pix',
      );
      if (!mounted) return;
      widget.cart.clear();
      _idempotency.clear();
      setState(() {
        _validation = null;
        _checkingOut = false;
      });
      Navigator.of(context).pushNamed(
        AppRoutes.orderConfirmation,
        arguments: OrderConfirmationArgs(
          orderId: result.order.id,
          accessToken: result.accessToken,
        ),
      );
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _error = error.toString();
        _checkingOut = false;
      });
    }
  }

  @override
  void dispose() {
    _nameController.dispose();
    _emailController.dispose();
    _couponController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('Carrinho (${widget.cart.itemCount})')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            if (widget.cart.isEmpty)
              const Text('Carrinho vazio.')
            else
              Expanded(
                child: ListView.builder(
                  itemCount: widget.cart.lines.length,
                  itemBuilder: (context, index) {
                    final line = widget.cart.lines[index];
                    return ListTile(
                      title: Text(line.productName),
                      subtitle: Text(
                        '${line.variant.displayName} - ${line.variant.formattedPrice}',
                      ),
                      trailing: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          IconButton(
                            onPressed: () {
                              setState(() {
                                widget.cart.decrement(line.variant.id);
                              });
                            },
                            icon: const Icon(Icons.remove),
                          ),
                          Text('${line.quantity}'),
                          IconButton(
                            onPressed: () {
                              setState(() {
                                widget.cart.increment(line.variant.id);
                              });
                            },
                            icon: const Icon(Icons.add),
                          ),
                        ],
                      ),
                    );
                  },
                ),
              ),
            const SizedBox(height: 8),
            Flexible(
              child: SingleChildScrollView(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    TextField(
                      controller: _nameController,
                      decoration: const InputDecoration(
                        labelText: 'Nome do cliente',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 8),
                    TextField(
                      controller: _emailController,
                      keyboardType: TextInputType.emailAddress,
                      decoration: const InputDecoration(
                        labelText: 'E-mail do cliente',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 8),
                    TextField(
                      controller: _couponController,
                      decoration: const InputDecoration(
                        labelText: 'Cupom',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 8),
                    FilledButton(
                      onPressed:
                          widget.cart.isEmpty || _validating ? null : _validate,
                      child: _validating
                          ? const CircularProgressIndicator()
                          : const Text('Validar carrinho'),
                    ),
                    const SizedBox(height: 8),
                    FilledButton.tonal(
                      onPressed: widget.cart.isEmpty || _checkingOut
                          ? null
                          : _checkout,
                      child: _checkingOut
                          ? const CircularProgressIndicator()
                          : const Text('Finalizar pedido'),
                    ),
                    if (_error != null) Text('Erro: $_error'),
                    if (_validation != null)
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Subtotal validado: ${_validation!.formattedSubtotal}',
                          ),
                          Text('Desconto: ${_validation!.formattedDiscount}'),
                          Text('Total: ${_validation!.formattedTotal}'),
                          if (_validation!.couponCode != null)
                            Text('Cupom: ${_validation!.couponCode}'),
                        ],
                      ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

void addToCart(
  CartStore cart,
  CatalogProduct product,
  CatalogVariant variant,
) {
  cart.add(product, variant);
}
