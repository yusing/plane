# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from importlib import import_module
from types import SimpleNamespace

import pytest
from django.db.migrations.loader import MigrationLoader
from django.test import override_settings

from plane.db.models import DraftIssue, Issue, IssueType, IssueView, Project, ProjectIssueType, ProjectMember
from plane.db.models.issue_type import seed_project_issue_types
from plane.utils.filters.filter_backend import ComplexFilterBackend
from plane.utils.filters.filterset import IssueFilterSet


pytestmark = pytest.mark.unit


@pytest.fixture
def projects(workspace, create_user):
    result = []
    for identifier in ("ONE", "TWO"):
        project = Project.objects.create(name=identifier, identifier=identifier, workspace=workspace)
        ProjectMember.objects.create(project=project, member=create_user, role=20)
        result.append(project)
    return result


@pytest.mark.parametrize("public", [False, True])
def test_seeded_catalog_edits_are_project_local(request, projects, workspace, public):
    client = request.getfixturevalue("api_key_client" if public else "session_client")
    one, two = projects
    for project in projects:
        seed_project_issue_types(project, workspace)
    links = ProjectIssueType.objects.filter(issue_type__name="TODO")
    first, second = (links.get(project=project).issue_type for project in projects)
    api = "/api/v1" if public else "/api"
    resource = "work-item-types" if public else "issue-types"
    url = f"{api}/workspaces/{workspace.slug}/projects/{one.pk}/{resource}/"
    resp = client.patch(f"{url}{first.pk}/", {"name": "Personal", "logo_props": {"color": "#112233"}}, format="json")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Personal"
    second.refresh_from_db()
    assert second.name == "TODO"
    assert second.logo_props["color"] != "#112233"
    assert client.patch(f"{url}{second.pk}/", {"name": "wrong"}, format="json").status_code == 404
    assert client.patch(f"{url}{first.pk}/", {"name": "fIxMe"}, format="json").status_code == 400


def test_split_legacy_types_preserves_assignments_and_filters(projects, workspace, create_user):
    one, two = projects
    shared = IssueType.objects.create(workspace=workspace, name="Legacy", logo_props={"color": "#123456"})
    for project in projects:
        ProjectIssueType.objects.create(project=project, issue_type=shared, is_default=True)
    other = IssueType.objects.create(workspace=workspace, name="Other")
    unrelated = Issue.objects.create(project=one, workspace=workspace, name="Other", type=other)
    original_issue = Issue.objects.create(project=one, workspace=workspace, name="One", type=shared)
    issue = Issue.objects.create(project=two, workspace=workspace, name="Existing", type=shared)
    draft = DraftIssue.objects.create(project=two, workspace=workspace, name="Draft", type=shared)
    views = [
        IssueView.objects.create(
            project=project,
            workspace=workspace,
            name="Saved filter",
            filters={"issue_type": [str(shared.pk)]},
            owned_by=create_user,
        )
        for project in (one, two, None)
    ]

    matching = {original_issue.pk, issue.pk}
    cases = [
        ({"type_id__exact": str(shared.pk)}, matching),
        ({"type_id__in": f"{shared.pk},{other.pk}"}, matching | {unrelated.pk}),
        ({"not": {"type_id__exact": str(shared.pk)}}, {unrelated.pk}),
    ]
    rich_views = [
        IssueView.objects.create(workspace=workspace, name="Rich", owned_by=create_user, rich_filters=expression)
        for expression, _ in cases
    ]

    def check_rich_views():
        for view, (_, expected) in zip(rich_views, cases):
            view.refresh_from_db()
            results = ComplexFilterBackend().filter_queryset(
                None,
                Issue.objects.all(),
                SimpleNamespace(filterset_class=IssueFilterSet),
                filter_data=view.rich_filters,
            )
            assert set(results.values_list("pk", flat=True)) == expected

    check_rich_views()
    migration = import_module("plane.db.migrations.0128_isolate_project_issue_types")
    with override_settings(MIGRATION_MODULES={}):
        historical_apps = MigrationLoader(None).project_state([("db", "0127_numeric_priority")]).apps
        migration.isolate_project_issue_types(historical_apps, None)

    local = ProjectIssueType.objects.get(project=two).issue_type
    assert local.pk != shared.pk
    assert local.name == shared.name
    assert local.logo_props == shared.logo_props
    issue.refresh_from_db()
    draft.refresh_from_db()
    assert issue.type_id == draft.type_id == local.pk
    assert ProjectIssueType.objects.get(project=one, is_default=True).issue_type_id == shared.pk
    for view, expected in zip(views, ([str(shared.pk)], [str(local.pk)], [str(shared.pk), str(local.pk)])):
        view.refresh_from_db()
        assert view.filters["issue_type"] == expected
        assert view.query["type_id__in"] == expected
    check_rich_views()
