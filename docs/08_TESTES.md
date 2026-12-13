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

## 11. Dados de teste

- Fábricas ou fixtures para produtos, variações, cupons e pedidos.
- Banco de teste isolado, recriado ou limpo entre execuções.
- Nunca usar dados reais de clientes.
