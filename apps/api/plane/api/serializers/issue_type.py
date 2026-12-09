# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework import serializers

from plane.db.models import IssueType
from .base import BaseSerializer


class IssueTypeSerializer(BaseSerializer):
    is_default = serializers.BooleanField(required=False)

    class Meta:
        model = IssueType
        fields = [
            "id",
            "workspace",
            "name",
            "description",
            "logo_props",
            "is_epic",
            "is_default",
            "is_active",
            "level",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "workspace", "created_at", "updated_at"]
