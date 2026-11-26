# E-commerce: Loja Virtual

Plataforma de loja virtual para pequenas empresas e comerciantes, com catálogo, estoque, pedidos e pagamentos.

> **Status:** Fase 1 (Fundação) em andamento. M-001 a M-004 concluídas. Veja `STATUS_DO_PROJETO.md` e os arquivos `Relatorio_0.N.txt` para o estado detalhado.

## Visão geral

- **Modelo inicial:** uma empresa, uma loja virtual.
- **Monetização:** mensalidade fixa.
- **Acesso:** por subdomínio da plataforma (ex.: `minhaloja.plataforma.com.br`).
- **Duas interfaces, um backend:** loja pública (visitante compra sem cadastro) e painel administrativo protegido.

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

As rotas iniciais são `/` (loja), `/admin/login` e `/admin` (painel, ainda sem autenticação).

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

Os testes de banco do backend usam SQLite por padrão apenas para verificação local. Para usar PostgreSQL real, defina `TEST_DATABASE_URL` com a URL de um banco exclusivo de teste antes de rodar o pytest. A suíte de concorrência com PostgreSQL real está prevista para a Fase 4.

## Variáveis de ambiente

Lista completa em `.env.example`: `APP_ENV`, `DEBUG`, `BACKEND_URL`, `FRONTEND_URL`, `SECRET_KEY`, `DATABASE_URL`, configurações de sessão e limite de login, credenciais do Mercado Pago, armazenamento e SMTP. Todas as credenciais ficam só no backend.

## Documentação

Comece por `AGENTS.md`, depois `docs/00_PROCESSO_E_MISSOES.md`, `STATUS_DO_PROJETO.md`, `docs/DECISOES.md` e os documentos de `docs/` ligados à missão. Decisões já tomadas: D-01, D-02 e D-12. As demais seguem pendentes.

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
