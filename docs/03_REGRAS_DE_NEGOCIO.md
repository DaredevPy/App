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

Etapas de produção aprovadas em D-13 (2026-12-08, sequência mantida):

```
Aguardando pagamento -> Pagamento confirmado -> Aguardando início da produção -> Em produção
-> Aguardando aprovação do cliente (quando aplicável) -> Produção concluída
-> Preparando envio -> Enviado -> Entregue
Estados terminais/exceção: Cancelado, Expirado
```

Observações:
- "Aguardando aprovação do cliente" se aplica quando o pedido tem peça personalizada que exige aprovação por fotos (D-16).
- Esta lista registra as etapas aprovadas; a máquina formal de transições permitidas/proibidas (D-11) continua pendente de aprovação.
- A proposta técnica anterior (M-072/M-072A) permanece em `11_ESTADOS_E_CICLO_DO_PEDIDO.md` como insumo, sem aprovação.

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
- RN-037: política de cancelamento e reembolso definida em D-06 (2026-12-08): pronta entrega antes do envio, reembolso total; pronta entrega depois de entregue, arrependimento em até 7 dias do recebimento com devolução (defeito/erro da loja: frete de volta por conta da loja; arrependimento puro: frete de volta por conta do cliente); personalizado antes da produção, reembolso total; personalizado com produção já iniciada, sem reembolso; peça já aprovada nas fotos, sem cancelamento. O texto oficial para a loja depende de avaliação jurídica antes de publicação.
- RN-038 (D-16): pagamento TOTAL antes do início da produção (sem sinal parcial). Produção só começa com pagamento confirmado.
- RN-039 (D-15): para Pix e cartão, a reserva segue D-05 (15 min iniciais) e pode ter 1 prorrogação de 15 min, somente se o cliente já iniciou o pagamento; no máximo 1 prorrogação por pedido. Boleto não segura estoque (reserva só após compensação).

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
- RN-066 (D-14): frete por tabela pré-definida por região; valores somados na cobrança no checkout. Tabela configurável via card no front-end do admin (editar valor e prazo, ligar/desligar região, adicionar/remover região, sem código e sem deploy).
- RN-067 (D-14): pedido fechado guarda o valor do frete dele (snapshot). Alterações futuras na tabela não alteram pedidos já criados.
- RN-068 (D-14): regra de frete grátis configurável (limite único no mesmo card).
- RN-069 (D-14): CEP fora da tabela cai em "frete a consultar" e trava o checkout até a loja informar o valor.
- RN-06A (D-14): prazo de transporte é separado do prazo de fabricação. Valor registrado no pedido; composição do custo registrada internamente.

## 7A. Produto personalizado e aprovação

- RN-075 (D-16): pagamento TOTAL antes do início da produção (sem sinal parcial). Produção só começa com pagamento confirmado.
- RN-076 (D-16): loja envia fotos da peça pronta; 1 rodada de ajustes grátis; 3 dias para o cliente responder; sem aprovação automática.
- RN-077 (D-16): se o cliente não responder, a loja chama no WhatsApp e o pedido fica parado em "aguardando aprovação".

## 7B. Consulta pública, privacidade e retenção

- RN-090 (D-17): código público de consulta aleatório de 8 caracteres (letras e números), sem sequência; válido até 90 dias depois da entrega.
- RN-091 (D-17): limite de 5 tentativas erradas por hora por IP; depois bloqueio temporário.
- RN-092 (D-17): a consulta pública mostra só código, produto, status, última atualização e recados importantes (sem dados pessoais).
- RN-093 (D-19): pedidos e notas fiscais guardados por 5 anos (obrigação fiscal), depois anonimizados. Cliente pode pedir exclusão dos dados dele a qualquer momento, mantendo só o registro fiscal anonimizado.
- RN-094 (D-19): histórico visível ao cliente na consulta pública (sem dados pessoais) e completo no admin. Auditoria registra quem mexeu em pedido e estoque.

## 7C. WhatsApp (consentimento e eventos)

- RN-095 (D-18): eventos de WhatsApp: pagamento confirmado; produção concluída e peça aguardando aprovação (com link das fotos); pedido enviado; pedido entregue; problema (a loja pode chamar).
- RN-096 (D-18): opt-in no checkout registrado com data, hora e texto aceito. Saída respondendo "SAIR" ou na página de consulta.
- RN-097 (D-18): canal só para atualização de pedido e resolução de problema, nada de propaganda. Mecanismo de envio (manual x automático) NÃO decidido.

## 8. Relatórios

- RN-070: relatórios mostram pedidos, vendas aprovadas, faturamento bruto, descontos, mais vendidos e estoque baixo.
- RN-071: faturamento não é lucro. O MVP não afirma calcular lucro real.

## 9. Mensalidade

- RN-080: a plataforma é cobrada por mensalidade fixa.
- RN-081: forma de cobrança, inadimplência e bloqueio **(a aprovar)**.

## 10. Pontos em aberto

Ver `DECISOES.md` para o registro completo. Resumo do que segue pendente:
- D-11 (status/transições formais do pedido): proposta em `11_ESTADOS_E_CICLO_DO_PEDIDO.md`, pendente de aprovação formal (as etapas foram registradas em D-13, mas a máquina de transições não).
- D-06: a regra de negócio foi decidida (2026-12-08), mas o texto oficial da política para a loja depende de avaliação jurídica antes de publicação.
- D-04: provedor de cálculo de frete/transportadora (a regra por tabela foi decidida em D-14).
- D-18: mecanismo de envio do WhatsApp (manual x automático) NÃO decidido.
- D-15: limite máximo geral da prorrogação de capacidade (além do pedido) continua pendente.
- D-03, D-07, D-08, D-09, D-10, D-12 (store_id em tabelas comerciais): pendentes.
- M-044 (suíte em PostgreSQL real) e revisões humanas pendentes conforme `STATUS_DO_PROJETO.md`.

A política de reserva e expiração do estoque foi decidida em D-05 (2026-12-02) e complementada por D-15 (2026-12-08). As etapas de produção foram registradas em D-13 (2026-12-08).
