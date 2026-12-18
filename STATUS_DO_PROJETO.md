# Status do Projeto

> Atualizado em: 17/12/2026 (atualização 0.87)
> Fase atual: **8. Homologação**
> Referência do estado real: Git e código. Se este arquivo divergir do repositório, o repositório vence. Corrija este arquivo.

Legenda: `[x]` pronto · `[~]` em andamento ou aguardando revisão · `[ ]` não iniciado

## Resumo

Fase 1 concluída. Fase 2 concluída com autenticação, sessões, proteção administrativa e auditoria. Bloco M-032 a M-041 concluído: busca/paginação, auditoria de leitura, exportações CSV, readiness do banco, correlation ID e documentação operacional. M-042 preparou o pacote de revisão humana. M-043 concluiu a higiene do repositório: arquivo de processo movido para `docs/00_PROCESSO_E_MISSOES.md`, raiz corrigida para `App/` no `AGENTS.md`, `.gitattributes` com `eol=lf` e Argon2id leve apenas nos testes. Verificação em 26/11/2026: 146 testes backend e 9 testes frontend passando; `flutter analyze` sem problemas; `git diff --check` sem erros e sem aviso LF/CRLF. Tempo do pytest caiu de 264,23 s para 197,09 s. Alembic 0010 estava sem divergências na verificação anterior.
 Ainda sem revisão humana. PostgreSQL real foi validado em 2026-12-13 (M-044/M-045, ver `Relatorio_0.77.txt`). O histórico da M-043 permanece no branch `m-043-higiene` com commits `b307100` (T-1), `0bbd408` (T-2), `4272556` (T-3), `5c48a0e` (T-4) e commit final de fechamento; o trabalho atual está no branch `m-044-postgres`.

**Atualização documental (2026-12-08):** as 8 pendências de negócio da Loja Estática foram decididas por Renato e formalizadas nesta missão documental (D-06, D-13, D-14, D-15, D-16, D-17, D-18, D-19). Nenhum código, teste, migration ou SQL foi executado. D-11 continua pendente de aprovação formal (as etapas foram registradas em D-13, mas a máquina de transições não).

**Validação em PostgreSQL real (2026-12-13):** o Product Owner confirmou `TEST_DB_SUITE` e `TEST_DB_MIGRATIONS` como bancos distintos, exclusivos de teste, sem dados reais e sem uso por outro processo, e autorizou as 3 frentes. Resultado real: migrations `0011` aplicadas/revertidas em `TEST_DB_MIGRATIONS` (`upgrade head` → `0011`, `check` sem novas operações, `downgrade -1` → `0010`, `upgrade head` → `0011`); suíte backend com **155 passed** em PostgreSQL real em 169,94 s; concorrência HTTP real com a mesma `Idempotency-Key` criou **1 pedido**, mesmo id, **1 débito de estoque** e token da 2ª resposta válido. Evidência em `Relatorio_0.77.txt`. Nenhum código, teste, migration ou decisão foi alterado; revisão humana pendente.

**Endurecimento da idempotência (2026-12-13):** hash SHA-256 do payload canônico guardado em `orders.idempotency_payload_hash` (migration `0012`); mesma chave com payload diferente retorna 409 `IDEMPOTENCY_KEY_REUSED` sem novo pedido, débito ou rotação de token; pedidos antigos com hash nulo continuam com replay; a chave expira em 7 dias a partir de `orders.created_at`, com limpeza no uso e função de limpeza em lote. Suíte backend com **162 passed** no SQLite padrão; a validação em PostgreSQL real continua sendo a de 155 testes do `Relatorio_0.77.txt`. Evidência em `Relatorio_0.81.txt`.

**Estados do pedido / D-11 (2026-12-15, Missão 4):** `orders.status` (`aguardando_pagamento` por padrão, indexado) + tabela `order_status_history` (de/para, ator, nota, created_at) via migration `0013_order_status` (backfill de pedidos antigos para `aguardando_pagamento` sem histórico inventado). Máquina de estados centralizada no serviço: transições válidas conforme D-11; inválida retorna 409 `INVALID_STATUS_TRANSITION` sem efeito colateral; estado inexistente 422. API admin (`POST /api/v1/admin/orders/{id}/status`, `GET /api/v1/admin/orders/{id}/status-history`) atrás da auth/CSRF existente. Consulta pública expõe `status` e `updated_at` sem dados internos. Cancelamento só antes da produção; sem reembolso/estorno/CDC/agendador/gateway nesta missão. Suíte backend: **174 passed** (SQLite padrão). Evidência em `Relatorio_0.82.txt`.

**Validação PostgreSQL real das migrations 0012/0013 (2026-12-15, Relatório 0.84, interrompida por falha):** preflight OK sem expor segredo (APP_ENV=test; DATABASE_URL=localhost:5433/loja_test_migrations; TEST_DATABASE_URL=localhost:5433/loja_test_suite; bancos distintos; BancoLoja não acessado). Frente 1 OK: `0011 -> 0013 (head) -> check -> downgrade 0011 -> upgrade 0013 (head) -> check`, com inspeção read-only confirmando `orders.idempotency_payload_hash` (VARCHAR(64) NULL), `orders.status` (NOT NULL, default `aguardando_pagamento`, índice `ix_orders_status`) e tabela `order_status_history` (FK orders, índices por order_id/created_at); downgrade removeu status/histórico/payload_hash e manteve idempotency_key. Limitação: backfill observado em 1 pedido preexistente no banco de teste (status `aguardando_pagamento`, 0 históricos). Frente 2 FALHOU (PostgreSQL real, 2 failed/38 passed/1 warning em 46,69 s; suite completa não executada): `test_expired_key_clears_old_order_and_creates_new_purchase` (updated_at aware -03:00 vs naive esperado) e `test_purge_expired_idempotency_keys_clears_only_expired` (limpeza em lote retornou 1, esperado 2). Frente 3 (conferência read-only das ressalvas da Missão 4) NÃO executada por parada obrigatória. Nenhum código/teste/migration alterado.

**Correção de timezone naive/aware e revalidação PostgreSQL (2026-12-17, Relatório 0.85):** preflight OK novamente, sem expor segredo, com a árvore limpa no início e os mesmos destinos de teste (`localhost:5433/loja_test_migrations` e `localhost:5433/loja_test_suite`; bancos distintos; BancoLoja não acessado; `.env` não lido). Auditoria em `backend/app` e `backend/tests`: 2 fixtures e 2 asserções arrancavam/ comparavam tzinfo de forma ambígua, e `backend/app/repositories/order.py` construía fronteiras de filtro por dia com `datetime.combine(...)` naive contra `created_at` timestamptz. Correções: fixtures passaram a manter UTC aware; asserções normalizam com `astimezone(timezone.utc)` sem enfraquecer a fronteira exata de 7 dias + 1 segundo (`cleared == 2`, chave recente preservada); fronteiras de data do repositório passaram a `tzinfo=timezone.utc`. Serviços, sessões, cupons e modelos já estavam UTC aware; nenhuma migration nova. Frente 2 (testes focados, PostgreSQL real, sem paralelismo): **40 passed, 1 warning in 35.03s**, incluindo os 2 testes que falharam no 0.84. Frente 3 (suíte completa, PostgreSQL real): **174 passed, 1 warning in 210.98s (0:03:30)**. Frente 4 (somente leitura): `updated_at` tem `onupdate=func.now()` e a transição altera status com commit, mas não há teste específico que compare o avanço; a consulta pública continua exigindo `X-Order-Token` (recusa: token errado 404, ausente 422); o Flutter espera `customer_name`, `customer_email` e `items[].id`, ausentes na `PublicOrderResponse`, além de não consumir `status`/`updated_at`. Nenhum commit/push/merge; pronto para revisão humana.

**Fechamento das ressalvas do 0.85 (2026-12-17, Relatório 0.86):** preflight OK com topo `2482cb4`, árvore limpa e mesmos destinos de teste; nenhum segredo exposto e `BancoLoja` não acessado. Frente 1: filtro e relatório por dia passaram a usar `America/Sao_Paulo` (`STORE_TIMEZONE` em `backend/app/repositories/order.py`; `_local_day` em `backend/app/services/report.py`), com teste novo provando que pedido às 22h locais (01h UTC do dia seguinte) entra no dia local correto e não no seguinte. Frente 2: Flutter ajustado ao contrato público mínimo (`order.dart` e `order_confirmation_page.dart`), sem `customer_name`/`customer_email`/`items[].id`; `PublicOrderResponse` intacta; `flutter analyze` sem issues e `flutter test` com 18 testes passando. Frente 3: novo teste em `test_order_status.py` prova avanço estrito de `updated_at` em três transições seguidas, com instante inicial no passado para determinismo. Frente 4 em PostgreSQL real: focados **47 passed, 1 warning in 63,48 s**; suíte completa **176 passed, 1 warning in 211,40 s (0:03:31)** (174 + 2 testes novos). Nenhum commit/push/merge; pronto para revisão humana.

**Reserva temporária de estoque D-05 (2026-12-17, Relatório 0.87):** preflight OK sem expor segredo (APP_ENV=test; localhost:5433/loja_test_migrations e localhost:5433/loja_test_suite, distintos; BancoLoja não acessado; `.env` não lido). Migration `0014_stock_reservations` (upgrade/check/downgrade/upgrade/check em `loja_test_migrations`): adiciona `orders.payment_method` (pix/cartao/boleto, default pix), check de não-negativo em `inventory.quantity` e tabela `stock_reservations` (ativa/convertida/liberada/expirada, expires_at UTC, extended_at/payment_started_at, FKs/índices/checks). Checkout Pix/cartão cria reserva 15 min sem debitar físico; boleto sem reserva. Confirmação converte reserva ativa e debita uma vez atomicamente (ou debita sem reserva quando boleto/expirada, com falha sem efeito colateral se sem estoque). Cancelar/expirar libera reserva ativa; convertida não devolve. Expiração preguiçosa no uso; prorrogação única +15 min só com sinal de pagamento iniciado (serviço testável, sem endpoint). Idempotência/replay preservados. Testes novos `test_stock_reservation.py` (11). Validação em PostgreSQL real (`loja_test_suite`): focados **54 passed, 1 warning in 88.71s (0:01:28)**; suíte completa **187 passed, 1 warning in 194.76s (0:03:14)**. Frontend: `flutter analyze` sem issues, `flutter test` 18 passed (contrato compatível). Nenhum commit/push/merge; aguardando revisão humana.

## Fase 1. Fundação

- [~] `AGENTS.md`, `CLAUDE.md`, `README.md`: criados, aguardando revisão; raiz real `App/` corrigida no `AGENTS.md` (M-043), README já correto
- [~] `docs/*.md`: rascunhos revisados pontualmente; `00_PROCESSO_E_MISSOES.md` movido para `docs/` (M-043); D-01, D-02 e D-12 decididas
- [x] Repositório Git e `.gitignore` (M-001)
- [x] `.env.example` (M-001)
- [x] Estrutura `backend/` e `frontend/` (M-001)
- [x] Backend mínimo com `/health` (M-002)
- [x] Frontend mínimo com rotas (M-003)
- [x] SQLAlchemy e primeira migration (M-004)
- [x] Testes iniciais e README com instruções (M-005)
- [x] `Relatorio_0.1.txt` a `Relatorio_0.5.txt`

## Fase 2. Segurança

- [x] Decisão D-01 (autenticação e sessões): cookie seguro
- [x] Modelo de usuário e papéis (M-006)
- [x] Login administrativo com Argon2id (M-007)
- [x] Proteção de rotas administrativas e limite de tentativas (M-008)
- [x] Sessão: logout, /me e expiração (M-009)
- [x] Auditoria e testes de segurança (M-010)

## Fase 3. Catálogo

- [x] Categorias (M-011, migration `0005_categories`)
- [x] Produtos (M-012, migration `0006_products`)
- [x] Variações (M-013, migration `0007_product_variants`)
- [ ] Imagens (depende de D-03)
- [x] Ativação e arquivamento
- [x] Catálogo público com filtros e detalhe (M-014, sem imagens)
- [x] Contratos registrados em `docs/07_API.md`

## Fase 4. Estoque

- [x] Decisão D-05 (reserva e expiração) — implementada em 0.87, aguardando revisão humana
- [x] Saldo por variação e inicialização com movimento (M-015, migration `0008_inventory_tables`)
- [x] Movimentações manuais e débito atômico (M-016, sem reserva)
- [x] Alerta de estoque baixo (M-017)
- [x] Reservas com prazo (15 min, preguiçosa, D-05 / 0.87; sem agendador)
- [x] Expiração segura no uso (D-05 / 0.87; sem agendador)
- [x] Teste de concorrência (última unidade, reserva atômica D-05 / 0.87)

## Fase 5. Loja

- [x] Catálogo público com pesquisa e filtros (M-014)
- [x] Detalhe do produto no backend (M-014) e no Flutter Web (M-019)
- [x] Validação de carrinho no backend (M-018; com reserva/disponibilidade D-05)
- [x] Carrinho no Flutter Web com validação no backend (M-020; backend considera reserva D-05)
- [x] Checkout como visitante (M-024) e no Flutter Web (M-027)
- [ ] Identidade visual definida (`docs/DESIGN.md`)

## Fase 6. Comercial

- [x] Pedidos com snapshot e checkout com débito atômico (M-022/M-024) e estados do pedido/histórico (D-11 / Missão 4)
- [x] Decisão D-11 (status do pedido): formalizada na Missão 4 (2026-12-15) com máquina de estados, histórico, API admin e migration 0013; webhook/pagamento automático continuam pendentes
- [ ] Mercado Pago em ambiente de testes
- [ ] Webhook validado e idempotente
- [x] Cupons com cálculo no backend e aplicação no carrinho (M-021)
- [ ] Frete (depende de D-04)
- [ ] Decisão D-06 (cancelamento e reembolso)

## Fase 7. Administração

- [ ] Dashboard
- [ ] Relatórios
- [ ] Configurações da loja

## Fase 8. Homologação

- [x] Pacote de revisão humana preparado (M-042)
- [x] Higiene do repositório (M-043)
- [x] Validação M-044/M-045 em PostgreSQL real (migrations, suíte backend e concorrência HTTP)
- [x] Endurecimento da idempotência do checkout: hash do payload, 409 `IDEMPOTENCY_KEY_REUSED`, retenção de 7 dias e limpeza em lote (`Relatorio_0.81.txt`)
- [~] Testes completos: backend em PostgreSQL real validado (155 testes); frontend e compra completa pendentes
- [ ] Revisão de segurança
- [ ] Backups e teste de restauração (D-09)
- [ ] Hospedagem (D-07), domínio, subdomínio e HTTPS
- [ ] Monitoramento
- [ ] Compra completa em homologação

## Decisões pendentes que bloqueiam o próximo passo

D-01, D-02, D-05, D-06, D-12 (modelo de chaves/dinheiro), D-13, D-14, D-15, D-16, D-17, D-18 e D-19 estão decididas (D-06 e D-13-D-19 formalizadas em 2026-12-08). Continuam pendentes: D-11 (status/transições formais do pedido, aprovação formal), avaliação jurídica do texto oficial da D-06, mecanismo de envio do WhatsApp (manual x automático, D-18), limite máximo geral da prorrogação de capacidade (D-15, além do pedido), D-03, D-04 (provedor de cálculo/transportadora), D-07, D-08, D-09, D-10 e o subitem de `store_id` nas tabelas comerciais (D-12). A criação do primeiro administrador ainda não tem decisão operacional; os testes criam o usuário diretamente no banco. Lista completa em `docs/DECISOES.md`.
## Próxima missão sugerida

1. Revisão humana do `Relatorio_0.87.txt` (reserva D-05) e, se aprovado, avançar para o próximo item de homologação (e-mail/Outbox após aprovação). Também permanecem para revisão os relatórios `0.86`, `0.85`, a Missão 4 (D-11 / estados do pedido), `0.82`, o pacote M-042/M-043 e os relatórios `0.77` a `0.84`.
2. Miss?o futura para agendar a limpeza em lote das chaves de idempot?ncia expiradas (existe apenas a fun??o test?vel, sem cron/agendador).
3. Defini??es pendentes: avalia??o jur?dica do texto oficial da D-06; mecanismo de envio do WhatsApp (D-18); limite m?ximo geral da prorroga??o de capacidade (D-15).
4. Depois das decisões correspondentes: Mercado Pago em testes + webhook idempotente (respeitando D-11), frete, backups/restauração e compra completa em homologação (reserva D-05 implementada em 0.87, sujeita a revisão).

## Histórico de relatórios

| Relatório | Missão | Data |
|---|---|---|
| Relatorio_0.1.txt | M-001 - Repositório, .gitignore, .env.example e estrutura | 2026-11-24 |
| Relatorio_0.2.txt | M-002 - Backend mínimo com /health e configuração | 2026-11-24 |
| Relatorio_0.3.txt | M-003 - Frontend mínimo com rotas da loja e do painel | 2026-11-24 |
| Relatorio_0.4.txt | M-004 - SQLAlchemy, Alembic e primeira migration | 2026-11-24 |
| Relatorio_0.5.txt | M-005 - Testes iniciais e README | 2026-11-24 |
| Relatorio_0.6.txt | M-006 - Modelo de usuário e papéis | 2026-11-24 |
| Relatorio_0.7.txt | M-007 - Login administrativo com Argon2id e cookie seguro | 2026-11-24 |
| Relatorio_0.8.txt | M-008 - Proteção administrativa, CSRF e limite de tentativas | 2026-11-24 |
| Relatorio_0.9.txt | M-009 - Logout, /me, expiração e limpeza de sessões | 2026-11-24 |
| Relatorio_0.10.txt | M-010 - Auditoria e testes de segurança | 2026-11-24 |
| Relatorio_0.11.txt | M-011 - Categorias | 2026-11-26 |
| Relatorio_0.12.txt | M-012 - Produtos | 2026-11-26 |
| Relatorio_0.13.txt | M-013 - Variações comerciais | 2026-11-26 |
| Relatorio_0.14.txt | M-014 - Catálogo público | 2026-11-26 |
| Relatorio_0.15.txt | M-015 - Saldo de estoque e movimento inicial | 2026-11-26 |
| Relatorio_0.16.txt | M-016 - Movimentações e débito atômico | 2026-11-26 |
| Relatorio_0.17.txt | M-017 - Alerta de estoque baixo | 2026-11-26 |
| Relatorio_0.18.txt | M-018 - Validação de carrinho no backend | 2026-11-26 |
| Relatorio_0.19.txt | M-019 - Catálogo no Flutter Web | 2026-11-26 |
| Relatorio_0.20.txt | M-020 - Carrinho no Flutter Web | 2026-11-26 |
| Relatorio_0.21.txt | M-021 - Cupons e validação no carrinho | 2026-11-26 |
| Relatorio_0.22.txt | M-022 - Pedidos e itens com snapshot | 2026-11-26 |
| Relatorio_0.23.txt | M-023 - Serviço de checkout | 2026-11-26 |
| Relatorio_0.24.txt | M-024 - Checkout público | 2026-11-26 |
| Relatorio_0.25.txt | M-025 - Consulta pública do pedido | 2026-11-26 |
| Relatorio_0.26.txt | M-026 - Consulta administrativa de pedidos | 2026-11-26 |
| Relatorio_0.27.txt | M-027 - Checkout no Flutter | 2026-11-26 |
| Relatorio_0.28.txt | M-028 - Confirmação do pedido no Flutter | 2026-11-26 |
| Relatorio_0.29.txt | M-029 - Relatório de uso de cupons | 2026-11-26 |
| Relatorio_0.30.txt | M-030 - Relatório administrativo de vendas | 2026-11-26 |
| Relatorio_0.31.txt | M-031 - Filtros, paginação e concorrência | 2026-11-26 |
| Relatorio_0.32.txt | M-032 - Busca e paginação de categorias | 2026-11-26 |
| Relatorio_0.33.txt | M-033 - Busca e paginação de produtos | 2026-11-26 |
| Relatorio_0.34.txt | M-034 - Busca e paginação de variações | 2026-11-26 |
| Relatorio_0.35.txt | M-035 - Busca e paginação de cupons | 2026-11-26 |
| Relatorio_0.36.txt | M-036 - Auditoria de leitura administrativa | 2026-11-26 |
| Relatorio_0.37.txt | M-037 - Exportação CSV de vendas | 2026-11-26 |
| Relatorio_0.38.txt | M-038 - Exportação CSV de cupons | 2026-11-26 |
| Relatorio_0.39.txt | M-039 - Health readiness do banco | 2026-11-26 |
| Relatorio_0.40.txt | M-040 - Correlation ID em logs | 2026-11-26 |
| Relatorio_0.41.txt | M-041 - Documentação operacional e verificação final | 2026-11-26 |
| Relatorio_0.42.txt | M-042 - Preparação do pacote de revisão humana | 2026-11-26 |
| Relatorio_0.43.txt | M-043 - Higiene do repositório | 2026-11-26 |
| Relatorio_0.72.txt | M-072 - Proposta de estados e ciclo de vida do pedido (D-11) | 2026-12-02 |
| Relatorio_0.72A.txt | M-072A - Refinamento da proposta de estados e ciclo de vida do pedido | 2026-12-03 |
| Relatorio_0.75.txt | M-045 - Idempotência no checkout | 2026-12-09 |
| Relatorio_0.76.txt | Validação da M-045 em PostgreSQL real (tentativa bloqueada) | 2026-12-10 |
| Relatorio_0.77.txt | Validação da M-045 em PostgreSQL real (3 frentes concluídas) | 2026-12-13 |
| Relatorio_0.78.txt | Frontend envia Idempotency-Key no checkout | 2026-12-13 |
| Relatorio_0.79.txt | Higiene de docs e README (escapes e Idempotency-Key opcional) | 2026-12-13 |
| Relatorio_0.80.txt | Correção de resíduos de documentação antes do merge | 2026-12-13 |
| Relatorio_0.81.txt | Missão 3 - Endurecimento da idempotência do checkout | 2026-12-13 |
| Relatorio_0.82.txt | Missão 4 - Estados do pedido (D-11) | 2026-12-15 |
| Relatorio_0.84.txt | Validação PostgreSQL real - migrations 0012/0013 (interrompida na Frente 2) | 2026-12-15 |
| Relatorio_0.85.txt | Correção de timezone naive/aware + revalidação PostgreSQL real | 2026-12-17 |
| Relatorio_0.86.txt | Fechar ressalvas do 0.85 (dia local, contrato Flutter, updated_at) | 2026-12-17 |
| Relatorio_0.87.txt | M-088/D-05 - Reserva temporaria de estoque (migration 0014) | 2026-12-17 |
| Relatorio_0.88.txt | M-088 cont. - saida manual nao fura reserva + idempotencia por metodo + conversao mista tudo-ou-nada | 2026-12-18 |
