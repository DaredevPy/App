# E-commerce: Loja Virtual

Plataforma de loja virtual para pequenas empresas e comerciantes, com catálogo, estoque, pedidos e pagamentos.

> **Status:** em homologação (Fase 8). Catálogo, carrinho, checkout, pedidos, estoque e painel administrativo implementados; autenticação com sessões no servidor e auditoria. Veja `STATUS_DO_PROJETO.md` para o estado detalhado e os arquivos `Relatorio_0.N.txt` para o histórico de cada missão.

## Visão geral

- **Modelo inicial:** uma empresa, uma loja virtual.
- **Monetização:** mensalidade fixa.
- **Acesso:** por subdomínio da plataforma (ex.: `minhaloja.plataforma.com.br`).
- **Duas interfaces, um backend:** loja pública (visitante compra sem cadastro) e painel administrativo protegido.

## O que já funciona

- Catálogo público com categorias, produtos, variações, filtros, busca e paginação
- Carrinho validado no backend e checkout como visitante, com pedido registrado com snapshot dos itens e débito atômico de estoque
- Checkout idempotente: o frontend envia uma chave de idempotência e repetir a mesma compra devolve o mesmo pedido, sem duplicar a venda nem o débito de estoque, validado em PostgreSQL real com requisições simultâneas
- Cupons de desconto com cálculo no backend
- Estoque por variação, com movimentações manuais e alerta de estoque baixo
- Painel administrativo protegido: login com Argon2id, sessões no servidor, papéis de acesso, CSRF e auditoria de ações e leituras administrativas
- Consulta de pedidos (pública e administrativa), exportações CSV, health/readiness do banco e correlation ID nos logs
- Migrations versionadas com Alembic e suíte de testes automatizados (155 testes de backend com pytest em PostgreSQL real e 18 testes de frontend com Flutter Test)

## O que ainda não está pronto

- Pagamento real: a integração com o Mercado Pago ainda não foi concluída
- Reserva temporária de estoque durante o pagamento (decisão aprovada, código pendente)
- Compra completa em homologação e revisão de segurança final
- Hospedagem, domínio e HTTPS

## Stack

| Camada | Tecnologia |
|---|---|
| Frontend | Flutter Web (Dart 3.12) |
| Backend | Python 3.11+ com FastAPI |
| Banco | PostgreSQL 15+ |
| ORM e migrations | SQLAlchemy 2.x e Alembic (D-02) |
| Autenticação | Sessão em cookie seguro (D-01) |
| Pagamentos | Mercado Pago |
| Testes | Pytest e Flutter Test |

## Estrutura do repositório

A raiz do repositório é esta pasta (`App/`), onde ficam `AGENTS.md`, `README.md`, `STATUS_DO_PROJETO.md` e os relatórios.

```
  AGENTS.md
  CLAUDE.md
  README.md
  STATUS_DO_PROJETO.md
  Relatorio_0.N.txt
  .env.example
  .gitignore
  backend/           # FastAPI
  frontend/          # Flutter Web
  docs/              # documentação do produto e da arquitetura
```

## Pré-requisitos

- Python 3.11 ou superior
- Flutter SDK (canal stable) com suporte a Web
- PostgreSQL 15 ou superior para desenvolvimento e testes de integração
- Git

## Configuração inicial

```bash
cp .env.example .env
# no Windows: Copy-Item .env.example .env
# edite .env: SECRET_KEY é obrigatório e deve ser aleatório
```

Nunca versione `.env`. Use apenas `.env.example`, sem valores reais.

## Banco de dados

Com um PostgreSQL local disponível e `DATABASE_URL` definida no `.env`:

```bash
cd backend
alembic upgrade head
alembic downgrade base
```

A primeira migration cria a tabela `stores` (id UUID, nome, subdomínio único e timestamps).

## Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

- API em `http://localhost:8000`
- Saúde em `http://localhost:8000/health` e `http://localhost:8000/api/v1/health`
- Documentação interativa em `http://localhost:8000/docs`

## Frontend

```bash
cd frontend
flutter pub get
flutter run -d chrome
```

As rotas são / (loja pública), /admin/login e /admin (painel protegido por login, com sessão no servidor).

## Testes

```bash
# Backend
cd backend
python -m pytest -q

# Frontend
cd frontend
flutter test
flutter analyze
```

Os testes de banco do backend usam SQLite por padrão apenas para verificação local. Para usar PostgreSQL real, defina `TEST_DATABASE_URL` com a URL de um banco exclusivo de teste antes de rodar o pytest. A validação em PostgreSQL real já foi executada (Relatório 0.77): migrations, 155 testes de backend e concorrência HTTP com a mesma `Idempotency-Key`. O frontend tem 18 testes (Relatório 0.78).

## Variáveis de ambiente

Lista completa em `.env.example`: `APP_ENV`, `DEBUG`, `BACKEND_URL`, `FRONTEND_URL`, `SECRET_KEY`, `DATABASE_URL`, configurações de sessão e limite de login, credenciais do Mercado Pago, armazenamento e SMTP. Todas as credenciais ficam só no backend.

## Documentação

Comece por `AGENTS.md`, depois `docs/00_PROCESSO_E_MISSOES.md`, `STATUS_DO_PROJETO.md`, `docs/DECISOES.md` e os documentos de `docs/` ligados à missão. Decisões registradas em docs/DECISOES.md, incluindo autenticação e sessões (D-01), ORM e migrations (D-02), cancelamento e reembolso (D-06) e as regras de produção, reserva, frete e aprovação do cliente (D-13 a D-19).

## Fluxo de trabalho

O desenvolvimento acontece em missões pequenas, com escopo e critérios de aceitação. Cada missão fecha com testes, atualização do `STATUS_DO_PROJETO.md` e um novo `Relatorio_0.N.txt`. Alterações geradas por IA passam por revisão humana.

## Fases

1. Fundação
2. Segurança
3. Catálogo
4. Estoque
5. Loja
6. Comercial
7. Administração
8. Homologação
