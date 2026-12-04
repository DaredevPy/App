# 02. Escopo do MVP

> Versão 0.1. Rascunho baseado no Relatório Técnico v1.0. A seção "Fora do escopo" é **proposta** e precisa de aprovação do Product Owner. Nada fora deste escopo é implementado sem autorização.

## 1. Dentro do escopo

### 1.1. Loja virtual (consumidor)

- RF-L01: página inicial, catálogo, pesquisa e filtro por categoria.
- RF-L02: detalhe do produto com galeria de fotografias.
- RF-L03: seleção de tamanho e cor (variação).
- RF-L04: carrinho com inclusão, remoção e alteração de quantidade.
- RF-L05: aplicação de cupom.
- RF-L06: dados de entrega e checkout.
- RF-L07: compra como visitante, sem cadastro obrigatório.
- RF-L08: consulta e acompanhamento das informações do pedido.

### 1.2. Painel administrativo

- RF-A01: login administrativo.
- RF-A02: dashboard com indicadores principais.
- RF-A03: cadastro, edição, ativação e arquivamento de produtos.
- RF-A04: gerenciamento de categorias, fotografias e variações.
- RF-A05: controle de estoque e consulta de movimentações.
- RF-A06: consulta e atualização de pedidos.
- RF-A07: configuração de cupons, frete e dados comerciais.
- RF-A08: relatórios de vendas e estoque.

### 1.3. Estoque

- RF-E01: estoque por variação comercializável.
- RF-E02: quantidade inicial, entrada de mercadorias e saída manual autorizada.
- RF-E03: reserva durante a compra, com prazo e expiração (D-05).
- RF-E04: baixa após confirmação do pagamento (D-05).
- RF-E05: liberação de reserva em pedido expirado (D-05) ou cancelado
  (D-06, pendente).
- RF-E06: histórico de movimentações e alerta de estoque baixo.

### 1.4. Pedidos e pagamentos

- RF-P01: criação de pedido com recálculo de valores no backend.
- RF-P02: pedido e pagamento como entidades separadas.
- RF-P03: pagamento via Mercado Pago, iniciado pelo backend.
- RF-P04: confirmação por webhook validado ou consulta confiável ao provedor.
- RF-P05: tratamento de pagamento aprovado, recusado, pendente e cancelado.
- RF-P06: histórico de status do pedido.

Estados e transições: proposta em `11_ESTADOS_E_CICLO_DO_PEDIDO.md` (D-11
pendente de aprovação).

### 1.5. Cupons

- RF-C01: desconto percentual ou em valor fixo.
- RF-C02: validade e ativação/desativação.
- RF-C03: valor mínimo de compra.
- RF-C04: limite total de usos e limite por consumidor.
- RF-C05: validação e cálculo do desconto no backend.

### 1.6. Entrega

- RF-F01: entrega própria, com critério de cobrança configurável.
- RF-F02: retirada na loja, sem frete.
- RF-F03: cálculo de frete por Correios/transportadoras (CEP, peso, dimensões).

### 1.7. Relatórios

- RF-R01: quantidade de pedidos.
- RF-R02: vendas aprovadas.
- RF-R03: faturamento bruto por período.
- RF-R04: descontos concedidos.
- RF-R05: produtos mais vendidos.
- RF-R06: produtos com estoque baixo.

### 1.8. Acesso por subdomínio

- RF-S01: loja acessada por subdomínio da plataforma.
- RF-S02: resolução do subdomínio para a loja feita no backend.

## 2. Fora do escopo do MVP **(proposta)**

- Multi-tenant completo (várias empresas com isolamento de dados e painel de gestão da plataforma).
- Cálculo de lucro real (exigiria custo de mercadoria, taxas, frete e despesas).
- Contas de consumidor com login obrigatório.
- Aplicativo mobile nativo.
- Outros gateways de pagamento além do Mercado Pago.
- Marketplace com vários vendedores.
- Domínio próprio do lojista (só subdomínio da plataforma).
- Emissão de nota fiscal.
- Integração com ERP.

## 3. Pendências que afetam o escopo

Ver `DECISOES.md`:

- Política de cancelamento e reembolso.
- Provedor de frete.
- Provedor de e-mail e quais notificações entram no MVP.
- Cobrança da mensalidade (se entra no MVP ou é manual).

A política de reserva e expiração do estoque foi decidida em D-05
(2026-12-02); a compatibilidade do prazo com o fluxo real do provedor de
pagamento será validada em missão própria.

## 4. Critérios de aceitação do MVP **(proposta)**

1. Compra completa funciona da seleção do produto à confirmação do pagamento em ambiente de testes.
2. Duas compras simultâneas da última unidade resultam em uma venda e uma recusa.
3. Webhook repetido não duplica pedido, pagamento nem baixa de estoque.
4. Preço, desconto e frete são sempre recalculados no backend.
5. Operações administrativas são negadas no backend para quem não tem permissão.
6. Testes automatizados passam, incluindo concorrência com PostgreSQL real.
