# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from uuid import UUID

from lxml import etree, html
from django.db import transaction
from django.utils import timezone

from plane.db.models import Issue, IssueComment, IssueDescriptionVersion
from plane.utils.signature import action_attribution, extract_signature, merge_signature_history


def is_editor_id_migration(old_html, new_html):
    """Only the editor's addition of missing block UUIDs may be silent."""
    if old_html == new_html:
        return True
    block_tags = {
        "p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre", "hr",
        "ul", "ol", "li", "table", "img", "image-component", "issue-embed-component",
    }
    try:
        previous = html.fragment_fromstring(old_html, create_parent="div")
        current = html.fragment_fromstring(new_html, create_parent="div")
        added = False
        for old, new in zip(previous.iter(), current.iter(), strict=True):
            if old.tag != new.tag:
                return False
            is_block = new.tag in block_tags or (new.tag == "div" and new.get("data-block-type") == "callout-component")
            node_id = new.get("data-id")
            if is_block and "data-id" not in old.attrib and node_id:
                if UUID(node_id).version != 4:
                    return False
                del new.attrib["data-id"]
                added = True
        return added and etree.tostring(previous, method="c14n") == etree.tostring(current, method="c14n")
    except (ValueError, etree.LxmlError):
        return False


@transaction.atomic
def save_issue(serializer, request, *, before=None, editor_migration=False):
    """Save atomically. Return true only for a verified editor ID migration."""
    issue = serializer.instance
    signature = extract_signature(request)
    if issue is None:
        action = action_attribution(request.user, signature, timezone.now())
        serializer.save(creation_attribution=action, signature=signature)
        return False
    # Rebase a partial update on the current row, not a stale request snapshot.
    serializer.instance = Issue.objects.select_for_update().get(pk=issue.pk)
    if before is not None:
        before["description_html"] = serializer.instance.description_html
    serializer.validated_data.pop("signature", None)
    changed = {
        field for field in ("description_html", "description_json", "description_binary")
        if field in serializer.validated_data and serializer.validated_data[field] != getattr(serializer.instance, field)
    }
    id_migration = (
        editor_migration
        and changed <= {"description_html"}
        and "description_html" in serializer.validated_data
        and is_editor_id_migration(serializer.instance.description_html, serializer.validated_data["description_html"])
    )
    if not changed or id_migration:
        serializer.save()
        return id_migration
    action = action_attribution(request.user, signature, timezone.now())
    issue = serializer.save(body_edit_attribution=action)
    IssueDescriptionVersion.record_action(issue, action)
    return False


@transaction.atomic
def save_comment(serializer, request, **kwargs):
    signature = extract_signature(request)
    comment = serializer.instance
    if comment is None:
        kwargs.update(
            creation_attribution=action_attribution(request.user, signature, timezone.now()),
            signature=signature,
            signature_history=merge_signature_history([], signature),
        )
    else:
        comment = IssueComment.objects.select_for_update().get(pk=comment.pk)
        serializer.instance = comment
        if any(
            field in serializer.validated_data and serializer.validated_data[field] != getattr(comment, field)
            for field in ("comment_html", "comment_json")
        ):
            at = timezone.now()
            kwargs.update(edit_attribution=action_attribution(request.user, signature, at), edited_at=at)
        if signature:
            kwargs.update(
                signature=signature,
                signature_history=merge_signature_history(comment.signature_history, signature),
            )
    return serializer.save(**kwargs)
