"""The runtime contract (app/runtime/contract.py): field rules, roles and money, without a database."""
from decimal import Decimal

import pytest

from app.domain import DomainValidationError, UnknownCommandError
from app.runtime.contract import CONTRACTS, Caller, ForbiddenError, PayloadValidationError, authorize, check_command, field_errors, money

OP = {"fields": [
    {"name": "amount", "rules": ["required", "money", "unsigned"]},
    {"name": "currency", "rules": ["required", "currency"]},
    {"name": "email", "rules": ["email"]},
    {"name": "id", "rules": ["uuid"]},
    {"name": "count", "rules": ["integer", "min 1", "max 10"]},
    {"name": "kind", "rules": ["enum a,b"]},
    {"name": "on", "rules": ["date"]},
], "roles": ["teller"], "permissions": ["transfers:write"]}


def rules_of(payload):
    return sorted((e["field"], e["rule"]) for e in field_errors(OP, payload))


def test_a_valid_payload_has_no_errors():
    assert field_errors(OP, {"amount": "1250.50", "currency": "USD", "email": "a@b.co", "id": "00000000-0000-4000-8000-000000000001",
                             "count": 3, "kind": "a", "on": "2026-01-15"}) == []


def test_every_broken_field_is_listed():
    assert rules_of({"currency": "usd", "email": "x", "id": "1", "count": 0, "kind": "c", "on": "someday"}) == [
        ("amount", "required"), ("count", "min"), ("currency", "currency"), ("email", "email"), ("id", "uuid"), ("kind", "enum"), ("on", "date")]
    assert rules_of({"amount": "-5.00", "currency": "USD"}) == [("amount", "unsigned")]
    assert rules_of({"amount": "10.5", "currency": "JPY", "count": 2.5}) == [("amount", "money"), ("count", "integer")]
    assert rules_of({"amount": 10, "currency": "USD", "count": True}) == [("amount", "money"), ("count", "integer"), ("count", "min")]
    assert field_errors(OP, {"currency": "USD"})[0]["message"] == "amount is required"


def test_roles_and_permissions():
    authorize(OP, Caller(roles=["teller"], permissions=["transfers:write"]), "T.x")
    with pytest.raises(ForbiddenError, match="role teller"):
        authorize(OP, Caller(roles=["customer"], permissions=["transfers:write"]), "T.x")
    with pytest.raises(ForbiddenError, match="permission transfers:write"):
        authorize(OP, Caller(roles=["teller"]), "T.x")


def test_check_command_knows_the_commands_of_the_contract():
    with pytest.raises(UnknownCommandError):
        check_command("NoSuchAggregate", "x", {})
    CONTRACTS["ContractTest"] = {"commands": {"pay": OP}}
    with pytest.raises(ForbiddenError):
        check_command("ContractTest", "pay", {"amount": "1.00", "currency": "USD"}, Caller(roles=["customer"]))
    check_command("ContractTest", "pay", {"amount": "1.00", "currency": "USD"})
    with pytest.raises(PayloadValidationError) as err:
        check_command("ContractTest", "pay", {"currency": "USD"})
    assert err.value.errors == [{"field": "amount", "rule": "required", "message": "amount is required"}]
    assert isinstance(err.value, DomainValidationError)


def test_money_is_exact_with_the_currency_scale():
    assert money("1250.5", "USD") == Decimal("1250.50")
    assert str(money("1250.5", "USD")) == "1250.50"
    assert str(money("1250", "JPY")) == "1250"
    with pytest.raises(DomainValidationError):
        money("10.5", "JPY")
    with pytest.raises(DomainValidationError):
        money("ten", "USD")
