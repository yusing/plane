# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import transaction
from rest_framework import status
from rest_framework.response import Response

from plane.api.serializers.issue_type import IssueTypeSerializer
from plane.app.permissions import ProjectAdminPermission, ProjectLitePermission
from plane.db.models import Issue, IssueType, Project, ProjectIssueType
from .base import BaseAPIView


def _serialize_project_types(issue_types, project_id):
    links = {
        str(link.issue_type_id): link
        for link in ProjectIssueType.objects.filter(
            project_id=project_id,
            deleted_at__isnull=True,
        )
    }
    data = IssueTypeSerializer(issue_types, many=True).data
    for item in data:
        link = links.get(str(item["id"]))
        if link is not None:
            item["is_default"] = link.is_default
            item["level"] = link.level
    return data


class IssueTypeListCreateAPIEndpoint(BaseAPIView):
    """List and create work item types for a project."""

    serializer_class = IssueTypeSerializer
    model = IssueType

    def get_permissions(self):
        if self.request.method == "GET":
            return [ProjectLitePermission()]
        return [ProjectAdminPermission()]

    def get_queryset(self):
        return (
            IssueType.objects.filter(
                workspace__slug=self.kwargs.get("slug"),
                project_issue_types__project_id=self.kwargs.get("project_id"),
                project_issue_types__deleted_at__isnull=True,
                is_active=True,
            )
            .order_by("project_issue_types__level", "level", "name")
            .distinct()
        )

    def get(self, request, slug, project_id):
        results = _serialize_project_types(self.get_queryset(), project_id)
        return Response({"results": results}, status=status.HTTP_200_OK)

    def post(self, request, slug, project_id):
        project = Project.objects.get(pk=project_id, workspace__slug=slug)
        name = (request.data.get("name") or "").strip()
        if not name:
            return Response({"name": ["Name is required"]}, status=status.HTTP_400_BAD_REQUEST)

        if IssueType.objects.filter(
            project_issue_types__project_id=project_id,
            project_issue_types__deleted_at__isnull=True,
            name__iexact=name,
        ).exists():
            return Response({"name": ["The issue type name is already taken"]}, status=status.HTTP_400_BAD_REQUEST)

        serializer = IssueTypeSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        is_default = bool(serializer.validated_data.get("is_default", False))
        with transaction.atomic():
            if is_default:
                ProjectIssueType.objects.filter(project_id=project_id, deleted_at__isnull=True, is_default=True).update(
                    is_default=False
                )

            issue_type = serializer.save(workspace=project.workspace, created_by=request.user)
            max_level = (
                ProjectIssueType.objects.filter(project_id=project_id, deleted_at__isnull=True)
                .order_by("-level")
                .values_list("level", flat=True)
                .first()
            )
            ProjectIssueType.objects.create(
                workspace=project.workspace,
                project=project,
                issue_type=issue_type,
                level=(max_level + 1) if max_level is not None else 0,
                is_default=is_default,
                created_by=request.user,
            )

        data = _serialize_project_types([issue_type], project_id)[0]
        return Response(data, status=status.HTTP_201_CREATED)


class IssueTypeDetailAPIEndpoint(BaseAPIView):
    """Retrieve, update, or delete a project work item type."""

    serializer_class = IssueTypeSerializer
    model = IssueType

    def get_permissions(self):
        if self.request.method == "GET":
            return [ProjectLitePermission()]
        return [ProjectAdminPermission()]

    def get_queryset(self):
        return (
            IssueType.objects.filter(
                workspace__slug=self.kwargs.get("slug"),
                project_issue_types__project_id=self.kwargs.get("project_id"),
                project_issue_types__deleted_at__isnull=True,
                is_active=True,
            )
            .order_by("project_issue_types__level", "level", "name")
            .distinct()
        )

    def get(self, request, slug, project_id, pk):
        issue_type = self.get_queryset().filter(pk=pk).first()
        if not issue_type:
            return Response({"error": "Issue type not found"}, status=status.HTTP_404_NOT_FOUND)
        data = _serialize_project_types([issue_type], project_id)[0]
        return Response(data, status=status.HTTP_200_OK)

    def patch(self, request, slug, project_id, pk):
        issue_type = self.get_queryset().filter(pk=pk).first()
        if not issue_type:
            return Response({"error": "Issue type not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = IssueTypeSerializer(issue_type, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        name = serializer.validated_data.get("name")
        if name and self.get_queryset().exclude(pk=pk).filter(name__iexact=name).exists():
            return Response({"name": ["The issue type name is already taken"]}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            serializer.save()
            if serializer.validated_data.get("is_default"):
                ProjectIssueType.objects.filter(project_id=project_id, deleted_at__isnull=True).update(is_default=False)
                ProjectIssueType.objects.filter(
                    project_id=project_id, issue_type_id=pk, deleted_at__isnull=True
                ).update(is_default=True)

        data = _serialize_project_types([issue_type], project_id)[0]
        return Response(data, status=status.HTTP_200_OK)

    def delete(self, request, slug, project_id, pk):
        link = ProjectIssueType.objects.filter(
            project_id=project_id,
            workspace__slug=slug,
            issue_type_id=pk,
            deleted_at__isnull=True,
        ).first()
        if not link:
            return Response({"error": "Issue type not found"}, status=status.HTTP_404_NOT_FOUND)
        if link.is_default:
            return Response({"error": "Default issue type cannot be deleted"}, status=status.HTTP_400_BAD_REQUEST)

        Issue.objects.filter(project_id=project_id, type_id=pk).update(type=None)
        link.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
