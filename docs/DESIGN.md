# Design

> Versão 0.1. Rascunho. Estética é a última prioridade do projeto, depois de funcionamento, segurança, consistência, requisitos, manutenibilidade e experiência. A identidade visual definitiva é **decisão do Product Owner** e ainda não existe. Este documento entra em uso na fase da Loja.

## 1. Princípios

- Clareza antes de enfeite.
- Compra simples, com poucos passos e sem cadastro obrigatório.
- Consistência entre loja e painel, com componentes compartilhados.
- Feedback claro em toda ação: carregando, sucesso, erro.
- Acessível por teclado e com contraste adequado.
- Funciona bem no celular. Boa parte das compras acontece por ele.

## 2. Identidade visual (a definir)

- Nome e logotipo.
- Paleta de cores.
- Tipografia.
- Tom de voz dos textos.

Como a loja é de uma empresa específica, vale decidir se a identidade pertence à plataforma, ao lojista (configurável em `store_settings`) ou aos dois.

## 3. Tokens de design (proposta)

Centralizar em `frontend/lib/app/theme/`:

- Cores: primária, secundária, fundo, superfície, texto, sucesso, aviso, erro.
- Tipografia: títulos, corpo, legenda.
- Espaçamento: escala fixa (ex.: 4, 8, 12, 16, 24, 32).
- Raio de borda e sombras.

Nenhuma cor ou tamanho solto nos widgets.

## 4. Responsividade

- Layout adaptável para celular, tablet e desktop.
- Loja: prioridade para o celular.
- Painel: prioridade para o desktop, mas utilizável no tablet.
- Pontos de quebra definidos no tema **(a definir)**.

## 5. Telas da loja

- Início e catálogo com pesquisa e filtro por categoria.
- Detalhe do produto: galeria, seleção de variação, estoque disponível, botão de adicionar.
- Carrinho: itens, quantidades, cupom, resumo.
- Checkout: dados, entrega ou retirada, frete, pagamento.
- Acompanhamento do pedido.

## 6. Telas do painel

- Login.
- Dashboard com indicadores.
- Produtos: lista, formulário, variações, imagens.
- Categorias.
- Estoque: saldos e movimentações.
- Pedidos: lista, detalhe, mudança de status.
- Cupons.
- Configurações: dados comerciais e frete.
- Relatórios.

## 7. Estados de tela

Toda tela que consome dados trata:

- Carregando (indicador ou esqueleto).
- Vazio (mensagem útil, com ação sugerida).
- Erro (mensagem clara, opção de tentar de novo).
- Sucesso.

## 8. Componentes compartilhados

Em `shared/widgets` e `shared/components`:

- Botões, campos de formulário, seletor de variação, card de produto, resumo de preço, selo de status, diálogo de confirmação, mensagens de erro.

## 9. Acessibilidade

- Contraste suficiente.
- Rótulos nos campos.
- Navegação por teclado no painel.
- Textos alternativos nas imagens dos produtos.
- Mensagens de erro que não dependem só de cor.

## 10. Imagens

- Galeria com imagem principal e ordem de exibição.
- Carregamento progressivo e dimensões previsíveis para evitar saltos de layout.

## 11. Pendências

- Identidade visual da loja.
- Referências visuais aprovadas.
- Textos padrão (tom de voz, mensagens de erro).
