# 07. API

> Versão 0.1. Rascunho de convenções e mapa de rotas. É **proposta**: os contratos definitivos (campos, códigos de erro) são definidos missão a missão e devem ser registrados aqui. A autenticação depende da decisão D-01.

## 1. Convenções

- REST com JSON.
- Prefixo de versão: `/api/v1`.
- Nomes de recursos no plural e em inglês, consistentes com as tabelas (`products`, `orders`).
- Datas em ISO 8601, em UTC.
- Valores monetários conforme decisão D-12 (nunca ponto flutuante).
- Documentação interativa gerada pelo FastAPI em `/docs`.
- Toda entrada validada por schema.

## 2. Áreas da API

- **Pública (loja):** não exige login. Catálogo, carrinho validado, cotação de frete, cupom, criação de pedido, consulta de pedido.
- **Administrativa:** exige autenticação e permissão. Produtos, estoque, pedidos, cupons, relatórios, configurações.
- **Webhooks:** chamada do Mercado Pago, validada por assinatura.

## 3. Mapa de rotas (proposta)

### Pública

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/v1/store/products` | Lista produtos com filtros e pesquisa |
| GET | `/api/v1/store/products/{id}` | Detalhe com variações e imagens |
| GET | `/api/v1/store/categories` | Lista categorias |
| GET | `/api/v1/ready` | Prontidão do banco |
| POST | `/api/v1/store/cart/validate` | Valida itens, preços e estoque |
| POST | `/api/v1/store/shipping/quote` | Cota frete |
| POST | `/api/v1/store/coupons/validate` | Valida cupom |
| POST | `/api/v1/store/checkout` | Cria pedido (Idempotency-Key opcional) |
| GET | `/api/v1/store/orders/{id}` | Consulta pedido (com token de acesso do pedido) |

### Administrativa

| Método | Rota | Descrição |
|---|---|---|
| POST | `/api/v1/admin/auth/login` | Login |
| POST | `/api/v1/admin/auth/logout` | Logout |
| GET | `/api/v1/admin/auth/me` | Sessão atual |
| CRUD | `/api/v1/admin/products` | Produtos e variações |
| CRUD | `/api/v1/admin/categories` | Categorias |
| POST | `/api/v1/admin/products/{id}/images` | Upload de imagem |
| GET/POST | `/api/v1/admin/inventory` | Saldos e movimentações |
| GET/PATCH | `/api/v1/admin/orders` | Consulta e atualização de pedidos |
| CRUD | `/api/v1/admin/coupons` | Cupons |
| GET/PUT | `/api/v1/admin/settings` | Dados comerciais e frete |
| GET | `/api/v1/admin/reports/*` | Relatórios |

### Webhook

| Método | Rota | Descrição |
|---|---|---|
| POST | `/api/v1/webhooks/mercado-pago` | Recebe notificações de pagamento |

## 4. Criação de pedido

- Cliente envia itens (variação e quantidade), dados do cliente, modalidade de entrega e cupom opcional.
- O cliente **não** envia preço, desconto, frete nem total. Se enviar, o backend ignora.
- Cabeçalho `Idempotency-Key` **opcional**, com valor UUID. A mesma chave com o mesmo conteúdo devolve o mesmo pedido, sem duplicar a venda nem o débito de estoque. A mesma chave com conteúdo diferente retorna 409 `IDEMPOTENCY_KEY_REUSED`, sem criar pedido nem debitar estoque. Chave vazia ou inválida retorna 422 `INVALID_IDEMPOTENCY_KEY`. Sem o cabeçalho, o comportamento é o checkout comum. O frontend envia a chave em cada tentativa de compra.
- Resposta traz o pedido pendente e os dados para iniciar o pagamento.
- A resposta atual não expõe status. A proposta de estados e transições está em
  `11_ESTADOS_E_CICLO_DO_PEDIDO.md` (D-11 pendente) e não foi implementada.

## 5. Formato de erro (proposta)

```json
{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Estoque insuficiente para a variação informada.",
    "details": {}
  }
}
```

Códigos HTTP: 400 (entrada inválida), 401 (não autenticado), 403 (sem permissão), 404 (não encontrado), 409 (conflito, como estoque ou chave de idempotência), 422 (validação), 429 (limite de requisições), 500 (erro interno, sem detalhes sensíveis).

## 6. Autenticação e permissões

- Rotas `/admin` exigem sessão ou token válido e papel adequado, verificados no backend.
- Mecanismo definitivo: ver D-01.

## 7. Paginação e filtros (proposta)

- Listas paginadas com `page` e `page_size`, com teto de tamanho.
- Filtros por query string.

## 7A. Comportamentos documentados pelas decisões de 2026-12-08 (sem implementação)

Esta seção registra comportamentos de API pretendidos. Não há endpoint implementado por esta missão documental.

### Consulta de frete por CEP (D-14)
- Comportamento pretendido (público): informar CEP (e dados necessários do carrinho/endereço) para obter valor/prazo de frete pela tabela de região configurada no admin.
- Regras: usar tabela pré-definida por região; considerar regra de frete grátis configurável; quando CEP fora da tabela, retornar estado "frete a consultar" e o checkout deve ser travado até a loja informar o valor.
- O valor calculado para um pedido fechado deve ser registrado como snapshot no pedido (RN-067). Prazo de transporte separado do prazo de fabricação.

### Consulta pública por código (D-17)
- Comportamento pretendido (público): consultar pedido por código público aleatório de 8 caracteres (letras e números), sem sequência.
- Resposta pública deve mostrar apenas: código, produto, status, última atualização e recados importantes. Sem dados pessoais.
- Validade: até 90 dias depois da entrega.
- Proteção: limite de 5 tentativas erradas por hora por IP; depois bloqueio temporário. Não expor se o código existe além da resposta segura definida.

### Opt-in/opt-out WhatsApp (D-18)
- Comportamento pretendido: registrar opt-in no checkout com data, hora e texto aceito. Permitir saída por resposta "SAIR" ou pela página de consulta.
- Canal somente para atualização de pedido e resolução de problema (nada de propaganda). Eventos: pagamento confirmado; produção concluída e peça aguardando aprovação (com link das fotos); pedido enviado; pedido entregue; problema.
- Mecanismo de envio (manual x automático): NÃO decidido.

## 8. Contratos detalhados

Registrar aqui, a cada missão, o contrato de cada endpoint criado: método, rota, permissão, entrada, saída e erros.

### GET /health (M-002)

- Permissão: pública.
- Entrada: nenhuma.
- Saída 200: `{"status": "ok", "environment": "local"}`.
- Erros: nenhum esperado.
- Também disponível como `GET /api/v1/health`.

### GET /api/v1/ready (M-039)

- Permissão: pública.
- Entrada: nenhuma.
- Saída 200: `{"status": "ok", "database": "ok", "environment": "..."}`.
- Saída 503: `{"status": "error", "database": "unavailable", "environment": "..."}` quando `SELECT 1` falha.
- Erros de banco não são expostos na resposta.

### POST /api/v1/admin/auth/login (M-007)

- Permissão: pública.
- Entrada: `{"email": "admin@exemplo.com", "password": "..."}`.
- Saída 200: `{"user": {"id": "uuid", "email": "...", "full_name": "...", "role": "admin"}}`.
- Efeito: define cookie de sessão HttpOnly, Secure em produção, SameSite=Lax, com validade configurada. O valor bruto do token nunca volta no corpo da resposta; o banco guarda apenas o hash SHA-256 do token.
- Erros: 400 entrada inválida; 401 `INVALID_CREDENTIALS` para e-mail desconhecido, senha errada ou usuário inativo (mensagem única, sem distinção); 422 validação de schema; 429 `TOO_MANY_ATTEMPTS` após o limite de falhas na janela configurada.
- Efeito adicional (M-008): cookie `csrf_token` não HttpOnly para proteção de operações que alteram estado.

### GET /api/v1/admin/ping e POST /api/v1/admin/ping (M-008)

- Permissão: sessão ativa com papel `admin` ou `manager`, verificada no backend.
- Saída 200: `{"pong": true, "role": "admin"}`.
- POST exige cabeçalho `X-CSRF-Token` igual ao cookie `csrf_token` (double-submit).
- Erros: 401 `UNAUTHENTICATED` ou `SESSION_EXPIRED`; 403 `FORBIDDEN` (papel sem permissão) ou `CSRF_INVALID`; 422 validação de schema.

### GET /api/v1/admin/auth/me (M-009)

- Permissão: sessão ativa com papel `admin` ou `manager`.
- Entrada: nenhuma.
- Saída 200: `{"user": {"id": "...", "email": "...", "full_name": "...", "role": "admin"}, "session": {"expires_at": "...", "idle_timeout_minutes": 30}}`.
- Erros: 401 `UNAUTHENTICATED` ou `SESSION_EXPIRED`; 403 `FORBIDDEN`.

### POST /api/v1/admin/auth/logout (M-009)

- Permissão: sessão ativa com papel `admin` ou `manager`.
- Entrada: nenhuma; exige cabeçalho `X-CSRF-Token` igual ao cookie `csrf_token`.
- Saída 200: `{"logged_out": true}`.
- Efeito: revoga a sessão no banco e remove os cookies `admin_session` e `csrf_token`.
- Erros: 401 `UNAUTHENTICATED` ou `SESSION_EXPIRED`; 403 `FORBIDDEN` ou `CSRF_INVALID`.

### Limpeza de sessões (M-009)

- A cada login bem-sucedido, sessões expiradas ou revogadas antes da janela de bloqueio de login são removidas.
- Não há job agendado; a limpeza ocorre durante o login.

### /api/v1/admin/categories (M-011)

- Permissão: sessão ativa com papel `admin` ou `manager`; escrita exige `X-CSRF-Token`.
- `GET /api/v1/admin/categories`: query `include_inactive` (padrão `false`), `search`, `page` (padrão 1) e `page_size` (1 a 100, padrão 20); saída 200 `{"items": [CategoryResponse], "total", "page", "page_size"}` (M-032).
- `GET /api/v1/admin/categories/{id}`: saída 200 `CategoryResponse`; 404 `CATEGORY_NOT_FOUND`.
- `POST /api/v1/admin/categories`: entrada `{"name": "...", "description": null}`; slug gerado no backend pela normalização do nome; saída 201 `CategoryResponse`; 409 `CATEGORY_SLUG_EXISTS`.
- `PATCH /api/v1/admin/categories/{id}`: entrada com ao menos um de `name` e `description`; `description: null` limpa o valor; saída 200 `CategoryResponse`.
- `DELETE /api/v1/admin/categories/{id}`: desativação lógica; saída 200 `CategoryResponse` com `is_active: false`; sem exclusão física.
- `CategoryResponse`: `id`, `name`, `slug`, `description`, `is_active`, `created_at`, `updated_at`.
- Erros: 401 `UNAUTHENTICATED` ou `SESSION_EXPIRED`; 403 `FORBIDDEN` ou `CSRF_INVALID`; 404 `CATEGORY_NOT_FOUND`; 409 `CATEGORY_SLUG_EXISTS`; 422 validação de schema.
- Auditoria: `CATEGORY_CREATED`, `CATEGORY_UPDATED` e `CATEGORY_DEACTIVATED`, sem senha ou token.

### /api/v1/admin/products (M-012)

- Permissão: sessão ativa com papel `admin` ou `manager`; escrita exige `X-CSRF-Token`.
- `GET /api/v1/admin/products`: filtros `category_id`, `status` e `include_archived` (padrão `false`), mais `search`, `page` (padrão 1) e `page_size` (1 a 100, padrão 20); saída 200 `{"items": [ProductResponse], "total", "page", "page_size"}` (M-033).
- `GET /api/v1/admin/products/{id}`: saída 200 `ProductResponse`; 404 `PRODUCT_NOT_FOUND`.
- `POST /api/v1/admin/products`: entrada `name`, `description` opcional e `category_id`; status inicial `ativo`; saída 201 `ProductResponse`; 404 `CATEGORY_NOT_FOUND`.
- `PATCH /api/v1/admin/products/{id}`: ao menos um de `name`, `description`, `category_id` e `status` (`ativo`, `inativo`, `arquivado`); `description: null` limpa o valor; saída 200.
- `DELETE /api/v1/admin/products/{id}`: arquivamento lógico (`status = arquivado`); saída 200 `ProductResponse`.
- `ProductResponse`: `id`, `category_id`, `name`, `description`, `status`, `created_at`, `updated_at`.
- Erros: 401 `UNAUTHENTICATED` ou `SESSION_EXPIRED`; 403 `FORBIDDEN` ou `CSRF_INVALID`; 404 `CATEGORY_NOT_FOUND` ou `PRODUCT_NOT_FOUND`; 422 validação de schema; 500 sem detalhes sensíveis.
- Auditoria: `PRODUCT_CREATED`, `PRODUCT_UPDATED` e `PRODUCT_ARCHIVED`, sem senha ou token.

### Variações administrativas (M-013)

- Permissão: sessão ativa com papel `admin` ou `manager`; escrita exige `X-CSRF-Token`.
- `GET /api/v1/admin/products/{product_id}/variants`: lista variações ativas; `include_inactive=true` inclui inativas; `search` (SKU, cor ou tamanho), `page` (padrão 1) e `page_size` (1 a 100, padrão 20); saída 200 `{"items": [VariantResponse], "total", "page", "page_size"}` (M-034).
- `POST /api/v1/admin/products/{product_id}/variants`: entrada `sku`, `price_cents` (inteiro >= 0), `color`, `size`, `weight_grams`, `width_mm`, `height_mm` e `depth_mm`; SKU é normalizado em maiúsculas; saída 201; 409 `SKU_EXISTS`.
- `GET /api/v1/admin/variants/{id}`: saída 200; 404 `VARIANT_NOT_FOUND`.
- `PATCH /api/v1/admin/variants/{id}`: ao menos um campo editável; saída 200; 422 para campo inválido.
- `DELETE /api/v1/admin/variants/{id}`: desativação lógica; saída 200 com `is_active: false`.
- `VariantResponse`: `id`, `product_id`, `sku`, `color`, `size`, `price_cents`, `weight_grams`, `width_mm`, `height_mm`, `depth_mm`, `is_active`, `created_at`, `updated_at`.
- Erros: 401, 403 `FORBIDDEN` ou `CSRF_INVALID`, 404 `PRODUCT_NOT_FOUND` ou `VARIANT_NOT_FOUND`, 409 `SKU_EXISTS`, 422 validação de schema.
- Auditoria: `VARIANT_CREATED`, `VARIANT_UPDATED` e `VARIANT_DEACTIVATED`, sem segredo.

### Catálogo público (M-014)

- Permissão: pública; nenhuma sessão exigida.
- `GET /api/v1/store/categories`: saída 200 `{"items": [PublicCategoryResponse]}`; apenas categorias ativas.
- `GET /api/v1/store/products`: filtros `category_id`, `search` (até 100 caracteres), `page` (padrão 1) e `page_size` (padrão 12, máximo 50); saída 200 `{"items": [PublicProductResponse], "total": N, "page": N, "page_size": N}`.
- `GET /api/v1/store/products/{id}`: saída 200 `PublicProductResponse`; 404 `PRODUCT_NOT_FOUND` para produto inexistente/inativo/arquivado; 404 `PRODUCT_UNAVAILABLE` sem variação ativa.
- `PublicProductResponse`: `id`, `category_id`, `name`, `description` e `variants` (`id`, `sku`, `color`, `size`, `price_cents`).
- Regra: listagem mostra somente produtos ativos com pelo menos uma variação ativa. Preços vêm do banco, nunca do navegador.
- Imagens ainda não são retornadas (dependem de D-03).

### Estoque administrativo (M-015)

- Permissão: `admin`; CSRF exigido em `POST`.
- `GET /api/v1/admin/inventory`: saída 200 `{"items": [InventoryResponse]}`.
- `POST /api/v1/admin/inventory`: corpo `{variant_id, quantity >= 0, low_stock_threshold >= 0}`; saída 201 `InventoryResponse`; 404 `VARIANT_NOT_FOUND`; 409 `INVENTORY_EXISTS` se a variação já tiver saldo; 422 para quantidade negativa.
- `GET /api/v1/admin/inventory/{id}/movements`: saída 200 `{"items": [MovementResponse]}` com o histórico do saldo; inclui `entrada_inicial` quando criado.
- Toda inicialização gera `inventory_movements` e auditoria `INVENTORY_INITIALIZED` sem segredo.

### Movimentações administrativas (M-016)

- `POST /api/v1/admin/inventory/{id}/movements`: corpo `{movement_type: "entrada" | "saida" | "perda", quantity > 0, notes opcional}`; saída 200 `InventoryResponse`.
- `entrada` aumenta o saldo; `saida` e `perda` reduzem; saldo negativo é rejeitado com 409 `INSUFFICIENT_STOCK`.
- Toda movimentação manual gera `inventory_movements` e auditoria `INVENTORY_MOVEMENT_RECORDED`.
- `InventoryService.debit(variant_id, quantity)` é a baixa atômica usada pelo backend: atualização condicional `quantity >= quantidade`, 409 `INSUFFICIENT_STOCK` se a última unidade já foi consumida, e movimento `saida` com auditoria `INVENTORY_DEBITED`.
- Reservas e expiração estão definidas em D-05, mas ainda não foram implementadas.

### Alerta de estoque baixo (M-017)

- `GET /api/v1/admin/inventory/alerts/low-stock`: saída 200 `{"items": [LowStockItemResponse], "total": N}`.
- Critério: `quantity <= low_stock_threshold`, restrito a produtos com status `ativo` e variações `is_active=true`.
- Cada item traz `inventory_id`, `variant_id`, `sku`, `product_name`, `quantity` e `low_stock_threshold`.
- A rota exige sessão administrativa; nenhuma decisão pendente foi aplicada.

### Carrinho público (M-018)

- `POST /api/v1/store/cart/validate`: corpo `{"items": [{"variant_id": UUID, "quantity": 1..99}]}` com 1 a 50 itens; sem sessão e sem CSRF.
- Quantidades repetidas para a mesma variação são somadas antes da validação.
- Preço unitário, SKU, nome do produto e disponibilidade são buscados no banco; campos de preço enviados pelo navegador são ignorados.
- Saída 200 com `items` (`variant_id`, `sku`, `product_name`, `unit_price_cents`, `quantity`, `line_total_cents`) e `subtotal_cents`.
- Saída 409 `CART_UNAVAILABLE` com `details.items[].code` em `VARIANT_NOT_FOUND`, `VARIANT_UNAVAILABLE` ou `INSUFFICIENT_STOCK`.
- A rota não reserva nem debita estoque; a reserva definida em D-05 ainda não foi implementada.
- M-021 acrescenta `coupon_code` opcional ao corpo e `discount_cents`, `total_cents` e `coupon_code` à resposta. Código é normalizado em maiúsculas; desconto é calculado no backend.

### Cupons administrativos (M-021)

- Permissão: `admin`; CSRF exigido em `POST` e `PATCH`.
- `GET /api/v1/admin/coupons`: lista `CouponResponse`; `search` (código ou descrição), `page` (padrão 1) e `page_size` (1 a 100, padrão 20); saída 200 `{"items": [CouponResponse], "total", "page", "page_size"}` (M-035).
- `POST /api/v1/admin/coupons`: cria cupom com `code`, `discount_type`, `percent_basis_points` ou `discount_cents`, limites opcionais e validade; 409 `COUPON_EXISTS` para código repetido; 422 `INVALID_COUPON` para configuração inválida.
- `PATCH /api/v1/admin/coupons/{id}`: atualiza descrição, `is_active`, `usage_limit`, `expires_at` e `max_discount_cents`; desativação é lógica.
- Regras de aplicação: cupom ativo, não expirado, com usos disponíveis e `subtotal >= min_subtotal_cents`; erros `COUPON_NOT_FOUND`, `COUPON_INACTIVE`, `COUPON_EXPIRED`, `COUPON_EXHAUSTED` e `COUPON_MIN_SUBTOTAL`.
- `GET /api/v1/admin/coupons/usage` (M-029): requer sessão administrativa; agrupa pedidos por `coupon_code` e retorna `used_count`, `orders_count`, `total_discount_cents` por cupom e totais gerais. Pedidos sem cupom são ignorados.
- `GET /api/v1/admin/coupons/usage.csv` (M-038): exporta `codigo,usos,pedidos,desconto_centavos` com os mesmos filtros; resposta `text/csv` e `Content-Disposition: attachment; filename="cupons.csv"`.

### Relatório de vendas (M-030)

- `GET /api/v1/admin/reports/sales`: requer sessão administrativa.
- `GET /api/v1/admin/reports/sales.csv` (M-037): exporta `data,pedidos,faturamento_centavos` por dia com os mesmos filtros; resposta `text/csv` e `Content-Disposition: attachment; filename="vendas.csv"`.
- Retorna total de pedidos, faturamento bruto somado de `orders.total_cents`, desconto total, itens vendidos, ticket médio inteiro e agrupamento por dia.
- O relatório não calcula lucro: não há custo de mercadoria, taxas, frete ou despesas.
- Percentual usa `basis_points` inteiros (1500 = 15%) com arredondamento para centavos e teto opcional; valor fixo nunca excede o subtotal.

### Checkout público (M-024)

- `POST /api/v1/store/checkout`: corpo `{customer_name, customer_email, items, coupon_code?}`; sem sessão e sem CSRF.
- Saída 201 com `order` (snapshot e totais) e `access_token` de consulta do visitante.
- Valores são recalculados no backend; estoque é debitado na mesma transação; cupom é contabilizado.
- Erros: 422 `INVALID_EMAIL`, 409 `CART_UNAVAILABLE`, 409 `IDEMPOTENCY_KEY_REUSED`, 404 `COUPON_NOT_FOUND`.
- Nenhum status de pedido é definido nesta missão (D-11 pendente).

### Idempotência do checkout (M-045 e endurecimento posterior)

- Cabeçalho `Idempotency-Key` opcional, com valor UUID.
- O backend guarda um hash SHA-256 do payload canônico: nome sem espaços nas pontas, e-mail sem espaços e em minúsculas, cupom sem espaços e em maiúsculas (ou nulo) e itens ordenados por variação.
- A mesma chave com o mesmo hash devolve o mesmo pedido, sem duplicar a venda nem o débito de estoque.
- A mesma chave com hash diferente retorna 409 `IDEMPOTENCY_KEY_REUSED`, sem novo pedido, sem débito e sem rotacionar o token do pedido original.
- Pedidos criados antes do hash (hash nulo) continuam aceitando replay da mesma chave, por compatibilidade.
- A chave vale por 7 dias a partir de `orders.created_at`. Depois disso, o próximo checkout com a mesma chave limpa a chave e o hash do pedido antigo e segue como compra nova; o pedido antigo não é alterado em outros campos nem apagado.
- Chave vazia ou inválida retorna 422 `INVALID_IDEMPOTENCY_KEY`.
- Sem o cabeçalho, o comportamento é o checkout comum.
- O frontend envia a chave em cada tentativa de compra.

### Consulta pública do pedido (M-025 / Missão 4)

- GET /api/v1/store/orders/{id} com cabe?alho obrigatório X-Order-Token; saída 200 PublicOrderResponse.
- A resposta pública expõe: id, status, subtotal_cents, discount_cents, 	otal_cents, coupon_code, created_at, updated_at e items (snapshot: nome/SKU/cor/tamanho/pre?o/quantidade/total da linha).
- A resposta pública **não** expõe customer_name, customer_email, token/hash, nota interna, ator nem hist?rico completo.
- Token ? comparado como hash com hmac.compare_digest; nunca ? aceito pela URL.
- Token inválido ou pedido inexistente retorna 404 ORDER_NOT_FOUND; cabeçalho ausente retorna 422.
### Pedidos administrativos (M-026 / Miss?o 4)

- GET /api/v1/admin/orders: requer sess?o administrativa; lista pedidos mais recentes primeiro com items, 	otal, page e page_size. Cada item inclui status e updated_at.
- GET /api/v1/admin/orders/{id}: requer sess?o administrativa; retorna OrderResponse (inclui status e updated_at).
- POST /api/v1/admin/orders/{id}/status: requer sess?o administrativa e CSRF (X-CSRF-Token). Corpo {"status": "<estado>", "note": "opcional"}. Valida a transi??o na m?quina de estados (D-11), grava hist?rico e atualiza o pedido na mesma transa??o. Retorna 200 com OrderResponse atualizado.
- GET /api/v1/admin/orders/{id}/status-history: requer sess?o administrativa; retorna {"items": [...]} em ordem cronol?gica. Cada item exp?e rom_status, 	o_status, ctor_type, ctor_email, 
ote e created_at (sem expor ctor_id).
- Hash do token de visitante nunca ? exposto nas respostas.

#### Estados do pedido (D-11, Miss?o 4)

Valores persistidos em snake_case:

- guardando_pagamento (estado inicial de todo pedido novo)
- pagamento_confirmado
- guardando_inicio_producao
- em_producao
- guardando_aprovacao_cliente (quando aplic?vel)
- producao_concluida
- preparando_envio
- enviado
- entregue (terminal)
- cancelado (terminal)
- expirado (terminal)

Transi??es v?lidas:

- guardando_pagamento -> pagamento_confirmado, cancelado, expirado
- pagamento_confirmado -> guardando_inicio_producao, preparando_envio (pronta entrega pula produ??o), cancelado
- guardando_inicio_producao -> em_producao, cancelado
- em_producao -> guardando_aprovacao_cliente, producao_concluida
- guardando_aprovacao_cliente -> em_producao (rodada de ajuste), producao_concluida
- producao_concluida -> preparando_envio
- preparando_envio -> enviado
- enviado -> entregue
- entregue, cancelado, expirado -> nenhuma (terminais)

Regras:

- Transi??o inv?lida retorna 409 INVALID_STATUS_TRANSITION, com mensagem clara em portugu?s informando estado de origem e destino tentado; nenhum estado/hist?rico ? gravado.
- Estado inexistente no payload retorna 422 INVALID_ORDER_STATUS.
- expirado s? sai de guardando_pagamento e, nesta miss?o, s? por a??o manual do admin (sem agendador/expira??o autom?tica).
- Cancelamento nesta miss?o s? existe antes da produ??o (conforme transi??es acima). N?o h? reembolso, estorno de estoque nem l?gica de CDC; mudar para cancelado n?o devolve estoque nem dinheiro (miss?o futura, depende de D-06).
- Toda transi??o grava hist?rico na mesma transa??o: pedido, estado anterior, estado novo, ator admin autenticado (id/e-mail no padr?o de auditoria), nota opcional e data/hora.
- Cria??o do pedido grava a primeira linha de hist?rico (rom_status = null, 	o_status = aguardando_pagamento, ctor_type = system).
- Replay de idempot?ncia n?o cria nova linha de hist?rico nem muda estado.
- Pedidos antigos (anteriores ? migration 0013) recebem guardando_pagamento no backfill, sem linha de hist?rico inventada.

### Filtros e paginação (M-031)

- `GET /api/v1/admin/orders` aceita `page` (padrão 1), `page_size` (1 a 100, padrão 20), `customer_email`, `start_date` e `end_date`.
- `GET /api/v1/admin/reports/sales` e `GET /api/v1/admin/coupons/usage` aceitam `start_date` e `end_date`.
- Intervalo invertido retorna 422 `INVALID_DATE_RANGE`.
- Paginação devolve `total`, `page` e `page_size` no corpo; nenhum filtro depende de status de pedido.
