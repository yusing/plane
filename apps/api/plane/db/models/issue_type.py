# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Django imports
from django.db import models
from django.db.models import Q

# Module imports
from .project import ProjectBaseModel
from .base import BaseModel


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


def seed_project_issue_types(project, workspace, created_by=None):
    """Ensure default work item types exist in the workspace and are linked to the project."""
    created_links = []
    for item in DEFAULT_ISSUE_TYPES:
        issue_type = IssueType.objects.filter(
            workspace=workspace,
            name__iexact=item["name"],
            deleted_at__isnull=True,
        ).first()
        if issue_type is None:
            issue_type = IssueType.objects.create(
                workspace=workspace,
                name=item["name"],
                description=item["description"],
                logo_props=item["logo_props"],
                is_default=item["is_default"],
                is_active=True,
                level=item["level"],
                created_by=created_by,
            )
        link, _ = ProjectIssueType.objects.get_or_create(
            project=project,
            issue_type=issue_type,
            deleted_at__isnull=True,
            defaults={
                "workspace": workspace,
                "level": int(item["level"]),
                "is_default": item["is_default"],
                "created_by": created_by,
            },
        )
        created_links.append(link)
    return created_links


class IssueType(BaseModel):
    workspace = models.ForeignKey("db.Workspace", related_name="issue_types", on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    logo_props = models.JSONField(default=dict)
    is_epic = models.BooleanField(default=False)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    level = models.FloatField(default=0)
    external_source = models.CharField(max_length=255, null=True, blank=True)
    external_id = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        verbose_name = "Issue Type"
        verbose_name_plural = "Issue Types"
        db_table = "issue_types"

    def __str__(self):
        return self.name


class ProjectIssueType(ProjectBaseModel):
    issue_type = models.ForeignKey("db.IssueType", related_name="project_issue_types", on_delete=models.CASCADE)
    level = models.PositiveIntegerField(default=0)
    is_default = models.BooleanField(default=False)

    class Meta:
        unique_together = ["project", "issue_type", "deleted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "issue_type"],
                condition=Q(deleted_at__isnull=True),
                name="project_issue_type_unique_project_issue_type_when_deleted_at_null",
            )
        ]
        verbose_name = "Project Issue Type"
        verbose_name_plural = "Project Issue Types"
        db_table = "project_issue_types"
        ordering = ("project", "issue_type")

    def __str__(self):
        return f"{self.project} - {self.issue_type}"
