# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from __future__ import annotations

import difflib
from typing import Any

from bs4 import BeautifulSoup
from django.utils import timezone


SIGNATURE_FIELDS = ("harness", "session_id", "model", "reasoning_effort")
SIGNATURE_HEADER_MAP = {
    "harness": "HTTP_X_PLANE_SIGNATURE_HARNESS",
    "session_id": "HTTP_X_PLANE_SIGNATURE_SESSION_ID",
    "model": "HTTP_X_PLANE_SIGNATURE_MODEL",
    "reasoning_effort": "HTTP_X_PLANE_SIGNATURE_REASONING_EFFORT",
}


def normalize_signature(raw: Any) -> dict[str, str] | None:
    """Validate and normalize an agent signature payload into a canonical dict."""
    if not raw or not isinstance(raw, dict):
        return None

    normalized: dict[str, str] = {}
    for field in SIGNATURE_FIELDS:
        value = raw.get(field)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            normalized[field] = text[:255]

    if not normalized:
        return None

    signed_at = raw.get("signed_at")
    if isinstance(signed_at, str) and signed_at.strip():
        normalized["signed_at"] = signed_at.strip()[:64]
    else:
        normalized["signed_at"] = timezone.now().isoformat().replace("+00:00", "Z")

    return normalized


def extract_signature(request) -> dict[str, str] | None:
    """Extract an optional agent signature from request body or X-Plane-Signature-* headers."""
    if request is None:
        return None

    body_sig = None
    data = getattr(request, "data", None)
    if isinstance(data, dict):
        body_sig = data.get("signature")

    if isinstance(body_sig, dict):
        return normalize_signature(body_sig)

    meta = getattr(request, "META", None) or {}
    header_sig: dict[str, str] = {}
    for field, header_key in SIGNATURE_HEADER_MAP.items():
        val = meta.get(header_key)
        if val:
            header_sig[field] = val

    return normalize_signature(header_sig) if header_sig else None


def merge_signature_history(
    existing_history: list[dict[str, str]] | None,
    new_signature: dict[str, str] | None,
) -> list[dict[str, str]]:
    """Keep the latest signature per (harness, session_id), preserving prior session entries."""
    history = [entry for entry in (existing_history or []) if isinstance(entry, dict)]
    if not new_signature:
        return history

    new_key = (new_signature.get("harness", ""), new_signature.get("session_id", ""))
    filtered = [
        entry
        for entry in history
        if (entry.get("harness", ""), entry.get("session_id", "")) != new_key
    ]
    filtered.append(new_signature)
    return filtered


def html_to_diff_lines(html: str | None) -> list[str]:
    """Convert description HTML into deterministic plain-text lines suitable for unified diffs."""
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    lines: list[str] = []

    def _walk(node) -> None:
        name = getattr(node, "name", None)
        if name is None:
            text = str(node)
            if text.strip():
                lines.append(text.strip())
            return

        if name in ("pre",):
            code_text = node.get_text("\n", strip=False).strip("\n")
            lines.append("```")
            if code_text:
                lines.extend(code_text.splitlines())
            lines.append("```")
            return

        if name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(name[1])
            text = node.get_text(" ", strip=True)
            if text:
                lines.append(f"{'#' * level} {text}")
            return

        if name == "li":
            text = node.get_text(" ", strip=True)
            if text:
                lines.append(f"- {text}")
            return

        if name in ("p", "blockquote"):
            text = node.get_text("\n", strip=True)
            if text:
                prefix = "> " if name == "blockquote" else ""
                for part in text.splitlines():
                    if part.strip():
                        lines.append(f"{prefix}{part.strip()}")
            return

        if name in ("ul", "ol", "div", "section", "article", "table", "thead", "tbody", "tr", "body", "html"):
            for child in node.children:
                _walk(child)
            return

        text = node.get_text(" ", strip=True)
        if text:
            lines.append(text)

    for child in soup.children:
        _walk(child)

    return lines


def compute_description_diff(old_html: str | None, new_html: str | None) -> str | None:
    """Compute a unified diff between two HTML descriptions. Returns None when unchanged."""
    old_lines = html_to_diff_lines(old_html)
    new_lines = html_to_diff_lines(new_html)
    if old_lines == new_lines:
        return None
    diff_lines = list(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile="description (before)",
            tofile="description (after)",
            lineterm="",
        )
    )
    return "\n".join(diff_lines) if diff_lines else None
