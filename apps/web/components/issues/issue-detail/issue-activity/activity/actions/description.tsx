/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { AlignLeftOutline } from "@makeplane/propel/icons";
import { cn } from "@plane/utils";
// hooks
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
// components
import { IssueActivityBlockComponent, IssueLink } from "./";

type TIssueDescriptionActivity = { activityId: string; showIssue?: boolean; ends: "top" | "bottom" | undefined };

function DescriptionDiffBlock({ diff }: { diff: string }) {
  const [expanded, setExpanded] = useState(true);
  const seen = new Map<string, number>();
  const lines = diff.split("\n").map((text) => {
    const count = (seen.get(text) ?? 0) + 1;
    seen.set(text, count);
    return { key: `${count}:${text}`, text };
  });

  return (
    <div className="mt-2">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="text-caption-sm-medium text-tertiary hover:text-primary"
      >
        {expanded ? "Hide diff" : "Show diff"}
      </button>
      {expanded && (
        <pre className="font-mono mt-1 max-h-80 overflow-auto rounded-md border border-subtle bg-layer-1 p-2 text-[11px] leading-relaxed">
          {lines.map(({ key, text: line }) => {
            const isAdded = line.startsWith("+") && !line.startsWith("+++");
            const isRemoved = line.startsWith("-") && !line.startsWith("---");
            const isHunk = line.startsWith("@@");
            return (
              <div
                key={key}
                className={cn("px-1 break-words whitespace-pre-wrap", {
                  "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300": isAdded,
                  "bg-red-500/10 text-red-700 dark:text-red-300": isRemoved,
                  "text-tertiary": isHunk,
                })}
              >
                {line || " "}
              </div>
            );
          })}
        </pre>
      )}
    </div>
  );
}

export const IssueDescriptionActivity = observer(function IssueDescriptionActivity(props: TIssueDescriptionActivity) {
  const { activityId, showIssue = true, ends } = props;
  // hooks
  const {
    activity: { getActivityById },
  } = useIssueDetail();

  const activity = getActivityById(activityId);

  if (!activity) return <></>;
  return (
    <IssueActivityBlockComponent
      icon={<AlignLeftOutline width={14} height={14} className="text-secondary" aria-hidden="true" />}
      activityId={activityId}
      ends={ends}
    >
      <>
        updated the description
        {showIssue ? ` of ` : ``}
        {showIssue && <IssueLink activityId={activityId} />}.
        {activity.diff && <DescriptionDiffBlock diff={activity.diff} />}
      </>
    </IssueActivityBlockComponent>
  );
});
