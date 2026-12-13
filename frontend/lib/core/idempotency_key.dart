import 'dart:math';

final Random _secureRandom = Random.secure();

/// Gera uma chave de idempotencia no formato UUID v4 (minusculo).
///
/// Usa Random.secure() para evitar dependencia externa. O valor e adequado
/// para o cabecalho Idempotency-Key do checkout.
String generateIdempotencyKey() {
  final bytes = List<int>.generate(16, (_) => _secureRandom.nextInt(256));

  // Versao 4.
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  // Variante RFC 4122 (10xx).
  bytes[8] = (bytes[8] & 0x3f) | 0x80;

  final hex = bytes
      .map((byte) => byte.toRadixString(16).padLeft(2, '0'))
      .join();

  return '${hex.substring(0, 8)}-'
      '${hex.substring(8, 12)}-'
      '${hex.substring(12, 16)}-'
      '${hex.substring(16, 20)}-'
      '${hex.substring(20)}';
}
