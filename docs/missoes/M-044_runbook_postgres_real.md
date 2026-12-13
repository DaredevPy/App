# Runbook M-044 — Verificação em PostgreSQL real

Finalidade: descrever, antes da execução, como realizar as duas frentes da
M-044 sem expor credenciais, sem usar banco incorreto e sem alterar código.

**Estado deste runbook:** preparado em 2026-11-27 e posteriormente corrigido
em 2026-11-27; a data não implica que preparação e correção ocorreram no mesmo
instante. **Executado em 2026-12-13** com autorização do Product Owner;
evidência em `Relatorio_0.77.txt`. O texto abaixo permanece como registro do
procedimento planejado.

## 1. Papel das variáveis e bancos

| Variável | Uso | Valor |
|---|---|---|
| `TEST_DATABASE_URL` | Seleciona o banco da frente 1 (suíte) | URL de `TEST_DB_SUITE`, fornecida pelo PO |
| `DATABASE_URL` | Seleciona o banco da frente 2 (Alembic) | URL de `TEST_DB_MIGRATIONS`, fornecida pelo PO |
| `APP_ENV` | Ambiente da aplicação | `test` |
| `SECRET_KEY` | Obrigatório por `Settings` (`config.py:19`) | Valor de teste, nunca segredo real |

Regras de injeção e proteção explícita de credenciais:

- As conexões serão configuradas localmente pelo PO, por variáveis de ambiente
  da sessão que executará os comandos ou por mecanismo seguro de armazenamento
  de segredos. Nenhuma URL ou credencial deve ser solicitada na conversa.
- É proibido colar URLs completas, usuários ou senhas em prompts ou conversas.
- É proibido compartilhar arquivos `.env` contendo segredos.
- É proibido registrar credenciais em arquivos versionados, relatórios ou
  documentos, inclusive senhas, tokens e parâmetros sensíveis.
- É proibido exibir credenciais em logs ou saídas de terminal.
- Não gravar URLs em `.env`, `alembic.ini`, arquivos temporários versionados,
  relatório, log, mensagem de commit ou histórico de comandos.
- Não passar URL como argumento de linha de comando.
- Não usar `alembic upgrade --sql` (modo offline): `env.py:18-26` usa
  `literal_binds=True` e poderia imprimir valores.
- Não imprimir `env`, não usar `echo` com variáveis e não compartilhar saída
  bruta que possa conter credenciais.

`get_settings()` usa `lru_cache` (`config.py:44`): definir as variáveis antes
de iniciar cada processo Python/Alembic.

`backend/tests/conftest.py:9` substitui `DATABASE_URL` pelo valor de
`TEST_DATABASE_URL` antes de importar a aplicação. Portanto, na frente 1 a
aplicação e as fixtures usam o mesmo `TEST_DB_SUITE`.

`backend/app/db/migrations/env.py:20,30` usa `get_settings().database_url`.
Portanto, na frente 2 `DATABASE_URL` deve apontar para `TEST_DB_MIGRATIONS`.

## 2. Verificação das proteções contra banco incorreto

Não foi localizado guard automático em `backend/app/`: `config.py`,
`db/session.py` e `db/migrations/env.py` apenas leem `database_url` sem validar
nome do database, ambiente ou lista de permissões. A proteção desta missão é
**procedural**.

**Risco conhecido (R-01):** A conferência humana reduz o risco, mas não garante
que a conexão esteja apontando para o banco correto. A ausência de uma proteção
automática contra banco incorreto permanece como risco conhecido. Nenhuma etapa
manual abaixo deve ser apresentada como proteção infalível.

Mapeamento obrigatório — frente → variável → alias:

| Frente | Variável de ambiente | Alias autorizado |
|---|---|---|
| Suíte pytest | `TEST_DATABASE_URL` | `TEST_DB_SUITE` |
| Alembic | `DATABASE_URL` | `TEST_DB_MIGRATIONS` |

Checklist pré-execucão, nesta ordem:

1. **Frente escolhida (R-03):** declarar explicitamente qual frente será
   executada: suíte pytest ou Alembic.
2. **Variável correspondente (R-03):** declarar explicitamente a variável usada
   pela frente: `TEST_DATABASE_URL` ou `DATABASE_URL`.
3. **Alias autorizado (R-03):** declarar explicitamente o alias autorizado:
   `TEST_DB_SUITE` ou `TEST_DB_MIGRATIONS`. Os três elementos devem estar
   definidos e coerentes com o mapeamento acima; se não estiverem, interromper.
4. **Confirmação do PO:** os aliases `TEST_DB_SUITE` e `TEST_DB_MIGRATIONS`
   correspondem a bancos distintos, exclusivos de teste, sem dados reais ou
   importantes e sem uso por outro processo.
5. **Destino sem exposição de segredos (R-04):**
   1. O PO confirma localmente, fora da conversa, o mapeamento entre o alias
      autorizado e o destino real.
   2. O operador confere apenas os componentes não secretos do destino — host,
      porta e nome do banco — exclusivamente no ambiente local da sessão que
       executará a frente, contra o mapeamento aprovado. Procedimento prático
       sem exposição:
       - acessar localmente a configuração já injetada pelo PO (variável da
         sessão ou gerenciador seguro de segredos), sem colar o valor em prompt,
         terminal compartilhado, arquivo ou relatório;
       - observar/extrair apenas host, porta e nome do banco; não imprimir
         usuário, senha, query string nem URL completa; não registrar credenciais
         em log, relatório ou arquivo versionado;
       - comparar somente esses três componentes com o mapeamento aprovado pelo
         PO fora da conversa;
       - registrar apenas o alias autorizado e o resultado da conferência, por
         exemplo "conferido" ou "divergente";
       - se não houver forma segura de conferir os componentes localmente,
         interromper a operação e solicitar orientação ao PO, sem tentar
         alternativa que exponha a URL.
   3. O relatório registra somente o alias e o resultado da conferência, nunca
      a URL completa, senhas, tokens ou parâmetros sensíveis.
   4. Divergência ou ausência de confirmação interrompe o procedimento.
   5. O alias é apenas um rótulo; a aparência da URL não comprova que o banco é
      seguro. Não solicitar URLs ou credenciais na conversa.
6. **Identidade da URL (vinculada ao item 5):** conferir localmente que a URL
   em uso corresponde ao alias autorizado para a frente, apenas em conjunto com
   a confirmação local do PO descrita no item 5. A aparência da URL não comprova
   a identidade do banco; o nome ou o formato da URL não é prova. Rejeitar
   qualquer URL que aponte para produção, para o database padrão `ecommerce`
   de `.env.example` ou para banco compartilhado. Se o PO não tiver confirmado
   localmente o destino real, interromper; a conferência visual isolada não
   autoriza prosseguir.
7. **Nomes proibidos:** tratar como suspeito qualquer destino cujo nome indique
   produção, homologação compartilhada ou outro projeto.
8. **Ambiente:** confirmar `APP_ENV=test` e que `SESSION_COOKIE_SECURE` não foi
   elevado para um valor de produção pela sessão de execução. `conftest.py:3-8`
   define valores de teste e Argon2 leve; não alterá-los.
9. **Ausência de `.env` local (estado verificado em 2026-11-27):**
   `backend/.env` não existia nessa data. Se aparecer, parar e verificar
   precedência; variáveis de ambiente do processo têm prioridade, mas a
   presença do arquivo é uma mudança fora do escopo. Não compartilhar `.env`
   com segredos.
10. **Variável efetivamente consumida (R-05/P-03):** antes de cada frente,
    confirmar explicitamente qual variável o processo utilizará:
    - pytest: `TEST_DATABASE_URL` está definida, não está vazia nem contém
      apenas espaços, tem formato de URL sintaticamente válido e usa o esquema
      compatível com o driver real do projeto, `postgresql+psycopg2://`
      (`psycopg2-binary==2.9.12` em `backend/requirements.txt:7`; padrão em
      `backend/app/core/config.py:20`), e aponta para `TEST_DB_SUITE`
      previamente confirmado pelo PO no item 5; o fallback SQLite de
      `conftest.py:9` não será usado e a conexão não será substituída por
      `DATABASE_URL`. Uma variável definida como string vazia é consumida como
      URL e não aciona o fallback SQLite.
    - Alembic: `DATABASE_URL` aponta para `TEST_DB_MIGRATIONS` e
      `TEST_DATABASE_URL` não está sendo confundida com a variável usada por
      `env.py:20,30`.
    Estas confirmações são manuais e procedimentais; o código não implementa
    essa proteção nem bloqueia automaticamente um destino incorreto. Os três
    níveis distintos da verificação da frente 1 estão descritos logo após este
    checklist; nenhum deles, isoladamente, comprova os demais.
11. **Isolamento da frente 1:** confirmar que a suíte será executada sem
    paralelismo externo. `pytest.ini` não configura xdist; não usar `-n` nem
    `PYTEST_ADDOPTS` que habilite paralelismo, porque as fixtures recriam o
    schema com `create_all`/`drop_all`.
12. **Isolamento da frente 2:** confirmar que `TEST_DB_MIGRATIONS` está vazio ou
    sem tabelas da aplicação antes do `upgrade head`. Não reutilizar o banco da
    frente 1.
13. **Saída:** conferir que comandos e relatórios não conterão URL, host,
    usuário ou senha antes de executar.

Se qualquer verificação falhar: interromper, registrar o motivo e consultar o
Product Owner. Não prosseguir "com cuidado extra".

### Níveis de verificação da URL da frente 1 (P-03)

A conferência da `TEST_DATABASE_URL` tem três níveis independentes:

1. **Validade sintática:** a URL possui formato de URL válido. Isso não prova
   que o dialeto é PostgreSQL nem que o destino é o correto.
2. **Compatibilidade técnica:** o esquema corresponde a PostgreSQL e ao driver
   efetivamente declarado no projeto. O driver é `psycopg2`
   (`psycopg2-binary==2.9.12` em `backend/requirements.txt:7`) e a configuração
   real usa `postgresql+psycopg2://` (`backend/app/core/config.py:20`). Portanto,
   a URL da frente 1 deve usar `postgresql+psycopg2://`. Esquema SQLite ou de
   outro dialeto não é aceito como evidência de PostgreSQL.
3. **Identidade do destino:** host, porta e nome do banco correspondem ao
   ambiente de testes aprovado pelo PO (`TEST_DB_SUITE`), conferidos localmente
   sem expor usuário, senha, query string ou URL completa, conforme o item 5.

Nenhum desses níveis, isoladamente, comprova os demais: URL sintaticamente
válida não é necessariamente PostgreSQL; URL PostgreSQL não comprova que o
destino é o banco correto; o alias `TEST_DB_SUITE` é apenas um rótulo e não
comprova a identidade do banco. A confirmação do destino continua dependendo da
conferência local e da aprovação do Product Owner. Todas as verificações são
procedimentais e manuais; não existe guard automático implementado no código
para substituí-las.

**Recomendação futura, não executada nesta missão:** em etapa futura autorizada,
considerar uma pré-verificação de identidade do PostgreSQL por consulta somente
de leitura, por exemplo `SELECT current_database()`, antes de qualquer operação
destrutiva. Esta instrução documental não autoriza conexão ou consulta agora.

## 3. Frente 1 — suíte em PostgreSQL real

Banco: `TEST_DB_SUITE`, via `TEST_DATABASE_URL`.

> **AVISO DESTRUTIVO:** A suíte utiliza `create_all` e `drop_all` nas fixtures e
> pode destruir e recriar estruturas no banco configurado. Não utilizar banco
> com dados reais ou importantes, mesmo que os dados sejam sintéticos.

Antes de executar, declarar: frente = suíte pytest; variável =
`TEST_DATABASE_URL`; alias = `TEST_DB_SUITE`. Confirmar também, manualmente e
antes de iniciar o processo, que `TEST_DATABASE_URL` está definida, não está
vazia nem contém apenas espaços, tem formato de URL sintaticamente válido e usa
o esquema `postgresql+psycopg2://`, compatível com o driver declarado em
`backend/requirements.txt:7` e com a configuração em
`backend/app/core/config.py:20`; e que aponta para `TEST_DB_SUITE` conforme a
confirmação local do PO (item 5). Confirmar que o fallback SQLite de
`conftest.py:9` não será usado e que a conexão não será substituída por
`DATABASE_URL` (checklist da seção 2, itens 1 a 3, 5, 6 e 10; níveis de
verificação P-03 logo após o checklist). Não imprimir o valor da variável, nem
usuário, senha ou query string; se não for possível confirmar esses pontos sem
exposição, interromper. Validade sintática, esquema PostgreSQL e alias,
isoladamente, não provam o destino correto.

Preparação (somente após aprovação):

```bash
cd backend
# exportar TEST_DATABASE_URL=<valor fornecido pelo PO, fora do repositório>
# exportar APP_ENV=test e SECRET_KEY=<valor de teste>
python -m pytest -q
```

Características reais verificadas no código:

- `conftest.py:9` usa `TEST_DATABASE_URL` se definida; caso contrário usa
  SQLite.
- `conftest.py:41,45` e as fixtures de API/integração chamam
  `Base.metadata.create_all(engine)` e `Base.metadata.drop_all(engine)`.
- `tests/integration/test_checkout_concurrency.py:76-90` usa
  `ThreadPoolExecutor(max_workers=2)` para disputar a última unidade.

Evidências a registrar:

- comando executado, sem URL;
- data/hora e duração;
- contagem real de testes coletados, passados, falhados, erros e ignorados;
- resultado do teste de concorrência;
- falhas com mensagem e arquivo/linha, se houver;
- declaração explícita de que **esta frente não valida migrations**.

Critérios: frente executada no banco correto; nenhuma alteração de código;
resultado real registrado. Falha de teste com causa não clara interrompe a
missão.

## 4. Frente 2 — migrations em PostgreSQL real

Banco: `TEST_DB_MIGRATIONS`, via `DATABASE_URL`.

Antes de executar, declarar: frente = Alembic; variável = `DATABASE_URL`; alias
= `TEST_DB_MIGRATIONS`. Confirmar que `DATABASE_URL` aponta para esse banco e
que `TEST_DATABASE_URL` não está sendo confundida com a variável usada pelo
Alembic (`env.py:20,30`); ver checklist da seção 2, itens 1 a 3 e 10.

Preparação (somente após aprovação):

```bash
cd backend
# exportar DATABASE_URL=<valor fornecido pelo PO, fora do repositório>
# exportar SECRET_KEY=<valor de teste>; APP_ENV=test é opcional para Alembic
alembic upgrade head
alembic current
alembic check
alembic downgrade base
```

Características reais verificadas no código:

- `alembic.ini` tem `script_location = app/db/migrations` e
  `sqlalchemy.url` vazio.
- `env.py:20,30` obtém a URL de `get_settings().database_url`, ou seja, da
  variável `DATABASE_URL` do processo.
- Existem 10 arquivos de revisão, de `0001_initial_schema.py` a
  `0010_order_tables.py`.

Evidências a registrar:

- comandos executados, sem URL;
- revisão retornada por `alembic current` — esperado `0010 (head)`, mas só pode
  ser afirmado se o comando tiver sido executado;
- saída e código de resultado de `alembic check`, indicando divergência ou sua
  ausência;
- resultado do `downgrade base`, executado somente no banco exclusivo;
- confirmação de que nenhuma migration foi editada.

Ordem e segurança:

- `upgrade head` antes de `current` e `check`.
- `downgrade base` por último; é destrutivo e só é permitido no
  `TEST_DB_MIGRATIONS`.
- Não executar DDL manual, não pular revisões, não usar `--sql`.
- Divergência detectada por `check`, falha de upgrade/downgrade ou conexão com
  banco diferente do alias autorizado: interromper e consultar o PO.

## 5. Resultado e relatório

O relatório final será `App/Relatorio_0.44.txt`, criado somente após a execução
autorizada. Estrutura obrigatória:

1. Identificação da missão, fase, datas, executor e status real.
2. Frente 1 — suíte: comando, banco por alias, evidências e resultado.
3. Frente 2 — migrations: comandos, revisão observada, `check`, downgrade e
   resultado.
4. Proteção contra banco incorreto: verificações realizadas, alias confirmado e
   resultado da conferência de destino, sem URL.
5. Credenciais: confirmação de que não foram registradas.
6. Arquivos criados/alterados.
7. Testes executados e não executados, com motivos.
8. Pendências, limitações e divergências.
9. Estado do Git e critérios de aceitação atendidos ou não atendidos.

Regras do relatório:

- Manter as duas frentes separadas, mesmo que uma tenha falhado e a outra não.
- Não declarar "testes passaram" ou "migrations válidas" sem saída real.
- Não reescrever relatórios anteriores.
- Não usar a execução em SQLite como substituto de evidência em PostgreSQL.
- Se uma frente não for executada, registrar explicitamente o motivo.

## 6. Estado atual

- Ficha e runbook preparados em 2026-11-27 e posteriormente corrigidos em
  2026-11-27 (etapas distintas na mesma data).
- Estado verificado em 2026-11-27: nenhuma URL fornecida; nenhuma variável
  definida para execução; `backend/.env` não existia.
- Correções documentais R-01 a R-07 aplicadas em 2026-11-27 e correções P-01 a
  P-05 aplicadas posteriormente em 2026-11-27, sem autorização de execução.
- Correção documental da lacuna P-03 aplicada em 2026-11-27 nos dois documentos:
  esquema `postgresql+psycopg2://` identificado no código e três níveis de
  verificação diferenciados, sem autorização de execução.
- Nenhum teste, Alembic, SQL, DDL, DML ou `SELECT` executado.
- `Relatorio_0.44.txt` ainda não criado.
- `STATUS_DO_PROJETO.md` ainda não atualizado para a M-044.
- Nenhuma Skill ativada ou executada; nenhuma ferramenta instalada.
- `AGENTS.md` permanece com a alteração local da Missão 10, não commitada e
  preservada; este runbook não a modifica.
