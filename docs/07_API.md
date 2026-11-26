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
| POST | `/api/v1/store/cart/validate` | Valida itens, preços e estoque |
| POST | `/api/v1/store/shipping/quote` | Cota frete |
| POST | `/api/v1/store/coupons/validate` | Valida cupom |
| POST | `/api/v1/store/orders` | Cria pedido (exige chave de idempotência) |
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
- Cabeçalho `Idempotency-Key` obrigatório. A mesma chave retorna o mesmo pedido, sem duplicar.
- Resposta traz o pedido pendente e os dados para iniciar o pagamento.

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

## 8. Contratos detalhados

Registrar aqui, a cada missão, o contrato de cada endpoint criado: método, rota, permissão, entrada, saída e erros.

### GET /health (M-002)

- Permissão: pública.
- Entrada: nenhuma.
- Saída 200: `{"status": "ok", "environment": "local"}`.
- Erros: nenhum esperado.
- Também disponível como `GET /api/v1/health`.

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
- `GET /api/v1/admin/categories`: query `include_inactive` (padrão `false`); saída 200 `{"items": [CategoryResponse]}`.
- `GET /api/v1/admin/categories/{id}`: saída 200 `CategoryResponse`; 404 `CATEGORY_NOT_FOUND`.
- `POST /api/v1/admin/categories`: entrada `{"name": "...", "description": null}`; slug gerado no backend pela normalização do nome; saída 201 `CategoryResponse`; 409 `CATEGORY_SLUG_EXISTS`.
- `PATCH /api/v1/admin/categories/{id}`: entrada com ao menos um de `name` e `description`; `description: null` limpa o valor; saída 200 `CategoryResponse`.
- `DELETE /api/v1/admin/categories/{id}`: desativação lógica; saída 200 `CategoryResponse` com `is_active: false`; sem exclusão física.
- `CategoryResponse`: `id`, `name`, `slug`, `description`, `is_active`, `created_at`, `updated_at`.
- Erros: 401 `UNAUTHENTICATED` ou `SESSION_EXPIRED`; 403 `FORBIDDEN` ou `CSRF_INVALID`; 404 `CATEGORY_NOT_FOUND`; 409 `CATEGORY_SLUG_EXISTS`; 422 validação de schema.
- Auditoria: `CATEGORY_CREATED`, `CATEGORY_UPDATED` e `CATEGORY_DEACTIVATED`, sem senha ou token.
