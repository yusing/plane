/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TActionAttribution } from "@plane/types";
import { calculateTimeAgo, renderFormattedDate, renderFormattedTime } from "@plane/utils";
import { SignatureBadge } from "./signature-badge";

export function ActionByline({ action, label }: { action: TActionAttribution; label: string }) {
  const account = action.display_name || action.actor_id;
  return (
    <span className="inline-flex flex-wrap items-baseline gap-x-1 text-caption-sm-regular text-tertiary">
      {account && (
        <span>
          {label} <strong className="font-medium">{account}</strong>
        </span>
      )}
      {action.signature && <SignatureBadge signature={action.signature} compact />}
      {account && <span aria-hidden="true">·</span>}
      <time dateTime={action.at} title={`${renderFormattedDate(action.at)} at ${renderFormattedTime(action.at)}`}>
        {calculateTimeAgo(action.at)}
      </time>
    </span>
  );
}
