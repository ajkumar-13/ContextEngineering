"""Offline tests for the pure refund logic. stdlib + pytest; the MCP runtime is not needed."""
from __future__ import annotations

import pytest

from mcp_quickstart.refunds import Order, check_refund_eligibility, lookup_order


def test_simple_refund_is_eligible():
    d = check_refund_eligibility(Order("A1", total_usd=200, days_since_purchase=5), 50)
    assert d.eligible and not d.requires_manager_approval


def test_already_refunded_is_rejected():
    d = check_refund_eligibility(
        Order("A1", 200, 5, already_refunded=True), 50
    )
    assert not d.eligible and "already" in d.reason.lower()


def test_outside_window_is_rejected():
    d = check_refund_eligibility(Order("A1", 200, days_since_purchase=45), 50)
    assert not d.eligible and "window" in d.reason.lower()


def test_the_window_includes_its_last_day():
    assert check_refund_eligibility(Order("A1", 200, days_since_purchase=30), 50).eligible
    assert not check_refund_eligibility(Order("A1", 200, days_since_purchase=31), 50).eligible


def test_amount_over_total_is_rejected():
    d = check_refund_eligibility(Order("A1", total_usd=40, days_since_purchase=5), 50)
    assert not d.eligible and "exceeds" in d.reason.lower()
    assert check_refund_eligibility(Order("A1", total_usd=40, days_since_purchase=5), 40).eligible


@pytest.mark.parametrize("amount, manager", [(1000, False), (1000.01, True), (1500, True)])
def test_refund_over_1000_needs_manager_approval(amount, manager):
    d = check_refund_eligibility(Order("A1", total_usd=5000, days_since_purchase=5), amount)
    assert d.eligible and d.requires_manager_approval == manager


@pytest.mark.parametrize("amount", [0, -10, 1e-9, float("nan"), float("inf"), True])
def test_amount_that_is_no_positive_number_is_rejected(amount):
    d = check_refund_eligibility(Order("A1", 200, 5), amount)
    assert not d.eligible


@pytest.mark.parametrize("amount", [0.001, 19.999, 1000.004])
def test_amount_with_a_fraction_of_a_cent_is_rejected(amount):
    d = check_refund_eligibility(Order("A1", 5000, 5), amount)
    assert not d.eligible and "whole cents" in d.reason


def test_float_error_does_not_refuse_an_ordinary_amount():
    assert check_refund_eligibility(Order("A1", 200, 5), 19.99).eligible
    assert check_refund_eligibility(Order("A1", total_usd=0.3, days_since_purchase=5), 0.1 + 0.2).eligible


def test_order_facts_come_from_the_store():
    assert lookup_order("B-1177").total_usd == 2400.0
    assert lookup_order("Z-0000") is None
