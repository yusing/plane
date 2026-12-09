# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations, models


DEFAULT_ISSUE_TYPES = [
    {
        "name": "TODO",
        "description": "General task or action item",
        "logo_props": {"color": "#3A82F6"},
        "is_default": True,
        "level": 0,
    },
    {
        "name": "FR",
        "description": "Feature request",
        "logo_props": {"color": "#8B5CF6"},
        "is_default": False,
        "level": 1,
    },
    {
        "name": "FIXME",
        "description": "Bug, defect, or broken behavior to fix",
        "logo_props": {"color": "#EF4444"},
        "is_default": False,
        "level": 2,
    },
    {
        "name": "CLEANUP",
        "description": "Refactor, technical debt, or cleanup",
        "logo_props": {"color": "#10B981"},
        "is_default": False,
        "level": 3,
    },
]


def seed_existing_projects_issue_types(apps, schema_editor):
    Project = apps.get_model("db", "Project")
    IssueType = apps.get_model("db", "IssueType")
    ProjectIssueType = apps.get_model("db", "ProjectIssueType")

    Project._base_manager.filter(deleted_at__isnull=True, is_issue_type_enabled=False).update(
        is_issue_type_enabled=True
    )

    for project in Project._base_manager.filter(deleted_at__isnull=True).select_related("workspace").iterator():
        workspace = project.workspace
        for item in DEFAULT_ISSUE_TYPES:
            issue_type = (
                IssueType._base_manager.filter(
                    workspace_id=workspace.id,
                    name__iexact=item["name"],
                    deleted_at__isnull=True,
                )
                .order_by("created_at")
                .first()
            )
            if issue_type is None:
                issue_type = IssueType._base_manager.create(
                    workspace_id=workspace.id,
                    name=item["name"],
                    description=item["description"],
                    logo_props=item["logo_props"],
                    is_default=item["is_default"],
                    is_active=True,
                    level=item["level"],
                )
            if not ProjectIssueType._base_manager.filter(
                project_id=project.id,
                issue_type_id=issue_type.id,
                deleted_at__isnull=True,
            ).exists():
                ProjectIssueType._base_manager.create(
                    workspace_id=workspace.id,
                    project_id=project.id,
                    issue_type_id=issue_type.id,
                    level=int(item["level"]),
                    is_default=item["is_default"],
                )


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0125_reset_project_deploy_board_identity"),
    ]

    operations = [
        migrations.AlterField(
            model_name="project",
            name="is_issue_type_enabled",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="issue",
            name="signature",
            field=models.JSONField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="issueactivity",
            name="diff",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="issueactivity",
            name="signature",
            field=models.JSONField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="issuecomment",
            name="signature",
            field=models.JSONField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="issuecomment",
            name="signature_history",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.RunPython(seed_existing_projects_issue_types, migrations.RunPython.noop),
    ]
