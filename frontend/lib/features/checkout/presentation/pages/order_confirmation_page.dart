import 'package:flutter/material.dart';

import '../../../products/data/repositories/catalog_repository.dart';
import '../../data/models/order.dart';

class OrderConfirmationArgs {
  final String orderId;
  final String accessToken;

  const OrderConfirmationArgs({
    required this.orderId,
    required this.accessToken,
  });
}

class OrderConfirmationPage extends StatefulWidget {
  final OrderConfirmationArgs args;
  final CatalogRepository repository;

  const OrderConfirmationPage({
    super.key,
    required this.args,
    required this.repository,
  });

  @override
  State<OrderConfirmationPage> createState() => _OrderConfirmationPageState();
}

class _OrderConfirmationPageState extends State<OrderConfirmationPage> {
  late final Future<ClientOrder> _order;

  @override
  void initState() {
    super.initState();
    _order = widget.repository.order(
      widget.args.orderId,
      accessToken: widget.args.accessToken,
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Confirmação do pedido')),
      body: FutureBuilder<ClientOrder>(
        future: _order,
        builder: (context, snapshot) {
          if (snapshot.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return Center(child: Text('Erro: ${snapshot.error}'));
          }
          final order = snapshot.data!;
          return SingleChildScrollView(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Icon(Icons.check_circle, color: Colors.green, size: 48),
                const SizedBox(height: 8),
                Text('Pedido ${order.id} criado.'),
                Text('Cliente: ${order.customerName}'),
                Text('E-mail: ${order.customerEmail}'),
                Text('Subtotal: ${_format(order.subtotalCents)}'),
                Text('Desconto: ${_format(order.discountCents)}'),
                Text('Total: ${_format(order.totalCents)}'),
                if (order.couponCode != null)
                  Text('Cupom: ${order.couponCode}'),
                const SizedBox(height: 8),
                Text(
                  'O pagamento ainda nao foi confirmado; sua forma de pagamento sera tratada em etapa futura.',
                ),
                const SizedBox(height: 16),
                Text(
                  'Itens',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                ...order.items.map(
                  (item) => ListTile(
                    title: Text(item.productName),
                    subtitle: Text(
                      '${item.variantSku} - ${item.quantity} x ${_format(item.unitPriceCents)}',
                    ),
                    trailing: Text(_format(item.lineTotalCents)),
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  String _format(int cents) {
    final reais = cents ~/ 100;
    final centavos = (cents % 100).toString().padLeft(2, '0');
    return 'R\$ $reais,$centavos';
  }
}
