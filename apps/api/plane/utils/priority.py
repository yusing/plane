# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

PRIORITY_MIN = Decimal("0.0")
PRIORITY_MAX = Decimal("10.0")
PRIORITY_STEP = Decimal("0.1")
PRIORITY_DEFAULT = Decimal("0.0")

PRIORITY_PRESETS = (
    Decimal("10.0"),
    Decimal("7.5"),
    Decimal("5.0"),
    Decimal("2.5"),
    Decimal("0.0"),
)

LEGACY_PRIORITY_MAP = {
    "urgent": Decimal("10.0"),
    "high": Decimal("7.5"),
    "medium": Decimal("5.0"),
    "low": Decimal("2.5"),
    "none": Decimal("0.0"),
}


def parse_priority(value: Any) -> Decimal:
    """Parse and validate a numeric priority in [0.0, 10.0] with 0.1 step."""
    if value is None or isinstance(value, bool):
        raise ValueError("Priority must be a number between 0 and 10 in 0.1 steps.")
    try:
        raw = Decimal(str(value).strip()) if isinstance(value, str) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Priority must be a number between 0 and 10 in 0.1 steps.") from exc
    if not raw.is_finite():
        raise ValueError("Priority must be a finite number between 0 and 10 in 0.1 steps.")
    if raw < PRIORITY_MIN or raw > PRIORITY_MAX:
        raise ValueError("Priority must be between 0.0 and 10.0.")
    scaled = raw * Decimal("10")
    if scaled != scaled.to_integral_value():
        raise ValueError("Priority must be in 0.1 increments.")
    return raw.quantize(PRIORITY_STEP)


def format_priority(value: Any) -> str:
    """Format a priority value to one decimal place (e.g. '7.5')."""
    if value is None or value == "":
        return "0.0"
    try:
        return f"{parse_priority(value):.1f}"
    except ValueError:
        return str(value)


def validate_priority_step(value: Any) -> None:
    try:
        parse_priority(value)
    except ValueError as exc:
        raise DjangoValidationError(str(exc)) from exc


class PriorityField(serializers.DecimalField):
    """DRF field for numeric priorities in [0.0, 10.0] with 0.1 step, serialized as float."""

    def __init__(self, **kwargs):
        kwargs.setdefault("max_digits", 3)
        kwargs.setdefault("decimal_places", 1)
        kwargs.setdefault("min_value", PRIORITY_MIN)
        kwargs.setdefault("max_value", PRIORITY_MAX)
        kwargs.setdefault("coerce_to_string", False)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        if data is None and self.allow_null:
            return None
        try:
            return parse_priority(data)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def to_representation(self, value):
        if value is None:
            return None
        return float(value)
