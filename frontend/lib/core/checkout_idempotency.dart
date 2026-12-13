import 'idempotency_key.dart';

/// Mantem a chave de idempotencia de uma tentativa de checkout.
///
/// A mesma impressao digital do conteudo da compra reutiliza a chave; uma
/// impressao diferente gera chave nova; [clear] descarta a chave apos sucesso.
class CheckoutIdempotencyKey {
  final String Function() _generate;
  String? _key;
  String? _fingerprint;

  CheckoutIdempotencyKey({String Function()? generate})
      : _generate = generate ?? generateIdempotencyKey;

  String keyFor(String fingerprint) {
    final current = _key;
    if (current != null && _fingerprint == fingerprint) {
      return current;
    }
    final key = _generate();
    _key = key;
    _fingerprint = fingerprint;
    return key;
  }

  void clear() {
    _key = null;
    _fingerprint = null;
  }
}
