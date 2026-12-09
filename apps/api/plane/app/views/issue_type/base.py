# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import transaction
from rest_framework import status
from rest_framework.response import Response

from plane.app.permissions import ROLE, allow_permission
from plane.app.serializers.issue_type import IssueTypeSerializer
from plane.db.models import Issue, IssueType, Project, ProjectIssueType
from .. import BaseViewSet


class IssueTypeViewSet(BaseViewSet):
    serializer_class = IssueTypeSerializer
    model = IssueType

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

    def _serialize_for_project(self, issue_types, project_id):
        links = {
            link.issue_type_id: link
            for link in ProjectIssueType.objects.filter(
                project_id=project_id,
                deleted_at__isnull=True,
            )
        }
        data = IssueTypeSerializer(issue_types, many=True).data
        for item in data:
            link = links.get(item["id"]) or next(
                (v for k, v in links.items() if str(k) == str(item["id"])),
                None,
            )
            if link is not None:
                item["is_default"] = link.is_default
                item["level"] = link.level
        return data

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST])
    def list(self, request, slug, project_id):
        queryset = self.get_queryset()
        return Response(self._serialize_for_project(queryset, project_id), status=status.HTTP_200_OK)

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST])
    def retrieve(self, request, slug, project_id, pk):
        issue_type = self.get_queryset().filter(pk=pk).first()
        if not issue_type:
            return Response({"error": "Issue type not found"}, status=status.HTTP_404_NOT_FOUND)
        data = self._serialize_for_project([issue_type], project_id)[0]
        return Response(data, status=status.HTTP_200_OK)

    @allow_permission([ROLE.ADMIN])
    def create(self, request, slug, project_id):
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
                ProjectIssueType.objects.filter(
                    project_id=project_id, deleted_at__isnull=True, is_default=True
                ).update(is_default=False)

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

        data = self._serialize_for_project([issue_type], project_id)[0]
        return Response(data, status=status.HTTP_201_CREATED)

    @allow_permission([ROLE.ADMIN])
    def partial_update(self, request, slug, project_id, pk):
        issue_type = self.get_queryset().filter(pk=pk).first()
        if not issue_type:
            return Response({"error": "Issue type not found"}, status=status.HTTP_404_NOT_FOUND)

        name = request.data.get("name")
        if name is not None:
            name = name.strip()
            if not name:
                return Response({"name": ["Name is required"]}, status=status.HTTP_400_BAD_REQUEST)
            if (
                IssueType.objects.filter(
                    project_issue_types__project_id=project_id,
                    project_issue_types__deleted_at__isnull=True,
                    name__iexact=name,
                )
                .exclude(pk=pk)
                .exists()
            ):
                return Response({"name": ["The issue type name is already taken"]}, status=status.HTTP_400_BAD_REQUEST)

        serializer = IssueTypeSerializer(issue_type, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            serializer.save()
            if "is_default" in request.data and request.data.get("is_default"):
                ProjectIssueType.objects.filter(
                    project_id=project_id, deleted_at__isnull=True
                ).update(is_default=False)
                ProjectIssueType.objects.filter(
                    project_id=project_id, issue_type_id=pk, deleted_at__isnull=True
                ).update(is_default=True)

        data = self._serialize_for_project([issue_type], project_id)[0]
        return Response(data, status=status.HTTP_200_OK)

    @allow_permission([ROLE.ADMIN])
    def mark_as_default(self, request, slug, project_id, pk):
        issue_type = self.get_queryset().filter(pk=pk).first()
        if not issue_type:
            return Response({"error": "Issue type not found"}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            ProjectIssueType.objects.filter(
                project_id=project_id, deleted_at__isnull=True
            ).update(is_default=False)
            ProjectIssueType.objects.filter(
                project_id=project_id, issue_type_id=pk, deleted_at__isnull=True
            ).update(is_default=True)

        data = self._serialize_for_project([issue_type], project_id)[0]
        return Response(data, status=status.HTTP_200_OK)

    @allow_permission([ROLE.ADMIN])
    def destroy(self, request, slug, project_id, pk):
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
