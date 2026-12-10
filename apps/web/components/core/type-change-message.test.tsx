/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { TypeChangeMessage } from "./type-change-message";

test("describes setting, changing and removing work item types", () => {
  for (const [oldValue, newValue, expected] of [
    [null, "Task", "set the type to Task"],
    ["Task", "Bug", "changed the type from Task to Bug"],
    ["Bug", null, "removed the type"],
  ]) {
    const html = renderToStaticMarkup(<TypeChangeMessage oldValue={oldValue} newValue={newValue} />);
    assert.equal(html.replace(/<[^>]*>/g, ""), expected);
  }
});
