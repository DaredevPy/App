# 01. Visão do Produto

> Versão 0.1. Rascunho baseado no Relatório Técnico v1.0. Itens marcados como **(proposta)** precisam de aprovação do Product Owner.

## 1. Resumo

Plataforma web de comércio eletrônico que permite a uma pequena empresa ter sua própria loja virtual, com catálogo de produtos, controle de estoque, carrinho, checkout, pagamentos, entrega e relatórios, administrada por um painel protegido.

## 2. Problema

Pequenos comerciantes precisam vender online, mas enfrentam:

- Custo e complexidade para montar e manter uma loja virtual.
- Dificuldade de controlar estoque por variação (tamanho, cor) sem vender o que não existe.
- Dificuldade de integrar pagamento, frete e cupons de forma confiável.
- Falta de visão simples das vendas.

## 3. Público-alvo

- **Cliente da plataforma:** pequenas empresas e comerciantes que querem uma loja virtual própria.
- **Usuário final da loja:** consumidores que compram os produtos.

## 4. Perfis de usuário

| Perfil | Descrição | Acesso |
|---|---|---|
| Consumidor (visitante) | Navega, monta carrinho e compra sem cadastro obrigatório | Loja pública |
| Administrador (proprietário) | Gerencia produtos, estoque, pedidos, cupons, frete e relatórios | Painel administrativo, com login |

## 5. Proposta de valor

- Loja pronta, acessada por subdomínio da plataforma (ex.: `minhaloja.plataforma.com.br`).
- Estoque controlado por variação, com reserva durante a compra.
- Pagamento via Mercado Pago, com confirmação segura por webhook.
- Três modalidades de entrega: entrega própria, retirada na loja e Correios/transportadoras.
- Cupons e relatórios básicos de vendas.

## 6. Modelo de negócio

- **Modelo inicial:** uma empresa, uma loja virtual.
- **Monetização:** mensalidade fixa.
- **Detalhes da cobrança da mensalidade:** pendentes (ver `DECISOES.md`).

A arquitetura deve permitir associar endereço (subdomínio) a loja, mas o produto inicial atende somente uma empresa. Não é um SaaS multi-tenant completo nesta fase.

## 7. Objetivos do produto

1. Permitir que o lojista venda online com segurança e sem inconsistências de estoque ou de pagamento.
2. Dar ao lojista controle simples de produtos, pedidos e estoque.
3. Oferecer experiência de compra direta, sem cadastro obrigatório.
4. Ser fácil de manter e evoluir.

## 8. Fora do foco desta fase

- Multi-tenant completo (várias empresas com isolamento de dados).
- Cálculo de lucro real.

A lista completa está em `02_ESCOPO_DO_MVP.md`.

## 9. Princípios do produto

Ordem de prioridade nas decisões:

1. Funcionamento
2. Segurança
3. Consistência dos dados
4. Atendimento aos requisitos
5. Manutenibilidade
6. Experiência do usuário
7. Estética

## 10. Critérios de sucesso do MVP **(proposta)**

- Uma compra completa funciona da seleção do produto até a confirmação do pagamento.
- Nenhuma venda acima do estoque disponível, mesmo com compras simultâneas.
- Nenhum pedido marcado como pago sem confirmação validada do provedor.
- Lojista consegue cadastrar produtos com variações e acompanhar pedidos sem ajuda técnica.

## 11. Responsabilidades

- **Product Owner:** decisões de produto.
- **Scrum Master / Assistente técnico:** orientação técnica e acompanhamento.
