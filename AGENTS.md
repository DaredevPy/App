# AGENTS.md

Regras permanentes para qualquer agente de IA que trabalhe neste repositório.
Leia este arquivo inteiro antes de começar qualquer tarefa.

## 1. O projeto

Plataforma de loja virtual (e-commerce) para pequenas empresas e comerciantes.

- **Modelo inicial:** uma empresa, uma loja virtual.
- **Monetização:** mensalidade fixa.
- **Acesso:** subdomínio da plataforma (ex.: `minhaloja.plataforma.com.br`).
- **Duas interfaces, um backend:**
  - Loja virtual pública (consumidores).
  - Painel administrativo protegido (proprietário).

> O produto inicial NÃO é um SaaS multi-tenant completo. A infraestrutura deve permitir associar endereço a loja, mas só existe uma empresa por enquanto. Não implemente multi-tenant além disso sem autorização.

## 2. Stack

| Camada | Tecnologia |
|---|---|
| Frontend | Flutter Web (Dart) |
| Backend | Python + FastAPI |
| Banco de dados | PostgreSQL |
| Comunicação | REST API / JSON |
| Pagamentos | Mercado Pago |
| Imagens | Serviço externo de armazenamento de objetos (a definir) |
| Testes backend | Pytest |
| Testes frontend | Flutter Test |
| Versionamento | Git |

## 3. Ordem de prioridade

Em caso de conflito, decida nesta ordem:

1. Funcionamento
2. Segurança
3. Consistência dos dados
4. Atendimento aos requisitos
5. Manutenibilidade
6. Experiência do usuário
7. Estética

## 4. Estrutura do repositório

```
App/
  AGENTS.md
  frontend/          # Flutter Web
  backend/           # FastAPI
  docs/
    00_PROCESSO_E_MISSOES.md
    01_VISAO_DO_PRODUTO.md
    02_ESCOPO_DO_MVP.md
    03_REGRAS_DE_NEGOCIO.md
    04_ARQUITETURA.md
    05_MODELO_DE_DADOS.md
    06_SEGURANCA.md
    DECISOES.md
  STATUS_DO_PROJETO.md
  Relatorio_NN.txt   # relatórios sequenciais, na raiz
  .gitignore
  .env.example
  README.md
```

A estrutura real do repositório manda. Se algo divergir deste arquivo, respeite o que já existe e avise.

### Backend (`backend/app/`)

- `api/v1/endpoints/`: recebe HTTP, valida entrada, encaminha.
- `schemas/`: formatos de entrada e saída.
- `services/`: regras de negócio (estoque, descontos, criação de pedido).
- `repositories/`: acesso aos dados.
- `models/`: entidades do banco.
- `integrations/`: serviços externos (`mercado_pago`, `shipping`, `storage`, `notifications`).
- `core/`: config, segurança, exceções, logging.
- `db/`: sessão, base, migrations.

### Frontend (`frontend/lib/`)

- Organização por funcionalidade em `features/` (storefront, products, cart, checkout, orders, payments, inventory, coupons, shipping, reports, dashboard, authentication).
- Código compartilhado em `shared/` e infraestrutura em `core/`.

## 5. Regras de ouro

### Backend é a fonte da verdade
- Nenhuma operação comercial crítica depende só do frontend.
- Recalcule no backend: preços, descontos, cupons, frete, estoque e totais.
- Nunca aceite valor de desconto, preço ou total vindo do navegador.
- Permissões administrativas são verificadas no backend em toda operação. Esconder botão no frontend não é proteção.

### Pedido e pagamento são entidades separadas
- O pedido pode existir com pagamento pendente, recusado ou em processamento.
- O pedido só é considerado pago após **webhook validado** ou **consulta confiável** ao Mercado Pago.
- O retorno do navegador à loja NÃO confirma pagamento.
- Credenciais do Mercado Pago ficam só no backend. Comece sempre em ambiente de testes.

### Estoque
- Controlado por **variação comercializável** (ex.: camiseta preta P), não só por produto.
- Toda alteração gera registro em `inventory_movements`.
- Reservas têm prazo de validade e expiração segura.
- Duas compras simultâneas não podem consumir a mesma última unidade.

### Consistência
- Use transações no banco em operações críticas.
- Aplique idempotência em operações repetíveis (webhooks, criação de pedido).
- Evite pedido duplicado e baixa de estoque duplicada.
- Itens do pedido guardam um **snapshot** (descrição, variação, preço unitário) do momento da compra.

### Segurança
- Senhas com hash apropriado (Argon2id).
- Segredos em variáveis de ambiente. Nunca no código, nunca no Git. Mantenha `.env.example` atualizado, sem valores reais.
- Consultas parametrizadas, validação de entrada, limite de requisições em endpoints sensíveis.
- Logs sem senhas, tokens ou dados de pagamento.
- HTTPS obrigatório. Dados pessoais tratados conforme a LGPD.
- Subdomínio → loja é resolvido no backend. Não confie em identificador enviado livremente pelo navegador.

### Imagens
- Arquivos ficam no armazenamento externo. O PostgreSQL guarda só metadados e referências.
- Upload e autorização passam pelo backend.

### Relatórios
- Faturamento não é lucro. Não afirme calcular lucro real sem custo de mercadoria, taxas, frete e despesas.

## 6. Como trabalhar

O processo completo (ordem de leitura, ciclo da missão, modelo do relatório `.txt` e prompts de sessão) está em `docs/00_PROCESSO_E_MISSOES.md`. Leia antes de começar.

- Trabalhe em **missões pequenas**, com escopo definido e critérios de aceitação.
- **Não implemente nada fora do escopo** sem autorização do Product Owner.
- Antes de codar, leia os arquivos relevantes de `docs/` e o `STATUS_DO_PROJETO.md`.
- Código simples. Aplique SOLID quando fizer sentido. Não crie camada ou abstração para operação simples.
- Crie testes automatizados junto com o código.
- Versione toda mudança de banco com migration.
- Alterações geradas por IA passam por revisão humana.
- Ao terminar uma missão, atualize `STATUS_DO_PROJETO.md` e gere o próximo `Relatorio_NN.txt` na raiz.
- Git e código são a referência do estado real. Documentação desatualizada não vence o código: sinalize a divergência.

## 7. Decisões pendentes (não decida sozinho)

Estes pontos NÃO estão aprovados. Se a tarefa depender de um deles, pare e pergunte. Quando uma decisão for tomada, registre em `docs/DECISOES.md`.

- Estratégia definitiva de autenticação e sessões
- ORM e ferramenta de migrations
- Serviço de armazenamento de imagens
- Provedor de cálculo de frete
- Política de reserva e expiração do estoque
- Política de cancelamento e reembolso
- Estratégia de hospedagem
- Provedor de e-mail
- Política de backup e recuperação
- Detalhes operacionais da cobrança da mensalidade

## 8. Testes

- **Unitários:** preços, descontos, cupons, frete, validação de estoque, transições de status.
- **Integração:** backend com PostgreSQL, Mercado Pago, armazenamento e frete.
- **API / fluxo completo:** autenticação, produtos, pedidos, pagamentos, compra completa.
- **Concorrência:** compras simultâneas, última unidade, webhooks repetidos, requisições duplicadas.
- Testes de banco usam **PostgreSQL real**, não só SQLite.

## 9. Fases de desenvolvimento

1. Fundação (docs, estrutura, configs, banco, testes iniciais)
2. Segurança (autenticação, sessões, proteção administrativa)
3. Catálogo (produtos, categorias, imagens, variações)
4. Estoque (saldos, movimentações, reservas, concorrência)
5. Loja (catálogo público, carrinho, checkout)
6. Comercial (pedidos, Mercado Pago, webhooks, cupons, frete)
7. Administração (dashboard, relatórios, configurações)
8. Homologação (testes completos, segurança, backups, disponibilização)

Não pule fases sem autorização.

## 10. Comandos

Preencher quando a fundação estiver pronta.

```
# Backend
# instalar dependências:
# rodar servidor:
# rodar testes:
# criar migration:

# Frontend
# instalar dependências:
# rodar web:
# rodar testes:
```

## 11. Nunca faça

- Confiar em preço, desconto ou total vindo do cliente.
- Marcar pedido como pago sem confirmação validada do provedor.
- Expor credenciais ou segredos no frontend ou no Git.
- Guardar imagens dentro do banco.
- Alterar o snapshot de itens de pedidos já criados.
- Implementar funcionalidade fora do escopo do MVP.
- Tomar decisão da seção 7 sem aprovação.

---

## Skills Técnicas Disponíveis e Limites de Utilização

As duas referências técnicas abaixo estão preparadas em `.opencode/skills/`. Consultá-las é permitido quando a tarefa justificar; **consultar não ativa, não executa e não autoriza** nenhuma ação. A existência destas Skills nunca autoriza comandos, alterações de arquivo, DDL/DML, testes ou decisões do produto.

### Hierarquia de autoridade

1. O Product Owner é a autoridade final sobre requisitos, prioridades, escopo e decisões do produto.
2. Os documentos oficiais de requisitos e decisões (`docs/DECISOES.md`, requisitos aprovados e `STATUS_DO_PROJETO.md`) determinam as regras aprovadas.
3. O código, as migrations e os testes existentes devem ser inspecionados para verificar o comportamento real.
4. Este `AGENTS.md` orienta o comportamento dos agentes, respeitando os itens anteriores.
5. As Skills são referências técnicas auxiliares, sem autoridade para alterar decisões do projeto, criar requisitos ou ampliar o escopo de uma missão.

Em caso de divergência entre uma Skill e o projeto — `AGENTS.md`, `docs/DECISOES.md`, requisitos aprovados, arquitetura implementada, migrations existentes, regras de negócio ou escopo da missão — interrompa a aplicação da recomendação, registre a divergência, explique o risco, apresente uma recomendação ao Product Owner e aguarde autorização. Não adapte o projeto automaticamente à Skill, não modifique a arquitetura para seguir recomendações genéricas e não escolha silenciosamente qual regra ignorar.

### `postgresdb` — `.opencode/skills/postgresdb/SKILL.md`

**Finalidade permitida:** referência técnica para modelagem PostgreSQL; tipos de dados e compatibilidade; chaves primárias e estrangeiras; índices e índices parciais; constraints e integridade referencial; transações e concorrência; bloqueios e consistência; consultas SQL e desempenho; migrations e evolução de schema; integridade de dados e prevenção de registros inválidos.

**Casos de uso:** revisar modelos, migrations, consultas e regras de integridade; avaliar `EXPLAIN`, índices, transações e concorrência; sinalizar divergências entre documentação e estrutura real.

**Limites obrigatórios:** a Skill não pode criar, editar ou executar migrations sem autorização expressa; executar DDL ou DML; criar, remover ou modificar tabelas, colunas, índices ou constraints por iniciativa própria; alterar dados reais ou de desenvolvimento sem autorização; executar comandos destrutivos (`DROP`, `TRUNCATE` ou equivalentes); alterar a configuração de conexão com o banco; substituir decisões de modelagem aprovadas; introduzir novos tipos sem verificar compatibilidade com código e migrations; presumir que estrutura descrita em documentação existe no banco; tratar recomendação da Skill como prova de implementação correta.

**Compatibilidade com o projeto:** dinheiro é armazenado em centavos com `Integer`, conforme D-12 e implementação atual. Não recomendar mudança indiscriminada para `BigInteger`/`BIGINT` por preferência genérica. Toda recomendação de mudança de schema deve apresentar estado atual encontrado, problema identificado, justificativa técnica, impacto nas migrations, impacto no backend e nos dados existentes, e testes necessários. A decisão de implementar pertence ao Product Owner.

### `code-review` — `.opencode/skills/code-review/SKILL.md`

**Finalidade permitida:** referência técnica para revisão de código; identificação de defeitos; vulnerabilidades e riscos de segurança; inconsistências entre camadas; violações de regras de negócio; problemas de concorrência; escritas duplicadas; falhas de autorização; regressões; cobertura e qualidade dos testes; divergências entre documentação e implementação.

**Casos de uso:** revisar diffs, commits ou mudanças fornecidas; priorizar segurança, integridade e compatibilidade arquitetural; distinguir achados confirmados de suspeitas e limitações da análise. Comandos Git de leitura continuam subordinados à autorização da missão vigente.

**Limites obrigatórios:** a Skill não pode corrigir automaticamente problemas encontrados; editar arquivos em revisão somente de leitura; executar auto-fix ou ferramentas de correção automática; criar commits, push, stash ou checkout; modificar migrations, banco de dados ou configurações; expandir o escopo da revisão; tratar suspeitas como defeitos confirmados sem evidência; classificar como vulnerabilidade confirmada algo não demonstrado; exigir refatorações estéticas sem justificativa funcional, de segurança ou manutenção; introduzir complexidade desnecessária.

**Apresentação dos achados:** toda revisão deve distinguir problema confirmado, risco potencial, recomendação de melhoria e limitação da análise. Quando possível, cada achado deve informar identificador, arquivo e localização, evidência observada, impacto, severidade justificada, recomendação e necessidade ou não de autorização para correção. Revisar código não concede autorização para corrigir os problemas encontrados.

### Regras gerais para as duas Skills

1. São referências técnicas consultivas.
2. Não são agentes autônomos.
3. Não possuem autoridade sobre o Product Owner.
4. Não podem alterar o escopo de uma missão.
5. Não podem executar comandos apenas porque suas instruções os recomendam.
6. Não podem instalar dependências, pacotes, ferramentas ou extensões.
7. Não podem acessar serviços externos ou bancos de dados sem autorização específica.
8. Não podem modificar arquivos fora do escopo autorizado.
9. Não podem substituir testes, evidências ou validação humana.
10. Não podem considerar exemplos genéricos como decisões aprovadas do projeto.

**Separação entre consulta e execução:** é permitido consultar o conteúdo de `SKILL.md` quando a tarefa justificar. Isso não autoriza executar scripts da Skill, invocar ferramentas externas, instalar dependências, executar comandos sugeridos, aplicar alterações recomendadas ou modificar o projeto. Qualquer ação que ultrapasse a consulta documental deve respeitar a autorização da missão correspondente.

**Conflito de instruções:** se uma Skill recomendar algo contrário a `AGENTS.md`, `docs/DECISOES.md`, requisitos aprovados, arquitetura implementada, migrations existentes, regras de negócio ou escopo da missão, interrompa a aplicação daquela recomendação, registre a divergência e apresente a análise ao Product Owner. Não escolha silenciosamente qual regra ignorar.
