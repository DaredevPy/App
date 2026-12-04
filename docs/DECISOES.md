# Registro de Decisões

> Versão 0.2. As opções listadas em "Pendentes" são sugestões, não decisões. Nenhum agente decide nada daqui sozinho. Quando o Product Owner decidir, mova o item para "Decididas" e informe data e justificativa.

## Pendentes

### D-03. Armazenamento de imagens
- Impacta: `09_INTEGRACOES.md`, custo.
- Opções a avaliar: serviço de objetos compatível com S3; outros.
- Status: pendente.

### D-04. Provedor de cálculo de frete
- Impacta: `09_INTEGRACOES.md`, `03_REGRAS_DE_NEGOCIO.md`.
- Opções a avaliar: API dos Correios; agregador de transportadoras.
- Status: pendente.

### D-06. Política de cancelamento e reembolso
- Impacta: `03_REGRAS_DE_NEGOCIO.md`, pagamentos.
- Perguntas: quem pode cancelar e até quando? Reembolso total ou parcial? Quem executa, o painel ou o provedor?
- Status: pendente.

### D-07. Estratégia de hospedagem
- Impacta: `10_INFRAESTRUTURA.md`, custo.
- Perguntas: frontend, backend e banco gerenciado ou servidor próprio?
- Status: pendente.

### D-08. Provedor de e-mail
- Impacta: notificações de pedido, recuperação de acesso.
- Status: pendente.

### D-09. Política de backup e recuperação
- Impacta: `06_SEGURANCA.md`, `10_INFRAESTRUTURA.md`.
- Perguntas: frequência, retenção, meta de recuperação.
- Status: pendente.

### D-10. Cobrança da mensalidade
- Impacta: escopo do MVP, regras de negócio.
- Perguntas: cobrança manual ou automática? O que acontece com inadimplência?
- Status: pendente.

### D-11. Status do pedido e transições
- Impacta: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, testes.
- Proposta inicial em `03_REGRAS_DE_NEGOCIO.md`, seção 3.
- Proposta detalhada em `11_ESTADOS_E_CICLO_DO_PEDIDO.md`, explicitamente
  pendente de aprovação: versão 0.1 (M-072, 2026-12-02) e refinamento 0.2
  (M-072A, 2026-12-03).
- Abrange: estados do pedido, estados da tentativa de pagamento, situação de
  conciliação financeira, transições permitidas e proibidas, reembolso e
  chargeback, idempotência e retenção de chaves, eventos duplicados/fora de
  ordem, coordenação com o provedor (Outbox) e conflito entre pagamento tardio e
  expiração da reserva (D-05).
- Status: pendente (proposta refinada apresentada; nenhuma transição aprovada).

### D-12. Propagação de `store_id` nas tabelas comerciais
- Impacta: `05_MODELO_DE_DADOS.md`.
- Perguntas: as tabelas de pedido, estoque e catálogo já carregam `store_id` ou isso entra em fase futura?
- Status: pendente (subitem remanescente da decisão original D-12).

## Decididas

### D-01. Autenticação e sessões
- Data: 2026-11-24
- Decisão: sessão server-side identificada por cookie seguro (HttpOnly, Secure, SameSite=Lax) no painel administrativo, com expiração, renovação e proteção CSRF.
- Justificativa: mantém o estado da sessão no backend, facilita revogação e reduz exposição de credenciais ao navegador.
- Alternativas descartadas: tokens access + refresh (JWT), por exigir estratégia adicional de revogação.
- Aprovado por: Product Owner (aprovação registrada em 2026-11-24).
- Documentos atualizados: `06_SEGURANCA.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.

### D-02. ORM e ferramenta de migrations
- Data: 2026-11-24
- Decisão: SQLAlchemy 2.x com Alembic para migrations versionadas.
- Justificativa: opção sugerida no documento, adequada a PostgreSQL e ao padrão de camadas do backend.
- Alternativas descartadas: SQL cru com migrations manuais.
- Aprovado por: Product Owner (aprovação registrada em 2026-11-24).
- Documentos atualizados: `05_MODELO_DE_DADOS.md`, `STATUS_DO_PROJETO.md`.

### D-05. Política de reserva e expiração do estoque
- Data: 2026-12-02
- Decisão: adotar reserva temporária de estoque no início do checkout, sem baixa
  definitiva imediata. No checkout, o backend verifica o estoque disponível e, se
  houver quantidade suficiente, reserva a quantidade solicitada. A reserva não
  reduz o estoque físico; ela reduz o estoque disponível pelo prazo configurado.
  O prazo inicial é de **15 minutos, configurável**, e sua compatibilidade com o
  fluxo real do provedor de pagamento deverá ser validada em missão própria.
  A reserva é convertida em baixa definitiva somente após confirmação confiável
  do pagamento, conforme RN-032. Se o pagamento não for concluído dentro do
  prazo, a reserva poderá ser liberada. Conversão, expiração e liberação devem
  ser atômicas e idempotentes: uma reserva já convertida não pode ser liberada e
  confirmações de pagamento repetidas não podem gerar baixa duplicada. O estoque
  disponível é o estoque físico menos as reservas ativas; o estoque físico nunca
  pode ficar negativo.
- Justificativa: evitar venda acima do estoque em compras simultâneas, preservar
  a baixa definitiva para o momento da confirmação do pagamento e permitir a
  liberação de unidades de pedidos não concluídos.
- Alternativas descartadas: não informadas na aprovação; este registro não
  avalia alternativas além da política aprovada.
- Aprovado por: Product Owner (aprovação registrada na missão M-071, em
  2026-12-02).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`,
  `05_MODELO_DE_DADOS.md`, `02_ESCOPO_DO_MVP.md`, `GLOSSARIO.md`, `07_API.md`
  e `09_INTEGRACOES.md`.

Conceitos:

- **Estoque físico:** quantidade existente da variação, armazenada em
  `inventory.quantity`.
- **Estoque reservado:** soma das quantidades das reservas ativas e não expiradas
  da variação.
- **Estoque disponível:** estoque físico menos estoque reservado. É o valor usado
  para decidir se uma nova compra pode ser reservada.

Regras operacionais aprovadas:

1. Ao iniciar o checkout, o sistema verifica a disponibilidade da quantidade
   solicitada.
2. Havendo disponibilidade, a quantidade é reservada temporariamente.
3. A reserva não representa baixa definitiva do estoque físico.
4. O prazo inicial da reserva é de 15 minutos, configurável; a compatibilidade
   com o fluxo real do provedor de pagamento será verificada em missão própria.
5. Após confirmação confiável do pagamento, a reserva é convertida em baixa
   definitiva.
6. Se o pagamento não for concluído dentro do prazo, a reserva poderá ser
   liberada.
7. Uma reserva expirada não poderá ser liberada novamente se já tiver sido
   convertida em baixa.
8. Confirmações de pagamento repetidas não poderão provocar baixas duplicadas.
9. O estoque disponível deverá considerar as quantidades reservadas.
10. O estoque físico não poderá ficar negativo.

Observação: a política de cancelamento e reembolso (D-06) permanece pendente e
não foi alterada por esta decisão. A implementação de reservas, expiração,
liberação e baixa após pagamento não faz parte desta missão documental.

### D-12. Modelagem de dinheiro e chaves
- Data: 2026-11-24
- Decisão: valores monetários como inteiros em centavos; chaves primárias como UUID. Nunca usar ponto flutuante para dinheiro.
- Justificativa: evita erros de arredondamento e padroniza identificadores entre as entidades.
- Alternativas descartadas: `NUMERIC` com precisão fixa; chaves primárias inteiras; ponto flutuante.
- Aprovado por: Product Owner (aprovação registrada em 2026-11-24).
- Documentos atualizados: `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.
- Observação: a questão sobre `store_id` nas tabelas comerciais continua pendente e foi registrada separadamente acima.

## Modelo de registro

```
### D-NN. Título
- Data:
- Decisão:
- Justificativa:
- Alternativas descartadas:
- Aprovado por:
- Documentos atualizados:
```
