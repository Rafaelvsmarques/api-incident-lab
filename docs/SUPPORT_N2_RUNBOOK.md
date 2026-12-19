# Roteiro de troubleshooting N2 / N2 support runbook

## Cenário didático

O analista recebe um chamado escalado, reproduz a integração HTTP, correlaciona
o identificador com logs e prepara o encaminhamento. Não há dados de clientes,
sistemas produtivos, credenciais ou vínculo comercial com qualquer empresa.

### 1. Reproduzir HTTP

Inicie `python -m api_incident_lab --port 8080`. Importe
[`collections/api-incident-lab.postman_collection.json`](../collections/api-incident-lab.postman_collection.json)
em um cliente compatível com coleção Postman v2.1. Confira que a variável
`baseUrl` aponta exclusivamente para `http://127.0.0.1:8080`.

A coleção contém saúde, sucesso, 401 simulado, recuperação 503→200 e entrada
inválida. O HTTP 200 do diagnóstico pode conter falha 401/503 da API simulada:
não confunda o transporte da requisição de diagnóstico com seu resultado.

As mesmas cinco requisições foram executadas por integração Python; o cliente
Postman e os scripts JavaScript de asserção **não foram executados** nesta rodada.
O JSON é um material de estudo, não certificação Postman.

### 2. Correlacionar logs e dados

Em outro terminal:

```sh
python -m api_incident_lab.triage
python -m api_incident_lab.triage --ticket LAB-101
python -m api_incident_lab.triage --ticket LAB-103
```

O exercício SQLite cria quatro chamados e seis eventos fictícios independentes
do histórico HTTP. O relatório usa LEFT JOIN, agrupamento, contagem condicional,
subconsulta e parâmetros SQL. Um evento órfão é destacado globalmente.
Consulta somente leitura após criar a base; não leia arquivos ou bancos reais.

- LAB-101: duas respostas 503; encaminhar ao N3 com a evidência e ID.
- LAB-102: 401; verificar autenticação/autorização sem compartilhar segredos.
- LAB-103: 503 seguido de 200; investigar recorrência antes de encerrar.
- LAB-104: ausência de logs; coletar evidências, não assumir êxito.

### 3. Registrar o encaminhamento

| Campo | Exemplo sintético |
|---|---|
| Chamado | LAB-101 |
| Impacto | Integração fictícia indisponível |
| Reprodução | POST /api/diagnose com cenário server_error |
| Evidence | eventos 503, trace-a, horários e serviço simulados |
| Hipótese | indisponibilidade a investigar, não causa confirmada |
| Próxima ação | N3 verifica serviço, dependências e logs |
| Limitação | não há telemetria de produção; exemplos HTTP e SQL são independentes |

## English

Start the loopback server, exercise the imported Postman-format collection
and inspect the SQL fixture using the commands above. The HTTP and SQL exercises
are deliberately separate. Compare a persistent failure, an access rejection,
a recovered failure, and missing evidence. Document impact, reproduction,
timestamps, correlation ID, hypothesis, and next escalation. No production data
or actual customer systems are used. Python integration tests exercised the
five requests; Postman runtime assertions have not yet been run.

Reference: [Postman collection docs](https://learning.postman.com/api-docs/api-reference/collections/get-collection/).
