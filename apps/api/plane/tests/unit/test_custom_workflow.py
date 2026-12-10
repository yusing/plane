# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Unit tests for custom MEKUGI workflow features:
- Default states (Open, In Progress, Done, Obsolete) and default work item types (TODO, FR, FIXME, CLEANUP)
- Archiving work items in any state group (replacing Stale)
- Native description unified diff changelog and type activity tracking
- Native agent/actor signatures on issues, comments (with signature_history), and activities
"""

from importlib import import_module
from unittest.mock import patch
import json
import pytest
from django.db import connection
from django.test import RequestFactory
from rest_framework.test import APIClient
from django.utils import timezone

from plane.bgtasks.issue_activities_task import issue_activity
from plane.db.models import (
    DEFAULT_STATES,
    Issue,
    IssueActivity,
    IssueComment,
    IssueType,
    Label,
    Project,
    ProjectIssueType,
    ProjectMember,
    State,
    Workspace,
    WorkspaceMember,
    seed_project_issue_types,
)
from plane.utils.issue_filters import issue_filters
from plane.utils.signature import (
    compute_description_diff,
    extract_signature,
    merge_signature_history,
    normalize_signature,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def project_env(db, create_user):
    workspace = Workspace.objects.create(name="Custom WS", slug="custom-ws", owner=create_user)
    WorkspaceMember.objects.create(workspace=workspace, member=create_user, role=20)
    project = Project.objects.create(
        name="Custom Project",
        identifier="CUST",
        workspace=workspace,
        created_by=create_user,
    )
    ProjectMember.objects.create(project=project, member=create_user, workspace=workspace, role=20)
    State.objects.bulk_create(
        [
            State(
                name=state["name"],
                color=state["color"],
                project=project,
                sequence=state["sequence"],
                workspace=workspace,
                group=state["group"],
                default=state.get("default", False),
                created_by=create_user,
            )
            for state in DEFAULT_STATES
        ]
    )
    seed_project_issue_types(project=project, workspace=workspace, created_by=create_user)
    return {
        "user": create_user,
        "workspace": workspace,
        "project": project,
    }


def test_default_states_and_issue_types_seeded_without_default_labels(project_env):
    project = project_env["project"]

    state_names = list(State.objects.filter(project=project).order_by("sequence").values_list("name", flat=True))
    assert state_names == ["Open", "In Progress", "Done", "Obsolete"]
    assert State.objects.get(project=project, name="Open").default is True

    type_names = list(
        ProjectIssueType.objects.filter(project=project, deleted_at__isnull=True)
        .order_by("level")
        .values_list("issue_type__name", flat=True)
    )
    assert type_names == ["TODO", "FR", "FIXME", "CLEANUP"]
    assert project.is_issue_type_enabled is True
    assert Label.objects.filter(project=project).count() == 0


def test_issue_assigns_default_todo_type_on_create(project_env):
    project = project_env["project"]
    workspace = project_env["workspace"]

    issue = Issue.objects.create(name="Default typed item", project=project, workspace=workspace)
    assert issue.type is not None
    assert issue.type.name == "TODO"


def test_issue_type_filtering(project_env):
    project = project_env["project"]
    workspace = project_env["workspace"]

    fr_type = IssueType.objects.get(workspace=workspace, name="FR")
    fixme_type = IssueType.objects.get(workspace=workspace, name="FIXME")

    fr_issue = Issue.objects.create(name="Feature", project=project, workspace=workspace, type=fr_type)
    Issue.objects.create(name="Bug", project=project, workspace=workspace, type=fixme_type)

    filters = issue_filters({"issue_type": str(fr_type.id)}, "GET")
    matched = list(Issue.objects.filter(project=project, **filters))
    assert [item.id for item in matched] == [fr_issue.id]


def test_archive_work_item_in_open_and_in_progress_states(session_client, api_key_client, project_env):
    workspace = project_env["workspace"]
    project = project_env["project"]
    open_state = State.objects.get(project=project, name="Open")
    in_progress_state = State.objects.get(project=project, name="In Progress")

    open_issue = Issue.objects.create(
        name="Stale open issue", project=project, workspace=workspace, state=open_state
    )
    in_progress_issue = Issue.objects.create(
        name="Stale active issue", project=project, workspace=workspace, state=in_progress_state
    )

    # App API archive on Open (unstarted) state
    app_archive_url = f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/{open_issue.id}/archive/"
    resp = session_client.post(app_archive_url)
    assert resp.status_code == 200
    open_issue.refresh_from_db()
    assert open_issue.archived_at is not None

    # External v1 API archive + unarchive on In Progress (started) state
    ext_archive_url = (
        f"/api/v1/workspaces/{workspace.slug}/projects/{project.id}"
        f"/work-items/{in_progress_issue.id}/archive/"
    )
    resp = api_key_client.post(ext_archive_url)
    assert resp.status_code == 200
    in_progress_issue.refresh_from_db()
    assert in_progress_issue.archived_at is not None

    resp = api_key_client.delete(ext_archive_url)
    assert resp.status_code == 204
    in_progress_issue.refresh_from_db()
    assert in_progress_issue.archived_at is None


def test_description_diff_changelog_records_every_edit_without_coalescing(project_env):
    user = project_env["user"]
    project = project_env["project"]
    workspace = project_env["workspace"]

    issue = Issue.objects.create(
        name="Tracked doc",
        project=project,
        workspace=workspace,
        description_html="<p>Line one</p><p>Line two</p>",
    )

    sig = {"harness": "claude-code", "session_id": "sess-123", "model": "claude-opus-5-5", "reasoning_effort": "high"}

    issue_activity(
        type="issue.activity.updated",
        requested_data=json.dumps({"description_html": "<p>Line one</p><p>Line two updated</p>"}),
        current_instance=json.dumps({"description_html": "<p>Line one</p><p>Line two</p>"}),
        issue_id=str(issue.id),
        actor_id=str(user.id),
        project_id=str(project.id),
        epoch=int(timezone.now().timestamp()),
        signature=sig,
    )
    issue_activity(
        type="issue.activity.updated",
        requested_data=json.dumps({"description_html": "<p>Line one</p><p>Line three</p>"}),
        current_instance=json.dumps({"description_html": "<p>Line one</p><p>Line two updated</p>"}),
        issue_id=str(issue.id),
        actor_id=str(user.id),
        project_id=str(project.id),
        epoch=int(timezone.now().timestamp()) + 1,
        signature=sig,
    )

    activities = list(IssueActivity.objects.filter(issue=issue, field="description").order_by("created_at"))
    assert len(activities) == 2
    assert "-Line two" in activities[0].diff
    assert "+Line two updated" in activities[0].diff
    assert activities[0].signature["harness"] == "claude-code"
    assert activities[0].signature["model"] == "claude-opus-5-5"
    assert "-Line two updated" in activities[1].diff
    assert "+Line three" in activities[1].diff


def test_type_activity_tracking(project_env):
    user = project_env["user"]
    project = project_env["project"]
    workspace = project_env["workspace"]

    todo_type = IssueType.objects.get(workspace=workspace, name="TODO")
    fixme_type = IssueType.objects.get(workspace=workspace, name="FIXME")
    issue = Issue.objects.create(name="Type change", project=project, workspace=workspace, type=todo_type)

    issue_activity(
        type="issue.activity.updated",
        requested_data=json.dumps({"type_id": str(fixme_type.id)}),
        current_instance=json.dumps({"type_id": str(todo_type.id)}),
        issue_id=str(issue.id),
        actor_id=str(user.id),
        project_id=str(project.id),
        epoch=int(timezone.now().timestamp()),
    )

    activity = IssueActivity.objects.filter(issue=issue, field="type").first()
    assert activity is not None
    assert activity.old_value == "TODO"
    assert activity.new_value == "FIXME"
    assert activity.old_identifier == todo_type.id
    assert activity.new_identifier == fixme_type.id


def test_signature_utils_body_headers_and_history():
    rf = RequestFactory()

    # Body signature
    req_body = rf.post("/")
    req_body.data = {
        "signature": {
            "harness": "codex",
            "session_id": "abc-123",
            "model": "gpt-5.4",
            "reasoning_effort": "medium",
        }
    }
    sig1 = extract_signature(req_body)
    assert sig1["harness"] == "codex"
    assert sig1["session_id"] == "abc-123"
    assert sig1["model"] == "gpt-5.4"
    assert sig1["reasoning_effort"] == "medium"
    assert "signed_at" in sig1

    # Header signature
    req_hdr = rf.post(
        "/",
        HTTP_X_PLANE_SIGNATURE_HARNESS="claude-code",
        HTTP_X_PLANE_SIGNATURE_SESSION_ID="sess-999",
        HTTP_X_PLANE_SIGNATURE_MODEL="claude-sonnet-5-5",
        HTTP_X_PLANE_SIGNATURE_REASONING_EFFORT="high",
    )
    req_hdr.data = {}
    sig2 = extract_signature(req_hdr)
    assert sig2["harness"] == "claude-code"
    assert sig2["session_id"] == "sess-999"
    assert sig2["model"] == "claude-sonnet-5-5"
    assert sig2["reasoning_effort"] == "high"

    # History merges/deduplicates by (harness, session_id)
    history = merge_signature_history([], sig1)
    history = merge_signature_history(history, sig2)
    sig1_updated = normalize_signature({**sig1, "reasoning_effort": "high"})
    history = merge_signature_history(history, sig1_updated)
    assert len(history) == 2
    assert history[-1]["session_id"] == "abc-123"
    assert history[-1]["reasoning_effort"] == "high"

    # Diff helper
    diff = compute_description_diff("<p>Alpha</p>", "<p>Beta</p>")
    assert diff is not None
    assert "-Alpha" in diff and "+Beta" in diff
    assert compute_description_diff("<p>Same</p>", "<p>Same</p>") is None
    assert "+<b>Same</b>" in compute_description_diff("<p>Same</p>", "<b>Same</b>")


def test_comment_signature_and_history_via_app_api(session_client, project_env):
    workspace = project_env["workspace"]
    project = project_env["project"]
    issue = Issue.objects.create(name="Commented issue", project=project, workspace=workspace)

    url = f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/{issue.id}/comments/"
    resp = session_client.post(
        url,
        data={"comment_html": "<p>Initial note</p>"},
        format="json",
        HTTP_X_PLANE_SIGNATURE_HARNESS="claude-code",
        HTTP_X_PLANE_SIGNATURE_SESSION_ID="s1",
        HTTP_X_PLANE_SIGNATURE_MODEL="claude-opus-5-5",
        HTTP_X_PLANE_SIGNATURE_REASONING_EFFORT="high",
    )
    assert resp.status_code == 201
    comment_id = resp.data["id"]
    assert resp.data["signature"]["session_id"] == "s1"
    assert len(resp.data["signature_history"]) == 1

    # Edit from a second session appends to signature_history
    patch_resp = session_client.patch(
        f"{url}{comment_id}/",
        data={"comment_html": "<p>Updated note</p>"},
        format="json",
        HTTP_X_PLANE_SIGNATURE_HARNESS="codex",
        HTTP_X_PLANE_SIGNATURE_SESSION_ID="s2",
        HTTP_X_PLANE_SIGNATURE_MODEL="gpt-5.4",
    )
    assert patch_resp.status_code == 200
    comment = IssueComment.objects.get(pk=comment_id)
    assert comment.signature["session_id"] == "s2"
    assert [entry["session_id"] for entry in comment.signature_history] == ["s1", "s2"]

    assert resp.data["creation_attribution"] == comment.creation_attribution
    assert comment.creation_attribution["signature"]["session_id"] == "s1"
    assert comment.edit_attribution["signature"]["session_id"] == "s2"
    saved_edit = comment.edit_attribution
    response = session_client.patch(
        f"{url}{comment_id}/", {"comment_html": "<p>Updated note</p>"}, format="json"
    )
    assert response.data["edit_attribution"] == saved_edit


def test_body_edits_track_the_saving_session(api_key_client, session_client, project_env):
    project = project_env["project"]
    user = project_env["user"]
    url = f"/api/v1/workspaces/{project.workspace.slug}/projects/{project.id}/work-items/"
    response = api_key_client.post(
        url,
        {"name": "Session edits", "description_html": "<p>body</p>", "signature": {"session_id": "a"}},
        format="json",
    )
    assert response.status_code == 201, response.data
    issue_id = response.data["id"]
    creation = response.data["creation_attribution"]
    assert creation["actor_id"] == str(user.pk)
    assert creation["signature"]["session_id"] == "a"
    assert response.data["body_edit_attribution"] is None

    detail = f"{url}{issue_id}/"
    with patch("plane.api.views.issue.issue_activity.delay") as queued:
        response = api_key_client.patch(
            detail,
            {"description_html": "<p><strong>body</strong></p>", "signature": {"session_id": "b"}},
            format="json",
        )
    edit_event = queued.call_args.kwargs
    assert response.status_code == 200, response.data
    edited = response.data["body_edit_attribution"]
    assert edited["display_name"] == user.display_name
    assert edited["signature"]["session_id"] == "b"
    assert response.data["creation_attribution"] == creation
    assert response.data["signature"] == creation["signature"]
    for payload in ({"name": "Renamed"}, {"description_html": response.data["description_html"]}):
        response = api_key_client.patch(detail, payload, format="json")
        assert response.data["body_edit_attribution"] == edited

    response = api_key_client.patch(detail, {"description_html": "<p>unsigned</p>"}, format="json")
    assert response.data["body_edit_attribution"]["signature"] is None
    issue_activity(**edit_event)
    activity = IssueActivity.objects.get(issue_id=issue_id, field="description")
    assert "+<p><strong>body</strong></p>" in activity.diff
    assert activity.signature == edited["signature"]
    versions = Issue.objects.get(pk=issue_id).description_versions.order_by("last_saved_at")
    assert [(v.description_html, v.attribution) for v in versions] == [
        ("<p>body</p>", creation),
        ("<p><strong>body</strong></p>", edited),
        ("<p>unsigned</p>", response.data["body_edit_attribution"]),
    ]
    listed = session_client.get(f"{detail.replace('/api/v1/', '/api/')}description-versions/")
    assert listed.status_code == 200, listed.data
    assert [row["attribution"] for row in listed.data["results"]] == [
        version.attribution for version in reversed(list(versions))
    ]

    for body, signature in (("next", None), ("first", {"session_id": "c"}), ("last", {"session_id": "c"})):
        result = api_key_client.patch(detail, {"description_html": f"<p>{body}</p>", "signature": signature}, format="json")
        assert result.status_code == 200
    assert list(versions.values_list("description_html", flat=True))[-3:] == [
        "<p>unsigned</p>", "<p>next</p>", "<p>last</p>"
    ]


def test_unsigned_web_autosaves_keep_sessions_separate(project_env):
    user = project_env["user"]
    project = project_env["project"]
    clients = [APIClient(), APIClient()]
    for client in clients:
        client.force_login(user)
    issue = Issue.objects.create(project=project, name="Autosaves", description_html="<p>initial</p>")
    url = f"/api/workspaces/{project.workspace.slug}/projects/{project.pk}/issues/{issue.pk}/"

    for session, content in [(0, "a1"), (0, "a2"), (1, "b1"), (1, "b2"), (0, "a3")]:
        response = clients[session].patch(url, {"description_html": f"<p>{content}</p>"}, format="json")
        assert response.status_code == 204, response.data
    versions = issue.description_versions.order_by("last_saved_at")
    assert list(versions.values_list("description_html", flat=True)) == ["<p>a2</p>", "<p>b2</p>", "<p>a3</p>"]
    assert all(version.attribution["signature"] is None for version in versions)
    version_url = f"/api/workspaces/{project.workspace.slug}/projects/{project.pk}/work-items/{issue.pk}/description-versions/"
    listing = clients[0].get(version_url)
    assert listing.status_code == 200
    assert all("browser_session_hash" not in row for row in listing.data["results"])
    detail = clients[0].get(f"{version_url}{versions.first().pk}/")
    assert detail.status_code == 200
    assert "browser_session_hash" not in detail.data


def test_editor_id_migration_does_not_hide_substantive_changes(project_env, session_client):
    project = project_env["project"]
    issue = Issue.objects.create(project=project, name="Editor", description_html="<p>text</p>")
    url = f"/api/workspaces/{project.workspace.slug}/projects/{project.pk}/issues/{issue.pk}/"
    node_id = "c7a97612-0ce9-4cdd-b23d-c50e516fee04"
    migrated = f'<p data-id="{node_id}">text</p>'

    with patch("plane.app.views.issue.base.issue_activity.delay") as activity:
        response = session_client.patch(url, {"description_html": migrated, "skip_activity": "true"}, format="json")
        assert response.status_code == 204
        activity.assert_not_called()
    issue.refresh_from_db()
    assert issue.description_html == migrated
    assert issue.body_edit_attribution is None
    assert not issue.description_versions.exists()

    with patch("plane.app.views.issue.base.issue_activity.delay") as activity:
        response = session_client.patch(
            url, {"description_html": migrated.replace("text", "<strong>text</strong>"), "skip_activity": True},
            format="json",
        )
        assert response.status_code == 204
        assert json.loads(activity.call_args.kwargs["current_instance"])["description_html"] == migrated
    issue.refresh_from_db()
    assert issue.body_edit_attribution["actor_id"] == str(project_env["user"].pk)
    assert issue.description_versions.get().attribution == issue.body_edit_attribution


def test_backfill_uses_action_events_not_mutable_signatures(project_env):
    user = project_env["user"]
    project = project_env["project"]
    issue = Issue.objects.create(project=project, name="Legacy", description_html="<p>current</p>")
    Issue.objects.filter(pk=issue.pk).update(created_by=user, signature={"session_id": "unrelated"})
    comment = IssueComment.objects.create(issue=issue, project=project, actor=user, comment_html="<p>final</p>")
    IssueComment.objects.filter(pk=comment.pk).update(signature={"session_id": "not-creation"})
    common = dict(project=project, issue=issue, actor=user)
    IssueActivity.objects.create(**common, verb="created", field=None, comment="created the issue",
                                 signature={"session_id": "creator"})
    IssueActivity.objects.create(**common, verb="updated", field="description",
                                 epoch=10, new_value=issue.description_html, signature={"session_id": "editor"})
    for session in ("a", "b"):
        IssueActivity.objects.create(**common, verb="updated", field="comment", issue_comment=comment,
                                     epoch=20, new_value=comment.comment_html, signature={"session_id": session})

    migration = import_module("plane.db.migrations.0129_action_attribution").Migration
    with connection.cursor() as cursor:
        cursor.execute(migration.operations[-1].sql)

    issue.refresh_from_db()
    comment.refresh_from_db()
    assert issue.creation_attribution["signature"] == {"session_id": "creator"}
    assert issue.body_edit_attribution["signature"] == {"session_id": "editor"}
    assert comment.creation_attribution["signature"] is None
    assert comment.edit_attribution is None
