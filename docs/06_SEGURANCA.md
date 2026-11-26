# 06. Segurança

> Versão 0.1. Baseada no Relatório Técnico v1.0. Estratégia de autenticação e sessões conforme D-01 (decidida).

## 1. Princípio

Segurança vem logo depois de funcionamento na ordem de prioridade do projeto. Toda proteção crítica fica no backend. O frontend nunca é barreira de segurança.

## 2. Autenticação

- Login administrativo.
- Senhas com hash apropriado, como **Argon2id**.
- Sessões seguras, com expiração.
- Proteção contra tentativas abusivas de login (limite de tentativas, atraso progressivo ou bloqueio temporário).
- Estratégia definitiva: D-01 - sessão server-side em cookie HttpOnly, Secure em produção e SameSite=Lax, com expiração por TTL e inatividade.

## 3. Autorização

- O backend verifica permissões em toda operação administrativa.
- Ocultar botões ou páginas no frontend não é proteção.
- Papéis em `roles`, associados a `users`.
- Princípio do menor privilégio.

## 4. Proteção de dados

- HTTPS obrigatório.
- Segredos em variáveis de ambiente ou gerenciador de segredos. Nunca no código nem no Git.
- `.env.example` sem valores reais.
- Validação de entradas.
- Consultas parametrizadas, sem concatenar SQL.
- Proteção contra XSS e CSRF conforme o mecanismo de sessão escolhido.
- Limite de requisições (rate limiting) em endpoints sensíveis.
- Logs sem senhas, tokens ou dados de pagamento.
- Correlation ID aceito em `X-Correlation-ID` ou gerado como UUID, devolvido na resposta e incluído nos logs de requisição (M-040); query string não é registrada.

## 5. Integridade comercial

- Preço, desconto, frete e total sempre recalculados no backend.
- Cupom validado no backend. O valor de desconto vindo do navegador é ignorado.
- Transações no banco em operações críticas.
- Idempotência em criação de pedido e processamento de webhook.

## 6. Pagamentos e Mercado Pago

- A integração roda no backend. Credenciais privadas nunca vão ao frontend.
- Webhooks têm autenticidade validada antes de qualquer efeito.
- Eventos são registrados para auditoria.
- Retorno do navegador à loja não confirma pagamento.
- Começar em ambiente de testes do provedor.
- Dados de cartão não passam pelo backend nem ficam armazenados por nós. O provedor processa esses dados.

## 7. Subdomínio e loja

- O backend resolve subdomínio para loja.
- Não confiar em identificador de loja enviado livremente pelo navegador.

## 8. Upload de imagens

- Upload controlado e autorizado pelo backend.
- Validar tipo e tamanho do arquivo.
- Imagens servidas do armazenamento externo, sem executar conteúdo enviado pelo usuário.

## 9. LGPD

- Coletar só os dados necessários para a compra e a entrega.
- Dados pessoais: nome, contato, endereço dos consumidores.
- Definir base legal, política de privacidade e prazo de retenção **(a definir)**.
- Permitir atender pedidos do titular (acesso, correção, exclusão), respeitando obrigações de guarda de pedidos.
- Não registrar dados pessoais desnecessários em logs.

## 10. Auditoria

- Registrar operações importantes: login administrativo, alteração de produto, preço, estoque, cupom, status de pedido e eventos de pagamento. Eventos de autenticação implementados na M-010; categorias na M-011; produtos e variações na M-012/M-013; inicialização de estoque na M-015; os demais entram com suas respectivas rotas.
- Registros com data, autor e ação.
- Leituras administrativas autenticadas registradas como `ADMIN_READ` com caminho da requisição, sem parâmetros de consulta, senhas, tokens ou dados de pagamento (M-036).

## 11. Backups e recuperação

- Backups do banco de dados.
- Política de backup e recuperação **(a decidir)**.
- Testar a restauração, não só gerar o backup.

## 12. Checklist por missão

- [x] Endpoint administrativo verifica permissão no backend (M-008).
- [x] Entradas validadas por schema.
- [x] Nenhum segredo no código ou no Git.
- [x] Nenhum dado sensível em logs.
- [x] Valores comerciais recalculados no backend na validação do carrinho (M-018).
- [ ] Operações repetíveis são idempotentes (sem operações repetíveis ainda).
- [x] Testes de autorização cobrem acesso negado (M-008).
- [x] Logout revoga a sessão e remove cookies (M-009).
- [x] Expiração por inatividade e por TTL com testes (M-009).
- [x] Auditoria de login, logout, falhas, bloqueio, negação e expiração (M-010).
- [x] Eventos auditados sem senha nem token, com data, autor, IP e user-agent (M-010).
- [x] Alterações de categoria auditadas com autor e data (M-011).
- [x] Alterações de produto auditadas com autor e data (M-012).
- [x] Alterações de variação auditadas com autor e data (M-013).
- [x] Inicialização de estoque auditada com autor e data (M-015).
- [x] Movimentações manuais e baixa automática auditadas (M-016).
- [x] Preço e disponibilidade do carrinho recalculados no backend (M-018).
- [x] Desconto de cupom calculado no backend, sem aceitar valor do navegador (M-021).
- [x] Criação e atualização de cupom auditadas (M-021).
- [x] Criação de pedido auditada, com token de visitante armazenado apenas como hash (M-023).
- [x] No Flutter, token de visitante trafega por argumento de rota e cabeçalho `X-Order-Token`, sem aparecer em URL, log ou resposta administrativa (M-028).
