"""Exercício de suporte N2: correlaciona chamados e logs fictícios em SQLite."""
from __future__ import annotations

import argparse
from contextlib import closing
import json
import sqlite3

# IDs de correlação e horários inventados para que o exercício seja reproduzível.
TICKETS = (
    ("LAB-101", "integração", "trace-a", "timeout ao sincronizar"),
    ("LAB-102", "acesso", "trace-b", "acesso recusado"),
    ("LAB-103", "integração", "trace-c", "sincronização intermitente"),
    ("LAB-104", "cadastro", "trace-d", "sem retorno do cliente"),
)
EVENTS = (
    ("trace-a", "2026-01-01T09:00:00Z", "gateway", 503, 82),
    ("trace-a", "2026-01-01T09:00:01Z", "gateway", 503, 91),
    ("trace-b", "2026-01-01T09:01:00Z", "identity", 401, 10),
    ("trace-c", "2026-01-01T09:02:00Z", "worker", 503, 88),
    ("trace-c", "2026-01-01T09:02:01Z", "worker", 200, 34),
    ("trace-z", "2026-01-01T09:03:00Z", "gateway", 500, 71),
)
SCHEMA = """
CREATE TABLE ticket (
    id TEXT PRIMARY KEY, queue TEXT NOT NULL,
    trace_id TEXT NOT NULL, summary TEXT NOT NULL
);
CREATE TABLE event (
    id INTEGER PRIMARY KEY, trace_id TEXT NOT NULL,
    observed_at TEXT NOT NULL, service TEXT NOT NULL,
    status INTEGER NOT NULL CHECK (status BETWEEN 100 AND 599),
    latency_ms INTEGER NOT NULL CHECK (latency_ms >= 0)
);
CREATE INDEX event_trace_time ON event(trace_id, observed_at, id);
"""
REPORT_SQL = """
SELECT t.id, t.queue, t.summary, t.trace_id,
       COUNT(e.id) AS events,
       SUM(CASE WHEN e.status >= 500 THEN 1 ELSE 0 END) AS upstream_errors,
       SUM(CASE WHEN e.status IN (401, 403) THEN 1 ELSE 0 END) AS access_errors,
       MAX(e.latency_ms) AS max_latency_ms,
       (SELECT last.status FROM event last WHERE last.trace_id = t.trace_id
        ORDER BY last.observed_at DESC, last.id DESC LIMIT 1) AS last_status
FROM ticket t LEFT JOIN event e ON e.trace_id = t.trace_id
WHERE (? IS NULL OR t.id = ?)
GROUP BY t.id, t.queue, t.summary, t.trace_id ORDER BY t.id
"""
TIMELINE_SQL = """
SELECT observed_at, service, status, latency_ms
FROM event WHERE trace_id = ? ORDER BY observed_at, id
"""


def open_fixture() -> sqlite3.Connection:
    """Cada execução usa uma base sintética independente, sem arquivo real."""
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO ticket VALUES (?, ?, ?, ?)", TICKETS)
    db.executemany(
        "INSERT INTO event(trace_id, observed_at, service, status, latency_ms) "
        "VALUES (?, ?, ?, ?, ?)", EVENTS
    )
    db.commit()
    # Bloqueia gravações acidentais depois de criar a base de demonstração.
    db.execute("PRAGMA query_only = ON")
    return db


def recommendation(row: dict) -> str:
    if not row["events"]:
        return "Coletar evidências de forma autorizada; não concluir a causa."
    if row["last_status"] in (401, 403):
        return "Verificar autenticação/permissões e escalar sem compartilhar segredos."
    if row["last_status"] >= 500:
        return "Escalar ao N3 com ID de correlação, reprodução e linha do tempo."
    if row["upstream_errors"] and 200 <= row["last_status"] < 300:
        return "Falha recuperada; verificar recorrência antes de encerrar."
    return "Revisar evidências e confirmar a resolução com o usuário."


def investigate(db: sqlite3.Connection, ticket_id: str | None = None) -> dict:
    """Relatório com LEFT JOIN: chamados sem logs não somem da análise."""
    if ticket_id is not None and (not isinstance(ticket_id, str) or not ticket_id.strip()):
        raise ValueError("Informe um identificador de chamado válido.")
    # Parâmetros SQL separam os identificadores informados da instrução.
    rows = db.execute(REPORT_SQL, (ticket_id, ticket_id)).fetchall()
    if ticket_id is not None and not rows:
        raise ValueError("Chamado não encontrado na base fictícia.")
    cases = []
    for raw in rows:
        row = dict(raw)
        timeline = db.execute(TIMELINE_SQL, (row["trace_id"],))
        row["timeline"] = [dict(event) for event in timeline]
        row["next_step"] = recommendation(row)
        cases.append(row)
    orphan_events = db.execute(
        "SELECT COUNT(*) FROM event e WHERE NOT EXISTS "
        "(SELECT 1 FROM ticket t WHERE t.trace_id = e.trace_id)"
    ).fetchone()[0]
    return {"dataset": "sintético", "tickets": cases,
            "unmatched_events_global": orphan_events,
            "limitation": "Correlação indica pistas, não comprova causa raiz."}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticket", help="Exemplo: LAB-101")
    args = parser.parse_args(argv)
    try:
        with closing(open_fixture()) as db:
            print(json.dumps(investigate(db, args.ticket), ensure_ascii=False, indent=2))
    except ValueError as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
