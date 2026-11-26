import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:loja_estatica/app/app.dart';
import 'package:loja_estatica/app/router.dart';
import 'package:loja_estatica/features/storefront/presentation/pages/storefront_page.dart';

void main() {
  testWidgets('rota inicial mostra a loja', (tester) async {
    await tester.pumpWidget(const LojaApp());

    expect(find.text('Loja Virtual'), findsOneWidget);
    expect(find.text('Catalogo em breve.'), findsOneWidget);
  });

  testWidgets('loja navega para o login administrativo', (tester) async {
    await tester.pumpWidget(const LojaApp());

    await tester.tap(find.text('Area administrativa'));
    await tester.pumpAndSettle();

    expect(find.text('Login administrativo'), findsOneWidget);
    expect(find.text('Autenticacao em breve.'), findsOneWidget);
  });

  testWidgets('rota do painel mostra o painel', (tester) async {
    await tester.pumpWidget(const LojaApp());

    final context = tester.element(find.byType(StorefrontPage));
    Navigator.of(context).pushNamed(AppRoutes.admin);
    await tester.pumpAndSettle();

    expect(find.text('Painel administrativo'), findsOneWidget);
    expect(find.text('Painel em breve.'), findsOneWidget);
  });
}
