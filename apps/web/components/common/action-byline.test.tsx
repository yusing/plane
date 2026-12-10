/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { ActionByline } from "./action-byline";

test("renders the account, harness and exact action time without exposing session details inline", () => {
  const at = "2026-06-05T00:00:00Z";
  const html = renderToStaticMarkup(
    <ActionByline
      label="Last edited by"
      action={{
        at,
        actor_id: "account-1",
        display_name: "Sam",
        signature: { harness: "codex", session_id: "session-1", model: "model-1" },
      }}
    />
  );
  const text = html.replace(/<[^>]*>/g, "");
  assert.match(text, /Last edited by Sam.*· codex.*·/);
  assert.doesNotMatch(text, /session-1|model-1/);
  assert.match(html, /Session: session-1/);
  assert.ok(html.includes(`dateTime="${at}"`));
});

test("an unsigned action has no agent label", () => {
  const html = renderToStaticMarkup(
    <ActionByline
      label="Created by"
      action={{
        at: "2026-06-05T00:00:00Z",
        actor_id: "account-1",
        display_name: "Sam",
        signature: null,
      }}
    />
  );
  assert.match(html.replace(/<[^>]*>/g, ""), /Created by Sam/);
  assert.doesNotMatch(html, /Harness|Agent|Session/);
});
