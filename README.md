# Painel Premium Wi-Fi

Sistema interno da Starman Net que substitui o uso direto do Home Insight
(Huawei iMaster NCE-FAN) no atendimento diário. Ver a especificação completa
em `SPEC.md`.

Estado atual: **Fase 1 — Somente leitura** (scaffold inicial).

## Rodando localmente

```bash
cp .env.example .env
# edite .env com as credenciais reais do NCE e uma APP_SECRET_KEY forte
docker compose up --build
```

A API sobe em `http://localhost:8000`. Health check em `GET /saude`.

### Rodar as migrações

```bash
docker compose exec api alembic upgrade head
```

### Criar o primeiro usuário (Admin)

Não há autorregistro — só Admin gerencia usuários (seção 7 da spec). Crie o
primeiro pelo script interativo:

```bash
docker compose exec -it api python -m app.scripts.criar_usuario
```

## Escopo da Fase 1

- Login próprio (JWT em cookie httponly) e RBAC por papel (N1, N2/NOC, Campo, Admin).
- Cliente NCE (`app/services/nce_client.py`) com cache de token em Redis (TTL 1500s),
  retry em 302/401 e backoff exponencial em 503.
- Busca única com heurística de `gateway-id-type` e fallback em cascata
  (`app/services/gateway_search.py`).
- Veredito (semáforo de sinal óptico), Wi-Fi e dispositivos conectados
  (`app/services/veredito.py`, `app/services/gateway_info.py`).
- Auditoria de ações de escrita (tabela pronta; sem ações de escrita ainda na Fase 1).

**Critério de aceite:** N1 resolve um chamado de lentidão sem abrir o Home Insight.

Fora do escopo desta fase: speed test, diagnóstico, reselecionar canal, alterar
SSID/senha, reiniciar gateway, carimbo de `customized-id`, notificações via SSE
(ver seção 10 da spec).

## Pendências antes de ir para produção

Ver seção 11 da spec. Os pontos mais sensíveis já sinalizados no código:

- **Faixas de sinal óptico** (`app/services/veredito.py`) — vieram direto da
  spec, não validadas ainda contra o padrão das OLTs Huawei da Starman.
- **Formato de resposta do NCE** para `home-gateway-info`, `ssids`,
  `sub-devices` e `batch-query-gateway-id-mapping` (`app/services/gateway_info.py`,
  `app/services/gateway_search.py`) foi assumido a partir da convenção do NBI;
  precisa ser confirmado com o NBI Test Tool antes de usar em produção.
- Definir o formato do `customized-id` antes da Fase 3 (recarimbar a base depois é caro).
- Criar o usuário NBI dedicado e solicitar whitelist do IP da VM à Connectoway.

## Estrutura

```
backend/
  app/
    api/        rotas (auth, painel)
    core/       segurança (JWT/hash) e RBAC
    models/     tabelas (usuarios, auditoria, diagnosticos, speedtests, snapshot_gateway)
    services/   NCEClient, busca única, veredito, agregação, auditoria
    templates/  HTMX-lite + Jinja2 (login, busca, resultado)
    static/     css e js do front-end
  alembic/      migrações
```
