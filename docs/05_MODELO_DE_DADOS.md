# 05. Modelo de Dados

> Versão 0.1. Baseada no Relatório Técnico v1.0. Cardinalidades, índices, restrições, chaves estrangeiras e a estratégia de migrations serão detalhadas na missão específica de modelagem. Campos marcados **(proposta)** são sugestões, não decisões.

## 1. Princípios

- Priorizar integridade referencial, consistência, rastreabilidade e prevenção de duplicidades.
- PostgreSQL como banco único.
- Migrations versionadas.
- Pedido guarda snapshot dos dados comerciais.
- Arquivos de imagem nunca ficam no banco, só metadados.
- Toda alteração de saldo gera movimentação.

## 2. Entidades

| Área | Entidades | Responsabilidade |
|---|---|---|
| Usuários e segurança | `users`, `roles`, `user_sessions` | Identificação, autenticação e autorização administrativa |
| Produtos | `products`, `categories`, `product_images`, `product_variants` | Catálogo, imagens, categorias e variações |
| Estoque | `inventory`, `inventory_movements`, `stock_reservations` | Saldo, movimentações e reservas temporárias |
| Clientes | `customers`, `customer_addresses` | Consumidores e endereços |
| Pedidos | `orders`, `order_items`, `order_status_history` | Pedidos, itens e histórico de status |
| Pagamentos | `payments`, `payment_events` | Cobranças, estados e eventos recebidos |
| Cupons | `coupons`, `coupon_redemptions` | Regras promocionais e uso |
| Entrega | `shipping_methods`, `shipping_quotes`, `shipments` | Modalidades, cotações e acompanhamento |
| Configurações | `store_settings` | Dados comerciais e configurações da loja |

## 3. Relacionamentos conceituais

```
CATEGORIAS
    |
    v
PRODUTOS
    |
    v
VARIAÇÕES -----> ESTOQUE -----> MOVIMENTAÇÕES
    |
    v
ITENS DO PEDIDO
    |
    v
PEDIDOS -------> PAGAMENTOS
    |            ENTREGA
    v
CLIENTES

CUPONS -------> PEDIDOS
```

## 4. Regras de modelagem

### 4.1. Produtos e variações

- Uma categoria tem nome, slug único gerado no backend e pode ser desativada sem apagar histórico.
- Uma variação é a combinação comercializável (ex.: camiseta preta P).
- Cada variação tem identificador próprio e controle individual de estoque.

### 4.2. Pedido e snapshot

- `order_items` guarda descrição, variação e preço unitário no momento da compra.
- Alterar o produto depois não muda o histórico.

### 4.3. Pedido e pagamento

- `orders` e `payments` são tabelas separadas.
- Um pedido pode existir com pagamento pendente, recusado ou em processamento.
- `payment_events` guarda cada notificação recebida, com identificador do evento do provedor para impedir processamento duplicado.
- A proposta de estados, transições, histórico e idempotência está em
  `11_ESTADOS_E_CICLO_DO_PEDIDO.md` (D-11 pendente). Nada desta seção está
  implementado além do que consta na seção 8.

### 4.4. Estoque

- `inventory` guarda o estoque físico por variação.
- `inventory_movements` é o histórico de entradas, saídas, baixas e liberações.
- `stock_reservations` guarda reservas com prazo de validade e ainda não está
  implementada no banco.

#### 4.4.1. Estoque físico, reservado e disponível (D-05)

- **Estoque físico:** quantidade existente da variação, armazenada em
  `inventory.quantity`.
- **Estoque reservado:** soma das quantidades das reservas ativas e não expiradas
  da variação.
- **Estoque disponível:** estoque físico menos estoque reservado. É o valor usado
  para decidir se uma nova compra pode ser reservada.
- A reserva não reduz o estoque físico; reduz o estoque disponível.
- A confirmação confiável do pagamento converte a reserva em baixa definitiva do
  estoque físico.
- A expiração remove a reserva do cálculo de disponível, sem alterar o estoque
  físico; a liberação por cancelamento depende de D-06 (pendente).
- Reserva já convertida não pode ser liberada; confirmação repetida não gera
  baixa duplicada.
- O estoque físico não pode ficar negativo.
- O prazo inicial da reserva é de 15 minutos, configurável; a compatibilidade
  com o fluxo real do provedor de pagamento será validada em missão própria.

### 4.5. Imagens

- `product_images` guarda: identificador do arquivo, produto associado, endereço de acesso, ordem de exibição e indicação de imagem principal.

### 4.6. Dados previstos pelas decisões de 2026-12-08 (documental, sem migration)

Esta seção registra dados novos exigidos pelas decisões D-13 a D-19. É modelo documental; nenhuma migration foi criada nesta missão.

- **Tabela de frete por região (`shipping_region_rules`, nome provisório):** região/identificador, faixas/critério de CEP ou região atendida, valor do frete em centavos (D-12), prazo de transporte (separado do prazo de fabricação), ativo (ligar/desligar), ordenação. Configurável pelo admin sem código/deploy (D-14). Pode incluir regra de frete grátis (limite único) como configuração da loja/card.
- **Snapshot de frete no pedido (`orders` / dados do pedido):** valor do frete cobrado em centavos, prazo de transporte informado, região/regra aplicada e indicador de "frete a consultar" quando aplicável. Pedido fechado guarda o valor do frete dele (D-14/RN-067). Composição do custo registrada internamente (campo/registro interno, sem expor ao cliente).
- **Código público de consulta (`orders.public_order_code` ou tabela dedicada, nome provisório):** código aleatório de 8 caracteres (letras e números), sem sequência; único; válido até 90 dias depois da entrega; associado ao pedido. Não substitui o token de acesso já existente sem decisão de implementação; registra a necessidade documental (D-17).
- **Controle de tentativas da consulta pública:** registro por IP/janela para limitar 5 tentativas erradas por hora por IP e aplicar bloqueio temporário (D-17). Pode ser tabela técnica ou mecanismo equivalente; detalhe de implementação pendente.
- **Consentimento WhatsApp (`whatsapp_consents`, nome provisório):** pedido/cliente/contato, opt-in (sim/não), data/hora do registro, texto aceito, canal/origem (checkout/página de consulta), data/hora do opt-out e origem do opt-out ("SAIR" ou página de consulta). Mantém histórico de consentimento (D-18).
- **Eventos/mensagens WhatsApp (registro documental):** tipo de evento (pagamento confirmado; produção concluída/aguardando aprovação com link das fotos; pedido enviado; pedido entregue; problema), referência ao pedido, data/hora, status de envio/entrega quando houver mecanismo. Mecanismo de envio (manual x automático) NÃO decidido.
- **Aprovação de peça personalizada:** campos/registro para estado de aprovação (aguardando aprovação do cliente), data/hora do envio das fotos, link/referência das fotos, contagem de rodada de ajuste (1 grátis), prazo de resposta (3 dias), data/hora da resposta/aprovação/solicitação de ajuste, e indicação de "loja chamou no WhatsApp" (D-16). Sem aprovação automática.
- **Auditoria de alterações:** `audit_events` já existe; as decisões exigem registrar quem mexeu em pedido e estoque (D-19). Futuras ações de pedido/estoque devem gerar evento de auditoria com ator, data/hora e detalhes, sem dados sensíveis desnecessários.
- **Retenção/anonimização (D-19):** pedidos e notas fiscais guardados por 5 anos (obrigação fiscal), depois anonimizados. Exclusão de dados pessoais sob demanda mantém somente registro fiscal anonimizado. Campos de identificação pessoal devem permitir anonimização sem perder o registro fiscal.

## 5. Campos sugeridos (proposta)

- Todas as tabelas: `id`, `created_at`, `updated_at`.
- `products`: nome, descrição, categoria, status (ativo, inativo, arquivado).
- `product_variants`: produto, atributos (cor, tamanho), identificador comercial, preço, peso e dimensões.
- `orders`: cliente, totais (itens, desconto, frete, total), modalidade de entrega, status, chave de idempotência.
- `order_items`: pedido, variação, descrição e preço no momento, quantidade.
- `payments`: pedido, provedor, identificador externo, valor, status.
- `coupons`: código, tipo, valor, validade, mínimo, limite total, limite por consumidor, ativo.

## 6. Restrições importantes (proposta)

- Quantidade em estoque não negativa.
- Estoque disponível igual ao estoque físico menos as reservas ativas; a reserva
  não pode exceder o estoque físico e o estoque físico não pode ficar negativo.
- Código de cupom único.
- Identificador externo de pagamento único por provedor.
- Identificador de evento do provedor único em `payment_events`.
- Chave de idempotência única em `orders`.
- Chaves estrangeiras em todas as relações.
- Pedido, pagamento e movimentações nunca são apagados fisicamente.

## 7. Decisões

- **D-12 (decidida em 2026-11-24):** valores monetários como inteiros em centavos; chaves primárias como UUID; nunca ponto flutuante.
- **D-02 (decidida em 2026-11-24):** SQLAlchemy 2.x com Alembic para migrations versionadas.
- **D-05 (decidida em 2026-12-02):** reserva temporária no início do checkout, com prazo inicial configurável de 15 minutos; baixa definitiva somente após confirmação confiável do pagamento; liberação idempotente na expiração; o cancelamento segue D-06; estoque disponível = estoque físico - reservas ativas. A implementação depende das próximas missões.
- **D-15 (decidida em 2026-12-08):** complementa D-05. Pix e cartão: 15 min iniciais + 1 prorrogação de 15 min (só se o cliente já iniciou o pagamento); no máximo 1 prorrogação por pedido. Boleto não segura estoque (reserva só após compensação). Limite máximo geral de prorrogação de capacidade (além do pedido) continua pendente.
- **D-06 (decidida em 2026-12-08):** política de cancelamento/reembolso (ver `DECISOES.md` e `03_REGRAS_DE_NEGOCIO.md`). Texto oficial para a loja depende de avaliação jurídica.
- **D-11 (pendente):** estados e transições do pedido e do pagamento; proposta detalhada em `11_ESTADOS_E_CICLO_DO_PEDIDO.md`, sem aprovação do Product Owner. As etapas foram registradas em D-13 (2026-12-08).
- **D-13 (decidida em 2026-12-08):** etapas de produção registradas (ver seção 3 e `DECISOES.md`).
- **D-14 (decidida em 2026-12-08):** frete por tabela de região configurável no admin; snapshot do valor no pedido.
- **D-16 (decidida em 2026-12-08):** aprovação de peça personalizada (pagamento total antes da produção, 1 rodada de ajuste, 3 dias, sem aprovação automática).
- **D-17 (decidida em 2026-12-08):** código público de consulta aleatório (8 chars), validade 90 dias após entrega, rate limit por IP.
- **D-18 (decidida em 2026-12-08):** WhatsApp opt-in/opt-out com registro de consentimento; eventos definidos; mecanismo de envio NÃO decidido.
- **D-19 (decidida em 2026-12-08):** retenção 5 anos (pedidos/NF) com anonimização posterior; exclusão de dados pessoais sob demanda preservando registro fiscal anonimizado; auditoria de pedido/estoque.
- **Exclusão:** lógica (`deleted_at`) ou arquivamento por status — a definir na missão de modelagem.
- **Multi-loja:** a tabela `stores` existe desde a M-004; propagar `store_id` nas tabelas comerciais segue pendente em `DECISOES.md`.

## 8. Tabelas implementadas

- `stores` (M-004, migration `0001_initial_schema`): `id` UUID, `name`, `subdomain` único, `created_at` e `updated_at`. A resolução do subdomínio será feita no backend.
- `categories` (M-011, migration `0005_categories`): `id` UUID, `name`, `slug` único gerado no backend, `description` opcional, `is_active` e timestamps. Desativação é lógica; não há exclusão física.
- `products` (M-012, migration `0006_products`): `id` UUID, `category_id` (FK), `name`, `description` opcional, `status` (`ativo`, `inativo`, `arquivado`) e timestamps. Arquivamento é lógico e validado no backend.
- `product_variants` (M-013, migration `0007_product_variants`): `id` UUID, `product_id` (FK), `sku` único normalizado em maiúsculas, cor, tamanho, `price_cents`, peso e dimensões em milímetros, `is_active` e timestamps. Preço é inteiro em centavos conforme D-12.
- `inventory` (M-015, migration `0008_inventory_tables`): `id` UUID, `variant_id` (FK único), `quantity` não negativa, `low_stock_threshold`, e timestamps. `quantity` representa o estoque físico; existe um registro por variação.
- `inventory_movements` (M-015, migration `0008_inventory_tables`): `id` UUID, `inventory_id` (FK), `movement_type`, `quantity`, `notes` opcional e `created_at`. Toda alteração de saldo gera movimento; a inicialização registra `entrada_inicial`.
- Reservas: `stock_reservations` ainda não existe no banco. Os conceitos de estoque reservado e disponível estão definidos em D-05 e na seção 4.4.1, mas não foram implementados.
- Alerta de estoque baixo (M-017): consulta derivada, sem nova tabela; considera `quantity <= low_stock_threshold` em produtos ativos com variações ativas.
- `coupons` (M-021, migration `0009_coupons`): `id` UUID, `code` único normalizado em maiúsculas, descrição, `discount_type` (`percentual` ou `valor_fixo`), `percent_basis_points` (basis points, inteiro), `discount_cents`, `min_subtotal_cents`, `max_discount_cents`, `usage_limit`, `used_count`, `expires_at`, `is_active` e timestamps. Nenhum percentual é armazenado como ponto flutuante.
- `orders` (M-022, migration `0010_order_tables`): `id` UUID, cliente, subtotal/desconto/total em centavos, `coupon_code` opcional, `access_token_hash` único para consulta do visitante e timestamps. Sem coluna de status: transições dependem de D-11.
- `order_items` (M-022, migration `0010_order_tables`): `id` UUID, `order_id` (FK), `product_id`/`variant_id` (FK), `product_name`, `variant_sku`, cor, tamanho, `unit_price_cents`, `quantity` e `line_total_cents`. Snapshot imutável do momento da compra.
- `roles` (M-006, migration `0002_security_tables`): `id` UUID, `name` único, `description` e timestamps.
- `users` (M-006): `id` UUID, `email` único, `password_hash`, `full_name`, `is_active`, `role_id` (FK), `last_login_at` e timestamps.
- `user_sessions` (M-006): `id` UUID, `user_id` (FK), `token_hash` único, `expires_at`, `last_seen_at`, `revoked_at` e `created_at`.
- `login_attempts` (M-008, migration `0003_login_attempts`): `id` UUID, `email`, `success`, `attempted_at` e `created_at`; usada para limite de tentativas.
- `audit_events` (M-010, migration `0004_audit_events`): `id` UUID, `event_type`, `actor_id` e `actor_email` opcionais, `ip_address`, `user_agent`, `details` JSON e `created_at`; sem senha nem token de sessão.

## 9. Estratégia de testes de banco

- Testes de banco usam PostgreSQL real, não só SQLite.
- Testes de concorrência cobrem disputa pela última unidade e eventos repetidos.
