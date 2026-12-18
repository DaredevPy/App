# 08. Testes

> Versão 0.1. Baseada no Relatório Técnico v1.0. Testes automatizados são criados desde a fundação, junto com o código.

## 1. Ferramentas

- Backend: **Pytest**.
- Frontend: **Flutter Test**.
- Banco: **PostgreSQL real** nos testes de banco. SQLite sozinho não basta, porque concorrência, restrições e travas se comportam diferente.

## 2. Estrutura

```
backend/tests/
  unit/          # regras isoladas, sem banco
  integration/   # com PostgreSQL e integrações
  api/           # endpoints e fluxo completo
frontend/test/   # widgets, estado e telas
```

## 3. Testes unitários

- Cálculo de preços e descontos.
- Aplicação e validação de cupons.
- Cálculo de frete.
- Validação de estoque.
- Transições de status do pedido.

## 4. Testes de integração

- Backend com PostgreSQL (repositories, constraints, migrations).
- Backend com Mercado Pago (ambiente de testes ou simulador).
- Backend com armazenamento de imagens.
- Backend com serviço de frete.

Integrações externas devem ter dublê (mock ou fake) nos testes rotineiros e um conjunto separado, executado de forma controlada, contra o ambiente de testes real do provedor.

## 5. Testes de API e fluxo completo

- Autenticação e autorização (acesso negado a quem não tem permissão).
- Cadastro e edição de produtos.
- Pedidos, pagamentos e estoque.
- Compra completa: da seleção do produto à confirmação do pagamento.

## 6. Testes de concorrência

Obrigatórios, com PostgreSQL real:

- Compras simultâneas pela última unidade: uma vence, as outras são recusadas.
- Notificações repetidas de webhook: efeito aplicado uma só vez.
- Requisições duplicadas de criação de pedido (mesma chave de idempotência): um só pedido.
- Expiração de reserva competindo com pagamento.

## 7. Testes de segurança

- Endpoint admin sem login: 401. Com login sem permissão: 403.
- Webhook com assinatura inválida: rejeitado e sem efeito.
- Cliente enviando preço ou desconto adulterado: ignorado.
- Logs não contêm senha, token ou dado de pagamento.

## 8. Frontend

- Widgets principais: card de produto, carrinho, formulário de checkout.
- Estados de tela: carregando, vazio, erro, sucesso.
- Rotas protegidas do painel redirecionam sem login.
- Lembrando: a proteção real está no backend.

## 9. Critérios de aceitação por missão

- Testes novos cobrem o comportamento pedido.
- Suíte existente continua passando.
- Casos de erro e limites cobertos, não só o caminho feliz.
- Missões que mexem em estoque, pedido ou pagamento incluem teste de concorrência ou idempotência.

## 10. Execução

```bash
# Backend
cd backend
python -m pytest -q

# Frontend
cd frontend
flutter test
flutter analyze
```

O backend usa SQLite em `test_backend.db` para verificação local rápida. Para executar a suíte contra PostgreSQL real, defina `TEST_DATABASE_URL` com a URL de um banco exclusivo de teste; a variável `DATABASE_URL` do processo de teste é substituída por ela antes da importação da aplicação. A migração pode ser validada separadamente com `alembic upgrade head` / `alembic current` / `alembic check` / `alembic downgrade base`, com `SECRET_KEY` e `DATABASE_URL` definidos no ambiente.

Verificação final do bloco M-032 a M-041: 145 testes backend passando, 9 testes frontend passando, `flutter analyze` sem problemas e Alembic na revisão `0010 (head)` sem novas operações de upgrade.

Verificação em 2026-12-13 (M-044/M-045), em PostgreSQL real e sem xdist: suíte backend com **155 passed** em 169,94 s usando `TEST_DATABASE_URL` (`TEST_DB_SUITE`); migrations validadas em banco separado com `DATABASE_URL` (`TEST_DB_MIGRATIONS`): `upgrade head` → `0011`, `check` sem novas operações, `downgrade -1` → `0010` e `upgrade head` → `0011`; concorrência HTTP real com a mesma `Idempotency-Key` criou 1 pedido, mesmo id, 1 débito de estoque e token da 2ª resposta válido. Evidência em `Relatorio_0.77.txt`.

Integração contínua (CI) executando a suíte a cada alteração **(a definir)**.

Validação 2026-12-15 (Relatorio_0.84.txt, branch m-044-postgres, commit 7f1eb49, PostgreSQL real, sem xdist):
- Preflight OK sem expor segredo: APP_ENV=test; DATABASE_URL -> localhost:5433/loja_test_migrations; TEST_DATABASE_URL -> localhost:5433/loja_test_suite (bancos distintos, nenhum BancoLoja). backend/.env não lido.
- Frente 1 (loja_test_migrations, Alembic): current=0011 -> upgrade head -> 0013 (head) -> check "No new upgrade operations detected" -> downgrade 0011 (removeu orders.status, order_status_history, orders.idempotency_payload_hash; manteve idempotency_key) -> upgrade head -> 0013 (head) -> check OK. Inspeção read-only confirmou schema 0013 (status NOT NULL default aguardando_pagamento + ix_orders_status; idempotency_payload_hash VARCHAR(64) NULL; order_status_history com FK para orders e índices por order_id/created_at). Limitação: backfill observado em 1 pedido preexistente no banco de teste (status aguardando_pagamento, 0 históricos); não prova conjunto maior de pedidos antigos.
- Frente 2 (loja_test_suite, TEST_DATABASE_URL): testes focados (8 arquivos, 40 testes) = 2 failed, 38 passed, 1 warning in 46.69s; suite completa NÃO executada (parada obrigatória por falha). Falhas: (1) tests/api/test_checkout_idempotency.py::test_expired_key_clears_old_order_and_creates_new_purchase - updated_at retornou datetime aware (-03:00) vs naive esperado; (2) tests/integration/test_idempotency_retention.py::test_purge_expired_idempotency_keys_clears_only_expired - limpeza em lote retornou 1, esperado 2.
- Frente 3 (conferência read-only das ressalvas da Missão 4): NÃO executada por causa da falha na Frente 2.
- Nenhum código/teste/migration/frontend alterado; nenhum commit/push/merge; BancoLoja não acessado.

Validação 2026-12-17 (Relatorio_0.85.txt, branch m-044-postgres, PostgreSQL real, sem xdist):
- Preflight OK com árvore limpa, sem expor segredo: APP_ENV=test; DATABASE_URL -> localhost:5433/loja_test_migrations; TEST_DATABASE_URL -> localhost:5433/loja_test_suite (bancos distintos, nenhum BancoLoja). backend/.env não lido.
- Auditoria naive/aware: 2 fixtures e 2 asserções em `tests/api/test_checkout_idempotency.py` e `tests/integration/test_idempotency_retention.py` corrigidas para UTC aware, com `astimezone(timezone.utc)` nas comparações; fronteiras de filtro por dia em `backend/app/repositories/order.py` passaram a `datetime.combine(..., tzinfo=timezone.utc)`. Serviços e modelos já estavam UTC aware; nenhuma migration nova.
- Frente 2 (loja_test_suite, TEST_DATABASE_URL): testes focados (8 arquivos, 40 testes) = **40 passed, 1 warning in 35.03s**, incluindo os 2 que falharam no 0.84.
- Frente 3 (loja_test_suite, TEST_DATABASE_URL): suíte completa = **174 passed, 1 warning in 210.98s (0:03:30)**.
- Frente 4 (somente leitura): `updated_at` tem `onupdate=func.now()` e transições com commit, mas sem teste específico de avanço; consulta pública exige `X-Order-Token` (404 token errado, 422 ausente); Flutter espera `customer_name`, `customer_email` e `items[].id`, ausentes na `PublicOrderResponse`, e não consome `status`/`updated_at`.
- Nenhum commit/push/merge; BancoLoja não acessado; nenhum segredo exposto; pronto para revisão humana.

Validação 2026-12-17 (Relatorio_0.86.txt, branch m-044-postgres, topo 2482cb4, PostgreSQL real, sem xdist):
- Preflight OK com árvore limpa, sem expor segredo: APP_ENV=test; DATABASE_URL -> localhost:5433/loja_test_migrations; TEST_DATABASE_URL -> localhost:5433/loja_test_suite (bancos distintos, nenhum BancoLoja). backend/.env não lido.
- Dia local: `backend/app/repositories/order.py` e `backend/app/services/report.py` passaram a filtrar/agrupar em America/Sao_Paulo, convertendo meia-noite local para instante UTC; novo teste em `test_admin_orders.py` prova que pedido às 22h locais (01h UTC do dia seguinte) entra no dia local 26 e não no 27.
- Contrato Flutter: `order.dart`, `order_confirmation_page.dart` e fixtures de teste ajustadas à `PublicOrderResponse` mínima; API pública intacta. `flutter analyze`: No issues found; `flutter test`: 18 testes passando ("All tests passed!").
- `updated_at`: novo teste em `test_order_status.py` prova avanço estrito em três transições seguidas, com instante inicial no passado para determinismo.
- Frente 4 (loja_test_suite, TEST_DATABASE_URL): testes focados (9 arquivos, incluindo `test_admin_sales_report.py`) = **47 passed, 1 warning in 63.48s (0:01:03)**; suíte completa = **176 passed, 1 warning in 211.40s (0:03:31)** (174 + 2 testes novos).
- Nenhum commit/push/merge; BancoLoja não acessado; nenhum segredo exposto; pronto para revisão humana.

## 11. Dados de teste

- Fábricas ou fixtures para produtos, variações, cupons e pedidos.
- Banco de teste isolado, recriado ou limpo entre execuções.
- Nunca usar dados reais de clientes.


Validação 2026-12-17 (Relatorio_0.87.txt, branch m-044-postgres, topo 8324302, PostgreSQL real, sem xdist):
- Preflight OK sem expor segredo: APP_ENV=test; DATABASE_URL -> localhost:5433/loja_test_migrations; TEST_DATABASE_URL -> localhost:5433/loja_test_suite (bancos distintos, nenhum BancoLoja). backend/.env não lido.
- D-05 (reserva temporária de estoque): migration 0014_stock_reservations em loja_test_migrations (upgrade head / alembic check / downgrade 0013 / upgrade head / alembic check). Adiciona orders.payment_method (pix|cartao|boleto, default pix), check ck_inventory_quantity_non_negative e tabela stock_reservations (status ativa/convertida/liberada/expirada, expires_at/extended_at/payment_started_at UTC, FKs orders/order_items CASCADE e product_variants RESTRICT, índices order_id/variant_id+status/expires_at/order_item_id). Inspeção read-only confirmou schema.
- Semântica: Pix/cartão reserva 15 min sem debitar físico no checkout; boleto sem reserva/debito. Confirmação converte reserva ativa e debita uma vez na mesma transação; sem reserva ativa (boleto/expirada) debita do disponível com UPDATE condicional atômico (falha sem efeito colateral). Cancelar/expirar libera reserva ativa; convertida não devolve. Expiração preguiçosa no uso. Prorrogação única +15 min apenas com sinal de pagamento iniciado (serviço testável, sem endpoint público). Idempotência preservada (replay/conflict).
- Testes novos (backend/tests/integration/test_stock_reservation.py, 11): reserva Pix sem débito, boleto sem reserva, última unidade 409 após reserva e passa após expiração, concorrência real 2 checkouts/1 unidade (1 reserva/1x409), confirmação converte+debita uma vez e repetição não debita, cancelamento libera e recompra passa, extensão única com pagamento iniciado (não iniciada/segunda/expirada recusadas), replay não duplica reserva e conflito sem efeito colateral, carrinho 2 itens rollback total, boleto confirmado sem reserva debita/sem estoque falha sem efeito.
- Focados (loja_test_suite, TEST_DATABASE_URL, sem -n): 10 arquivos = **54 passed, 1 warning in 88.71s (0:01:28)**.
- Suíte completa (loja_test_suite): **187 passed, 1 warning in 194.76s (0:03:14)**.
- Frontend (contrato compatível, sem mudança de tela): lutter analyze No issues found; lutter test 18 passed (All tests passed!).
- Nenhum commit/push/merge; BancoLoja não acessado; nenhum segredo exposto; pronto para revisão humana.



Valida???o 2026-12-18 (Relatorio_0.88.txt, branch m-044-postgres, topo aa07f03 + alteracoes locais nao commitadas, PostgreSQL real, sem xdist):
- Preflight OK sem expor segredo: APP_ENV=test; DATABASE_URL -> localhost:5433/loja_test_migrations; TEST_DATABASE_URL -> localhost:5433/loja_test_suite (bancos distintos, nenhum BancoLoja). backend/.env nao lido. Arvore inicial: apenas os 4 arquivos do parcial da Frente 1.
- Frente 1 auditada/concluida: saida/perda manual nao reduz fisico abaixo das reservas ativas nao expiradas (trava + expiracao preguicosa + checagem de disponivel); rejeita com 409 INSUFFICIENT_STOCK e mensagem de estoque reservado, sem alterar fisico nem gerar movimentacao; entrada livre; admin expoe quantity (fisico), reserved_quantity e available_quantity.
- Frente 2: payment_method entrou no hash canonico de idempotencia; mesma chave com metodo diferente => 409 IDEMPOTENCY_KEY_REUSED sem efeito colateral; ausente equivale a pix; replay identico devolve mesmo pedido. Flutter envia payment_method explicitamente ("pix") e fixture ajustada.
- Frente 3: confirmacao de pagamento passou a conversao mista tudo-ou-nada (confirm_for_order) na mesma transacao: agrega linhas duplicadas por variante, considera reservas ativas + faltante expirado/sem reserva, descontando reservas ativas; se faltar, nada muda.
- Frente 4: trava de inventario em ordem deterministica por variant_id (checkout reserva e confirmacao); movimentacao "saida" por reserva/parte confirmada; confirmacao repetida bloqueada pela transicao de status (sem segunda movimentacao).
- Focados (loja_test_suite, TEST_DATABASE_URL, sem -n): 4 arquivos (31 testes) = **31 passed, 1 warning in 45.19s**.
- Suite completa backend (loja_test_suite, TEST_DATABASE_URL, sem -n): **196 passed, 1 warning in 288.60s (0:04:48)** (187 + 9 novos).
- Frontend: lutter analyze = No issues found; lutter test = 18 passed (All tests passed!).
- Nenhum commit/push/merge; BancoLoja nao acessado; nenhum segredo exposto; migration nova nao criada.
