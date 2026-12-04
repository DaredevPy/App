# Glossário

> Versão 0.1. Termos usados no projeto. Quando um termo mudar de sentido, atualize aqui primeiro. Agentes de IA devem usar estes termos exatamente com estes significados.

## Negócio

- **Loja:** a loja virtual pública de uma empresa, acessada por subdomínio.
- **Empresa:** o cliente da plataforma. No produto inicial existe uma só.
- **Administrador / Proprietário:** quem opera o painel administrativo.
- **Consumidor / Cliente:** quem compra na loja. Pode ser **visitante** (sem cadastro).
- **Mensalidade:** cobrança fixa da empresa pela plataforma. Detalhes pendentes.
- **Product Owner:** responsável pelas decisões de produto.
- **MVP:** primeira versão utilizável, com o escopo mínimo aprovado.

## Catálogo

- **Produto:** item de catálogo (ex.: camiseta básica). Tem categoria, descrição e imagens.
- **Categoria:** agrupador de produtos.
- **Variação:** combinação comercializável de um produto (ex.: camiseta preta tamanho P). Tem identificação própria e estoque próprio.
- **Imagem do produto:** foto guardada no armazenamento externo. O banco guarda só metadados.
- **Arquivamento:** retirar um produto de venda sem apagar o histórico.

## Estoque

- **Estoque físico:** quantidade existente de uma variação, sem descontar reservas.
- **Estoque reservado:** soma das reservas ativas e não expiradas de uma variação.
- **Estoque disponível:** estoque físico menos estoque reservado. É o valor usado para decidir se uma nova compra pode ser reservada.
- **Saldo:** termo genérico para quantidade de estoque. Quando usado sem qualificação, refere-se ao estoque físico; prefira "estoque físico", "estoque reservado" ou "estoque disponível".
- **Movimentação:** registro de qualquer mudança de estoque (entrada, saída manual, baixa, liberação).
- **Reserva:** separação temporária de unidades durante o checkout, com prazo inicial configurável de 15 minutos (D-05). Não é baixa definitiva.
- **Baixa:** redução definitiva do estoque físico após confirmação confiável do pagamento (D-05).
- **Liberação:** remoção de uma reserva ativa por expiração (D-05) ou cancelamento (D-06, pendente), devolvendo as unidades ao estoque disponível sem alterar o estoque físico.
- **Estoque baixo:** estoque físico abaixo de um limite que gera alerta.

## Pedido e pagamento

- **Pedido:** registro da compra. Existe mesmo com pagamento pendente.
- **Item do pedido:** linha do pedido, com **snapshot** dos dados comerciais.
- **Snapshot:** cópia da descrição, variação e preço unitário no momento da compra. Não muda se o cadastro mudar depois.
- **Histórico de status:** sequência de mudanças de status do pedido.
- **Pagamento:** cobrança associada ao pedido. Entidade separada do pedido.
- **Estado do pedido:** situação do pedido no ciclo de vida (criado, aguardando pagamento, pago, expirado, cancelado etc.). Proposta pendente em D-11.
- **Estado do pagamento:** situação de uma tentativa de pagamento (pendente, em processamento, aprovado, recusado, cancelado, estornado, reembolsado). Não é sinônimo de estado do pedido.
- **Pagamento tardio:** pagamento aprovado após o vencimento da reserva; exige conciliação e não provoca baixa automática (proposta D-11).
- **Evento de pagamento:** notificação recebida do provedor, guardada para auditoria.
- **Webhook:** chamada que o Mercado Pago faz ao backend para avisar mudança de pagamento.
- **Idempotência:** propriedade de uma operação que, repetida, não gera efeito duplicado.

## Cupons e entrega

- **Cupom:** regra de desconto (percentual ou valor fixo) com validade e limites.
- **Resgate de cupom:** uso registrado de um cupom em um pedido.
- **Frete:** custo de entrega.
- **Entrega própria:** a empresa entrega e define a regra de cobrança.
- **Retirada na loja:** consumidor retira no estabelecimento, sem frete.
- **Cotação de frete:** consulta de preço e prazo a serviço externo (Correios, transportadoras).

## Relatórios

- **Faturamento bruto:** soma das vendas aprovadas no período.
- **Lucro:** faturamento menos custo de mercadoria, taxas, frete e despesas. O MVP **não** calcula lucro.

## Processo

- **Missão:** unidade pequena de trabalho, com escopo, critérios de aceitação e testes.
- **Relatório de missão:** arquivo `Relatorio_NN.txt` na raiz, gerado ao fim de cada missão.
- **Subdomínio:** endereço da loja na plataforma (ex.: `minhaloja.plataforma.com.br`).
