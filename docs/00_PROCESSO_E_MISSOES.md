# 00. Processo de Desenvolvimento e Contexto para IA

> Versão 0.1. Este arquivo é a **memória do processo**: como o projeto é conduzido, como uma IA entra no contexto, como o trabalho é fracionado em missões e como cada missão é fechada com um relatório `.txt`.
> Partes marcadas **(proposta)** ainda precisam de aprovação do Product Owner.

## 1. Para que serve

- Trazer qualquer modelo de IA para dentro do contexto de produção em poucos minutos, sem depender de memória de conversa.
- Garantir que o desenvolvimento seja **iterativo e incremental**, em passos pequenos, com controle em cada etapa.
- Registrar as regras e o processo em um lugar só, versionado no Git.

A conversa com a IA é descartável. O que vale é o que está no repositório.

## 2. Ordem de leitura para quem entra no projeto

1. `AGENTS.md`: regras permanentes.
2. Este arquivo: processo e missões.
3. `STATUS_DO_PROJETO.md`: em que fase estamos e o que falta.
4. `docs/DECISOES.md`: o que está decidido e o que está pendente.
5. Os arquivos de `docs/` ligados à missão (escopo, regras, arquitetura, dados, segurança, API, integrações).
6. O último `Relatorio_*.txt` na raiz: o que a missão anterior entregou.
7. O código e o Git, que são a referência do estado real.

Se algo na documentação divergir do código, o código vence. Sinalize a divergência no relatório da missão.

## 3. Papéis

| Papel | Responsabilidade |
|---|---|
| Product Owner | Decide o produto, aprova escopo, decisões e missões |
| Scrum Master / Assistente técnico | Orienta tecnicamente, ajuda a fracionar missões, acompanha |
| Agente de IA | Executa a missão aprovada, dentro do escopo, e reporta |
| Revisor humano | Revisa tudo que a IA gerou antes de considerar pronto |

A IA **propõe e executa**. Quem **decide** é o Product Owner.

## 4. Método: iterativo e incremental

- **Incremental:** cada missão entrega um pedaço pequeno que funciona, é testado e fica no repositório.
- **Iterativo:** o resultado de cada missão alimenta a próxima. Ajustes de rota acontecem entre missões, não no meio delas.
- Uma missão por vez. Não abrir uma missão nova com a anterior pela metade.
- Ordem das fases: Fundação, Segurança, Catálogo, Estoque, Loja, Comercial, Administração, Homologação. Não pular fases sem autorização.

## 5. O que é uma missão

Uma missão é a menor unidade de trabalho que entrega valor verificável.

### 5.1. Critérios de tamanho

Uma boa missão:

- Tem **um objetivo só**, descrito em uma frase.
- Cabe em uma sessão de trabalho com a IA **(proposta)**.
- Tem critérios de aceitação que podem ser testados.
- Pode ser revisada por uma pessoa em tempo razoável.
- Pode ser desfeita com segurança (um commit ou um branch).
- Não mistura camadas sem necessidade (por exemplo, banco, API e tela de uma vez).

Se a missão parece grande, **quebre**. Sinais de missão grande: mais de um objetivo, muitos arquivos novos, "e também...", dependência de decisão pendente.

### 5.2. Identificação

- ID sequencial: `M-001`, `M-002`, `M-003`...
- Cada missão pertence a uma fase.
- A ficha da missão fica em `docs/missoes/M-NNN_nome-curto.md` **(proposta)**.

### 5.3. Estados

`Proposta` → `Aprovada` → `Em andamento` → `Em revisão` → `Concluída`

Também possíveis: `Bloqueada` (depende de decisão ou de outra missão) e `Cancelada`.

Só o Product Owner move uma missão de `Proposta` para `Aprovada` e de `Em revisão` para `Concluída`.

## 6. Ficha da missão (modelo)

```
# M-NNN. Título curto

Fase:
Estado:
Depende de: (missões e decisões)

## Objetivo
Uma frase.

## Contexto
Por que agora. Documentos relacionados.

## Escopo (entra)
- ...

## Fora do escopo (não fazer)
- ...

## Critérios de aceitação
- [ ] ...
- [ ] ...

## Testes esperados
- ...

## Arquivos prováveis
- ...

## Riscos e pontos de atenção
- ...

## Decisões envolvidas
- D-NN: status
```

## 7. Ciclo de vida da missão

### Passo 1. Preparação
- A IA lê a ordem de leitura da seção 2.
- Confirma qual é a missão, a fase e o escopo.
- Verifica se há decisão pendente que bloqueia. Se houver, **para e pergunta**.

### Passo 2. Plano
- Antes de escrever código, a IA apresenta um plano curto: o que vai fazer, quais arquivos toca, quais testes cria.
- Se o plano sair do escopo, a IA avisa.
- O Product Owner aprova o plano.

### Passo 3. Execução
- Passos pequenos, na ordem do plano.
- Código simples. Sem abstração desnecessária.
- Testes criados junto com o código.
- Migrations versionadas.
- Nada fora do escopo. Se aparecer algo útil, anota como sugestão para outra missão.

### Passo 4. Verificação
- Rodar a suíte de testes e **registrar o resultado real**.
- Conferir cada critério de aceitação.
- Conferir o checklist de segurança de `docs/06_SEGURANCA.md` quando houver endpoint, dado sensível ou integração.

### Passo 5. Revisão humana
- Revisor lê o diff completo.
- Aprova, pede ajustes ou reprova.
- Ajustes voltam ao Passo 3, dentro da mesma missão.

### Passo 6. Fechamento
- Atualizar `STATUS_DO_PROJETO.md`.
- Atualizar `docs/DECISOES.md` se alguma decisão foi tomada.
- Atualizar os documentos de `docs/` que mudaram (contratos em `07_API.md`, modelo em `05_MODELO_DE_DADOS.md`, etc.).
- Gerar o `Relatorio_0.N.txt` na raiz.
- Fazer o commit final **(proposta: um branch por missão, commits pequenos, mensagem com o ID da missão)**.
- O Product Owner marca a missão como `Concluída`.

## 8. Relatório `.txt` de cada missão

### 8.1. Regras

- Um relatório por missão concluída. Sem relatório, a missão não está fechada.
- Arquivo de **texto puro** (`.txt`), na **raiz** do repositório.
- Nome com numeração sequencial: `Relatorio_0.1.txt`, `Relatorio_0.2.txt`, `Relatorio_0.3.txt`... Um número novo a cada missão concluída, na ordem em que são fechadas.
- O relatório registra o ID da missão, para ligar os dois.
- Depois de entregue, o relatório **não é reescrito**. Se algo estiver errado, o relatório seguinte registra a correção.
- O relatório diz a **verdade**: o que foi feito, o que não foi, o que não foi testado e por quê.
- O relatório não substitui o Git nem o `STATUS_DO_PROJETO.md`. Ele conta o que aconteceu naquela missão.

### 8.2. Modelo

```
RELATORIO 0.N
=====================================================
Missão: M-NNN - Título
Fase: N - Nome da fase
Início: AAAA-MM-DD
Conclusão: AAAA-MM-DD
Executado por: (modelo de IA e versão)
Revisado por: (nome)
Status final: CONCLUÍDA | CONCLUÍDA COM RESSALVAS | NÃO CONCLUÍDA

1. OBJETIVO
   (uma frase)

2. O QUE FOI ENTREGUE
   - ...

3. O QUE FICOU DE FORA
   - ... (e por quê)

4. ARQUIVOS CRIADOS OU ALTERADOS
   - caminho/arquivo: o que mudou

5. DECISÕES
   Tomadas: D-NN - decisão e justificativa
   Surgidas (pendentes): ...

6. TESTES
   Comando executado: ...
   Resultado: N passaram, N falharam
   Não executado: ... (motivo)

7. CRITÉRIOS DE ACEITAÇÃO
   - [x] critério 1
   - [ ] critério 2 (motivo)

8. PROBLEMAS, RISCOS E DÍVIDAS TÉCNICAS
   - ...

9. DIVERGÊNCIAS ENTRE DOCUMENTAÇÃO E CÓDIGO
   - ... (ou "nenhuma")

10. COMO VERIFICAR
    - comandos para rodar e conferir

11. DOCUMENTOS ATUALIZADOS
    - ...

12. GIT
    Branch: ...
    Commits: ...

13. PRÓXIMA MISSÃO SUGERIDA
    - M-NNN - título e motivo
```

## 9. Definição de pronto e de início

### 9.1. Uma missão pode **começar** quando

- Está `Aprovada` pelo Product Owner.
- Tem objetivo, escopo, fora do escopo e critérios de aceitação.
- Nenhuma decisão pendente bloqueia.
- A missão anterior está fechada, com relatório.

### 9.2. Uma missão está **pronta** quando

- Todos os critérios de aceitação foram atendidos, ou a exceção foi registrada.
- Os testes novos existem e a suíte inteira passa.
- Nada fora do escopo foi implementado.
- Validações e regras críticas estão no backend.
- Não há segredo no código nem dado sensível em log.
- Migrations versionadas, se houve mudança de banco.
- Revisão humana concluída.
- Documentos e `STATUS_DO_PROJETO.md` atualizados.
- `Relatorio_0.N.txt` gerado.

## 10. Quando a IA deve parar e perguntar

- A tarefa depende de uma decisão pendente (`docs/DECISOES.md`).
- O pedido sai do escopo da missão.
- A documentação contradiz o código ou outro documento.
- A tarefa exige mexer em algo crítico (pagamento, estoque, autenticação) de um jeito que não está descrito.
- Um teste falha e a causa não é clara.
- Falta uma credencial, um acesso ou um dado.

Pergunta curta, com as opções e a recomendação. Não decidir sozinha.

## 11. Conduta da IA

- Seguir o `AGENTS.md`.
- Não ampliar escopo.
- Não inventar decisão nem dado. O que não sabe, pergunta.
- Não declarar "pronto" sem ter rodado os testes. Se não rodou, diz.
- Relatar erros e limitações com clareza, sem esconder.
- Preferir a solução simples.
- Não tocar em arquivos que não precisa tocar.
- Responder em português.

## 12. Missões iniciais sugeridas **(proposta)**

Fase 1, Fundação:

- **M-001:** repositório Git, `.gitignore`, `.env.example` e estrutura de pastas.
- **M-002:** backend mínimo em FastAPI, com rota de saúde (`/health`) e configuração por ambiente.
- **M-003:** frontend mínimo em Flutter Web, com rotas da loja e do painel vazias.
- **M-004:** conexão com PostgreSQL e primeira migration (depende de D-02 e D-12).
- **M-005:** testes iniciais rodando no backend e no frontend, com instruções no `README.md`.

Fase 2, Segurança (depende de D-01):

- **M-006:** modelo de usuário e papéis.
- **M-007:** login administrativo com Argon2id e sessão.
- **M-008:** proteção de rotas administrativas e limite de tentativas.

As missões das demais fases são propostas quando a fase anterior estiver fechada.

## 13. Prompts prontos

### 13.1. Abrir uma sessão (trazer a IA para o contexto)

```
Você vai atuar como agente de desenvolvimento do projeto E-commerce (loja virtual).
Responda sempre em português.

Antes de qualquer ação, leia, nesta ordem:
1. AGENTS.md
2. docs/00_PROCESSO_E_MISSOES.md
3. STATUS_DO_PROJETO.md
4. docs/DECISOES.md
5. O último Relatorio_*.txt na raiz

Depois me diga, em poucas linhas:
- em que fase estamos e qual foi a última missão concluída;
- quais decisões pendentes podem bloquear o próximo passo;
- o que você entendeu das regras que não podem ser quebradas.

Não escreva código ainda. Espere eu passar a missão.
```

### 13.2. Iniciar uma missão

```
Missão: M-NNN - título

[cole aqui a ficha da missão]

Leia os documentos de docs/ ligados a esta missão.
Antes de codar, me apresente um plano curto: o que vai fazer, quais arquivos toca,
quais testes cria e o que fica fora. Se houver decisão pendente que bloqueie, pare e pergunte.
Só comece a executar depois que eu aprovar o plano.
```

### 13.3. Fechar uma missão

```
Missão M-NNN concluída. Faça o fechamento:
1. Rode os testes e me mostre o resultado real.
2. Confira cada critério de aceitação e diga o que foi atendido e o que não foi.
3. Atualize STATUS_DO_PROJETO.md e, se for o caso, docs/DECISOES.md e os docs alterados.
4. Gere Relatorio_0.N.txt na raiz, seguindo o modelo da seção 8.2 de docs/00_PROCESSO_E_MISSOES.md.
5. Sugira a próxima missão.
Seja honesto sobre o que não foi testado ou ficou de fora.
```

### 13.4. Retomar depois de uma pausa

```
Retome o projeto. Leia AGENTS.md, docs/00_PROCESSO_E_MISSOES.md, STATUS_DO_PROJETO.md
e o último Relatorio_*.txt. Compare com o estado do Git e me diga se há alguma divergência
antes de continuarmos.
```

## 14. Manutenção deste arquivo

- Atualize quando o processo mudar. Mudança de processo é decisão do Product Owner.
- Registre a mudança abaixo.

| Versão | Data | Mudança |
|---|---|---|
| 0.1 | 2026-11-24 | Criação |
