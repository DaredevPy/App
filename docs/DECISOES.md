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
- Nota (2026-12-08): a regra de negócio de frete por tabela de região foi decidida (D-14). A escolha de provedor de cálculo automático/transportadora continua pendente; o MVP documentado usa tabela pré-definida configurável pelo admin.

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
- Data: 2026-12-15 (Missão 4, formalização conforme decisão do PO)
- Status: aprovada (máquina de estados do pedido, conforme abaixo). Webhook/pagamento automático, reserva D-05, agendador e reembolso continuam fora desta decisão/implementação.
- Impacta: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, testes, migrations.
- Estados (valor persistido em `snake_case`): `aguardando_pagamento` (inicial), `pagamento_confirmado`, `aguardando_inicio_producao`, `em_producao`, `aguardando_aprovacao_cliente` (quando aplicável), `producao_concluida`, `preparando_envio`, `enviado`, `entregue` (terminal), `cancelado` (terminal), `expirado` (terminal).
- Transições válidas:
  - `aguardando_pagamento` -> `pagamento_confirmado`, `cancelado`, `expirado`
  - `pagamento_confirmado` -> `aguardando_inicio_producao`, `preparando_envio` (pronta entrega pula produção), `cancelado`
  - `aguardando_inicio_producao` -> `em_producao`, `cancelado`
  - `em_producao` -> `aguardando_aprovacao_cliente`, `producao_concluida`
  - `aguardando_aprovacao_cliente` -> `em_producao` (rodada de ajuste), `producao_concluida`
  - `producao_concluida` -> `preparando_envio`
  - `preparando_envio` -> `enviado`
  - `enviado` -> `entregue`
  - `entregue`, `cancelado`, `expirado` -> nenhuma
- Regras: qualquer outra transição é inválida (409 `INVALID_STATUS_TRANSITION`, sem efeito colateral). Estado inexistente no payload = 422. Toda transição grava histórico na mesma transação (de/para, ator admin, nota opcional, data/hora). Criação do pedido grava histórico inicial (`null` -> `aguardando_pagamento`, ator sistema). Cancelamento nesta missão só antes da produção e não devolve estoque nem dinheiro (reembolso/CDC pendentes, D-06). `expirado` só sai de `aguardando_pagamento` e só por ação manual do admin (sem agendador). Nenhuma transição é disparada por gateway/webhook/relógio nesta missão.
- Backfill (migration 0013): pedidos antigos recebem `aguardando_pagamento` sem linha de histórico inventada (pagamento nunca confirmado por gateway).
- Aprovado por: Product Owner (Renato), registrado na Missão 4 (2026-12-15).
- Documentos atualizados: `docs/07_API.md`, `docs/DECISOES.md`, `STATUS_DO_PROJETO.md`.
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


### D-06. Política de cancelamento e reembolso
- Data: 2026-12-08
- Status: aprovada.
- Decisão:
  - Pronta entrega, antes do envio: reembolso total.
  - Pronta entrega, depois de entregue: arrependimento em até 7 dias do recebimento com devolução. Defeito ou erro da loja: frete de volta por conta da loja. Arrependimento puro: frete de volta por conta do cliente.
  - Personalizado, antes da produção: reembolso total.
  - Personalizado, com produção já iniciada: sem reembolso.
  - Peça já aprovada nas fotos: sem cancelamento.
- Justificativa: distinguir pronta entrega de produto personalizado e proteger o trabalho já iniciado/aprovado, mantendo direito do cliente antes da produção e em casos de defeito/erro da loja.
- Alternativas descartadas: não registradas na consolidação.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.
- Ressalva: o texto oficial da política de cancelamento para a loja depende de avaliação jurídica antes de publicação. Esta decisão registra a regra de negócio aprovada; não substitui revisão legal.

### D-13. Etapas de produção do pedido
- Data: 2026-12-08
- Status: aprovada.
- Decisão: sequência mantida: Aguardando pagamento → Pagamento confirmado → Aguardando início da produção → Em produção → Aguardando aprovação do cliente (quando aplicável) → Produção concluída → Preparando envio → Enviado → Entregue; mais cancelado e expirado.
- Justificativa: cobrir o fluxo completo de pronta entrega e personalizado, incluindo aprovação do cliente quando aplicável.
- Alternativas descartadas: não registradas na consolidação.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.
- Observação: esta decisão registra as etapas aprovadas; a formalização da máquina de estados/transições (D-11) continua pendente de aprovação formal.

### D-14. Frete por tabela de região
- Data: 2026-12-08
- Status: aprovada.
- Decisão:
  - Tabela pré-definida por região, valores somados na cobrança no checkout.
  - Tabela configurável via card no front-end do admin (editar valor e prazo, ligar/desligar região, adicionar/remover região, sem código e sem deploy).
  - Pedido fechado guarda o valor do frete dele (snapshot).
  - Regra de frete grátis configurável (limite único no mesmo card).
  - CEP fora da tabela cai em "frete a consultar" e trava o checkout até a loja informar o valor.
  - Prazo de transporte separado do prazo de fabricação.
  - Valor registrado no pedido; composição do custo registrada internamente.
- Justificativa: dar controle operacional ao lojista sem deploy, com previsibilidade de cobrança e histórico preservado no pedido.
- Alternativas descartadas: cálculo automático por provedor como única fonte (provedor continua pendente em D-04).
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.

### D-15. Prorrogação da reserva de estoque
- Data: 2026-12-08
- Status: aprovada.
- Decisão:
  - Pix e cartão: 15 min iniciais + 1 prorrogação de 15 min (só se o cliente já iniciou o pagamento).
  - Boleto não segura estoque (reserva só após compensação).
  - No máximo 1 prorrogação por pedido.
- Justificativa: reduzir perda de venda por expiração durante pagamento já iniciado, sem segurar estoque indefinidamente; boleto tem compensação lenta.
- Alternativas descartadas: não registradas na consolidação.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.
- Observação: complementa D-05. O limite máximo geral da prorrogação de capacidade (regras operacionais além do pedido) continua pendente.

### D-16. Aprovação da peça personalizada
- Data: 2026-12-08
- Status: aprovada.
- Decisão:
  - Pagamento TOTAL antes do início da produção (nada de sinal parcial).
  - Produção só começa com pagamento confirmado.
  - Loja envia fotos da peça pronta; 1 rodada de ajustes grátis; 3 dias para o cliente responder; sem aprovação automática.
  - Se não responder, a loja chama no WhatsApp e o pedido fica parado em "aguardando aprovação".
- Justificativa: evitar produção sem pagamento e dar chance objetiva de ajuste sem travar indefinidamente sem registro.
- Alternativas descartadas: sinal parcial; aprovação automática por prazo.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.

### D-17. Código público de consulta do pedido
- Data: 2026-12-08
- Status: aprovada.
- Decisão:
  - Código aleatório de 8 caracteres (letras e números), nada de sequência.
  - Válido até 90 dias depois da entrega.
  - Limite de 5 tentativas erradas por hora por IP, depois bloqueio temporário.
  - Mostra só código, produto, status, última atualização e recados importantes (sem dados pessoais).
- Justificativa: permitir consulta pública sem expor dados pessoais e sem código adivinhável.
- Alternativas descartadas: sequência numérica; consulta sem limite de tentativas.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.

### D-18. WhatsApp: eventos e consentimento
- Data: 2026-12-08
- Status: aprovada.
- Decisão:
  - Eventos: pagamento confirmado; produção concluída e peça aguardando aprovação (com link das fotos); pedido enviado; pedido entregue; problema (a loja pode chamar).
  - Opt-in no checkout registrado com data, hora e texto aceito.
  - Saída respondendo "SAIR" ou na página de consulta.
  - Canal só para atualização de pedido e resolução de problema, nada de propaganda.
  - Mecanismo de envio (manual x automático): NÃO decidido.
- Justificativa: dar transparência ao cliente com consentimento registrado e canal restrito ao pedido.
- Alternativas descartadas: envio sem opt-in; uso do canal para propaganda.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.

### D-19. Histórico, privacidade e retenção
- Data: 2026-12-08
- Status: aprovada.
- Decisão:
  - Pedidos e notas fiscais guardados por 5 anos (obrigação fiscal), depois anonimizados.
  - Cliente pode pedir exclusão dos dados dele a qualquer momento (mantendo só o registro fiscal anonimizado).
  - Histórico visível ao cliente na consulta pública (sem dados pessoais) e completo no admin.
  - Auditoria registra quem mexeu em pedido e estoque.
- Justificativa: cumprir necessidade fiscal e privacidade, com histórico operacional e trilha de auditoria.
- Alternativas descartadas: não registradas na consolidação.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.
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
