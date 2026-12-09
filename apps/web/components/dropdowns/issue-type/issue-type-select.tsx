/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useMemo } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
// plane imports
import { Select } from "@plane/blocks/select";
import type { SelectPaginationParams, SelectTooltip, SelectTooltipOverride, SelectVariant } from "@plane/blocks/select";
import type { TIssueType, TPaginatedResponse } from "@plane/types";
// hooks
import { useIssueType } from "@/hooks/store/use-issue-type";

type IssueTypeOption = {
  id: string;
  name: string;
  color: string;
};

type IssueTypeSelectWebProps = {
  projectId: string | undefined | null;
  value: string | null | undefined;
  onChange: (typeId: string) => void;
  variant: SelectVariant;
  disabled?: boolean;
  placeholder?: string;
  onClose?: () => void;
  className?: string;
  tooltip?: SelectTooltip;
  testId?: string;
  tabIndex?: number;
};

const DEFAULT_TYPE_COLOR = "#3A82F6";

const toOption = (issueType: TIssueType): IssueTypeOption => ({
  id: issueType.id,
  name: issueType.name,
  color: typeof issueType.logo_props?.color === "string" ? issueType.logo_props.color : DEFAULT_TYPE_COLOR,
});

function TypeColorDot({ color }: { color: string }) {
  return (
    <span
      aria-hidden="true"
      className="inline-block size-2.5 shrink-0 rounded-full"
      style={{ backgroundColor: color }}
    />
  );
}

export const IssueTypeSelect = observer(function IssueTypeSelect(props: IssueTypeSelectWebProps) {
  const {
    projectId,
    value,
    onChange,
    variant,
    disabled = false,
    placeholder = "Type",
    onClose,
    className,
    tooltip,
    testId,
    tabIndex,
  } = props;
  const { workspaceSlug } = useParams();
  const { getProjectIssueTypes, getIssueTypeById, fetchProjectIssueTypes } = useIssueType();

  const resolvedTooltip = useMemo<SelectTooltipOverride | undefined>(() => {
    if (!tooltip) return undefined;
    const override = typeof tooltip === "object" ? tooltip : undefined;
    return {
      heading: override?.heading ?? "Type",
      emptyContent: override?.emptyContent ?? "None",
    };
  }, [tooltip]);

  const getValues = useCallback(
    async ({ search }: SelectPaginationParams): Promise<TPaginatedResponse<IssueTypeOption[]>> => {
      if (!workspaceSlug || !projectId) return { results: [] };
      const types =
        getProjectIssueTypes(projectId) ?? (await fetchProjectIssueTypes(workspaceSlug.toString(), projectId));
      const query = search?.trim().toLowerCase();
      const results = (types ?? []).filter((item) => !query || item.name.toLowerCase().includes(query)).map(toOption);
      return { results, next_page_results: false };
    },
    [workspaceSlug, projectId, getProjectIssueTypes, fetchProjectIssueTypes]
  );

  const selectedType = value ? getIssueTypeById(value) : undefined;
  const selected = selectedType ? toOption(selectedType) : null;

  return (
    <Select<IssueTypeOption>
      infinite
      getValues={getValues}
      value={selected}
      onChange={onChange}
      disabled={disabled}
      placeholder={placeholder}
      searchPlaceholder="Search types..."
      onClose={onClose}
      pinSelected={false}
      getOptionValue={(item) => item.id}
      getOptionLabel={(item) => item.name}
      getOptionIcon={(item) => <TypeColorDot color={item.color} />}
    >
      <Select.Trigger<IssueTypeOption>
        disabled={disabled}
        variant={variant}
        tabIndex={tabIndex}
        className={className}
        data-testid={testId}
        prependIcon={(items) => <TypeColorDot color={items[0]?.color ?? DEFAULT_TYPE_COLOR} />}
        label={(items) => items[0]?.name ?? placeholder}
        tooltip={resolvedTooltip}
      >
        {(items) => {
          const item = items[0];
          const label = item?.name ?? placeholder;
          return (
            (!!item || !!placeholder) && (
              <span className="flex min-w-0 grow items-center gap-2 truncate text-left">
                <span className="truncate">{label}</span>
              </span>
            )
          );
        }}
      </Select.Trigger>
    </Select>
  );
});
