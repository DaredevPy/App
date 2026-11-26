# 10. Infraestrutura

> Versão 0.1. Baseada no Relatório Técnico v1.0. A estratégia de hospedagem é decisão pendente (D-07). Este documento entra em uso na fase de Homologação, mas as escolhas afetam o desenvolvimento desde cedo.

## 1. Componentes necessários

- Hospedagem do frontend.
- Hospedagem do backend.
- PostgreSQL gerenciado ou servidor administrado.
- Armazenamento de imagens.
- Domínio da plataforma e certificado HTTPS.
- Backups do banco de dados.
- Monitoramento e logs.

## 2. Domínio e subdomínio

- A loja é acessada por endereço semelhante a `minhaloja.plataforma.com.br`.
- O endereço é resolvido para a loja correspondente.
- A resolução é validada no backend, sem confiar em identificador enviado livremente pelo navegador.
- O produto inicial tem uma só empresa, mas a infraestrutura permite associar endereço a loja.
- Considerar registro DNS curinga (`*.plataforma.com.br`) e certificado correspondente, se vários subdomínios forem usados.

## 3. Ambientes (proposta)

| Ambiente | Uso |
|---|---|
| Local | Desenvolvimento, PostgreSQL local, Mercado Pago em teste |
| Homologação | Validação antes de produção, dados fictícios, Mercado Pago em teste |
| Produção | Loja real, credenciais reais |

Cada ambiente tem suas próprias variáveis de ambiente e segredos. Nada de produção em desenvolvimento.

## 4. Configuração e segredos

- Variáveis de ambiente ou gerenciador de segredos.
- `.env.example` sem valores reais.
- Segredos nunca no Git.
- Rotação de credenciais prevista **(a definir)**.

## 5. Banco de dados

- PostgreSQL, preferencialmente gerenciado.
- Migrations versionadas, aplicadas de forma controlada em cada ambiente.
- Acesso restrito: só o backend conecta.
- Backups automáticos e teste de restauração.

## 6. Backup e recuperação (D-09)

A definir:

- Frequência dos backups.
- Tempo de retenção.
- Onde ficam guardados.
- Meta de tempo de recuperação.
- Rotina de teste de restauração.

## 7. Monitoramento e logs

- Logs estruturados do backend, sem dados sensíveis.
- `GET /api/v1/health`: verificação simples de processo.
- `GET /api/v1/ready`: verifica conectividade com o banco; 503 quando indisponível.
- Correlation ID: `X-Correlation-ID` informado pelo cliente ou UUID gerado, devolvido na resposta e registrado nos logs sem query string (M-040).
- Leituras administrativas geram `ADMIN_READ` com autor, caminho, IP e user-agent (M-036).
- Exportações CSV administrativas: `/api/v1/admin/reports/sales.csv` e `/api/v1/admin/coupons/usage.csv`.
- Monitoramento de disponibilidade da loja, API e webhook.
- Alertas para falhas de webhook, erros 5xx e banco indisponível.
- Retenção de logs **(a definir)**.

## 8. Implantação (deploy)

- Implantação repetível e documentada.
- Migrations antes ou junto da publicação do backend.
- Possibilidade de voltar a versão anterior.
- Integração contínua para testes e implantação **(a definir)**.

## 9. Segurança de rede

- HTTPS obrigatório, com redirecionamento do HTTP.
- CORS restrito aos endereços da loja e do painel.
- Limite de requisições em endpoints sensíveis.
- Webhook do Mercado Pago acessível publicamente, mas validado por assinatura.

## 10. Custos e escala

- Produto inicial atende uma empresa, então começar com o mínimo necessário.
- Custos recorrentes a considerar: hospedagem, banco, armazenamento, domínio, e-mail, monitoramento.
- Revisar quando passar de uma empresa para várias.

## 11. Checklist de homologação

- [ ] HTTPS ativo no domínio e subdomínio.
- [ ] Variáveis e segredos configurados por ambiente.
- [ ] Migrations aplicadas.
- [ ] Backup gerado e restauração testada.
- [ ] Webhook do Mercado Pago recebendo e validando em teste.
- [ ] Monitoramento e alertas ativos.
- [ ] Compra completa executada em homologação.
- [ ] Revisão de segurança concluída.
