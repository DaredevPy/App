import 'package:flutter/material.dart';

import '../../../../app/router.dart';

class StorefrontPage extends StatelessWidget {
  const StorefrontPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Loja Virtual')),
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Text('Catalogo em breve.'),
            ElevatedButton(
              onPressed: () => Navigator.of(context).pushNamed(AppRoutes.adminLogin),
              child: const Text('Area administrativa'),
            ),
          ],
        ),
      ),
    );
  }
}
