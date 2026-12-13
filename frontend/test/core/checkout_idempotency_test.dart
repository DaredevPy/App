import 'package:flutter_test/flutter_test.dart';
import 'package:loja_estatica/core/checkout_idempotency.dart';

void main() {
  test('reutiliza a chave para a mesma impressao digital', () {
    var calls = 0;
    final lifecycle = CheckoutIdempotencyKey(
      generate: () {
        calls += 1;
        return 'chave-$calls';
      },
    );

    final first = lifecycle.keyFor('compra-a');
    final retry = lifecycle.keyFor('compra-a');

    expect(retry, first);
    expect(calls, 1);
  });

  test('gera chave nova quando o conteudo da compra muda', () {
    var calls = 0;
    final lifecycle = CheckoutIdempotencyKey(
      generate: () {
        calls += 1;
        return 'chave-$calls';
      },
    );

    final first = lifecycle.keyFor('compra-a');
    final changed = lifecycle.keyFor('compra-b');

    expect(changed, isNot(first));
    expect(calls, 2);
  });

  test('clear descarta a chave apos sucesso', () {
    var calls = 0;
    final lifecycle = CheckoutIdempotencyKey(
      generate: () {
        calls += 1;
        return 'chave-$calls';
      },
    );

    final first = lifecycle.keyFor('compra-a');
    lifecycle.clear();
    final afterSuccess = lifecycle.keyFor('compra-a');

    expect(afterSuccess, isNot(first));
    expect(calls, 2);
  });
}
