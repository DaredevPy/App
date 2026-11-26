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

### D-05. Política de reserva e expiração do estoque
- Impacta: `03_REGRAS_DE_NEGOCIO.md`, estoque.
- Perguntas: prazo da reserva? Reserva ao iniciar checkout ou ao criar pedido? Baixa quando? Prazo diferente por meio de pagamento (cartão, Pix, boleto)?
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
- Impacta: `03_REGRAS_DE_NEGOCIO.md`, testes.
- Proposta inicial em `03_REGRAS_DE_NEGOCIO.md`, seção 3.
- Status: pendente.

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
