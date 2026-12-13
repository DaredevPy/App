import 'package:flutter_test/flutter_test.dart';
import 'package:loja_estatica/core/idempotency_key.dart';

void main() {
  final uuidV4 = RegExp(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
  );

  test('gera UUID v4 em minusculo', () {
    final key = generateIdempotencyKey();

    expect(uuidV4.hasMatch(key), isTrue, reason: 'chave gerada: $key');
  });

  test('duas chamadas geram chaves diferentes', () {
    final first = generateIdempotencyKey();
    final second = generateIdempotencyKey();

    expect(first, isNot(second));
  });

  test('versao e variante se mantem em varias chamadas', () {
    for (var i = 0; i < 50; i++) {
      final key = generateIdempotencyKey();
      expect(uuidV4.hasMatch(key), isTrue, reason: 'chave gerada: $key');
      expect(key.substring(14, 15), '4');
      expect('89ab'.contains(key.substring(19, 20)), isTrue);
    }
  });
}
