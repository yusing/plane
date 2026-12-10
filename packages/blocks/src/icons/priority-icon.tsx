/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import * as React from "react";
import { cn } from "@plane/utils";
import { getPriorityTone } from "@plane/constants";
import { PriorityUrgent, PriorityNone, PriorityHigh, PriorityLow, PriorityMedium } from "@makeplane/propel/icons";

export type IssuePriority = number;

/** @deprecated Use IssuePriority instead. */
export type TIssuePriorities = IssuePriority;

export type PriorityIconProps = {
  className?: string;
  priority: IssuePriority | string | undefined | null;
};

/** @deprecated Use PriorityIconProps instead. */
export type IPriorityIcon = PriorityIconProps;

export function PriorityIcon(props: PriorityIconProps) {
  const { priority, className = "size-3.5" } = props;

  const tone = getPriorityTone(priority);
  // get priority icon
  const icons = {
    urgent: PriorityUrgent,
    high: PriorityHigh,
    medium: PriorityMedium,
    low: PriorityLow,
    none: PriorityNone,
  };
  const Icon = icons[tone];

  if (!Icon) return null;

  return (
    <Icon
      className={cn(
        "shrink-0",
        {
          "text-priority-urgent": tone === "urgent",
          "text-priority-high": tone === "high",
          "text-priority-medium": tone === "medium",
          "text-priority-low": tone === "low",
          "text-priority-none": tone === "none",
        },
        className
      )}
    />
  );
}
