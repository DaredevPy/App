import 'package:flutter/material.dart';

import '../features/authentication/presentation/pages/admin_login_page.dart';
import '../features/dashboard/presentation/pages/admin_page.dart';
import '../features/storefront/presentation/pages/storefront_page.dart';
import 'router.dart';

class LojaApp extends StatelessWidget {
  const LojaApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Loja Virtual',
      initialRoute: AppRoutes.storefront,
      routes: {
        AppRoutes.storefront: (_) => const StorefrontPage(),
        AppRoutes.adminLogin: (_) => const AdminLoginPage(),
        AppRoutes.admin: (_) => const AdminPage(),
      },
    );
  }
}
