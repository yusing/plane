# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from collections import defaultdict
from uuid import uuid4

from django.db import migrations
from django.db.models import Count, F


def remap_filter_values(data, replacements, *, rich=False):
    """Keep saved type selections on the same projects after the split."""
    if not replacements or not isinstance(data, dict):
        return data
    if "not" in data:
        return {"not": remap_filter_values(data["not"], replacements, rich=rich)}
    for op in ("and", "or"):
        if isinstance(data.get(op), list):
            return {op: [remap_filter_values(child, replacements, rich=rich) for child in data[op]]}

    updated = {}
    for key, value in data.items():
        if key not in ("issue_type", "type_id", "type_id__exact", "type_id__in"):
            updated[key] = value
            continue
        if isinstance(value, list):
            selected = value
        elif isinstance(value, str):
            selected = [part.strip() for part in value.split(",")]
        else:
            updated[key] = value
            continue
        ids = [new for old in selected for new in replacements.get(str(old), [old])]
        if rich:
            # Rich-filter widgets read __in from a single comma-separated value.
            if len(ids) > 1:
                key = "type_id__in"
            csv = ",".join(map(str, ids))
            if key in updated:
                # Multiple lookups on the same field in a leaf are ANDed.
                existing = updated[key].split(",")
                overlap = [item for item in existing if item in ids]
                if not overlap:
                    return data  # The original disjoint lookups still match nothing.
                csv = ",".join(overlap)
            updated[key] = csv
        else:
            updated[key] = ids if isinstance(value, list) or len(ids) != 1 else ids[0]
    return updated


def isolate_project_issue_types(apps, schema_editor):
    Link = apps.get_model("db", "ProjectIssueType")
    shared = (
        Link._base_manager.order_by()
        .values("issue_type_id")
        .annotate(projects=Count("project_id", distinct=True))
        .filter(projects__gt=1)
    )
    project_ids = defaultdict(dict)
    workspace_ids = defaultdict(dict)
    for group in shared.iterator():
        original_id = group["issue_type_id"]
        links = Link._base_manager.filter(issue_type_id=original_id)
        # Keep the original ID for the oldest live association, when possible.
        projects = list(
            dict.fromkeys(
                links.order_by(F("deleted_at").asc(nulls_first=True), "created_at", "pk").values_list(
                    "project_id", flat=True
                )
            )
        )
        original = apps.get_model("db", "IssueType")._base_manager.get(pk=original_id)
        replacements = [str(original_id)]
        for project in projects[1:]:
            original.pk = uuid4()
            original.save(force_insert=True)
            links.filter(project_id=project).update(issue_type_id=original.pk)
            for name, field in (("Issue", "type_id"), ("DraftIssue", "type_id"), ("IssueVersion", "type")):
                apps.get_model("db", name)._base_manager.filter(project_id=project, **{field: original_id}).update(
                    **{field: original.pk}
                )
            activities = apps.get_model("db", "IssueActivity")._base_manager.filter(project_id=project, field="type")
            for field in ("old_identifier", "new_identifier"):
                activities.filter(**{field: original_id}).update(**{field: original.pk})
            project_ids[project][str(original_id)] = [str(original.pk)]
            replacements.append(str(original.pk))
        workspace_ids[original.workspace_id][str(original_id)] = replacements

    for name in (
        "ProjectUserProperty",
        "ModuleUserProperties",
        "CycleUserProperties",
        "IssueView",
        "WorkspaceUserProperties",
    ):
        model = apps.get_model("db", name)
        fields = ["filters", "rich_filters"]
        if name == "IssueView":
            fields.append("query")
        rows = model._base_manager.filter(workspace_id__in=workspace_ids)
        for row in rows.iterator():
            project = getattr(row, "project_id", None)
            replacements = project_ids.get(project, {}) if project else workspace_ids[row.workspace_id]
            updates = {}
            for field in fields:
                old = getattr(row, field)
                new = remap_filter_values(old, replacements, rich=field == "rich_filters")
                if old != new:
                    updates[field] = new
            if updates:
                model._base_manager.filter(pk=row.pk).update(**updates)


class Migration(migrations.Migration):
    dependencies = [("db", "0127_numeric_priority")]
    operations = [migrations.RunPython(isolate_project_issue_types, migrations.RunPython.noop)]
