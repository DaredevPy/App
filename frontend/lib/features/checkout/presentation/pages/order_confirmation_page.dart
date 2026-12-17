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
                Text('Status: ${_statusLabel(order.status)}'),
                Text('Criado em: ${_formatDateTime(order.createdAt)}'),
                Text('Atualizado em: ${_formatDateTime(order.updatedAt)}'),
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

  String _statusLabel(String status) {
    const labels = {
      'aguardando_pagamento': 'Aguardando pagamento',
      'pagamento_confirmado': 'Pagamento confirmado',
      'aguardando_inicio_producao': 'Aguardando início da produção',
      'em_producao': 'Em produção',
      'aguardando_aprovacao_cliente': 'Aguardando aprovação do cliente',
      'producao_concluida': 'Produção concluída',
      'preparando_envio': 'Preparando envio',
      'enviado': 'Enviado',
      'entregue': 'Entregue',
      'cancelado': 'Cancelado',
    };
    return labels[status] ?? status;
  }

  String _formatDateTime(DateTime value) {
    final local = value.toLocal();
    final day = local.day.toString().padLeft(2, '0');
    final month = local.month.toString().padLeft(2, '0');
    final year = local.year.toString().padLeft(4, '0');
    final hour = local.hour.toString().padLeft(2, '0');
    final minute = local.minute.toString().padLeft(2, '0');
    return '$day/$month/$year $hour:$minute';
  }
}
