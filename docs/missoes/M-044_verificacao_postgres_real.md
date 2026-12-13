# M-044. Verificação em PostgreSQL real: suíte de testes e migrations

Fase: 8 — Homologação
Estado: Executada em 2026-12-13 — 3 frentes concluídas; evidência em `Relatorio_0.77.txt`. O texto abaixo permanece como registro da preparação.
Depende de: M-043 concluída; aprovação desta ficha e do runbook; dois databases exclusivos de teste
Preparação autorizada em: 2026-11-27 (somente ficha e runbook; nenhuma execução)

Documentos relacionados: `AGENTS.md`, `docs/00_PROCESSO_E_MISSOES.md`,
`STATUS_DO_PROJETO.md`, `docs/08_TESTES.md`, `docs/DECISOES.md`,
`docs/05_MODELO_DE_DADOS.md`, `Relatorio_0.42.txt`, `Relatorio_0.43.txt`,
`docs/missoes/M-044_runbook_postgres_real.md`.

## Objetivo

Obter evidência real, separada e verificável de que (1) a suíte de testes do
backend executa em PostgreSQL real e (2) as migrations versionadas evoluem
corretamente em PostgreSQL real.

## Contexto

`STATUS_DO_PROJETO.md:98` e `Relatorio_0.43.txt:116` apontam a M-044 como
próxima missão: rodar a suíte em PostgreSQL real, incluindo concorrência e
transações. Até agora a evidência é em SQLite: `backend/tests/conftest.py:9`
usa `TEST_DATABASE_URL` quando definida e, na ausência dela, cai para
`sqlite:///./test_backend.db`. Estado verificado em 2026-11-27:
`TEST_DATABASE_URL` não estava definida e não havia `psql` nem Docker
instalados. Essa condição pode mudar quando o PO preparar o ambiente.

Há uma distinção técnica que esta missão precisa preservar: os testes criam o
schema com `Base.metadata.create_all()` e o removem com `drop_all()`
(`conftest.py:41,45` e fixtures de API/integração). Portanto, executar a suíte
em PostgreSQL **não** valida as migrations. `backend/app/db/migrations/env.py:20,30`
usa `get_settings().database_url`, ou seja, a validação de Alembic exige um
database separado, apontado por `DATABASE_URL`.

Foram localizadas 10 migrations (`0001` a `0010`) e 146 funções de teste no
backend. Esses números são contagem de código, não evidência de execução nesta
missão.

## Identificação prévia dos databases

Identificação lógica registrada antes de qualquer execução. URLs, host, portas,
usuários e senhas serão configurados localmente pelo Product Owner e **não**
serão gravados neste repositório, em relatórios, em logs, em documentos, em
comandos, em prompts ou em conversas.

Proteção explícita de credenciais:

- É proibido colar URLs completas, usuários ou senhas em prompts ou conversas.
- É proibido compartilhar arquivos `.env` contendo segredos.
- É proibido registrar credenciais em arquivos versionados, relatórios ou
  documentos, inclusive senhas, tokens e parâmetros sensíveis.
- É proibido exibir credenciais em logs ou saídas de terminal.
- As conexões serão configuradas localmente pelo PO, por variáveis de ambiente
  ou mecanismo seguro de armazenamento de segredos. Nenhuma credencial foi
  solicitada ou fornecida nesta missão.

| Alias lógico | Finalidade | Conteúdo permitido | Operações permitidas |
|---|---|---|---|
| `TEST_DB_SUITE` | Execução da suíte pytest contra PostgreSQL real | Banco exclusivo de teste, recriado pelas fixtures; sem dados prévios importantes, mesmo que sintéticos; somente dados sintéticos dos testes | `create_all`/`drop_all` pelas fixtures; leitura/escrita dos testes |
| `TEST_DB_MIGRATIONS` | Execução e validação das migrations Alembic | Banco exclusivo de teste, inicialmente sem tabelas da aplicação; nenhum dado real | `alembic upgrade head`, `current`, `check`, `downgrade base` |

Regras de identidade dos dois bancos:

- Não usar banco de produção, homologação compartilhada nem banco usado por
  outra pessoa ou outro processo.
- Não usar o database padrão da aplicação (`ecommerce` em `.env.example`) como
  alvo destas verificações.
- Os aliases acima são os únicos nomes permitidos em documentos e relatórios;
  valores reais ficam apenas em variáveis de ambiente injetadas pelo PO.
- Antes de cada frente, declarar explicitamente a frente escolhida, a variável
  correspondente e o alias autorizado, conforme o mapeamento em "Escopo". Se os
  três elementos não estiverem definidos e coerentes, interromper.
- Antes de cada frente, confirmar localmente que a URL em uso corresponde ao
  alias autorizado, somente em conjunto com a confirmação local do PO descrita
  em "Confirmação do destino sem exposição de segredos". A aparência da URL
  não prova a identidade do banco; na ausência dessa confirmação, interromper.
  Não existe validação automática desse tipo no código (`config.py`,
  `db/session.py` e `migrations/env.py` não contêm guard).

### Confirmação do destino sem exposição de segredos

O alias é apenas um rótulo de documento: não comprova o destino real. A
aparência da URL também não comprova que o banco é seguro. Antes de cada frente:

1. O PO confirma localmente, fora da conversa, o mapeamento entre o alias
   autorizado (`TEST_DB_SUITE` ou `TEST_DB_MIGRATIONS`) e o destino real.
2. O operador confere apenas os componentes não secretos do destino — host,
   porta e nome do banco — contra o mapeamento aprovado, sem revelar a URL. O
   procedimento prático de conferência local, sem imprimir usuário, senha,
   query string ou URL completa, está no runbook, item 5; se não houver forma
   segura de conferir os componentes localmente, interromper e solicitar
   orientação ao PO.
3. O relatório registra somente o alias e o resultado da conferência, nunca a
   URL completa, senhas, tokens ou parâmetros sensíveis.
4. Divergência ou ausência de confirmação interrompe o procedimento. Não
   solicitar URLs ou credenciais na conversa.

### Níveis de verificação da URL da frente 1 (P-03)

A verificação da `TEST_DATABASE_URL` possui três níveis distintos e
independentes:

1. **Validade sintática:** a URL tem formato válido; isso não prova que ela é
   PostgreSQL nem que aponta para o banco correto.
2. **Compatibilidade técnica:** o esquema deve ser compatível com PostgreSQL e
   com o driver realmente declarado no projeto: `postgresql+psycopg2://`
   (`psycopg2-binary==2.9.12` em `backend/requirements.txt:7`; padrão em
   `backend/app/core/config.py:20`). Esquema SQLite ou de outro dialeto não é
   aceito como evidência de PostgreSQL.
3. **Identidade do destino:** host, porta e nome do banco devem corresponder a
   `TEST_DB_SUITE`, conforme conferência local e aprovação do PO, sem exposição
   de usuário, senha, query string ou URL completa.

Nenhum desses níveis, isoladamente, comprova os demais. O alias `TEST_DB_SUITE`
é apenas um rótulo: não comprova a identidade do banco. Uma URL PostgreSQL
também não comprova, por si só, que o destino é o banco correto. A confirmação
do destino depende da conferência local e da aprovação do Product Owner. As
verificações são procedimentais e manuais; o código não implementa guard
automático.

Recomendação futura, não executada nesta missão: em etapa futura autorizada,
considerar uma pré-verificação de identidade do PostgreSQL por consulta somente
de leitura, por exemplo `SELECT current_database()`, antes de qualquer operação
destrutiva. Esta frase é apenas uma instrução documental; não autoriza consulta
ou conexão agora.

## Escopo (entra)

1. Manter esta ficha e o runbook como documentação preparatória, sem execução.
2. Após aprovação e fornecimento das URLs: executar a frente 1 em
   `TEST_DB_SUITE`, com `TEST_DATABASE_URL` apontando somente para ele.
3. Após aprovação e fornecimento das URLs: executar a frente 2 em
   `TEST_DB_MIGRATIONS`, com `DATABASE_URL` apontando somente para ele.
4. Registrar evidências das duas frentes de forma separada em
   `Relatorio_0.44.txt`, incluindo o que não foi executado e por quê.
5. Atualizar `STATUS_DO_PROJETO.md` no fechamento da missão, se autorizado.

## Fora do escopo (não fazer)

- Instalar PostgreSQL, `psql`, Docker, drivers ou qualquer ferramenta.
- Alterar código, testes, migrations, `alembic.ini`, `.env.example` ou
  configurações.
- Criar, modificar ou corrigir migrations.
- Usar SQLite como evidência de funcionamento em PostgreSQL.
- Usar banco de produção, compartilhado ou com dados reais.
- Expor URLs, credenciais ou segredos em arquivos versionados, relatórios,
  documentos, logs, comandos, histórico de shell, prompts ou conversas.
- Compartilhar arquivos `.env` contendo segredos.
- Decidir ou alterar D-01, D-02, D-12 ou qualquer decisão pendente.
- Corrigir divergências documentais preexistentes (por exemplo, `AGENTS.md` §7
  sobre D-01/D-02, `README.md` desatualizado ou a contagem 145/146 de testes).
- Executar testes, comandos Alembic ou qualquer acesso a PostgreSQL antes da
  aprovação explícita do Product Owner.
- Executar frontend, build, deploy, integrações externas, backup ou revisão
  humana nesta missão.

## Critérios de aceitação

- [ ] Os dois databases foram identificados por alias e finalidade antes da execução.
- [ ] O Product Owner confirmou que ambos são exclusivos de teste e não contêm dados reais.
- [ ] A proteção contra banco incorreto foi verificada antes de cada frente; ausência de guard automático foi registrada como risco conhecido, não como garantia.
- [ ] Antes da frente 1, confirmado explicitamente e manualmente que
  `TEST_DATABASE_URL` está definida, não está vazia nem contém apenas espaços,
  tem formato de URL sintaticamente válido e usa o esquema
  `postgresql+psycopg2://`, compatível com o driver `psycopg2` declarado em
  `backend/requirements.txt:7` e com a configuração em
  `backend/app/core/config.py:20`; que aponta para `TEST_DB_SUITE` previamente
  confirmado pelo PO; que validade sintática, compatibilidade técnica e
  identidade do destino foram diferenciadas e nenhuma delas, isoladamente,
  prova as outras; que o fallback SQLite de `conftest.py:9` não será usado e
  que a conexão não será substituída por `DATABASE_URL`.
- [ ] Antes da frente 2, confirmado explicitamente que `DATABASE_URL` aponta para `TEST_DB_MIGRATIONS` e que `TEST_DATABASE_URL` não foi confundida com a variável usada pelo Alembic (`env.py:20,30`).
- [ ] As confirmações de variáveis acima são manuais; o código não implementa essa proteção automaticamente.
- [ ] Nenhuma URL, host, usuário ou senha aparece em arquivos versionados, relatório, logs, comandos, prompts ou conversas.
- [ ] Frente 1 executada em `TEST_DB_SUITE`: comando, resultado, contagem de testes e eventual falha registrados com evidência real.
- [ ] Frente 2 executada em `TEST_DB_MIGRATIONS`: `upgrade head`, `current`, `check` e `downgrade base` registrados separadamente.
- [ ] A revisão `0010 (head)` foi confirmada por evidência real, não por documentação anterior.
- [ ] `Relatorio_0.44.txt` distingue claramente as duas frentes e não afirma resultado não obtido.
- [ ] Nenhum arquivo de código, migration, configuração ou decisão foi alterado.
- [ ] `STATUS_DO_PROJETO.md` atualizado apenas no fechamento, se autorizado.

## Testes esperados

Somente após aprovação e fornecimento das URLs:

> **AVISO DESTRUTIVO — frente `TEST_DB_SUITE`:** A suíte utiliza `create_all` e
> `drop_all` nas fixtures e pode destruir e recriar estruturas no banco
> configurado. Não utilizar banco com dados reais ou importantes, mesmo que os
> dados sejam sintéticos.

- Frente 1: `python -m pytest -q`, executado em `backend/` com
  `TEST_DATABASE_URL` definida, não vazia, com formato de URL sintaticamente
  válido, usando `postgresql+psycopg2://` e apontando para `TEST_DB_SUITE`
  previamente confirmado pelo PO, sem paralelismo e sem expor a URL completa.
  Validade sintática, compatibilidade técnica e identidade do destino são
  verificações distintas; nenhuma substitui a conferência local do PO.
- Frente 2: `alembic upgrade head`, `alembic current`, `alembic check` e
  `alembic downgrade base`, executados em `backend/` com `DATABASE_URL`
  definida para `TEST_DB_MIGRATIONS`.
- Cobertura de concorrência: o teste existente
  `tests/integration/test_checkout_concurrency.py` usa `ThreadPoolExecutor`
  com duas tentativas de checkout para a última unidade; executá-lo na frente 1.

Comandos detalhados, variáveis e verificações de segurança estão no runbook.

## Arquivos prováveis

- `docs/missoes/M-044_verificacao_postgres_real.md` — ficha preparada em
  2026-11-27 e posteriormente revisada e corrigida em 2026-11-27.
- `docs/missoes/M-044_runbook_postgres_real.md` — runbook preparado em
  2026-11-27 e posteriormente revisado e corrigido em 2026-11-27.
- A correção da lacuna P-03 foi registrada em 2026-11-27 nos dois documentos,
  sem autorização de execução.
- `Relatorio_0.44.txt` — relatório final, somente após execução real.
- `STATUS_DO_PROJETO.md` — atualização no fechamento, se autorizado.

Nenhum arquivo de `backend/app/`, `backend/tests/`, migrations ou decisões deve
ser alterado nesta missão.

## Riscos e pontos de atenção

- As fixtures usam `drop_all()`; um database errado causaria perda de dados.
- Não existe guard automático contra banco incorreto no código; a proteção é
  procedural e depende da confirmação prévia dos aliases. A conferência humana
  reduz o risco, mas não garante que a conexão esteja apontando para o banco
  correto; essa ausência permanece como risco conhecido.
- `create_all()` não exercita Alembic: as duas frentes não são substituíveis.
- `downgrade base` é destrutivo no database de migrations e só pode ocorrer no
  banco exclusivo, após `upgrade head`/`current`/`check`.
- A suíte de concorrência usa threads; paralelismo externo (xdist) pode
  interferir nas fixtures que recriam o schema.
- URLs podem vazar por comandos, logs Alembic ou saída de shell; não usar modo
  offline `--sql` e não imprimir variáveis de ambiente.
- `get_settings()` usa `lru_cache` (`config.py:44`): variáveis devem ser
  definidas antes de iniciar o processo, não depois da importação.

## Decisões envolvidas

- D-02 (SQLAlchemy 2.x + Alembic): aplicada, sem alteração.
- D-12 (UUID e dinheiro em centavos como inteiro): preservada, sem alteração.
- D-01: divergência documental preexistente em `AGENTS.md` §7, registrada, não
  resolvida nesta missão.
- Nenhuma decisão nova é tomada aqui. Qualquer dúvida volta ao Product Owner.
