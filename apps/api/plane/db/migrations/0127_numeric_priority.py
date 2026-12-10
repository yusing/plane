# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from decimal import Decimal
import django.core.validators
from django.db import migrations, models
import plane.utils.priority

LEGACY_PRIORITY_STRINGS = {
    "urgent": "10.0",
    "high": "7.5",
    "medium": "5.0",
    "low": "2.5",
    "none": "0.0",
}


def _map_priority_value(value):
    if value is None:
        return "0.0"
    raw = str(value).strip().lower()
    if raw in LEGACY_PRIORITY_STRINGS:
        return LEGACY_PRIORITY_STRINGS[raw]
    try:
        return f"{plane.utils.priority.parse_priority(raw):.1f}"
    except ValueError:
        return "0.0"


def convert_legacy_priorities_to_numeric(apps, schema_editor):
    Issue = apps.get_model("db", "Issue")
    DraftIssue = apps.get_model("db", "DraftIssue")
    IssueVersion = apps.get_model("db", "IssueVersion")
    IssueActivity = apps.get_model("db", "IssueActivity")
    IssueView = apps.get_model("db", "IssueView")

    for model in (Issue, DraftIssue, IssueVersion):
        for legacy, numeric in LEGACY_PRIORITY_STRINGS.items():
            model._base_manager.filter(priority=legacy).update(priority=numeric)
        for obj in model._base_manager.exclude(priority__in=list(LEGACY_PRIORITY_STRINGS.values())).only("id", "priority").iterator():
            mapped = _map_priority_value(obj.priority)
            if obj.priority != mapped:
                model._base_manager.filter(pk=obj.pk).update(priority=mapped)

    for activity in IssueActivity._base_manager.filter(field="priority").only("id", "old_value", "new_value").iterator():
        old_mapped = _map_priority_value(activity.old_value) if activity.old_value is not None else None
        new_mapped = _map_priority_value(activity.new_value) if activity.new_value is not None else None
        if old_mapped != activity.old_value or new_mapped != activity.new_value:
            IssueActivity._base_manager.filter(pk=activity.pk).update(old_value=old_mapped, new_value=new_mapped)

    for view in IssueView._base_manager.only("id", "filters", "rich_filters").iterator():
        changed = False
        filters = view.filters
        if isinstance(filters, dict) and isinstance(filters.get("priority"), list):
            mapped_list = [_map_priority_value(p) for p in filters["priority"]]
            if mapped_list != filters["priority"]:
                filters = {**filters, "priority": mapped_list}
                changed = True
        rich_filters = view.rich_filters
        if isinstance(rich_filters, dict):
            updated_rf = dict(rich_filters)
            for key, val in list(updated_rf.items()):
                if key == "priority" or key.startswith("priority__"):
                    if isinstance(val, str):
                        parts = [_map_priority_value(p) for p in val.split(",") if p.strip()]
                        joined = ",".join(parts)
                        if joined != val:
                            updated_rf[key] = joined
                            changed = True
                    elif isinstance(val, list):
                        mapped_list = [_map_priority_value(p) for p in val]
                        if mapped_list != val:
                            updated_rf[key] = mapped_list
                            changed = True
            if changed:
                rich_filters = updated_rf
        if changed:
            IssueView._base_manager.filter(pk=view.pk).update(filters=filters, rich_filters=rich_filters)


def revert_numeric_priorities_to_legacy(apps, schema_editor):
    Issue = apps.get_model("db", "Issue")
    DraftIssue = apps.get_model("db", "DraftIssue")
    IssueVersion = apps.get_model("db", "IssueVersion")

    def _to_legacy(val):
        try:
            num = float(val)
        except (TypeError, ValueError):
            return "none"
        if num <= 0.0:
            return "none"
        if num <= 3.3:
            return "low"
        if num <= 6.6:
            return "medium"
        if num <= 8.9:
            return "high"
        return "urgent"

    for model in (Issue, DraftIssue, IssueVersion):
        for obj in model._base_manager.only("id", "priority").iterator():
            model._base_manager.filter(pk=obj.pk).update(priority=_to_legacy(obj.priority))


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0126_work_item_types_diff_and_signatures"),
    ]

    operations = [
        migrations.RunPython(convert_legacy_priorities_to_numeric, revert_numeric_priorities_to_legacy),
        migrations.AlterField(
            model_name="draftissue",
            name="priority",
            field=models.DecimalField(
                decimal_places=1,
                default=Decimal("0.0"),
                max_digits=3,
                validators=[
                    django.core.validators.MinValueValidator(Decimal("0.0")),
                    django.core.validators.MaxValueValidator(Decimal("10.0")),
                    plane.utils.priority.validate_priority_step,
                ],
                verbose_name="Issue Priority",
            ),
        ),
        migrations.AlterField(
            model_name="issue",
            name="priority",
            field=models.DecimalField(
                decimal_places=1,
                default=Decimal("0.0"),
                max_digits=3,
                validators=[
                    django.core.validators.MinValueValidator(Decimal("0.0")),
                    django.core.validators.MaxValueValidator(Decimal("10.0")),
                    plane.utils.priority.validate_priority_step,
                ],
                verbose_name="Issue Priority",
            ),
        ),
        migrations.AlterField(
            model_name="issueversion",
            name="priority",
            field=models.DecimalField(
                decimal_places=1,
                default=Decimal("0.0"),
                max_digits=3,
                validators=[
                    django.core.validators.MinValueValidator(Decimal("0.0")),
                    django.core.validators.MaxValueValidator(Decimal("10.0")),
                    plane.utils.priority.validate_priority_step,
                ],
                verbose_name="Issue Priority",
            ),
        ),
    ]
