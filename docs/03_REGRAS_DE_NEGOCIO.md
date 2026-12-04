# 03. Regras de Negócio

> Versão 0.1. Rascunho baseado no Relatório Técnico v1.0. Regras marcadas **(a aprovar)** dependem de decisão do Product Owner e não devem ser implementadas antes disso.

## 1. Regras gerais

- RN-001: o backend é a fonte da verdade. Preço, desconto, cupom, frete, estoque e total são sempre recalculados e validados no backend antes de criar o pedido.
- RN-002: o carrinho pode viver no navegador, mas nada que ele contém é confiável.
- RN-003: a compra pode ser feita como visitante, sem cadastro.
- RN-004: operações administrativas exigem autenticação e permissão verificadas no backend.

## 2. Produtos e variações

- RN-010: um produto pode ter várias variações (ex.: cor e tamanho).
- RN-011: cada variação comercializável tem identificação própria e estoque individual.
- RN-012: produto pode ser ativado, desativado ou arquivado. Arquivar não apaga histórico de vendas.
- RN-013: um produto sem variação ativa com saldo não pode ser comprado.

## 3. Pedido

- RN-020: o pedido é criado como **pendente** depois que preços são recalculados e o estoque é reservado.
- RN-021: o pedido existe independentemente do estado do pagamento.
- RN-022: cada item do pedido guarda snapshot de descrição, variação e preço unitário no momento da compra.
- RN-023: alterações futuras no produto não alteram pedidos já criados.
- RN-024: toda mudança de status do pedido é registrada no histórico de status.
- RN-025: não pode haver pedido duplicado para a mesma tentativa de compra (idempotência).
- RN-026: transições de status válidas serão definidas em um diagrama de estados **(a aprovar)**.

Proposta de status, para discussão (**PROPOSTA PENDENTE — M-072; D-11 não aprovada**):

```
criado -> aguardando_pagamento -> pago -> em_preparacao -> enviado/pronto_para_retirada -> concluido
              |                     |
              +-> expirado          +-> reembolsado / parcialmente_reembolsado (D-06)
              +-> cancelado (D-06)
              +-> pagamento_tardio (conciliação)
```

Os estados do pagamento são separados dos estados do pedido. A matriz completa
de transições, a idempotência, o tratamento de eventos fora de ordem e a análise
do conflito entre pagamento tardio e expiração da reserva (D-05) estão em
`11_ESTADOS_E_CICLO_DO_PEDIDO.md`. Nada foi implementado e D-11 continua
pendente de aprovação do Product Owner.

## 4. Pagamento

- RN-030: pagamento é entidade separada do pedido.
- RN-031: o pagamento é criado e iniciado pelo backend junto ao Mercado Pago.
- RN-032: o pedido só vira **pago** após webhook com autenticidade validada ou consulta confiável ao provedor.
- RN-033: o retorno do navegador à loja nunca confirma pagamento.
- RN-034: estados tratados: aprovado, recusado, pendente, em processamento e cancelado.
- RN-035: todo evento recebido do provedor é registrado para auditoria.
- RN-036: processar o mesmo evento duas vezes não pode gerar efeito duplicado.
- RN-037: política de cancelamento e reembolso **(a aprovar)**.

## 5. Estoque

- RN-040: o estoque é controlado por variação.
- RN-041: toda alteração de saldo gera uma movimentação registrada.
- RN-042: ao iniciar o checkout, a compra reserva temporariamente as unidades
  solicitadas por prazo limitado. A reserva não é baixa definitiva do estoque
  físico (D-05).
- RN-043: reserva expirada libera as unidades reservadas, sem alterar o estoque
  físico (D-05). A liberação por pedido cancelado depende da política de
  cancelamento (D-06, pendente).
- RN-044: duas compras concorrentes não podem consumir a mesma última unidade.
- RN-045: a baixa definitiva do estoque físico ocorre após confirmação confiável
  do pagamento (D-05).
- RN-046: o prazo inicial da reserva é de 15 minutos, configurável; a
  compatibilidade com o fluxo real do provedor de pagamento será validada em
  missão própria (D-05).
- RN-047: saída manual exige permissão administrativa e fica registrada.
- RN-048: saldo abaixo do limite gera alerta de estoque baixo.
- RN-049: o estoque disponível é o estoque físico menos as reservas ativas;
  confirmações repetidas de pagamento não geram baixa duplicada e reserva já
  convertida não pode ser liberada (D-05).

## 6. Cupons

- RN-050: desconto pode ser percentual ou valor fixo.
- RN-051: cupom tem validade e pode ser ativado ou desativado.
- RN-052: cupom pode exigir valor mínimo de compra.
- RN-053: cupom tem limite total de usos e limite por consumidor.
- RN-054: o backend valida todas as condições e calcula o desconto. O valor vindo do navegador é ignorado.
- RN-055: o uso é registrado em `coupon_redemptions`.
- RN-056: o desconto nunca pode deixar o total negativo.
- RN-057: se o cupom não for combinável com outros ou se aplica a frete **(a aprovar)**.

## 7. Frete e entrega

- RN-060: três modalidades: entrega própria, retirada na loja e Correios/transportadoras.
- RN-061: retirada na loja não cobra frete.
- RN-062: entrega própria usa critério configurado (valor fixo, regiões ou distância).
- RN-063: serviços externos consideram CEP de origem e destino, peso, dimensões e embalagem.
- RN-064: o frete é recalculado no backend antes de criar o pedido.
- RN-065: provedores de frete são intercambiáveis, sem alterar regras centrais do pedido.

## 8. Relatórios

- RN-070: relatórios mostram pedidos, vendas aprovadas, faturamento bruto, descontos, mais vendidos e estoque baixo.
- RN-071: faturamento não é lucro. O MVP não afirma calcular lucro real.

## 9. Mensalidade

- RN-080: a plataforma é cobrada por mensalidade fixa.
- RN-081: forma de cobrança, inadimplência e bloqueio **(a aprovar)**.

## 10. Pontos em aberto

Ver `DECISOES.md` para reembolso, status do pedido e mensalidade. A política de
reserva e expiração do estoque foi decidida em D-05 (2026-12-02) e as regras da
seção 5 foram atualizadas. A proposta de estados e transições do pedido está em
`11_ESTADOS_E_CICLO_DO_PEDIDO.md` e continua pendente de aprovação (D-11).
