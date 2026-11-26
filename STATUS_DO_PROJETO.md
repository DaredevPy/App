# Status do Projeto

> Atualizado em: 26/11/2026
> Fase atual: **2. Segurança**
> Referência do estado real: Git e código. Se este arquivo divergir do repositório, o repositório vence. Corrija este arquivo.

Legenda: `[x]` pronto · `[~]` em andamento ou aguardando revisão · `[ ]` não iniciado

## Resumo

Fase 1 concluída. Fase 2 concluída com autenticação, sessões, proteção administrativa e auditoria. Fase 3 iniciada: M-011 entregou categorias com CRUD administrativo, slug gerado no backend e auditoria. Suíte backend com 48 testes passando. Ainda sem revisão humana, sem novos commits (existe o commit pré-existente `e6aeeaf VS_01`) e sem PostgreSQL real neste ambiente.

## Fase 1. Fundação

- [~] `AGENTS.md`, `CLAUDE.md`, `README.md`: criados, aguardando revisão; README com comandos reais
- [~] `docs/*.md`: rascunhos revisados pontualmente; D-01, D-02 e D-12 decididas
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
- [ ] Produtos
- [ ] Variações
- [ ] Imagens (depende de D-03)
- [ ] Ativação e arquivamento
- [ ] Contratos registrados em `docs/07_API.md`

## Fase 4. Estoque

- [ ] Decisão D-05 (reserva e expiração)
- [ ] Saldo por variação
- [ ] Movimentações
- [ ] Reservas com prazo
- [ ] Expiração segura
- [ ] Testes de concorrência (última unidade)

## Fase 5. Loja

- [ ] Catálogo público com pesquisa e filtros
- [ ] Detalhe do produto
- [ ] Carrinho
- [ ] Checkout como visitante
- [ ] Identidade visual definida (`docs/DESIGN.md`)

## Fase 6. Comercial

- [ ] Pedidos com snapshot e histórico de status
- [ ] Decisão D-11 (status do pedido)
- [ ] Mercado Pago em ambiente de testes
- [ ] Webhook validado e idempotente
- [ ] Cupons
- [ ] Frete (depende de D-04)
- [ ] Decisão D-06 (cancelamento e reembolso)

## Fase 7. Administração

- [ ] Dashboard
- [ ] Relatórios
- [ ] Configurações da loja

## Fase 8. Homologação

- [ ] Testes completos
- [ ] Revisão de segurança
- [ ] Backups e teste de restauração (D-09)
- [ ] Hospedagem (D-07), domínio, subdomínio e HTTPS
- [ ] Monitoramento
- [ ] Compra completa em homologação

## Decisões pendentes que bloqueiam o próximo passo

D-01, D-02 e D-12 estão decididas. O subitem de `store_id` da D-12 segue pendente para as tabelas comerciais. A criação do primeiro administrador ainda não tem decisão operacional; os testes criam o usuário diretamente no banco. Lista completa em `docs/DECISOES.md`.

## Próxima missão sugerida

1. Fase 3 (Catálogo) - M-012 - Produtos (CRUD, ativação e arquivamento, sem imagens nem variações), aguardando aprovação do Product Owner.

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
