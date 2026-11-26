import 'package:flutter/material.dart';

import '../core/network/api_client.dart';
import '../features/authentication/presentation/pages/admin_login_page.dart';
import '../features/cart/domain/cart_store.dart';
import '../features/cart/presentation/pages/cart_page.dart';
import '../features/checkout/presentation/pages/order_confirmation_page.dart';
import '../features/dashboard/presentation/pages/admin_page.dart';
import '../features/products/data/repositories/catalog_repository.dart';
import '../features/storefront/presentation/pages/storefront_page.dart';
import 'router.dart';

class LojaApp extends StatelessWidget {
  final CatalogRepository? catalogRepository;
  final CartStore cart;

  LojaApp({
    super.key,
    this.catalogRepository,
    CartStore? cart,
  }) : cart = cart ?? CartStore();

  @override
  Widget build(BuildContext context) {
    final repository =
        catalogRepository ?? CatalogRepository(ApiClient());
    return MaterialApp(
      title: 'Loja Virtual',
      initialRoute: AppRoutes.storefront,
      routes: {
        AppRoutes.storefront: (_) => StorefrontPage(
              repository: repository,
              cart: cart,
            ),
        AppRoutes.cart: (_) => CartPage(cart: cart, repository: repository),
        AppRoutes.orderConfirmation: (context) => OrderConfirmationPage(
              args: ModalRoute.of(context)!.settings.arguments
                  as OrderConfirmationArgs,
              repository: repository,
            ),
        AppRoutes.adminLogin: (_) => const AdminLoginPage(),
        AppRoutes.admin: (_) => const AdminPage(),
      },
    );
  }
}
