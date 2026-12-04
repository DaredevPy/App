# 11. Estados e ciclo de vida do pedido

> Versão 0.2 (2026-12-03, refinamento da M-072A sobre a versão 0.1 da M-072).
> **PROPOSTA PENDENTE DE APROVAÇÃO — D-11 NÃO DECIDIDA.**
> Este documento registra a análise e a proposta das missões M-072 e M-072A para
> a decisão **D-11 (status do pedido e transições)**, que continua **pendente**.
> Nada aqui é decisão aprovada e nada deve ser implementado antes de aprovação
> expressa do Product Owner. **D-06 (cancelamento e reembolso) também continua
> pendente** e não foi alterada por este documento. A política de estoque
> **D-05** permanece integralmente como está: reserva no checkout, baixa
> definitiva somente após confirmação confiável do pagamento, liberação na
> expiração, proibição de baixa ou liberação duplicada e estoque físico nunca
> negativo.
>
> A M-072A não implementa nada. Ela apenas refina conceitualmente a proposta,
> separa pedido, pagamento e conciliação financeira, detalha eventos, reembolso,
> chargeback, coordenação com o provedor, fulfillment e idempotência. As
> recomendações continuam dependendo do Product Owner.

## 1. Objetivo

Definir uma proposta tecnicamente precisa para:

1. separar o **estado comercial do pedido**, o **estado da tentativa de
   pagamento** e a **situação de conciliação financeira**;
2. tratar eventos de pagamento duplicados, simultâneos, fora de ordem e
   conflitantes sem presumir garantias que o provedor não oferece;
3. diferenciar **reembolso** de **chargeback** e preservar o histórico
   financeiro;
4. explicar a coordenação entre a transação PostgreSQL e as chamadas externas
   ao Mercado Pago, incluindo o padrão Transactional Outbox e seus limites;
5. reavaliar os estados de fulfillment diante do escopo atual do MVP;
6. detalhar a retenção e a reutilização de chaves de idempotência.

O documento continua sendo insumo para a decisão D-11. Ele não aprova D-11 nem
D-06 e não define política comercial de cancelamento, devolução, reembolso,
chargeback ou pagamento tardio.

## 2. Status, limites e relação com D-05/D-06

- **D-11:** pendente. Nenhuma lista de estados, matriz de transições ou regra de
  conciliação está aprovada.
- **D-06:** pendente. Este documento não decide quando cancelar, quando
  reembolsar, quem executa, quem paga taxas, o que fazer com frete ou quando
  repor estoque.
- **D-05:** aprovada e preservada. As regras de reserva, expiração, conversão,
  liberação e idempotência de estoque não são alteradas. O conflito entre
  pagamento aprovado e reserva expirada continua pendente de decisão do Product
  Owner.
- **Escopo desta missão:** documental. Não há código, modelo, migration,
  endpoint, service, repository, teste, SQL, Alembic, PostgreSQL, servidor ou
  integração com o Mercado Pago.
- **Natureza das recomendações:** técnicas e sujeitas a aprovação. Uma
  recomendação não se torna regra por estar escrita aqui.

## 3. Princípios

1. **Pedido, pagamento e conciliação são conceitos distintos.** O estado do
   pedido não é o estado do pagamento e nenhum dos dois é a situação de
   conciliação financeira.
2. **O backend é a fonte da verdade local.** Preço, estoque, status e
   confirmação de pagamento são validados no backend.
3. **Retorno do navegador nunca confirma pagamento.** Só webhook autenticado ou
   consulta confiável ao provedor confirmam (RN-032 e RN-033).
4. **O provedor é a autoridade sobre o pagamento, mas não sobre o pedido.** O
   estado financeiro confirmado no provedor orienta o pagamento; a decisão
   comercial sobre o pedido continua no backend e nas regras aprovadas.
5. **Histórico é append-only.** Correções não apagam eventos anteriores;
   reembolso e chargeback não podem fazer o pedido parecer que nunca foi pago.
6. **Não existe garantia de entrega única, ordenada ou imediata de webhooks.**
   O desenho deve assumir duplicidade, atraso, reentrega e possível
   indisponibilidade do provedor. Qualquer garantia específica do Mercado Pago
   deve ser confirmada na documentação vigente e no ambiente de testes antes de
   ser usada como premissa.
7. **Idempotência não é o mesmo que conciliação.** Idempotência evita repetir
   efeitos; conciliação descobre e resolve divergências que já aconteceram.
8. **D-05 manda no estoque.** Reserva não é baixa; baixa só após confirmação
   confiável do pagamento; estoque físico nunca negativo; conversão e liberação
   não podem ocorrer duas vezes.

## 4. As dimensões do modelo

A proposta separa quatro dimensões. Elas se relacionam, mas não são a mesma
coisa e não devem ser fundidas em uma única coluna de status.

| Dimensão | Pergunta que responde | Exemplo | Onde vive conceitualmente |
|---|---|---|---|
| **Estado comercial do pedido** | Em que ponto do ciclo comercial o pedido está? | `aguardando_pagamento`, `pago`, `cancelado` | `orders.status` (futuro) |
| **Estado da tentativa de pagamento** | Em que ponto está esta tentativa específica? | `pendente`, `aprovado`, `recusado` | `payments.status` (futuro) |
| **Situação de conciliação financeira** | Existe divergência ou exceção financeira pendente? | `pagamento_aprovado_sem_reserva`, `evento_conflitante` | ocorrência de conciliação (futuro) |
| **Situação de fulfillment** | O pedido foi separado, enviado, retirado ou concluído? | `em_preparacao`, `enviado` | dimensão separada (futuro; ver seção 8) |

Consequências da separação:

- Uma tentativa recusada **não** cria um estado de pedido "recusado"; o pedido
  continua em `aguardando_pagamento` enquanto houver nova tentativa possível,
  ou vai para `expirado`/`cancelado` conforme D-05/D-06.
- Um reembolso ou chargeback **não** rebaixa o pedido para "não pago"; ele
  registra uma operação financeira posterior e, se necessário, abre uma
  ocorrência de conciliação.
- Uma ocorrência de conciliação **não** é um estado do pedido. Ela pode existir
  enquanto o pedido está `pago`, `expirado` ou `aguardando_pagamento`.
- O fulfillment **não** deve ser usado para representar pagamento. Um pedido
  pode ser entregue e depois sofrer chargeback; são dimensões diferentes.

## 5. Estado comercial do pedido (proposta revisada)

### 5.1. Núcleo proposto

| Estado | Significado | Terminal? | Observação |
|---|---|---|---|
| `criado` | Pedido persistido, mas a intenção de pagamento ainda não foi confirmada como criada no provedor. | Não | Cobre falha na criação do pagamento sem perder o pedido. |
| `aguardando_pagamento` | Tentativa de pagamento registrada e aguardando confirmação confiável. A reserva pode estar ativa ou já ter expirado. | Não | Estado operacional principal entre checkout e confirmação. |
| `pago` | Pagamento aprovado de forma confiável foi registrado. | Não para a operação; sim para a progressão normal de pagamento | **Refinamento da M-072A:** `pago` significa confirmação financeira, não conversão de estoque nem fulfillment. A conversão da reserva continua obrigatória antes de separar/enviar (D-05) e pode virar ocorrência de conciliação se falhar. |
| `expirado` | Prazo da reserva vencido sem pagamento confirmado; reserva liberada. | Sim no fluxo normal | Cumpre D-05. Uma aprovação posterior não deve reabrir o pedido silenciosamente: abre conciliação e depende de decisão do Product Owner. |
| `cancelado` | Pedido cancelado antes da confirmação do pagamento, conforme D-06. | Sim | Regras exatas dependem de D-06. |

Estados removidos ou reclassificados nesta revisão:

- **`pagamento_tardio` deixa de ser proposto como estado comercial do pedido.**
  Ele é substituído pela combinação: pagamento `aprovado` + ocorrência de
  conciliação `pagamento_aprovado_sem_reserva` (ou equivalente). A justificativa
  está na seção 5.2.
- **`reembolsado` e `parcialmente_reembolsado` não são propostos como estados do
  pedido nesta versão.** Recomenda-se representá-los como operações e situação
  financeira derivada. Se D-06 decidir que devem ser estados comerciais, isso
  será uma decisão posterior e explícita.
- **Estados de fulfillment** não fazem parte do núcleo comercial nesta versão
  (seção 8).

### 5.2. Ponto 1 — `pagamento_tardio`: estado do pedido ou conciliação?

O problema: quando um pagamento é aprovado depois do vencimento da reserva, o
dinheiro entrou, mas o estoque pode ter sido liberado e até vendido. A M-072
criou o estado `pagamento_tardio` para não perder o fato financeiro. A revisão
humana apontou que esse estado mistura duas coisas: a situação comercial do
pedido e a pendência de conciliação financeira/estoque.

**Alternativa A — manter `pagamento_tardio` como estado do pedido.**

- Vantagens: visibilidade imediata na listagem de pedidos; simplicidade de
  consulta; um único lugar para a exceção.
- Desvantagens: o estado comercial passa a depender de um evento financeiro e
  de uma condição de estoque; fica ambíguo se o pedido "está pago" ou não; a
  transição posterior para `pago`, `reembolsado` ou `cancelado` precisa de
  regras comerciais ainda não aprovadas; tende a crescer com novas exceções
  (reembolso parcial, chargeback, divergência de valor).
- Riscos: relatórios e telas tratam `pagamento_tardio` como "não pago" ou como
  "pago" de forma inconsistente; o estado vira depósito de casos diferentes.

**Alternativa B — remover do pedido e representar como conciliação.**

- O pedido assume o estado comercial que reflete o fato principal: se o
  pagamento foi confirmado, `pago`; se não foi, permanece `expirado`,
  `aguardando_pagamento` ou `cancelado`.
- A exceção é registrada em uma ocorrência de conciliação com tipo, origem,
  evidência, responsável e resolução.
- Vantagens: separa fato comercial de pendência operacional; permite várias
  ocorrências simultâneas (por exemplo, pagamento aprovado sem reserva **e**
  valor divergente); não contamina a máquina de estados; facilita relatórios
  ("pedidos pagos", "pendências de conciliação").
- Desvantagens: exige uma entidade/processo de conciliação e treinamento
  operacional; a listagem simples de pedidos precisa de indicador auxiliar para
  mostrar a pendência; aumenta o número de conceitos.
- Riscos: se a conciliação não for bem visível, a equipe pode não perceber o
  problema; exige alerta e fila de trabalho.

**Alternativa C — manter um estado mínimo de exceção, mas separar o financeiro.**

- Criar, por exemplo, `pago_sem_reserva` como estado do pedido e manter a
  conciliação separada.
- Vantagens: visibilidade imediata sem usar o nome `pagamento_tardio`.
- Desvantagens: ainda mistura estoque com estado comercial; cria mais um estado
  terminal/não terminal para aprovar; pode ser desnecessário se a conciliação
  for visível.

**Recomendação técnica (pendente de aprovação): Alternativa B.**

1. `pagamento_tardio` não entra na lista canônica de estados do pedido.
2. O pagamento aprovado é registrado na tentativa de pagamento como `aprovado`.
3. A impossibilidade de converter a reserva (ou qualquer conflito de estoque)
   abre uma ocorrência de conciliação do tipo `pagamento_aprovado_sem_reserva`.
4. O pedido só é considerado `pago` se a confirmação financeira for válida. A
   decisão de aceitar, recomprar estoque, reembolsar ou cancelar continua
   dependendo do Product Owner e de D-06.
5. O pedido não sofre baixa de estoque sem reserva convertida; a D-05 continua
   valendo.
6. Se o Product Owner preferir a Alternativa A ou C, a proposta aceita a
   decisão, mas o modelo de conciliação continua necessário para os demais
   casos (evento conflitante, valor divergente, chargeback etc.).

Essa recomendação **não** decide o conflito comercial. Ela apenas impede que um
estado de pedido carregue, ao mesmo tempo, fato financeiro, exceção de estoque e
pendência operacional.

### 5.3. Semântica de `pago`

A M-072 dizia que `pago` significava "pagamento aprovado + reserva convertida em
baixa". A M-072A propõe separar:

- **Confirmação financeira:** pagamento `aprovado` de forma confiável.
- **Conversão de estoque:** reserva convertida em baixa, conforme D-05.
- **Fulfillment:** separação, envio ou retirada (seção 8).

Se a conversão de estoque falhar após uma aprovação válida, o pedido não deixa
de ter recebido pagamento. O problema é de estoque/conciliação, não de
existência do pagamento. Por isso a recomendação é que `pago` represente a
confirmação financeira e que a pendência de estoque seja visível em separado.

Riscos dessa semântica:

- Um pedido `pago` pode ainda não ser separável/enviável. Telas e relatórios
  precisam distinguir "pago" de "pronto para fulfillment".
- A operação pode interpretar `pago` como "tudo resolvido". É necessário um
  indicador de conciliação/estoque.
- Se o Product Owner preferir que `pago` só exista quando o estoque também está
  garantido, a Alternativa A/C volta a ser necessária e o conflito de pagamento
  tardio precisa de um estado explícito.

Nenhuma das duas semânticas está aprovada.

## 6. Estado da tentativa de pagamento (proposta revisada)

### 6.1. Tentativas e estados

Cada tentativa de pagamento é um registro próprio. Um pedido pode ter várias
tentativas ao longo do tempo, mas no máximo uma tentativa ativa por vez. Uma
recusa encerra aquela tentativa; não reabre o mesmo registro.

| Estado | Significado | Terminal? | Observação |
|---|---|---|---|
| `pendente` | Tentativa registrada localmente, ainda sem confirmação de criação/aceitação no provedor. | Não | Pode preceder o envio ou aguardar ação do cliente. |
| `em_processamento` | Provedor recebeu e está analisando (cartão, Pix, boleto, mediação). | Não | A reserva deve continuar ativa enquanto houver perspectiva real de confirmação, respeitando D-05. |
| `aprovado` | Pagamento confirmado de forma confiável. | Sim para a progressão da tentativa | Habilita a conversão da reserva, se ainda possível. Reembolso/chargeback posteriores não apagam essa aprovação. |
| `recusado` | Provedor recusou o pagamento. | Sim | Nova tentativa cria outro registro. |
| `cancelado` | Tentativa cancelada antes da aprovação. | Sim | Pode liberar a reserva conforme D-05/D-06. |
| `expirado` | Tentativa expirou sem aprovação (por exemplo, Pix/boleto vencido). | Sim | Proposto nesta revisão para não confundir expiração da tentativa com recusa. |

Não são propostos como estados da tentativa:

- `reembolsado`: é uma **operação financeira** posterior, com valor e
  identificador próprios. A tentativa continua `aprovado`; a situação
  financeira derivada passa a "reembolso parcial" ou "reembolsado".
- `estornado`/chargeback: é uma **contestação** posterior. A tentativa continua
  `aprovado`; a contestação tem registro, status e valores próprios.
- `in_mediation`: é uma situação de disputa/mediação, não uma progressão normal
  do pagamento. Deve ser registrada como ocorrência de chargeback/conciliação.

### 6.2. Situação financeira derivada

Além do estado da tentativa, a proposta prevê uma **situação financeira
derivada**, calculada a partir do pagamento aprovado e das operações de
reversão:

| Situação derivada | Como é obtida | Uso |
|---|---|---|
| `sem_reversao` | Pagamento aprovado e nenhum reembolso/chargeback registrado. | Situação normal. |
| `reembolso_parcial` | Soma dos reembolsos confirmados maior que zero e menor que o valor aprovado. | Relatórios e atendimento. |
| `reembolsado` | Soma dos reembolsos confirmados igual ao valor aprovado. | Situação financeira final do valor. |
| `chargeback_em_analise` | Contestação aberta ou em mediação. | Alerta e bloqueio operacional conforme D-06. |
| `chargeback_confirmado` | Contestação perdida/confirmada pelo provedor. | Perda financeira registrada. |
| `chargeback_recusado` | Contestação encerrada a favor da loja. | Nenhuma perda adicional. |

Essa situação é **derivada** e não substitui o histórico. Ela não deve ser
gravada como se fosse um estado da tentativa, porque reembolsos parciais
posteriores podem alterá-la sem apagar a aprovação original.

### 6.3. Mapeamento proposto do Mercado Pago

| Status do provedor | Leitura proposta |
|---|---|
| `pending` | Tentativa `pendente`. |
| `in_process`, `authorized` | Tentativa `em_processamento`. |
| `approved` | Tentativa `aprovado`. |
| `rejected` | Tentativa `recusado`. |
| `cancelled` | Tentativa `cancelado`. |
| `refunded` | Tentativa permanece `aprovado`; registrar operação de reembolso e atualizar a situação financeira derivada. |
| `charged_back` | Tentativa permanece `aprovado`; abrir ocorrência de chargeback/conciliação. |
| `in_mediation` | Abrir/atualizar ocorrência de disputa/mediação; não tratar como simples `em_processamento`. |

O mapeamento é proposta técnica. Os meios de pagamento do MVP (cartão, Pix,
boleto) e o comportamento exato de cada status ainda dependem de validação na
integração real. Não se presume que o provedor envie todos os status, na ordem
correta ou uma única vez.

## 7. Situação de conciliação financeira (novo)

### 7.1. Conceito

Uma **ocorrência de conciliação** é um registro de divergência ou exceção que
exige análise humana ou processamento controlado. Ela não é um estado do pedido
nem um estado da tentativa. Pode existir enquanto o pedido está em qualquer
estado compatível.

Campos conceituais (sem implementação):

- identificador da ocorrência;
- pedido e tentativa de pagamento relacionados, quando existirem;
- tipo da ocorrência;
- origem da detecção (webhook, consulta ao provedor, rotina de conciliação,
  operação administrativa);
- evidências (identificador do evento, status local, status do provedor,
  valores, datas);
- status da ocorrência;
- prioridade/severidade;
- histórico de análise e resolução (append-only);
- responsável e data de resolução;
- resultado: aceita, corrigida, reembolsada, cancelada, escalada ou descartada
  com justificativa.

### 7.2. Tipos propostos

| Tipo | Quando ocorre | Efeito imediato |
|---|---|---|
| `pagamento_aprovado_sem_reserva` | Aprovação válida, mas a reserva já expirou/foi liberada ou não há estoque para converter. | Nenhuma baixa automática; pedido e pagamento ficam registrados; decisão pendente. |
| `evento_conflitante` | Mesmo identificador de evento com conteúdo diferente, ou evento local incompatível com o provedor. | Não aplicar automaticamente; consultar o provedor. |
| `evento_fora_de_ordem_nao_resolvido` | Evento antigo chega depois de um mais recente e a consulta não esclarece o estado. | Preservar histórico; abrir análise. |
| `pagamento_orfao_no_provedor` | O provedor tem pagamento que a aplicação não registrou. | Não criar pedido automaticamente; localizar referência e conciliar. |
| `pagamento_local_sem_registro_no_provedor` | A aplicação tem tentativa que o provedor não reconhece. | Não confirmar; consultar e abrir análise. |
| `valor_divergente` | Valor aprovado, reembolsado ou contestado difere do esperado. | Não aplicar reversão automática. |
| `reembolso_divergente` | Reembolso local e do provedor não coincidem em valor, status ou identificador. | Abrir análise; não duplicar reembolso. |
| `chargeback` | Contestação iniciada pelo titular do meio de pagamento. | Registrar e acompanhar; efeito comercial conforme D-06. |
| `duplicidade_suspeita` | Indícios de pedido, pagamento ou reembolso duplicado. | Bloquear efeitos adicionais e investigar. |
| `falha_de_comunicacao` | Falha persistente ao criar consultar ou reverter pagamento. | Retentativa controlada; escalar se exceder o limite. |
| `reserva_nao_convertida` | Pagamento aprovado, mas conversão da reserva falhou por erro técnico. | Reprocessar de forma idempotente; se não resolver, conciliação. |

### 7.3. Status propostos

| Status | Significado |
|---|---|
| `aberta` | Detectada e ainda não analisada. |
| `em_analise` | Em investigação pela operação. |
| `aguardando_provedor` | Depende de resposta/consulta ao provedor. |
| `resolvida` | Tratada, com resultado e justificativa registrados. |
| `descartada` | Falso positivo ou duplicidade sem efeito, com justificativa. |

Uma ocorrência resolvida não deve ser apagada. Se houver novo fato, cria-se
nova ocorrência ou um novo registro de análise, preservando o histórico.

## 8. Ponto 5 — estados de fulfillment

### 8.1. Estados avaliados

- `em_preparacao`
- `enviado`
- `pronto_para_retirada`
- `concluido`

### 8.2. Situação atual do MVP

O escopo prevê entrega própria, retirada e frete (RF-F01 a RF-F03), mas o
código atual não possui endereço, modalidade de entrega, frete, shipment,
rastreamento ou atualização de pedido pelo painel. O checkout termina na
criação do pedido; não há pagamento nem fulfillment. Criar esses estados agora
seria uma máquina de estados sem operação real por trás.

Além disso, fulfillment tem regras próprias que ainda não existem:

- quem pode mover o pedido e com qual permissão;
- quando a separação começa e termina;
- o que acontece com envio parcial;
- como tratar devolução, extravio, recusa e reenvio;
- como o frete e o prazo se relacionam com o status;
- o que acontece se houver chargeback depois da entrega;
- como conciliar retirada presencial sem transportadora.

### 8.3. Alternativas

**Alternativa A — incluir os quatro estados agora, no mesmo ciclo do pedido.**

- Vantagens: visão completa em uma única máquina; tela de acompanhamento mais
  rica desde o início.
- Desvantagens: aumenta o escopo de D-11; exige regras operacionais ainda não
  aprovadas; mistura pagamento, logística e histórico; atrasa a definição do
  núcleo comercial.
- Riscos: estados sem transição real; permissões improvisadas; `concluido`
  tratado como encerramento financeiro, impedindo reembolso/chargeback
  posteriores.

**Alternativa B — adiar fulfillment e tratá-lo como dimensão separada.**

- D-11 define apenas o ciclo comercial/financeiro (criado, aguardando pagamento,
  pago, expirado, cancelado).
- Fulfillment entra em missão posterior, com estados, permissões, datas e
  integração de entrega próprios.
- Vantagens: mantém o MVP menor; evita complexidade prematura; permite evoluir
  sem reabrir as regras financeiras; `concluido` deixa de ser confundido com
  "financeiramente encerrado".
- Desvantagens: a tela de acompanhamento fica mais simples no início; a
  operação logística continua manual/fora do sistema até a missão própria.
- Riscos: pressão para improvisar status fora do modelo; necessidade de
  comunicação clara de que o MVP não rastreia envio.

**Alternativa C — incluir um subconjunto mínimo (`em_preparacao` e `concluido`).**

- Vantagens: dá algum acompanhamento sem os quatro estados.
- Desvantagens: ainda exige regras de quem move e quando; `concluido` continua
  ambíguo entre entrega e encerramento financeiro; pode virar estado incompleto
  que precisa ser refeito.
- Riscos: inconsistência entre retirada e envio; dificuldade de migrar depois.

### 8.4. Recomendação técnica (pendente de aprovação)

**Alternativa B: adiar os quatro estados de fulfillment para uma missão
posterior e modelá-los como dimensão separada do ciclo comercial.**

- Não excluir a evolução futura: os nomes podem ser reservados como referência,
  mas não entram na lista canônica de D-11 agora.
- Quando entrarem, `concluido` deve significar "entregue/retirado", não
  "financeiramente encerrado". Reembolso e chargeback posteriores continuam
  possíveis e não podem ser bloqueados por esse estado.
- A decisão final é do Product Owner. Se ele optar por incluir agora, as regras
  de permissão, transição e exceção precisam ser aprovadas junto.

## 9. Transições do pedido (proposta revisada)

### 9.1. Permitidas

| De | Para | Evento | Condição |
|---|---|---|---|
| `criado` | `aguardando_pagamento` | Tentativa de pagamento registrada/criada no provedor | Referência externa ou confirmação de criação; respeitando idempotência. |
| `criado` | `cancelado` | Cancelamento antes do pagamento | D-06. |
| `criado` | `expirado` | Reserva venceu antes de o pagamento ser iniciado | D-05. |
| `aguardando_pagamento` | `pago` | Pagamento aprovado confiável | Confirmação validada; conversão de estoque tratada separadamente. |
| `aguardando_pagamento` | `expirado` | Prazo da reserva vencido sem aprovação | D-05; libera a reserva. |
| `aguardando_pagamento` | `cancelado` | Cancelamento antes da aprovação | D-06. |
| `expirado` | `pago` | Aprovação tardia válida | **Condicionada à decisão do Product Owner** sobre pagamento tardio; abre conciliação `pagamento_aprovado_sem_reserva`. Não converte estoque automaticamente. |
| `pago` | `reembolsado` (se D-06 criar estado) | Reembolso total confirmado | D-06; alternativa à situação financeira derivada. |
| `pago` | `parcialmente_reembolsado` (se D-06 criar estado) | Reembolso parcial confirmado | D-06; alternativa à situação financeira derivada. |

Observações:

- **Não há transição `aguardando_pagamento` → `pagamento_tardio`** nesta versão,
  porque `pagamento_tardio` deixou de ser estado do pedido.
- **Recusa de pagamento não muda o estado do pedido** para um estado de recusa.
  O pedido continua `aguardando_pagamento` até nova tentativa, expiração ou
  cancelamento.
- **Chargeback e reembolso não rebaixam `pago` para "não pago".** Eles são
  operações financeiras; se D-06 decidir que também alteram o estado comercial,
  isso precisa ser explicitado e aprovado.
- **Fulfillment não aparece nesta matriz** nesta versão (seção 8).

### 9.2. Proibidas

| De | Para | Motivo |
|---|---|---|
| `pago` | `criado`, `aguardando_pagamento`, `expirado` | Pedido pago não volta a não pago. |
| `expirado` | `aguardando_pagamento` | Reativar reserva antiga esconde o conflito; usar conciliação. |
| `cancelado` | qualquer estado | Terminal; nova compra exige novo pedido. |
| `expirado` | `pago` sem confirmação válida e sem conciliação | Não inventar pagamento nem baixa de estoque. |
| `pago` | `pago` por evento duplicado | Idempotência; não gerar efeito duplicado. |
| qualquer | qualquer | Transição disparada apenas pelo retorno do navegador. |
| qualquer | qualquer | Transição sem evento validado ou sem idempotência. |
| qualquer | qualquer | Transição que provoque baixa de estoque duplicada. |
| qualquer | qualquer | Transição que trate reembolso/chargeback como se o pagamento nunca tivesse existido. |

## 10. Operações financeiras: reembolso e chargeback

### 10.1. Ponto 3 — distinção conceitual

| Aspecto | Reembolso | Chargeback |
|---|---|---|
| Origem | Operação de devolução de valores, iniciada pela loja/admin ou pelo fluxo de cancelamento. | Contestação financeira iniciada pelo titular do meio de pagamento. |
| Controle | A loja decide e executa conforme D-06. | O titular/provedor inicia; a loja responde e acompanha. |
| Valor | Pode ser total ou parcial. | Normalmente total ou o valor contestado; pode haver parcialidade conforme o provedor. |
| Certeza | A loja comanda a operação, mas depende da confirmação do provedor. | A loja não comanda o início; depende do prazo e da análise do provedor. |
| Efeito no pagamento | O pagamento aprovado continua registrado; o valor reembolsado é abatido. | O pagamento aprovado continua registrado; a contestação pode reverter o valor. |
| Efeito no pedido | Não rebaixa automaticamente; D-06 decide o efeito comercial. | Não rebaixa automaticamente; D-06 decide o efeito comercial e de fulfillment. |
| Representação proposta | Operação/evento `refund` vinculado ao pagamento, com valor, status e identificador externo. | Ocorrência/evento `chargeback` vinculado ao pagamento, com status, valor e histórico. |
| Relatórios | Faturamento bruto, reembolsos e líquido devem ser distinguidos. | Perda por chargeback deve ser distinta de reembolso voluntário. |

### 10.2. Por que não usar um único estado `estornado`

Usar `estornado` para reembolso e chargeback mistura naturezas diferentes:

- reembolso é uma devolução comandada pela loja;
- chargeback é uma disputa iniciada pelo titular;
- o prazo, o risco, a evidência e a responsabilidade são distintos;
- um chargeback pode ser revertido a favor da loja; um reembolso confirmado não
  "volta atrás";
- relatórios precisam separar devolução voluntária de perda por disputa.

### 10.3. Alternativas de representação

**Alternativa A — estados do pedido (`reembolsado`, `parcialmente_reembolsado`,
`estornado`).**

- Vantagens: simples para telas e filtros.
- Desvantagens: perde a distinção entre reembolso e chargeback; um pedido pode
  ter reembolso parcial e chargeback ao mesmo tempo; o estado não representa
  valores; dificulta histórico.

**Alternativa B — estados do pagamento.**

- Vantagens: fica próximo do fato financeiro.
- Desvantagens: a tentativa aprovada deixa de existir como fato; perde-se a
  noção de "foi pago e depois revertido"; reembolsos parciais múltiplos não
  cabem bem em um único estado; chargeback e reembolso continuam misturados se
  usarem o mesmo campo.

**Alternativa C — operações/eventos vinculados ao pagamento + situação
financeira derivada.**

- Vantagens: preserva o histórico; permite múltiplos reembolsos parciais;
  separa reembolso de chargeback; permite relatórios de valor bruto, reembolsado
  e perdido; não reescreve o passado.
- Desvantagens: exige mais registros e agregação; telas precisam calcular ou
  consultar a situação derivada; aumenta a complexidade do modelo.
- Riscos: se a agregação não for consistente, relatórios divergem; exige
  idempotência em cada operação.

**Recomendação técnica (pendente de aprovação): Alternativa C.**

- Registrar cada reembolso como operação com identificador próprio, valor,
  motivo, status, identificador externo e vínculo com o pagamento.
- Registrar cada chargeback como ocorrência/operação própria, com status,
  valores, prazos e evidências.
- Manter o pagamento `aprovado` como fato histórico.
- Calcular a situação financeira derivada (seção 6.2) para relatórios e telas.
- Não definir política de quando reembolsar, quanto reembolsar, quem paga taxas
  ou o que fazer com o estoque: isso é D-06.

### 10.4. Reembolso total e parcial

- **Total:** soma dos reembolsos confirmados igual ao valor aprovado. A situação
  derivada passa a `reembolsado`. O pedido não deve ser tratado como "nunca
  pago"; o histórico mantém a aprovação.
- **Parcial:** um ou mais reembolsos somam menos que o valor aprovado. A situação
  derivada passa a `reembolso_parcial`. Não repor estoque automaticamente;
  D-06 decide.
- **Múltiplos reembolsos:** cada um é uma operação distinta; a soma nunca pode
  exceder o valor aprovado (ou o valor elegível conforme D-06/provedor).
- **Idempotência:** cada operação de reembolso precisa de chave própria para não
  duplicar devolução em caso de repetição ou timeout.

### 10.5. Chargeback

- O chargeback não é uma decisão da loja; é uma contestação externa.
- Deve ser registrado mesmo que a loja vença a disputa.
- Status possíveis (proposta): `aberto`, `em_analise`, `em_mediacao`,
  `ganho_pela_loja`, `perdido_pela_loja`, `cancelado`.
- O valor contestado e o valor efetivamente perdido podem ser diferentes;
  registrar ambos quando o provedor informar.
- O efeito no fulfillment e a eventual suspensão de envio dependem de D-06.
- Não presumir prazo, reversibilidade ou garantia do provedor; validar na
  integração real.

## 11. Ponto 2 — eventos duplicados, simultâneos e fora de ordem

### 11.1. Por que uma lista linear de precedência não basta

A M-072 propôs:

```
pendente < em_processamento < recusado/cancelado < aprovado < reembolsado/estornado
```

Essa lista ajuda a explicar alguns casos, mas não representa corretamente todos
os acontecimentos financeiros:

- uma tentativa recusada seguida de outra aprovada não é "upgrade" da mesma
  tentativa; são registros diferentes;
- um evento antigo pode chegar depois de um mais recente e não ser
  necessariamente inválido;
- eventos duplicados e simultâneos não são resolvidos por precedência;
- reembolso e chargeback são operações posteriores, não degraus de uma mesma
  escada;
- o provedor pode ter um estado confirmado diferente do último evento recebido;
- a ordem de recebimento local não é a ordem dos fatos no provedor.

### 11.2. Identidade e evidências mínimas

A validação deve considerar, no mínimo:

1. **Identificador da tentativa de pagamento** (interno e/ou referência
   externa), para não misturar tentativas diferentes do mesmo pedido.
2. **Identificador único do evento do provedor**, para deduplicar.
3. **Tipo do evento/operação** (status de pagamento, reembolso, chargeback,
   mediação etc.).
4. **Estado financeiro confirmado no provedor**, obtido por consulta confiável
   quando necessário.
5. **Histórico de processamento local**: quando o evento foi recebido, quando foi
   processado, qual foi o resultado e quais transições ele provocou.
6. **Valores** (aprovado, reembolsado, contestado, perdido) e moeda.
7. **Datas do provedor** (ocorrência) e **datas locais** (recebimento e
   processamento), sem confundir umas com as outras.

### 11.3. Cenários mínimos

| Cenário | Tratamento proposto | Automático ou conciliação? |
|---|---|---|
| Duas tentativas: uma recusada, outra aprovada | Registros distintos. A recusa permanece terminal naquela tentativa; a aprovação da nova tentativa confirma o pedido. Não reabrir a recusada. | Automático, se a nova tentativa e o evento forem válidos. |
| Evento antigo recebido depois de um mais recente | Comparar com o estado confirmado no provedor. Se o estado local já reflete o fato mais recente, registrar o evento antigo como histórico e não retroceder. Se o provedor indicar fato não aplicado, aplicar a transição válida. Se não for possível confirmar, abrir conciliação. | Automático somente com confirmação do provedor; caso contrário, conciliação. |
| Evento duplicado (mesmo id, mesmo conteúdo) | Responder sucesso; não repetir efeito; registrar apenas a reentrega. | Automático. |
| Evento duplicado (mesmo id, conteúdo diferente) | Registrar inconsistência; consultar o provedor; não aplicar automaticamente; abrir conciliação. | Conciliação. |
| Dois eventos simultâneos para a mesma tentativa | Constraint única/atualização condicional garantem que apenas um efeito seja aplicado; o outro é tratado como repetição ou conflito. | Automático para o vencedor; o perdedor vira no-op ou conciliação se divergir. |
| Pagamento aprovado seguido de reembolso | Registrar operação de reembolso; manter a aprovação; atualizar a situação financeira derivada. Validar valor e identificador. | Automático para registrar; efeito comercial conforme D-06. |
| Pagamento aprovado seguido de chargeback | Registrar ocorrência de chargeback; manter a aprovação; acompanhar o status; não tratar como "nunca pago". | Registro automático; decisão comercial/fulfillment conforme D-06. |
| Conflito entre aplicação e provedor | O estado confirmado no provedor prevalece para o pagamento, desde que a consulta seja autenticada e confiável; o histórico local é preservado. Divergência não explicada abre conciliação. | Conciliação quando não houver regra automática segura. |
| Evento de pagamento desconhecido | Não criar pedido nem confirmar pagamento; localizar por referência externa; abrir conciliação. | Conciliação. |
| Valor divergente | Não aplicar reembolso/chargeback; abrir conciliação. | Conciliação. |
| Evento de status repetido sem mudança | Não alterar nada; registrar recebimento. | Automático. |

### 11.4. Regras de decisão

Processamento automático é permitido quando **todas** as condições abaixo forem
verdadeiras:

- o evento foi autenticado;
- o identificador do evento é único e ainda não foi processado com outro
  conteúdo;
- a tentativa de pagamento é conhecida e pertence ao pedido;
- o tipo de evento é conhecido;
- a transição é permitida para aquela tentativa;
- os valores são compatíveis com o pagamento;
- não há conflito com um estado confirmado mais recente no provedor;
- a operação é idempotente e usa atualização condicional/constraint;
- o efeito não depende de decisão comercial pendente (D-06).

Deve ir para conciliação quando:

- o evento é desconhecido ou não pode ser vinculado a uma tentativa;
- o mesmo identificador aparece com conteúdo diferente;
- o valor diverge;
- o provedor e a aplicação discordam e a consulta não resolve;
- o evento é antigo e a consulta ao provedor não confirma qual é o estado atual;
- há indício de duplicidade de pedido, pagamento ou reembolso;
- o efeito depende de política de cancelamento, reembolso, chargeback,
  fulfillment ou pagamento tardio ainda não aprovada;
- a conversão da reserva falha por falta de estoque ou erro técnico;
- a operação excede o limite de retentativas automáticas.

### 11.5. O que não presumir sobre o provedor

- Não presumir entrega exatamente uma vez.
- Não presumir ordem de entrega.
- Não presumir entrega imediata.
- Não presumir que todo evento traz o estado completo do pagamento.
- Não presumir que a ausência de webhook significa ausência de pagamento.
- Não presumir que a assinatura, o identificador ou o formato do payload serão
  sempre iguais entre versões da API.
- Não presumir que o provedor oferece chave de idempotência em todas as
  operações; se oferecer, usar; se não, usar referência única e conciliação.
- Não presumir que uma consulta ao provedor estará sempre disponível; prever
  retentativa e conciliação posterior.

Essas premissas devem ser verificadas na documentação vigente e no ambiente de
testes do Mercado Pago antes da implementação.

## 12. Ponto 4 — coordenação entre PostgreSQL e Mercado Pago

### 12.1. O problema fundamental

Uma chamada HTTP ao Mercado Pago **não participa da transação PostgreSQL**. O
banco pode confirmar (commit) e a chamada externa falhar; a chamada externa pode
ter sucesso e o banco falhar antes de registrar o resultado. Não existe commit
distribuído entre os dois. Portanto, o sistema precisa conviver com estados
temporariamente divergentes e reconciliá-los.

### 12.2. Janelas de falha

| Situação | O que pode acontecer | Consequência | Mitigação conceitual |
|---|---|---|---|
| Pedido e reserva registrados; falha ao criar pagamento no provedor | Banco tem pedido/reserva; provedor não tem pagamento. | Pedido fica em `criado`/`aguardando_pagamento` sem cobrança. | Outbox com comando de criação; retentativa; se persistir, cancelar/expirar conforme política. |
| Provedor cria o pagamento; aplicação falha antes de registrar o resultado | Provedor tem pagamento; banco não tem referência. | Pagamento órfão no provedor; risco de cobrança sem pedido vinculado. | Referência externa única/idempotência na criação; conciliação por referência; nunca criar segunda cobrança às cegas. |
| Webhook chega antes da atualização esperada pela aplicação | Evento recebido antes de o pagamento local estar visível. | Evento pode ser perdido se processado no mesmo instante. | Inbox/event store; processar depois; consultar provedor; vínculo por referência. |
| Webhook entregue novamente | Mesmo evento chega mais de uma vez. | Efeito duplicado se não houver deduplicação. | Identificador único do evento + constraint; resposta idempotente. |
| Aplicação reinicia durante o processamento | Processo morre entre leitura, chamada e gravação. | Trabalho fica pela metade; evento pode ser reprocessado. | Estado persistido; outbox/inbox; processamento idempotente; retomada. |
| Provedor indisponível ou lento | Timeout, 5xx, conexão interrompida. | Resultado incerto; pode ter havido efeito externo. | Retentativa com backoff; consulta posterior; conciliação; não repetir cegamente operação não idempotente. |
| Evento conflitante ou valor divergente | Provedor e banco discordam. | Estado local pode ficar incorreto. | Não sobrescrever; abrir conciliação; consultar provedor; preservar evidências. |

### 12.3. Transactional Outbox: o que resolve e o que não resolve

**Ideia conceitual:** na mesma transação local que grava o pedido, a reserva e a
tentativa de pagamento, grava-se também um registro de "comando pendente" na
outbox (por exemplo, "criar pagamento no provedor"). Um processo separado lê a
outbox e executa a chamada externa. Se a transação local falhar, o comando não
existe; se ela confirmar, o comando existe e poderá ser retentado.

**O que a Outbox ajuda a resolver:**

- evita perder a intenção de chamar o provedor quando o banco confirma;
- evita chamar o provedor antes de o estado local estar consistente;
- permite retentativa controlada e rastreável;
- separa a resposta rápida ao usuário do trabalho externo;
- cria trilha de auditoria do que foi planejado e do que foi executado.

**O que a Outbox não resolve:**

- não torna a chamada externa atômica com o banco;
- não garante que o provedor execute a operação exatamente uma vez;
- não garante ordem de eventos;
- não autentica webhooks;
- não impede pagamento órfão se o provedor criar algo e a resposta se perder;
- não decide o que fazer com pagamento tardio, reembolso ou chargeback;
- não substitui idempotência no provedor, deduplicação de eventos, consulta de
  estado e conciliação;
- não corrige divergência de valores ou de estoque.

**Conclusão:** Outbox é uma peça útil, não uma solução universal de consistência.

### 12.4. Fluxo conceitual proposto

1. **Checkout (transação local):** validar carrinho, recalcular valores, criar
   pedido `criado`, criar reserva ativa (D-05) e registrar a tentativa de
   pagamento `pendente` com uma referência interna idempotente. Gravar na mesma
   transação um comando de outbox "criar pagamento".
2. **Despacho da outbox:** um processo separado lê o comando, chama o provedor
   com a referência/chave idempotente (se suportada) e registra o resultado.
   Sucesso: grava identificador externo e atualiza a tentativa. Falha transitória:
   retenta com backoff. Falha definitiva: marca para conciliação/alerta.
3. **Confirmação do pedido:** quando o pagamento é confirmado, aplicar a
   transição de forma condicional e idempotente. A conversão da reserva em baixa
   ocorre na mesma transação local que registra a confirmação, respeitando D-05.
   Se a reserva não puder ser convertida, registrar a confirmação financeira e
   abrir ocorrência de conciliação; não debitar estoque sem reserva.
4. **Webhook:** validar autenticidade; gravar o evento bruto em uma inbox/event
   store com identificador único; responder rápido; processar de forma
   assíncrona e idempotente. Se o pagamento local ainda não existir, consultar o
   provedor e vincular por referência; se não for possível, conciliação.
5. **Processamento:** deduplicar, consultar o provedor quando necessário,
   validar tentativa/tipo/valor, aplicar transições permitidas e registrar
   histórico. Eventos ambíguos não são aplicados automaticamente.
6. **Conciliação periódica:** comparar tentativas pendentes/ambíguas e
   operações financeiras com o provedor; detectar órfãos, divergências e
   eventos não processados; abrir ocorrências e permitir resolução.
7. **Retentativas controladas:** classificar erros transitórios (timeout, 5xx,
   conexão) como retentáveis e erros de validação como não retentáveis; usar
   backoff, limite, jitter e alerta; nunca repetir operação não idempotente sem
   verificar o estado externo.
8. **Auditoria:** registrar comando, tentativa, resultado, correlation ID e
   evidências, sem dados sensíveis de pagamento.

Nada disso foi implementado. O fluxo é conceitual e não define tabelas, filas,
workers ou bibliotecas.

### 12.5. Consequências para o desenho

- O frontend não deve esperar a confirmação do provedor para receber o pedido;
  ele recebe o pedido criado e o estado "aguardando pagamento".
- O webhook deve ser rápido e não fazer trabalho pesado na requisição.
- A confirmação do pagamento não pode depender do retorno do navegador.
- A baixa de estoque deve ocorrer na transação local de confirmação, não na
  chamada externa.
- A ausência de webhook não pode ser tratada como ausência de pagamento; a
  conciliação consulta o provedor.
- O sistema deve suportar reentrega e reprocessamento sem duplicar efeitos.

## 13. Integração com D-05 e o conflito de pagamento tardio

### 13.1. D-05 preservada

As regras abaixo permanecem exatamente como aprovadas e não são alteradas por
esta proposta:

1. Reserva temporária no início do checkout.
2. Prazo inicial de 15 minutos, configurável.
3. A reserva não reduz o estoque físico; reduz o disponível.
4. Baixa definitiva somente após confirmação confiável do pagamento.
5. Liberação quando a reserva expirar sem pagamento.
6. Reserva já convertida não pode ser liberada.
7. Confirmação repetida não gera baixa duplicada.
8. Estoque disponível = físico - reservas ativas.
9. Estoque físico nunca negativo.

### 13.2. Fluxo proposto

1. **Checkout:** validar carrinho, recalcular valores, criar pedido `criado`,
   reserva ativa com `expires_at = agora + prazo configurável` e tentativa de
   pagamento, em transação local; usar outbox para a chamada externa.
2. **Pagamento iniciado:** pedido passa a `aguardando_pagamento`.
3. **Confirmação antes do vencimento:** validar o evento, converter a reserva
   ativa em baixa de forma atômica, registrar movimentação e histórico, e mudar
   o pedido para `pago`.
4. **Vencimento sem confirmação:** liberar a reserva ativa, registrar a
   liberação (sem alterar o físico) e mudar o pedido para `expirado`.
5. **Confirmação tardia:** registrar o pagamento como `aprovado`; não converter
   estoque automaticamente; abrir conciliação `pagamento_aprovado_sem_reserva`.
   A decisão de aceitar, recomprar estoque, reembolsar ou cancelar é do Product
   Owner/D-06. O pedido pode assumir `pago` conforme a semântica aprovada, mas
   não pode ser separado/enviado sem estoque reservado.

### 13.3. Alternativas para o conflito (sem decidir)

**Alternativa A — aceitar e tentar recomprar estoque.**

- Ao aprovar, tentar converter a reserva; se já liberada, tentar reservar
  novamente o estoque disponível de forma atômica.
- Se conseguir: pedido `pago` e estoque debitado.
- Se não conseguir: manter o pagamento registrado e abrir conciliação; reembolso
  depende de D-06.
- Riscos: pagamento aprovado sem produto; reembolso; experiência ruim; taxa do
  provedor; oversell se a recompra não for atômica.

**Alternativa B — recusar/estornar automaticamente após o vencimento.**

- Qualquer aprovação tardia é estornada e o pedido permanece `expirado`.
- Riscos: cliente pagou e não recebe; depende de D-06 e das regras do provedor;
  custo de estorno; prazo de devolução; imagem da loja.

**Alternativa C — estender a reserva ou usar janela de tolerância.**

- Não liberar a reserva enquanto o pagamento estiver `em_processamento`; ou
  manter uma janela adicional após o vencimento antes de liberar.
- Riscos: estoque preso por mais tempo; ainda existe um limite; exige job de
  expiração confiável; pode reduzir disponibilidade em pico.

**Alternativa D — permitir venda sem estoque (backorder).**

- Aceitar o pagamento e entregar depois.
- Riscos: contraria D-05 (estoque físico nunca negativo) e o objetivo da
  reserva; exige política comercial e logística que não existem.

### 13.4. Recomendação técnica (pendente de aprovação)

Recomenda-se a combinação **A + C moderada**, com conciliação explícita:

1. Não liberar uma reserva enquanto o pagamento associado estiver
   `em_processamento` ou em estado que indique confirmação iminente, respeitando
   um limite máximo de segurança a ser aprovado.
2. Na aprovação, tentar a conversão atômica da reserva. Se ela já tiver sido
   liberada, tentar reobter o estoque disponível de forma atômica.
3. Se a reobtenção falhar, não debitar estoque e registrar a confirmação
   financeira; abrir conciliação `pagamento_aprovado_sem_reserva`.
4. O reembolso, total ou parcial, e quem assume custos/taxas continuam
   dependendo de D-06.
5. O pedido não é separado/enviado sem estoque reservado e sem decisão
   comercial sobre o caso.

Essa recomendação não decide o conflito. O Product Owner precisa aprovar:

- se pagamento tardio é aceito, recusado ou tratado caso a caso;
- se existe janela de tolerância e qual é;
- se o pedido pode ser marcado `pago` antes da resolução do estoque;
- quem executa o reembolso e quem assume taxas;
- o que acontece se o estoque não puder ser reobtido;
- o que acontece com o fulfillment e a comunicação ao cliente.

## 14. Alternativas para D-06 (sem decidir)

D-06 continua pendente. As opções abaixo são apenas análise e não alteram a
decisão.

### 14.1. Cancelamento antes do pagamento

- Quem pode cancelar: cliente, administrador ou ambos.
- Até quando: enquanto o pedido estiver `criado` ou `aguardando_pagamento`.
- Efeito: liberar a reserva; pedido `cancelado`; sem reembolso.
- Risco: cancelamento concorrente com aprovação; exige transição condicional.

### 14.2. Cancelamento depois do pagamento

- Antes do fulfillment: reembolso total; estoque conforme o caso.
- Depois do envio: depende de devolução; reembolso após recebimento e
  conferência.
- Quem executa: painel administrativo ou provedor; recomendação é registrar a
  intenção no backend e executar via API do provedor, com idempotência.
- Risco: reembolso sem devolução; devolução sem reembolso; custo de frete.

### 14.3. Reembolso total ou parcial

- Total: situação financeira `reembolsado`; não conta como faturamento; reposição
  de estoque somente após devolução física confirmada, se D-06 assim decidir.
- Parcial: valor devolvido sem necessariamente repor estoque; operação
  financeira distinta, não estado do pedido nesta proposta.
- Risco: reembolso parcial sem critério; relatórios precisam distinguir
  faturamento bruto, reembolsos, chargebacks e líquido.

### 14.4. Chargeback

- Não é cancelamento voluntário; é contestação externa.
- Pode exigir resposta, evidências e prazo do provedor.
- Pode afetar fulfillment, estoque e relatórios.
- A política de suspensão, reenvio, cobrança e comunicação é D-06.
- Risco: tratar chargeback como reembolso e perder prazo/evidência.

### 14.5. Reposição de estoque

- Repor apenas após confirmação do reembolso e, quando houver devolução física,
  após conferência.
- Registrar movimentação própria (por exemplo, `devolucao`) e auditoria.
- Nunca repor duas vezes; nunca deixar o físico negativo.
- Risco: repor item danificado; repor antes de receber; divergência de saldo.

## 15. Ponto 6 — idempotência, retenção e reutilização de chaves

### 15.1. Dois problemas diferentes

| Problema | Quem gera a chave | O que evita | Retenção típica |
|---|---|---|---|
| **Idempotência da criação do pedido** | Cliente/checkout, por tentativa de compra. | Pedido duplicado e baixa duplicada por repetição da requisição. | Enquanto o cliente puder repetir a mesma tentativa; prazo a definir. |
| **Deduplicação de eventos do provedor** | Provedor, por evento. | Efeito duplicado por webhook repetido. | Longa, para auditoria e reprocessamento; independente da chave do pedido. |

A chave de idempotência do pedido **não** deve ser usada para deduplicar
webhooks, e o identificador do evento do provedor **não** deve ser usado como
chave de criação de pedido. São escopos, ciclos de vida e riscos diferentes.

### 15.2. Chave de criação do pedido

Proposta conceitual:

- Cabeçalho `Idempotency-Key` gerado pelo cliente por tentativa de compra.
- Escopo: loja + operação (`checkout`) + chave.
- Guardar **hash da chave** e **hash do payload canônico**, não
  necessariamente o payload completo, para reduzir exposição de dados pessoais.
- Guardar o resultado: status HTTP, referência ao pedido e um resumo da
  resposta; não é necessário guardar o corpo inteiro se o pedido puder ser
  reconstruído.
- Unique constraint no banco para impedir duas execuções concorrentes.
- Estado da chave: `em_processamento`, `concluida`, `falha_retentavel`,
  `falha_definitiva` (nomenclatura a validar).
- A chave só pode ser reutilizada com o **mesmo payload**. Payload diferente é
  conflito.

Comportamento proposto:

| Situação | Comportamento |
|---|---|
| Mesma chave e mesmo payload, requisição concluída | Retornar o mesmo pedido/resposta original; não criar outro pedido; não debitar estoque de novo. |
| Mesma chave e payload diferente | Retornar conflito (por exemplo, 409 `IDEMPOTENCY_KEY_REUSED`); não executar; registrar tentativa. |
| Mesma chave, primeira requisição ainda em processamento | Não executar em paralelo; retornar "em processamento" (409/425 ou equivalente) ou aguardar de forma controlada; nunca criar dois pedidos. |
| Repetição após resposta perdida | A chave persistida permite devolver o resultado; o cliente não precisa criar novo pedido. |
| Repetição após reinicialização da aplicação | A chave está no banco, não na memória; o comportamento é o mesmo. |
| Repetição depois da expiração da retenção | A chave deixa de ser reconhecida; uma nova requisição pode criar outro pedido. O cliente deve usar uma chave nova por tentativa; a retenção precisa cobrir o intervalo realista de retentativa. |
| Duas requisições simultâneas com a mesma chave | Unique constraint/transação garante um vencedor; o perdedor lê o resultado concluído ou retorna "em processamento"; nunca duas criações. |
| Falha transitória durante o processamento | A chave pode permitir retentativa segura; definir se o estado fica `falha_retentavel` e se a mesma chave pode ser repetida. |
| Falha definitiva (validação, conflito) | Retornar o erro; a chave não deve ser reutilizada com outro payload; registrar o resultado. |

### 15.3. Alternativas de retenção das chaves

| Alternativa | Vantagens | Desvantagens | Riscos |
|---|---|---|---|
| **A. Curta (24–48 h)** | Simples; pouco armazenamento; limpeza fácil. | Pode expirar antes de uma retentativa legítima (fim de semana, falha longa). | Pedido duplicado após a expiração; cliente reenvia no dia seguinte. |
| **B. Média (7 dias)** | Cobre a maioria das retentativas e indisponibilidades; armazenamento moderado. | Ainda pode ser curta para férias/feriados/incidentes longos. | Duplicidade em retentativa tardia. |
| **C. Longa (30 dias)** | Boa proteção; cobre a maior parte dos casos operacionais. | Mais armazenamento e dados; exige rotina de limpeza. | Custo e complexidade; ainda não é infinita. |
| **D. Muito longa (90 dias–1 ano)** | Alta proteção contra duplicidade; útil para auditoria. | Armazenamento maior; retenção de dados pessoais exige cuidado/LGPD; limpeza mais complexa. | Custo; necessidade de política de privacidade. |
| **E. Permanente/tombstone** | Máxima proteção; nunca reutiliza a chave. | Crescimento sem limite; exige arquivamento; não é prático para payload completo. | Custo operacional; privacidade; consultas lentas. |
| **F. TTL configurável + arquivamento** | Flexível; permite ajustar sem mudar código; pode arquivar apenas hash/referência. | Exige configuração, job de limpeza e monitoramento; a decisão do prazo continua necessária. | Configuração errada; expiração precoce ou retenção excessiva. |

**Recomendação técnica (pendente de aprovação): Alternativa F, com prazo
configurável e mínimo documentado.**

- Não escolher um prazo definitivo sem aprovação do Product Owner.
- O prazo deve cobrir, no mínimo, o intervalo realista de retentativa do
  cliente e uma janela operacional de incidentes.
- Guardar somente o necessário (hash da chave, hash do payload, referência ao
  pedido, status e timestamps), reduzindo dados pessoais.
- Separar a retenção da chave da retenção do pedido: o pedido e seu histórico
  têm prazo próprio, maior.
- Criar rotina de limpeza e métrica de chaves expiradas/reutilizadas.
- Documentar claramente o comportamento após a expiração: a chave antiga não
  protege mais; o cliente deve usar uma chave nova por tentativa.

### 15.4. Idempotência das operações financeiras

Além do checkout, precisam de idempotência própria:

- criação de pagamento no provedor (chave/referência única, se suportada);
- confirmação de pagamento (identificador do evento + atualização condicional);
- reembolso (chave própria por operação; valor e pagamento vinculados);
- chargeback (identificador do provedor; atualização de status idempotente);
- conversão e liberação de reserva (D-05);
- incremento de cupom (atualização condicional/constraint).

Nenhuma dessas operações deve depender apenas de uma consulta prévia ("já
existe?") sem constraint/atualização condicional, porque duas execuções
simultâneas podem passar pela consulta ao mesmo tempo.

### 15.5. Deduplicação de eventos do provedor

- Identificador único do evento por provedor, com constraint única.
- Retenção longa o suficiente para auditoria e reprocessamento; não usar o prazo
  da chave de checkout.
- Guardar payload bruto somente se necessário e com cuidado de segurança/LGPD;
  no mínimo, guardar hash, tipo, status, datas e resultado.
- Evento repetido responde sucesso e não repete efeito.
- Evento com mesmo id e conteúdo diferente não é descartado silenciosamente:
  registrar inconsistência e abrir conciliação.
- A deduplicação não substitui a consulta ao provedor nem a conciliação.

## 16. Modelagem mínima futura (proposta, não implementada)

Nada desta seção foi criado. É apenas referência conceitual para uma missão
futura, condicionada à aprovação de D-11 e D-06.

- `orders`: status comercial com constraint, `status_updated_at` e, se aprovado,
  `expires_at`/`reserved_until`; sem misturar fulfillment.
- `order_status_history`: pedido, estado anterior, estado novo, motivo, origem,
  ator e data; append-only.
- `payments`: pedido, provedor, identificador externo único por provedor, valor,
  meio, status da tentativa, datas; uma linha por tentativa.
- `payment_events`: identificador externo único, pagamento, tipo, payload/hash,
  recebido em, processado em, resultado; inbox/event store.
- `refunds`: pagamento, valor, motivo, status, identificador externo, datas;
  permite múltiplos reembolsos parciais.
- `chargebacks`/`disputes`: pagamento, valor contestado, valor perdido, status,
  prazo, evidências, identificador externo.
- `reconciliation_cases`: pedido, pagamento, tipo, status, prioridade,
  evidências, histórico de análise e resolução.
- `stock_reservations`: pedido, variação, quantidade, status, expira em,
  convertida em, liberada em (D-05).
- `idempotency_keys`: escopo, hash da chave, hash do payload, pedido, status,
  validade, resultado; unique constraint.
- `outbox`/`inbox`: comandos pendentes e eventos recebidos; processamento
  idempotente, retentativas e estado.
- Constraints: status válido; identificador externo único; valores não
  negativos; nenhuma quantidade negativa; nenhuma transição proibida aplicada
  pelo serviço/banco.

## 17. Divergências entre esta proposta, a documentação e o código

| Item | Documentação | Código atual |
|---|---|---|
| Status do pedido | D-11 pendente; RN-020 fala em pedido "pendente"; proposta revisada usa `criado`/`aguardando_pagamento` | `orders` não tem coluna de status (models/order.py e migration 0010) |
| Histórico de status | `order_status_history` previsto em 05_MODELO_DE_DADOS.md | Não existe |
| Pagamento | `payments` e `payment_events` previstos | Não existem; `integrations/mercado_pago` só tem `.gitkeep` |
| Reembolso/chargeback | Proposta em D-11/D-06 | Não existem tabelas nem operações |
| Conciliação | Proposta nesta versão | Não existe |
| Webhook | 07_API.md e 09_INTEGRACOES.md descrevem | Não existe rota nem validação |
| Outbox/inbox | Proposta conceitual nesta versão | Não existem |
| Reserva de estoque | D-05 aprovada; `stock_reservations` previsto | Não existe; checkout debita direto (services/order.py:70) |
| Estoque disponível | D-05: físico menos reservas | Carrinho compara `stock.quantity` (services/cart.py:56) |
| Idempotência de checkout | 07_API.md exige `Idempotency-Key` | Não existe; endpoint é `/store/checkout` |
| Fulfillment | RF-F01/F02 previstos; proposta de adiar | Não existe endereço, frete, shipment ou atualização de pedido |
| Faturamento | Relatórios devem considerar vendas aprovadas | `services/report.py` soma todos os pedidos |
| Nomenclatura | Proposta separa `criado` e `aguardando_pagamento` | RN-020 usa um único "pendente" |
| D-06 | Pendente | Sem cancelamento/reembolso |
| D-12 | Duplicidade pré-existente (store_id x dinheiro) | Não corrigida nesta missão |

## 18. Questões que precisam de decisão do Product Owner

1. Aprovar, alterar ou rejeitar a lista de estados do pedido (seção 5),
   incluindo a remoção de `pagamento_tardio` e a semântica de `pago`.
2. Aprovar, alterar ou rejeitar a lista de estados da tentativa de pagamento
   (seção 6) e o mapeamento do Mercado Pago.
3. Aprovar o modelo de conciliação financeira (seção 7): tipos, status,
   responsáveis e visibilidade operacional.
4. Aprovar o tratamento de reembolso e chargeback como operações/eventos
   vinculados ao pagamento (seção 10), ou decidir outra representação.
5. Aprovar a matriz de transições permitidas e proibidas (seção 9), incluindo a
   transição condicional `expirado` → `pago`.
6. Escolher o tratamento do pagamento tardio (alternativas A, B, C ou outra),
   incluindo janela de tolerância, semântica de `pago`, responsabilidade pelo
   reembolso e o que acontece se não houver estoque.
7. Decidir se os estados de fulfillment entram agora ou em missão posterior
   (seção 8); a recomendação é adiar.
8. Confirmar as chaves de idempotência, o escopo, o comportamento em conflito e
   o prazo de retenção (seção 15). Nenhum prazo definitivo foi escolhido.
9. Aprovar a direção conceitual de Outbox/inbox, retentativas e conciliação
   periódica (seção 12), sem implementação nesta missão.
10. Decidir D-06 separadamente: cancelamento, reembolso total/parcial,
    chargeback, quem executa, prazos, taxas e reposição de estoque.
11. Decidir se `reembolsado`/`parcialmente_reembolsado` são estados do pedido ou
    situação financeira derivada (recomendação: derivada).
12. Confirmar se o pedido pode ser marcado `pago` antes da resolução de estoque
    ou se `pago` exige reserva convertida.

## 19. O que esta proposta entrega e o que não entrega

Entrega:

- Separação explícita entre estado do pedido, estado da tentativa de pagamento,
  conciliação financeira e fulfillment.
- Reavaliação de `pagamento_tardio` com alternativas e recomendação.
- Distinção entre reembolso e chargeback, com preservação do histórico.
- Tratamento de eventos duplicados, simultâneos, fora de ordem e conflitantes,
  com critérios de automação e conciliação.
- Explicação da coordenação PostgreSQL/Mercado Pago, janelas de falha e limites
  da Transactional Outbox.
- Recomendação sobre fulfillment no MVP.
- Detalhamento da idempotência de checkout e da deduplicação de eventos, com
  alternativas de retenção.
- Preservação integral de D-05 e manutenção de D-06/D-11 como pendentes.
- Divergências entre proposta, documentação e código.

Não entrega:

- Implementação de estados, modelos, migrations, endpoints ou serviços.
- Implementação de Outbox, workers, filas, retentativas ou conciliação.
- Integração com o Mercado Pago.
- Política comercial de cancelamento, reembolso, chargeback ou pagamento
  tardio.
- Aprovação de D-11 ou D-06.
- Alteração de D-05.
- Correção da duplicidade D-12.
- Testes, SQL, Alembic, PostgreSQL ou Mercado Pago.
- Commits ou push.
