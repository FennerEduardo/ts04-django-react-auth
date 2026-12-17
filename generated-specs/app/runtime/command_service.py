"""Executes commands in one transaction: idempotency claim, aggregate load (FOR UPDATE),
domain logic, aggregate save and outbox insert. A domain error rolls everything back."""
from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict, List, Optional

import psycopg
from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode

from app.domain import DomainValidationError, UnknownCommandError, AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkAggregate, AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkCommand, AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkState
from .contract import Caller, ForbiddenError, NotFoundError  # noqa: F401 (the HTTP layer imports them from here too)
from .schema import schema_name
from .telemetry import context_from, traceparent_of, tracer

# Aggregate type used when a request does not name one.
DEFAULT_AGGREGATE = "AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework"

# Every aggregate of the service: (aggregate class, state enum, command class, commands).
AGGREGATES: Dict[str, Any] = {
    "AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework": (AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkAggregate, AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkState, AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkCommand, {
        "process_autenticacion_jwt_y_serializacion_transaccional_en_django_rest_framework": lambda agg, cmd: agg.process_autenticacion_jwt_y_serializacion_transaccional_en_django_rest_framework(cmd),
    }),
}


@dataclass
class CommandResult:
    status: str
    aggregate_id: str
    event_type: Optional[str] = None
    version: Optional[int] = None


def body_fingerprint(payload: Dict[str, Any]) -> str:
    """3.8.0 PD-02: the fingerprint of a command's body (keys sorted), kept with its Idempotency-Key. The same key with
    another body is refused (key-reused, 422) instead of answering the first request's result."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]


# Fields never kept in the read model (validated, never stored: a password, a reset token).
SECRET = re.compile("^(password|password_confirmation|current_password|new_password|passwd|secret|token|api_key|apikey)$", re.IGNORECASE)

# Authorization by object (OWASP API1, BOLA): the field that names the owner of each aggregate type with @owner.
OWNERS: Dict[str, str] = {}


def owner_bypass_roles() -> List[str]:
    """Roles that act on every aggregate of the tenant whoever owns it (GHK_OWNER_BYPASS_ROLES, e.g. "teller,backoffice")."""
    return [r for r in re.split(r"[ ,]+", os.environ.get("GHK_OWNER_BYPASS_ROLES", "")) if r]


def owner_scope(aggregate_type: str, caller: Optional[Caller]):
    """(limited, owner): whether the caller is limited to its own aggregates of the type, and its subject."""
    if caller is None or not OWNERS.get(aggregate_type) or any(r in owner_bypass_roles() for r in caller.roles):
        return False, None
    return True, caller.subject or None


def _event_json(event: Any) -> str:
    return json.dumps({
        "type": event.type.value,
        "aggregateId": event.aggregate_id,
        "version": event.version,
        "occurredOn": event.occurred_on.isoformat(),
        "payload": event.payload,
    })


class CommandService:
    def __init__(self, dsn: str, schema: str = "public") -> None:
        self.dsn = dsn
        self.s = schema_name(schema)

    def handle(self, tenant_id: str, aggregate_id: str, command: str, payload: Optional[Dict[str, Any]] = None,
               idempotency_key: Optional[str] = None, traceparent: Optional[str] = None,
               aggregate_type: Optional[str] = None, caller: Optional[Caller] = None) -> CommandResult:
        if not tenant_id:
            raise DomainValidationError("tenant_id is required")
        aggregate_type = aggregate_type or DEFAULT_AGGREGATE
        if aggregate_type not in AGGREGATES:
            raise DomainValidationError(f"Unknown aggregate type {aggregate_type}")
        # 3.8.0 S-07: an Idempotency-Key replays only the same command on the same aggregate.
        if idempotency_key:
            idempotency_key = f"{aggregate_type}|{aggregate_id}|{command}|{idempotency_key}"
        parent = context_from(traceparent)
        with tracer().start_as_current_span(f"{aggregate_type}.{command}", context=parent, kind=SpanKind.INTERNAL,
                                            attributes={"tenant.id": tenant_id, "aggregate.id": aggregate_id}) as span:
            try:
                return self._handle(aggregate_type, tenant_id, aggregate_id, command, payload or {}, idempotency_key, trace.set_span_in_context(span, parent), caller)
            except Exception as err:
                span.record_exception(err)
                span.set_status(Status(StatusCode.ERROR, str(err)))
                raise

    def _handle(self, aggregate_type, tenant_id, aggregate_id, command, payload, key, ctx, caller=None) -> CommandResult:
        cls, state_cls, command_cls, commands = AGGREGATES[aggregate_type]
        s = self.s
        with psycopg.connect(self.dsn) as conn:  # one transaction; rolled back on exception
            if key:
                # 3.8.0 PD-02: the body's fingerprint goes in a row of its own (<key>#body); the response keeps its shape.
                body = body_fingerprint(payload)
                claimed = conn.execute(f"INSERT INTO {s}.ghk_idempotency (tenant_id, key, status) VALUES (%s, %s, 'PROCESSING') ON CONFLICT DO NOTHING", (tenant_id, key))
                if claimed.rowcount == 0:
                    row = conn.execute(f"SELECT status, response FROM {s}.ghk_idempotency WHERE tenant_id = %s AND key = %s", (tenant_id, key)).fetchone()
                    seen = conn.execute(f"SELECT status, response FROM {s}.ghk_idempotency WHERE tenant_id = %s AND key = %s", (tenant_id, key + "#body")).fetchone()
                    conn.commit()
                    if seen and seen[0] != body:
                        return CommandResult("key-reused", aggregate_id)
                    if row and row[0] == "COMPLETED":
                        return CommandResult(**{**json.loads(row[1]), "status": "replayed"})
                    return CommandResult("in-progress", aggregate_id)
                conn.execute(f"INSERT INTO {s}.ghk_idempotency (tenant_id, key, status) VALUES (%s, %s, %s)", (tenant_id, key + "#body", body))
            row = conn.execute(f"SELECT state, version, owner_id FROM {s}.ghk_aggregates WHERE tenant_id = %s AND aggregate_type = %s AND id = %s FOR UPDATE",
                               (tenant_id, aggregate_type, aggregate_id)).fetchone()
            # BOLA: another owner's aggregate does not exist for this caller (404, not 403: its existence is not revealed).
            limited, scope = owner_scope(aggregate_type, caller)
            if row and limited and (scope is None or row[2] != scope):
                raise NotFoundError(f"{aggregate_type} {aggregate_id} was not found")
            if not row and limited and scope is None:
                raise ForbiddenError(f"{aggregate_type} needs a token with a subject (sub) to own what it creates")
            aggregate = cls.restore(aggregate_id, state_cls(row[0]), int(row[1])) if row else cls(aggregate_id)
            handler = commands.get(command)
            if handler is None:
                raise UnknownCommandError(f"Unknown command {command}")
            event = handler(aggregate, command_cls(aggregate_id, payload))
            conn.execute(
                f"INSERT INTO {s}.ghk_aggregates (tenant_id, aggregate_type, id, state, version) VALUES (%s, %s, %s, %s, %s) "
                f"ON CONFLICT (tenant_id, aggregate_type, id) DO UPDATE SET state = EXCLUDED.state, version = EXCLUDED.version, updated_at = now()",
                (tenant_id, aggregate_type, aggregate_id, aggregate.state.value, aggregate.version))
            # The read model: the fields the commands wrote, the last value of each (secrets left out).
            data = {k: v for k, v in payload.items() if not SECRET.match(k)}
            # The owner is set once, when the aggregate is created: the caller, or the payload's owner field when a bypass
            # role (a teller) creates it for a customer. Its field in the read model always names it.
            owner_field = OWNERS.get(aggregate_type)
            owner = row[2] if row else (scope if limited else (str(payload[owner_field]) if owner_field and payload.get(owner_field) not in (None, "") else (caller.subject if caller else None)))
            if owner_field and owner:
                data[owner_field] = owner
            conn.execute(
                f"UPDATE {s}.ghk_aggregates SET data = (COALESCE(NULLIF(data, ''), '{{}}')::jsonb || %s::jsonb)::text, owner_id = COALESCE(owner_id, %s) "
                f"WHERE tenant_id = %s AND aggregate_type = %s AND id = %s",
                (json.dumps(data), owner if owner_field else None, tenant_id, aggregate_type, aggregate_id))
            conn.execute(
                f"INSERT INTO {s}.ghk_outbox (id, tenant_id, aggregate_id, event_type, payload, traceparent) VALUES (%s, %s, %s, %s, %s, %s)",
                (str(uuid.uuid4()), tenant_id, aggregate_id, event.type.value, _event_json(event), traceparent_of(ctx)))
            result = CommandResult("created", aggregate_id, event.type.value, event.version)
            if key:
                conn.execute(f"UPDATE {s}.ghk_idempotency SET status = 'COMPLETED', response = %s WHERE tenant_id = %s AND key = %s",
                             (json.dumps(asdict(result)), tenant_id, key))
            conn.commit()
            return result

    def load(self, tenant_id: str, aggregate_id: str, aggregate_type: str = DEFAULT_AGGREGATE) -> Optional[Dict[str, Any]]:
        """The aggregate as tenant `tenant_id` sees it (None for other tenants' aggregates)."""
        with psycopg.connect(self.dsn) as conn:
            row = conn.execute(f"SELECT state, version FROM {self.s}.ghk_aggregates WHERE tenant_id = %s AND aggregate_type = %s AND id = %s",
                               (tenant_id, aggregate_type, aggregate_id)).fetchone()
        return {"state": row[0], "version": int(row[1])} if row else None

    def get(self, tenant_id: str, aggregate_type: str, aggregate_id: str, caller: Optional[Caller] = None) -> Optional[Dict[str, Any]]:
        """One aggregate of the tenant: the fields its commands wrote, with id, state and version. None when it does not
        exist, belongs to another tenant or (BOLA) to another owner."""
        limited, scope = owner_scope(aggregate_type, caller)
        if limited and scope is None:
            return None
        sql = f"SELECT id, state, version, data FROM {self.s}.ghk_aggregates WHERE tenant_id = %s AND aggregate_type = %s AND id = %s"
        params = [tenant_id, aggregate_type, aggregate_id]
        if limited:
            sql += " AND owner_id = %s"
            params.append(scope)
        with psycopg.connect(self.dsn) as conn:
            row = conn.execute(sql, params).fetchone()
        if not row:
            return None
        item = json.loads(row[3] or "{}")
        item.update({"id": row[0], "state": row[1], "version": int(row[2])})
        return item
