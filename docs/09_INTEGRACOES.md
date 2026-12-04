# 09. Integrações

> Versão 0.1. Baseada no Relatório Técnico v1.0. Todas as integrações ficam isoladas em `backend/app/integrations/`, para trocar ou adicionar provedores sem reescrever as regras centrais.

## 1. Regras comuns

- Toda integração roda no backend. O frontend nunca fala direto com provedores usando credenciais privadas.
- Credenciais em variáveis de ambiente.
- Cada integração expõe uma interface própria do projeto. As regras de pedido não conhecem detalhes do provedor.
- Timeouts, tratamento de erro e novas tentativas definidos por integração.
- Logs sem dados sensíveis.
- Começar sempre em ambiente de testes.

## 2. Mercado Pago

Pasta: `integrations/mercado_pago/`.

### 2.1. Responsabilidades

- Criar a solicitação de pagamento e associá-la ao pedido.
- Receber notificações por webhook e validar a autenticidade.
- Consultar o estado do pagamento no provedor quando necessário.
- Atualizar pedido e pagamento de forma consistente.
- Registrar eventos para auditoria e diagnóstico.
- Tratar aprovado, recusado, pendente e cancelado.

### 2.2. Fluxo

```
Backend cria pedido pendente
  -> cria pagamento no Mercado Pago
  -> consumidor paga
  -> Mercado Pago chama o webhook
  -> backend valida autenticidade
  -> registra o evento em payment_events
  -> consulta o estado no provedor, se necessário
  -> atualiza payments e orders em uma transação
  -> confirma baixa de estoque (conforme política aprovada)
```

### 2.3. Regras do webhook

1. Validar a assinatura ou autenticidade antes de qualquer efeito.
2. Registrar o evento com o identificador do provedor.
3. Se o evento já foi processado, responder sucesso e não fazer nada (idempotência).
4. Em caso de dúvida sobre o estado, consultar o provedor.
5. Responder rápido e fazer o trabalho pesado de forma segura.
6. Nunca marcar pago só por retorno do navegador.

### 2.4. Pontos a decidir

- Meios de pagamento no MVP (cartão, Pix, boleto).
- Prazo de expiração por meio de pagamento: a reserva de estoque tem prazo inicial configurável de 15 minutos (D-05); a compatibilidade por pagamento (cartão, Pix, boleto) será validada em missão própria.
- Reembolso (D-06).
- Status do pedido e do pagamento: proposta em
  `11_ESTADOS_E_CICLO_DO_PEDIDO.md` (D-11 pendente); nada implementado.

## 3. Frete

Pasta: `integrations/shipping/`.

- Modalidades: entrega própria, retirada na loja, Correios e transportadoras.
- A consulta externa usa CEP de origem e destino, peso, dimensões e embalagem.
- Interface comum de cotação, para trocar ou somar provedores.
- Cotação registrada em `shipping_quotes`.
- O frete é recalculado no backend antes de criar o pedido.
- Se o serviço externo falhar: definir comportamento (indisponibilizar a modalidade ou tentar de novo) **(a definir)**.
- Provedor: ver D-04.

## 4. Armazenamento de imagens

Pasta: `integrations/storage/`.

- Serviço externo de objetos.
- Backend controla upload e autorização.
- Banco guarda só metadados.
- Validar tipo e tamanho.
- Remoção de arquivo quando a imagem for excluída.
- Provedor: ver D-03.

## 5. Notificações

Pasta: `integrations/notifications/`.

- Provedor de e-mail: ver D-08.
- Candidatos a notificação: confirmação de pedido, pagamento aprovado, mudança de status, recuperação de acesso do administrador.
- Quais entram no MVP: **(a definir)**.

## 6. Testes das integrações

- Dublês nos testes rotineiros.
- Conjunto separado contra o ambiente de testes real do provedor.
- Casos: sucesso, recusa, timeout, resposta inesperada, evento repetido, assinatura inválida.

## 7. Variáveis de ambiente

Previstas: credenciais e segredo de webhook do Mercado Pago, credenciais do armazenamento, credenciais do frete e do e-mail. Listar em `.env.example` sem valores reais.
