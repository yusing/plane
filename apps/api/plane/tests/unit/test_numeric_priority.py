# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from decimal import Decimal
import pytest
from bs4 import BeautifulSoup
from django.template.loader import render_to_string

from plane.api.serializers.issue import IssueSerializer as PublicIssueSerializer
from plane.app.serializers.issue import IssueCreateSerializer, IssueFlatSerializer
from plane.bgtasks.email_notification_task import create_payload
from plane.bgtasks.issue_activities_task import track_priority
from plane.db.models import Issue, Project, ProjectMember, State, Workspace, WorkspaceMember
from plane.utils.filters.converters import LegacyToRichFiltersConverter
from plane.utils.grouper import issue_group_values
from plane.utils.issue_filters import filter_priority
from plane.utils.order_queryset import order_issue_queryset
from plane.utils.priority import PriorityField, format_priority, parse_priority

pytestmark = pytest.mark.unit


def test_parse_priority_valid_and_invalid():
    assert parse_priority(0) == Decimal("0.0")
    assert parse_priority("0") == Decimal("0.0")
    assert parse_priority(2.5) == Decimal("2.5")
    assert parse_priority("7.3") == Decimal("7.3")
    assert parse_priority(Decimal("10.0")) == Decimal("10.0")
    assert parse_priority(10) == Decimal("10.0")

    for bad in [None, True, False, "", "urgent", "high", "none", -0.1, 10.1, 1.25, "3.14", "NaN", "inf"]:
        with pytest.raises(ValueError):
            parse_priority(bad)


def test_priority_field_serialization_and_validation():
    field = PriorityField()
    assert field.to_internal_value("7.4") == Decimal("7.4")
    assert field.to_internal_value(5) == Decimal("5.0")
    assert field.to_representation(Decimal("7.4")) == 7.4
    assert isinstance(field.to_representation(Decimal("5.0")), float)

    with pytest.raises(Exception):
        field.to_internal_value(1.25)
    with pytest.raises(Exception):
        field.to_internal_value("urgent")


def test_format_priority():
    assert format_priority(0) == "0.0"
    assert format_priority(5) == "5.0"
    assert format_priority(Decimal("7.3")) == "7.3"
    assert format_priority(None) == "0.0"


def test_legacy_converter_and_filter_priority():
    converter = LegacyToRichFiltersConverter()
    assert converter._validate_value("priority", "7.5") is True
    assert converter._validate_value("priority", 0) is True
    assert converter._validate_value("priority", "10.0") is True
    assert converter._validate_value("priority", "urgent") is False
    assert converter._validate_value("priority", "1.25") is False

    out = filter_priority({"priority": "2.5,7.5,bad"}, {}, "GET")
    assert out["priority__in"] == [Decimal("2.5"), Decimal("7.5")]


def test_track_priority_dedupes_numeric_equivalents():
    activities = []
    track_priority({"priority": 5}, {"priority": "5.0"}, "i1", "p1", "w1", "u1", activities, 1)
    assert activities == []

    track_priority({"priority": 7.3}, {"priority": Decimal("5.0")}, "i1", "p1", "w1", "u1", activities, 1)
    assert len(activities) == 1
    assert activities[0].old_value == "5.0"
    assert activities[0].new_value == "7.3"


@pytest.mark.django_db
def test_issue_numeric_priority_ordering_grouping_and_serialization(create_user):
    workspace = Workspace.objects.create(name="Prio WS", slug="prio-ws", owner=create_user)
    WorkspaceMember.objects.create(workspace=workspace, member=create_user, role=20)
    project = Project.objects.create(name="Prio Proj", identifier="PRIO", workspace=workspace, created_by=create_user)
    ProjectMember.objects.create(project=project, member=create_user, workspace=workspace, role=20)
    state = State.objects.create(name="Open", color="#3A82F6", project=project, workspace=workspace, group="unstarted")

    i_low = Issue.objects.create(name="Low", project=project, workspace=workspace, state=state, priority=Decimal("1.2"))
    i_high = Issue.objects.create(
        name="High", project=project, workspace=workspace, state=state, priority=Decimal("9.8")
    )
    i_mid = Issue.objects.create(name="Mid", project=project, workspace=workspace, state=state, priority=Decimal("5.5"))

    qs = Issue.objects.filter(project=project)
    ordered_desc, _ = order_issue_queryset(qs, "-priority")
    assert list(ordered_desc.values_list("id", flat=True)) == [i_high.id, i_mid.id, i_low.id]

    ordered_asc, _ = order_issue_queryset(qs, "priority")
    assert list(ordered_asc.values_list("id", flat=True)) == [i_low.id, i_mid.id, i_high.id]

    keys = issue_group_values("priority", workspace.slug, project_id=project.id, queryset=qs)
    assert "9.8" in keys and "5.5" in keys and "1.2" in keys and "10.0" in keys and "0.0" in keys
    assert [float(k) for k in keys] == sorted([float(k) for k in keys], reverse=True)

    pub_data = PublicIssueSerializer(i_high).data
    assert pub_data["priority"] == 9.8
    assert isinstance(pub_data["priority"], float)

    list_data = IssueFlatSerializer(i_mid).data
    assert list_data["priority"] == 5.5

    create_ser = IssueCreateSerializer(
        data={"name": "New", "priority": 8.4},
        context={"project_id": project.id, "workspace_id": workspace.id},
    )
    assert create_ser.is_valid(), create_ser.errors
    assert create_ser.validated_data["priority"] == Decimal("8.4")


@pytest.mark.parametrize(
    ("before", "after", "before_color", "after_color"),
    [
        ("0.0", "0.1", None, "#E9F6E9"),
        ("3.3", "3.4", "#E9F6E9", "#FEFBE9"),
        ("6.6", "6.7", "#FEFBE9", "#FFE2C7"),
        ("8.9", "9.0", "#FFE2C7", "#FFDBDC"),
        ("urgent", "high", "#FFDBDC", "#FFE2C7"),
    ],
)
def test_priority_email_badges(before, after, before_color, after_color):
    activity = {"field": "priority", "old_value": before, "new_value": after, "activity_time": "2026-01-01T12:00:00Z"}
    changes = create_payload({"actor": [{"issue_activity": activity}]})["actor"]
    html = render_to_string("emails/notifications/issue-updates.html", {"data": [{"changes": changes}]})
    badges = BeautifulSoup(html, "html.parser").find_all("p")
    for label, color in [(before, before_color), (after, after_color)]:
        badge = next(p for p in badges if p.get_text(strip=True) == label)
        if color:
            assert color in badge["style"]
        else:
            assert "background-color" not in badge["style"]
