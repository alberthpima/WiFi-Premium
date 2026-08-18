# Painel Premium Wi-Fi — Especificação Técnica

Sistema interno da Starman Net que substitui o uso direto do Home Insight
(Huawei iMaster NCE-FAN) no atendimento diário.

**Princípio de projeto:** se um elemento de tela não ajuda a fechar um chamado,
ele não entra. A plataforma da Huawei é para explorar; esta é para responder e agir.

---

## 1. Arquitetura

```
Navegador / celular
        │  HTTPS (sessão própria, JWT)
        ▼
  Backend Python (FastAPI)  ──── PostgreSQL  (usuários, auditoria, histórico)
        │                   ──── Redis       (cache de token NCE e respostas curtas)
        │  HTTPS :26335 (X-Auth-Token)
        ▼
   iMaster NCE-FAN / Home Insight
```

Roda em VM Ubuntu no Proxmox/ESXi, tudo em Docker Compose.

**Regra inviolável:** o navegador NUNCA fala com o NCE. O token de 30 minutos
vive só no backend. Isso garante controle de permissão, auditoria e não expõe
credencial da operadora no front.

### Componentes

| Serviço | Função |
|---|---|
| `api` | FastAPI — endpoints do painel, RBAC, tradução das respostas do NCE |
| `worker` | Jobs assíncronos: polling de speed test/diagnóstico, sincronização de inventário, carimbo de customized-id |
| `postgres` | Usuários, papéis, log de auditoria, histórico de diagnósticos |
| `redis` | Cache do token NCE e de consultas repetidas (TTL 60s) |
| `web` | Front-end (React ou HTMX — ver seção 8) |

---

## 2. Camada de autenticação com o NCE

### Login

```
PUT https://{NCE_HOST}:26335/rest/plat/smapp/v1/sessions
Content-Type: application/json
{ "grantType": "password", "userName": "<usuario_nbi>", "value": "<senha>" }
```

Resposta:

```json
{ "accessSession": "x-yyyyy", "roaRand": "xxxxx", "expires": 1800 }
```

### Regras de uso

- Header `X-Auth-Token: <accessSession>` em todas as chamadas.
- Header `roarand: <roaRand>` **também** em toda chamada que não seja GET.
- Cachear em Redis com TTL de **1500s** (25 min), renovando antes de expirar.
- Em HTTP **302 ou 401**: invalidar cache, refazer login, repetir a chamada uma vez.
- Em HTTP **503**: backoff exponencial, máximo 3 tentativas.
- Usar um **usuário NBI dedicado**, nunca a conta de operação da equipe.
- Solicitar whitelist do IP da VM junto à Connectoway.

### Classe de cliente (esqueleto)

```python
class NCEClient:
    async def _token(self) -> tuple[str, str]:   # (accessSession, roaRand) com cache
    async def get(self, path: str, **params)     # injeta X-Auth-Token
    async def rpc(self, path: str, body: dict)   # injeta X-Auth-Token + roarand
    # retry automático em 302/401; backoff em 503
```

---

## 3. Busca única (o coração do painel)

Um campo só. O backend detecta o formato e chama:

```
POST /restconf/v1/operations/
     huawei-nce-resource-activation-configuration-home-gateway:batch-query-gateway-id-mapping
{
  "input": {
    "gateway-id-type": "CUSTOMIZED_ID",
    "gateway-id-list": [ { "gateway-id": "12345" } ]
  }
}
```

`gateway-id-type` aceita: `MAC`, `SN`, `PPPOE`, `GPON_SN`, `LOID`,
`CUSTOMIZED_ID`, `ALIAS`.

### Heurística de detecção do que foi digitado

| Padrão do texto | gateway-id-type |
|---|---|
| 12 caracteres hex | `MAC` |
| 16 caracteres alfanuméricos | `SN` |
| contém `@` | `PPPOE` |
| começa com `48575443` (HWTC) | `GPON_SN` |
| só dígitos | `CUSTOMIZED_ID` |
| qualquer outra coisa | `ALIAS` |

Normalizar MAC sempre: remover `:` `-` `.`, forçar maiúsculas, validar
`^[0-9A-F]{12}$` antes de enviar.

Se a heurística falhar, tentar os tipos em cascata até um retornar resultado.
Todo o resto do sistema opera com o **MAC** obtido aqui.

---

## 4. Estratégia do `customized-id`

Carimbar o **código do contrato do Voalle** dentro de cada gateway. É o que faz
a busca por cliente funcionar sem manter tabela paralela.

```
POST /restconf/v1/operations/
     huawei-nce-resource-activation-configuration-home-gateway:batch-config-homenetwork-customized-ids
{
  "huawei-nce-resource-activation-configuration-home-gateway:input": {
    "gateway-list": [
      { "mac": "501D933DC6FF", "customized-id": "CT-04821" }
    ]
  }
}
```

- Campo aceita até 256 caracteres.
- Definir um **formato fixo** desde o dia 1 (ex.: `CT-<numero_contrato>`) e
  documentar. Mudar depois exige recarimbar toda a base.
- Job de backfill: percorrer o inventário, cruzar por PPPoE com o Voalle,
  carimbar em lotes de 100 gateways.
- Incluir o carimbo no **POP de ativação** — todo gateway novo já nasce carimbado.

---

## 5. Tela de resultado

Uma página, quatro blocos. Sem abas, sem menu lateral.

### Bloco 1 — Veredito (o que o atendente lê em voz alta)

Semáforo + uma frase em português, gerada pelo backend. O atendente nunca vê
dBm bruto a menos que seja N2.

Fonte: `home-gateway-info?mac=` → objeto `pon-info`.

**Regras de classificação do sinal óptico (`receiving-power`):**

| Faixa | Status | Frase |
|---|---|---|
| ≥ -8 dBm | Vermelho | Sinal óptico alto demais — verificar atenuador |
| -8 a -25 dBm | Verde | Sinal óptico OK |
| -25 a -27 dBm | Amarelo | Sinal óptico no limite — monitorar |
| < -27 dBm | Vermelho | Sinal óptico ruim — abrir OS de fibra |

> Validar essas faixas com o padrão das OLTs Huawei da Starman antes de subir
> para produção. A API entrega o valor bruto; o corte é decisão de engenharia.

Também no veredito: `state` (Online/Offline), `up-time` traduzido para
"ligado há X" e `software-version` comparada com a versão homologada
(alerta se estiver defasada).

### Bloco 2 — Wi-Fi

Fonte: `home-gateway/ssids` e `home-gateway/wifi-band`.

Uma linha por rede: SSID · banda · canal · nº de dispositivos. Nada além disso.

### Bloco 3 — Dispositivos conectados

Fonte: `home-gateway/sub-devices?mac=&state=Online`

Campos que interessam: `device-name`, `device-type`, `connect-interface`
(LAN1..LANx / SSID1..SSIDx), `uplink-wifi-band` (2.4G/5G), `transmit-power`
(dBm; vale 0 para cabo), `up-link-negotiation-rate` /
`down-link-negotiation-rate`, `online-duration`, `is-ap`.

**Ordenar por pior sinal primeiro** — é quase sempre o dispositivo do topo que
gerou o chamado. Marcar visualmente quem está abaixo de -70 dBm.

### Bloco 4 — Ações (máximo cinco botões)

| Botão | Endpoint | Papel mínimo |
|---|---|---|
| Testar velocidade | `sectional-speed-test:start-speed-test` → `get-speed-test-result` | N1 |
| Diagnóstico rápido | `test-diagnosis-subscriber:one-click-diagnosis` → `get-diagnostic-result` | N1 |
| Reselecionar canal | `...home-gateway:wifi-channel-auto-select` | N2 |
| Alterar SSID / senha | `home-gateway/ssid` (PUT) | N2 |
| Reiniciar gateway | `...home-gateway:reboot-gateway` | N2 |

Toda ação passa por diálogo de confirmação e grava linha de auditoria.

---

## 6. Operações assíncronas

Speed test e diagnóstico **não retornam resultado na hora**: retornam um ID de
tarefa (`task-id` / `diagnostic-task-id`).

Fluxo correto:

1. `POST` dispara a tarefa → devolve o ID.
2. Backend enfileira job no worker.
3. Worker faz polling do resultado a cada 5s, timeout de 120s.
4. Front recebe via WebSocket ou polling leve; mostra spinner com contador.
5. Resultado gravado no Postgres — vira histórico que o NCE não retém.

Antes de oferecer o botão de speed test, consultar
`sectional-speed-test:speed-test-server-nodes` e deixar o servidor escolhido
fixo em configuração (o POP "Configurando Servidor Speed Test" do pacote
descreve o cadastro na plataforma).

Para diagnóstico, chamar `get-supported-diagnostic-items` uma vez por modelo de
gateway e cachear — nem todo modelo suporta todos os itens.

---

## 7. Perfis de acesso (RBAC)

| Capacidade | N1 | N2/NOC | Campo | Admin |
|---|:-:|:-:|:-:|:-:|
| Buscar e ver veredito | ✓ | ✓ | ✓ | ✓ |
| Ver valores brutos (dBm, potência, versões) | — | ✓ | ✓ | ✓ |
| Speed test / diagnóstico | ✓ | ✓ | ✓ | ✓ |
| Reselecionar canal | — | ✓ | ✓ | ✓ |
| Alterar SSID / senha | — | ✓ | ✓ | ✓ |
| Reiniciar gateway | — | ✓ | ✓ | ✓ |
| Carimbar customized-id | — | — | ✓ | ✓ |
| Whitelist de gateway | — | ✓ | — | ✓ |
| Ver auditoria e relatórios | — | ✓ | — | ✓ |
| Gerenciar usuários | — | — | — | ✓ |

**Técnico de campo** usa a mesma base com layout mobile: só busca, veredito,
dispositivos, speed test e reselecionar canal. Botões grandes, sem tabela larga.

### Auditoria (obrigatória)

Toda ação de escrita grava: usuário, papel, IP, MAC do gateway,
customized-id, endpoint chamado, payload enviado, status HTTP, timestamp.
Retenção mínima de 12 meses.

---

## 8. Front-end

Duas opções válidas:

- **HTMX + Jinja2** — servido pelo próprio FastAPI, um container a menos,
  deploy trivial. Recomendado se ninguém no time mantém React.
- **React + Vite** — melhor se você já pretende evoluir para dashboard do NOC.

Em ambos: mobile-first, porque o técnico de campo é usuário de primeira classe,
não um "depois a gente adapta".

---

## 9. Modelo de dados (PostgreSQL)

```sql
usuarios          (id, nome, email, senha_hash, papel, ativo, criado_em)
auditoria         (id, usuario_id, acao, gateway_mac, customized_id,
                   endpoint, payload, status_http, ip_origem, criado_em)
diagnosticos      (id, gateway_mac, tipo, task_id, resultado_json,
                   veredito, usuario_id, criado_em)
speedtests        (id, gateway_mac, task_id, download_mbps, upload_mbps,
                   latencia_ms, servidor, criado_em)
snapshot_gateway  (id, gateway_mac, customized_id, sn, modelo, firmware,
                   estado, rx_power, tx_power, temperatura, coletado_em)
```

`snapshot_gateway` alimentado por job periódico — é o que permite responder
"o sinal dele piorou nos últimos 30 dias?", pergunta que o Home Insight não
responde bem e que o NCE não guarda por muito tempo.

---

## 10. Fases

### Fase 1 — Somente leitura (2–3 semanas)

Login próprio, RBAC, cliente NCE com cache de token, busca única,
veredito, Wi-Fi, dispositivos conectados, auditoria.

**Critério de aceite:** N1 resolve um chamado de lentidão sem abrir o Home Insight.

### Fase 2 — Ações

Speed test, diagnóstico rápido, worker assíncrono, histórico em banco.

### Fase 3 — Escrita

Reselecionar canal, alterar SSID/senha, reiniciar. Só depois que a equipe
confiar na tela.

### Fase 4 — Proativo

Assinar `huawei-nce-notification-action:establish-subscription` e consumir o
stream SSE em `/restconf/streams/sse/v1/identifier/{identifier}` para receber
alarmes por push em vez de varrer a base. É o gancho natural com o projeto de
Observabilidade Proativa do NOC.

---

## 11. Pendências antes de codar

- [ ] Confirmar com a Connectoway a **release do tenant** (V100R022C10 ou
      V100R023C10). O guia 06 tem módulos que o 04 não tem.
- [ ] Obter a **lista de APIs efetivamente liberadas** na licença — a seção
      "Unimplemented and Customized APIs" da documentação é extensa e nem tudo
      está habilitado.
- [ ] Criar **usuário NBI dedicado** e solicitar whitelist do IP da VM.
- [ ] Validar credenciais e endpoints com o **NBI Test Tool**
      (`iMaster NCE V100R023C10 NBI Test Tool Instructions 03.pdf`) antes da
      primeira linha de código.
- [ ] Definir o **formato do customized-id** e registrar no POP de ativação.
- [ ] Validar as **faixas de potência óptica** com o padrão das OLTs da Starman.
- [ ] Não usar nada da seção **"Deprecated APIs" (V1)** em código novo.

---

## 12. Referência rápida de endpoints

| Função | Método | Caminho |
|---|---|---|
| Login | PUT | `/rest/plat/smapp/v1/sessions` |
| Logout | DELETE | `/rest/plat/smapp/v1/sessions` |
| Busca universal | POST | `/restconf/v1/operations/...home-gateway:batch-query-gateway-id-mapping` |
| Info do gateway | GET | `/restconf/v1/data/...home-gateway:home-gateway/home-gateway-info?mac=` |
| Dispositivos conectados | GET | `/restconf/v1/data/...home-gateway:home-gateway/sub-devices?mac=` |
| SSIDs | GET | `/restconf/v1/data/...home-gateway:home-gateway/ssids` |
| Banda Wi-Fi | GET/PUT | `/restconf/v1/data/...home-gateway:home-gateway/wifi-band` |
| Definir SSID | PUT | `/restconf/v1/data/...home-gateway:home-gateway/ssid` |
| Carimbar customized-id | POST | `/restconf/v1/operations/...home-gateway:batch-config-homenetwork-customized-ids` |
| Iniciar speed test | POST | `/restconf/v1/operations/...sectional-speed-test:start-speed-test` |
| Resultado speed test | POST | `/restconf/v1/operations/...sectional-speed-test:get-speed-test-result` |
| Servidores de speed test | GET | `/restconf/v1/data/...sectional-speed-test:speed-test-server-nodes` |
| Diagnóstico rápido | POST | `/restconf/v1/operations/...test-diagnosis-subscriber:one-click-diagnosis` |
| Resultado do diagnóstico | POST | `/restconf/v1/operations/...test-diagnosis-subscriber:get-diagnostic-result` |
| Itens suportados | POST | `/restconf/v1/operations/...test-diagnosis-subscriber:get-supported-diagnostic-items` |
| Reselecionar canal | POST | `/restconf/v1/operations/...home-gateway:wifi-channel-auto-select` |
| Reiniciar gateway | POST | `/restconf/v1/operations/...home-gateway:reboot-gateway` |
| Performance do gateway | POST | `/restconf/v1/operations/...home-gateway:query-gateway-pm-data` |
| Assinar notificações | POST | `/restconf/v1/operations/huawei-nce-notification-action:establish-subscription` |
| Stream SSE | GET | `/restconf/streams/sse/v1/identifier/{identifier}` |

Prefixo omitido nas linhas com `...`:
`huawei-nce-resource-activation-configuration-` para home-gateway,
`huawei-nce-homeinsight-` para sectional-speed-test,
`huawei-nce-` para test-diagnosis-subscriber.

Host base: `https://{NCE_HOST}:26335`
