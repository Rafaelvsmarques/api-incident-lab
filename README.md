# API Incident Lab

[Início rápido](#quick-start--início-rápido) · [Diagnóstico em Python](api_incident_lab/triage.py) · [Testes de navegador](#browser-end-to-end-checks) · [Português](#português) · [English](#english)

### O chamado terminou em HTTP 200. Houve falha?

No chamado fictício **LAB-103**, a sincronização falhou antes de se recuperar. Rode `python -m api_incident_lab.triage --ticket LAB-103` e acompanhe os dois eventos de `trace-c`. O último status sozinho esconde o erro anterior.

**Local troubleshooting laboratory for API integrations** • Python 3.10+ • No external dependencies

A small, deliberately scoped engineering portfolio prototype. Simulate API incidents, make real HTTP requests, track retry and latency behavior, and export structured diagnostic reports. All upstream responses and credentials are synthetic.

## Quick start / Início rápido

Clone this repository, enter its directory and run:

```bash
python -m api_incident_lab --port 8080
```

Open `http://127.0.0.1:8080` in a browser. On Windows use `py -m api_incident_lab --port 8080` if the `python` command is unavailable. No API key, paid service, package installation, or database is required. Stop with Ctrl+C. Choose another available port if 8080 is occupied.

Run automated unit and HTTP integration tests:

```bash
python -m unittest discover -v
```

## Português

### Problema e proposta

Integrações empresariais podem falhar por formatos inválidos, autenticação, autorização, indisponibilidade, lentidão ou limites de requisições. Um analista de suporte precisa distinguir os sintomas, preservar a evidência técnica, evitar retentativas inadequadas e saber quando escalar para outra equipe.

O objetivo deste laboratório é permitir praticar esse fluxo em ambiente controlado, sem acessar sistemas, dados ou credenciais reais.

### Fluxo de uso

1. Abra o painel local e selecione um cenário sintético, credencial de teste e máximo de tentativas (1–3).
2. Execute o diagnóstico. O cliente realiza requisições HTTP GET para uma API simulada no próprio processo.
3. Inspecione código de resposta, latência por tentativa, hipótese de causa e recomendação.
4. Exporte o relatório JSON; acompanhe as métricas e o histórico das últimas 100 execuções.

### Recursos entregues

- Nove cenários: saudável, 400, 401/200 (credencial inválida/válida), 403, 404, 429, 500, 503 transitório e timeout.
- Retentativas limitadas com backoff exponencial e respeito ao Retry-After de até 1 segundo; erros de cliente não retentáveis param imediatamente.
- Endpoint adicional de limite efetivo: duas chamadas a cada janela de cinco segundos em `/mock/quota`.
- Logs JSON de diagnóstico no console, métricas agregadas, histórico e exportação.
- Painel web responsivo com JavaScript sem bibliotecas.
- Testes unitários e de integração sem Internet.

## English

The lab targets support engineers who need to reproduce and differentiate API integration failures. It uses genuine HTTP calls against a controlled local mock and gives a transparent attempt trace, a rule-based cause hypothesis, and actionable recommendations rather than asserting a definitive root cause.

### Implemented capabilities

- Nine diagnostic scenarios including success, request validation, authentication, authorization, routing, quota, upstream failures and timeout.
- A fixed-window mock quota endpoint with a genuine request limit.
- Bounded retries, exponential backoff, support for short delta-seconds Retry-After.
- JSON diagnostic logging, an in-memory report history, a dashboard and JSON report export.
- Unit and integration tests over real local HTTP, without external dependencies.

## API / API REST

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Local server health |
| GET | `/api/scenarios` | Scenario catalog |
| POST | `/api/diagnose` | Run one bounded diagnostic |
| GET | `/api/incidents` | Latest 100 completed diagnostic reports |
| GET | `/api/metrics` | Metrics calculated over the same window |
| GET | `/mock/<scenario>` | Simulated upstream response |
| GET | `/mock/quota` | Genuine fixed-window quota exercise |

Example request (save the JSON in a file and send it to the local endpoint):

```json
{"scenario":"transient","attempts":3,"credentials":"missing"}
```

```bash
curl -H "Content-Type: application/json" -d '{"scenario":"transient","attempts":3,"credentials":"missing"}' http://127.0.0.1:8080/api/diagnose
```

On Windows PowerShell:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8080/api/diagnose -Method Post -ContentType application/json -Body '{"scenario":"transient","attempts":3,"credentials":"missing"}'
```

A transient diagnostic should report attempts 503 then 200 and an outcome of `recovered`. Durations depend on the machine. To demonstrate authentication, use scenario `auth` with `credentials` set to `missing`, `invalid`, or `valid`. These choices create only fixed synthetic values. The only test token accepted by the direct upstream is `lab-token`; this is not a credential from a real system.

Valid scenario identifiers are `healthy`, `bad_request`, `auth`, `forbidden`, `not_found`, `rate_limit`, `server_error`, `transient`, `timeout`. Requests must be JSON, up to 4 KiB, and contain only the three supported fields. Responses return a report even when the simulated upstream fails; the HTTP status of the diagnostic endpoint itself describes whether the diagnostic request succeeded.

## Exercício de suporte N2 / N2 support exercise

- [Roteiro de troubleshooting e escalonamento](docs/SUPPORT_N2_RUNBOOK.md) com reprodução HTTP, observação de evidências, hipóteses e encaminhamento.
- [Coleção no formato Postman v2.1](collections/api-incident-lab.postman_collection.json): cinco requisições locais, com asserções de exemplo. As requisições foram verificadas em integração Python; o ambiente Postman e suas asserções JavaScript não foram executados.
- Exercício complementar SQLite: quatro chamados e seis eventos sintéticos, correlação por ID, LEFT JOIN, agregações, filtros e linha do tempo. É uma base separada do histórico HTTP, em memória e somente leitura após a criação.

```sh
python -m api_incident_lab.triage --ticket LAB-103
python -m unittest discover -v
```

Try the local API collection and synthetic SQLite investigation. The SQL fixture is independent of the HTTP history; correlation suggests hypotheses, not proven root causes. See the bilingual runbook for steps and limitations.

## Architecture / Arquitetura

```mermaid
flowchart LR
    UI[Browser dashboard] -->|POST /api/diagnose| API[Local HTTP handler]
    API --> Engine[Diagnostic client]
    Engine -->|Loopback GET| Mock[Synthetic upstream]
    Mock -->|HTTP status / latency| Engine
    Engine -->|Report| API
    API --> History[Bounded in-memory history]
    API --> Logs[JSON console log]
    UI -->|GET metrics and incidents| API
```

- `api_incident_lab/server.py`: server, diagnostic engine, validation, bounded history, scenarios.
- `api_incident_lab/static/`: dashboard, styles and browser-side behavior.
- `tests/`: standard-library unit and integration tests.
- `docs/`: architectural decisions, business case and backlog.

See [architecture and roadmap](docs/ARCHITECTURE.md), [business case](docs/BUSINESS_CASE.md), [interview guide](INTERVIEW_GUIDE.md) and [AI usage](AI_USAGE.md).

## Status, security and limitations

MVP for local use only. Not a production HTTP service, real-time monitoring service, security scanner, incident response system, or replacement for analysis of production evidence. It binds to loopback by design, accepts only predefined mock targets, stores no user credentials and keeps at most 100 transient reports. Use synthetic exercises only. No TLS, persistence, multitenancy, SSO or continuous uptime polling is included. Docker is intentionally omitted for the initial loopback-only runtime to avoid widening network exposure. See [SECURITY.md](SECURITY.md).

Validation in the implementation environment: **26 automated tests passed** (including five HTTP requests from the collection and eight SQLite exercise tests). Run the suite yourself after cloning; a local test result is not evidence of production readiness. GitHub Actions also completed successfully for the validated revision: [unit and HTTP tests (Python 3.10/3.12)](https://github.com/Rafaelvsmarques/api-incident-lab/actions/runs/51624297654), [static checks (Ruff)](https://github.com/Rafaelvsmarques/api-incident-lab/actions/runs/51624297676), and [desktop/mobile Chromium end-to-end checks](https://github.com/Rafaelvsmarques/api-incident-lab/actions/runs/51624297812). These runs demonstrate the laboratory behavior, not production readiness or a complete accessibility audit. An optional browser suite is provided below.

License: MIT.

## Browser end-to-end checks

Optional regression suite for the local synthetic dashboard (no external requests or credentials):

```bash
python -m pip install playwright==1.62.0
python -m playwright install chromium
python -m tests.browser_e2e
```

The suite launches a disposable loopback server, exercises desktop (1280 × 900) and mobile (390 × 844) viewports, keyboard focus/submission, retry recovery, a non-retryable 403, metrics, history inspection and JSON export. It checks document overflow and uncaught page errors; it is not a full accessibility audit. The standard unittest suite stays dependency-free. The browser workflow records its own result in GitHub Actions.
