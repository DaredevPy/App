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


### D-06. Pol\u00edtica de cancelamento e reembolso
- Data: 2026-12-08
- Status: aprovada.
- Decis\u00e3o:
  - Pronta entrega, antes do envio: reembolso total.
  - Pronta entrega, depois de entregue: arrependimento em at\u00e9 7 dias do recebimento com devolu\u00e7\u00e3o. Defeito ou erro da loja: frete de volta por conta da loja. Arrependimento puro: frete de volta por conta do cliente.
  - Personalizado, antes da produ\u00e7\u00e3o: reembolso total.
  - Personalizado, com produ\u00e7\u00e3o j\u00e1 iniciada: sem reembolso.
  - Pe\u00e7a j\u00e1 aprovada nas fotos: sem cancelamento.
- Justificativa: distinguir pronta entrega de produto personalizado e proteger o trabalho j\u00e1 iniciado/aprovado, mantendo direito do cliente antes da produ\u00e7\u00e3o e em casos de defeito/erro da loja.
- Alternativas descartadas: n\u00e3o registradas na consolida\u00e7\u00e3o.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.
- Ressalva: o texto oficial da pol\u00edtica de cancelamento para a loja depende de avalia\u00e7\u00e3o jur\u00eddica antes de publica\u00e7\u00e3o. Esta decis\u00e3o registra a regra de neg\u00f3cio aprovada; n\u00e3o substitui revis\u00e3o legal.

### D-13. Etapas de produ\u00e7\u00e3o do pedido
- Data: 2026-12-08
- Status: aprovada.
- Decis\u00e3o: sequ\u00eancia mantida: Aguardando pagamento \u2192 Pagamento confirmado \u2192 Aguardando in\u00edcio da produ\u00e7\u00e3o \u2192 Em produ\u00e7\u00e3o \u2192 Aguardando aprova\u00e7\u00e3o do cliente (quando aplic\u00e1vel) \u2192 Produ\u00e7\u00e3o conclu\u00edda \u2192 Preparando envio \u2192 Enviado \u2192 Entregue; mais cancelado e expirado.
- Justificativa: cobrir o fluxo completo de pronta entrega e personalizado, incluindo aprova\u00e7\u00e3o do cliente quando aplic\u00e1vel.
- Alternativas descartadas: n\u00e3o registradas na consolida\u00e7\u00e3o.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.
- Observa\u00e7\u00e3o: esta decis\u00e3o registra as etapas aprovadas; a formaliza\u00e7\u00e3o da m\u00e1quina de estados/transi\u00e7\u00f5es (D-11) continua pendente de aprova\u00e7\u00e3o formal.

### D-14. Frete por tabela de regi\u00e3o
- Data: 2026-12-08
- Status: aprovada.
- Decis\u00e3o:
  - Tabela pr\u00e9-definida por regi\u00e3o, valores somados na cobran\u00e7a no checkout.
  - Tabela configur\u00e1vel via card no front-end do admin (editar valor e prazo, ligar/desligar regi\u00e3o, adicionar/remover regi\u00e3o, sem c\u00f3digo e sem deploy).
  - Pedido fechado guarda o valor do frete dele (snapshot).
  - Regra de frete gr\u00e1tis configur\u00e1vel (limite \u00fanico no mesmo card).
  - CEP fora da tabela cai em "frete a consultar" e trava o checkout at\u00e9 a loja informar o valor.
  - Prazo de transporte separado do prazo de fabrica\u00e7\u00e3o.
  - Valor registrado no pedido; composi\u00e7\u00e3o do custo registrada internamente.
- Justificativa: dar controle operacional ao lojista sem deploy, com previsibilidade de cobran\u00e7a e hist\u00f3rico preservado no pedido.
- Alternativas descartadas: c\u00e1lculo autom\u00e1tico por provedor como \u00fanica fonte (provedor continua pendente em D-04).
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.

### D-15. Prorroga\u00e7\u00e3o da reserva de estoque
- Data: 2026-12-08
- Status: aprovada.
- Decis\u00e3o:
  - Pix e cart\u00e3o: 15 min iniciais + 1 prorroga\u00e7\u00e3o de 15 min (s\u00f3 se o cliente j\u00e1 iniciou o pagamento).
  - Boleto n\u00e3o segura estoque (reserva s\u00f3 ap\u00f3s compensa\u00e7\u00e3o).
  - No m\u00e1ximo 1 prorroga\u00e7\u00e3o por pedido.
- Justificativa: reduzir perda de venda por expira\u00e7\u00e3o durante pagamento j\u00e1 iniciado, sem segurar estoque indefinidamente; boleto tem compensa\u00e7\u00e3o lenta.
- Alternativas descartadas: n\u00e3o registradas na consolida\u00e7\u00e3o.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.
- Observa\u00e7\u00e3o: complementa D-05. O limite m\u00e1ximo geral da prorroga\u00e7\u00e3o de capacidade (regras operacionais al\u00e9m do pedido) continua pendente.

### D-16. Aprova\u00e7\u00e3o da pe\u00e7a personalizada
- Data: 2026-12-08
- Status: aprovada.
- Decis\u00e3o:
  - Pagamento TOTAL antes do in\u00edcio da produ\u00e7\u00e3o (nada de sinal parcial).
  - Produ\u00e7\u00e3o s\u00f3 come\u00e7a com pagamento confirmado.
  - Loja envia fotos da pe\u00e7a pronta; 1 rodada de ajustes gr\u00e1tis; 3 dias para o cliente responder; sem aprova\u00e7\u00e3o autom\u00e1tica.
  - Se n\u00e3o responder, a loja chama no WhatsApp e o pedido fica parado em "aguardando aprova\u00e7\u00e3o".
- Justificativa: evitar produ\u00e7\u00e3o sem pagamento e dar chance objetiva de ajuste sem travar indefinidamente sem registro.
- Alternativas descartadas: sinal parcial; aprova\u00e7\u00e3o autom\u00e1tica por prazo.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.

### D-17. C\u00f3digo p\u00fablico de consulta do pedido
- Data: 2026-12-08
- Status: aprovada.
- Decis\u00e3o:
  - C\u00f3digo aleat\u00f3rio de 8 caracteres (letras e n\u00fameros), nada de sequ\u00eancia.
  - V\u00e1lido at\u00e9 90 dias depois da entrega.
  - Limite de 5 tentativas erradas por hora por IP, depois bloqueio tempor\u00e1rio.
  - Mostra s\u00f3 c\u00f3digo, produto, status, \u00faltima atualiza\u00e7\u00e3o e recados importantes (sem dados pessoais).
- Justificativa: permitir consulta p\u00fablica sem expor dados pessoais e sem c\u00f3digo adivinh\u00e1vel.
- Alternativas descartadas: sequ\u00eancia num\u00e9rica; consulta sem limite de tentativas.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.

### D-18. WhatsApp: eventos e consentimento
- Data: 2026-12-08
- Status: aprovada.
- Decis\u00e3o:
  - Eventos: pagamento confirmado; produ\u00e7\u00e3o conclu\u00edda e pe\u00e7a aguardando aprova\u00e7\u00e3o (com link das fotos); pedido enviado; pedido entregue; problema (a loja pode chamar).
  - Opt-in no checkout registrado com data, hora e texto aceito.
  - Sa\u00edda respondendo "SAIR" ou na p\u00e1gina de consulta.
  - Canal s\u00f3 para atualiza\u00e7\u00e3o de pedido e resolu\u00e7\u00e3o de problema, nada de propaganda.
  - Mecanismo de envio (manual x autom\u00e1tico): N\u00c3O decidido.
- Justificativa: dar transpar\u00eancia ao cliente com consentimento registrado e canal restrito ao pedido.
- Alternativas descartadas: envio sem opt-in; uso do canal para propaganda.
- Aprovado por: Renato (2026-12-08).
- Documentos atualizados: `03_REGRAS_DE_NEGOCIO.md`, `05_MODELO_DE_DADOS.md`, `07_API.md`, `STATUS_DO_PROJETO.md`.

### D-19. Hist\u00f3rico, privacidade e reten\u00e7\u00e3o
- Data: 2026-12-08
- Status: aprovada.
- Decis\u00e3o:
  - Pedidos e notas fiscais guardados por 5 anos (obriga\u00e7\u00e3o fiscal), depois anonimizados.
  - Cliente pode pedir exclus\u00e3o dos dados dele a qualquer momento (mantendo s\u00f3 o registro fiscal anonimizado).
  - Hist\u00f3rico vis\u00edvel ao cliente na consulta p\u00fablica (sem dados pessoais) e completo no admin.
  - Auditoria registra quem mexeu em pedido e estoque.
- Justificativa: cumprir necessidade fiscal e privacidade, com hist\u00f3rico operacional e trilha de auditoria.
- Alternativas descartadas: n\u00e3o registradas na consolida\u00e7\u00e3o.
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
