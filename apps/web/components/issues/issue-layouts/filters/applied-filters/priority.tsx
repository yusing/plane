/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";

// icons
import { formatPriority, normalizePriority } from "@plane/constants";
import { PriorityIcon } from "@plane/blocks/icons";
import { RemovableChip } from "@/components/common/removable-chip";
// types

type Props = {
  handleRemove: (val: string) => void;
  values: string[];
  editable: boolean | undefined;
};

export const AppliedPriorityFilters = observer(function AppliedPriorityFilters(props: Props) {
  const { handleRemove, values, editable } = props;

  return (
    <>
      {values.map((priority) => {
        const formatted = formatPriority(priority);
        return (
          <RemovableChip
            key={priority}
            variant="soft"
            icon={<PriorityIcon priority={normalizePriority(priority)} className="h-3 w-3" />}
            label={formatted}
            ariaLabel={formatted}
            onRemove={editable ? () => handleRemove(priority) : undefined}
          />
        );
      })}
    </>
  );
});
