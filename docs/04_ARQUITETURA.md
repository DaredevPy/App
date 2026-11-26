# 04. Arquitetura

> Versão 0.1. Baseada no Relatório Técnico v1.0 (proposta para aprovação). A estrutura real do repositório prevalece sobre este documento.

## 1. Visão geral

Duas interfaces, um backend.

```
CONSUMIDORES              ADMINISTRADOR
     |                          |
     v                          v
LOJA VIRTUAL WEB       PAINEL ADMINISTRATIVO
  Flutter Web              Flutter Web
        \                    /
         v                  v
            BACKEND FASTAPI
                  |
     +------------+------------+
     |            |            |
  PRODUTOS     PEDIDOS      CLIENTES
     +------------+------------+
                  |
              POSTGRESQL
                  |
     +------------+------------+
     |            |            |
  ESTOQUE     PAGAMENTOS   RELATÓRIOS
                  |
            MERCADO PAGO

Integrações complementares: armazenamento de imagens,
frete, notificações, domínio e HTTPS
```

## 2. Stack

| Camada | Tecnologia |
|---|---|
| Frontend | Flutter Web (Dart) |
| Backend | Python + FastAPI |
| Banco | PostgreSQL |
| Comunicação | REST API / JSON |
| Pagamentos | Mercado Pago |
| Imagens | Armazenamento externo de objetos |
| Testes | Pytest, Flutter Test |
| Versionamento | Git |

## 3. Frontend

Responsável pela experiência visual e interação. Loja pública e painel administrativo são separados por rotas e permissões, mas compartilham componentes e infraestrutura quando fizer sentido.

```
frontend/
  lib/
    main.dart
    app/            # app.dart, router.dart, theme/
    core/           # config, constants, errors, network, storage, utils
    features/
      storefront/ products/ cart/ checkout/ orders/ payments/
      inventory/ coupons/ shipping/ reports/ dashboard/ authentication/
    shared/         # widgets, models, components
  test/
```

- Organização por funcionalidade.
- O carrinho pode usar armazenamento local do navegador, mas o backend valida tudo de novo.
- Evitar abstrações desnecessárias.

## 4. Backend

Núcleo operacional. Nenhuma operação comercial crítica depende só do frontend.

Responsabilidades:

- Validar dados e aplicar regras de negócio.
- Controlar estoque, reservas e movimentações.
- Calcular preços, descontos e totais.
- Gerenciar clientes, pedidos e pagamentos.
- Validar notificações do provedor de pagamento.
- Gerenciar autenticação e permissões.
- Registrar operações importantes para auditoria.

```
backend/
  app/
    main.py
    api/v1/{router.py, endpoints/}
    core/{config, security, exceptions, logging}.py
    models/  schemas/  repositories/  services/
    integrations/{mercado_pago, shipping, storage, notifications}/
    db/{session.py, base.py, migrations/}
  tests/{unit, integration, api}/
```

### 4.1. Camadas

- **API / Endpoints:** recebe HTTP, valida entrada, encaminha.
- **Schemas:** formatos de entrada e saída.
- **Services:** regras de negócio (estoque, descontos, criação de pedido).
- **Repositories:** acesso e manipulação dos dados.
- **Models:** entidades do banco.
- **Integrations:** comunicação com serviços externos.

Aplicar com pragmatismo: não criar camada ou abstração para operação simples.

## 5. Fluxo de compra

```
Acessa a loja -> Consulta produtos -> Seleciona variação -> Adiciona ao carrinho
-> Informa dados pessoais -> Informa endereço ou retirada -> Sistema calcula frete
-> Aplica cupom -> Backend recalcula valores -> Valida e reserva estoque
-> Cria pedido pendente -> Inicia pagamento -> Mercado Pago
-> Confirmação via webhook -> Atualiza pagamento e pedido -> Confirma a venda
```

### 5.1. Proteção contra inconsistências

- Transações no banco em operações críticas.
- Impedir que compras concorrentes consumam a mesma última unidade.
- Idempotência em operações repetíveis.
- Evitar pedido duplicado e baixa duplicada de estoque.
- Recalcular preço e desconto no backend.
- Prazo de reserva e liberação para pedidos não pagos.

## 6. Imagens

- Arquivos ficam em armazenamento externo de objetos.
- PostgreSQL guarda só metadados: identificador do arquivo, produto, endereço de acesso, ordem de exibição e indicação de imagem principal.
- O backend controla upload e autorização.

## 7. Acesso por subdomínio

- A loja é acessada por endereço como `minhaloja.plataforma.com.br`.
- O backend resolve o subdomínio para a loja correspondente. Não confia em identificador enviado livremente pelo navegador.
- O produto inicial tem uma só empresa, mas a infraestrutura permite associar endereço a loja.

## 8. Requisitos não funcionais

Prioridade: funcionamento, segurança, consistência dos dados, requisitos, manutenibilidade, experiência, estética.

| Qualidade | Requisito |
|---|---|
| Consistência | Transações, idempotência, restrições de integridade no banco |
| Segurança | Ver `06_SEGURANCA.md` |
| Manutenibilidade | Código simples, separação de responsabilidades, migrations versionadas |
| Testabilidade | Testes automáticos desde a fundação, PostgreSQL real |
| Observabilidade | Logs estruturados sem dados sensíveis, correlation ID por requisição e monitoramento |
| Disponibilidade | Metas numéricas **(a definir)** |
| Desempenho | Metas numéricas **(a definir)** |
| Conformidade | LGPD |

## 9. Diretrizes de engenharia

- SOLID quando fizer sentido.
- Código simples, sem abstração sem necessidade.
- Validação no backend.
- Migrations versionadas.
- Revisão humana das alterações geradas por IA.
- Nada fora do escopo sem autorização do Product Owner.

## 10. Decisões pendentes

ORM e migrations, autenticação e sessões, armazenamento de imagens, frete, hospedagem, e-mail e backup. Ver `DECISOES.md`.
