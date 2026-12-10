/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import { Popover as BasePopover } from "@base-ui/react/popover";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  DEFAULT_PRIORITY,
  PRIORITY_MAX,
  PRIORITY_MIN,
  PRIORITY_PRESETS,
  PRIORITY_STEP,
  formatPriority,
  normalizePriority,
} from "@plane/constants";
import { PriorityIcon } from "../icons/priority-icon";
import type { TIssuePriorities } from "@plane/types";
import { cn } from "@plane/utils";
import { SelectTriggerChrome } from "../select/trigger-chrome";
import type { SelectTooltip, SelectVariant } from "../select/types";

/** A single priority option. */
export type PriorityOption = {
  key: TIssuePriorities;
  title: string;
};

export type PrioritySelectProps = {
  /** Selected numeric priority in [0, 10] with 0.1 step (null / undefined defaults to 0.0). */
  value: TIssuePriorities | null | undefined;
  /** Emits the next numeric priority. */
  onChange: (value: TIssuePriorities) => void;
  /** Controls trigger chrome, button sizing, and arrow visibility. Use icon-* for prepend-only. */
  variant: SelectVariant;
  disabled?: boolean;
  placeholder?: string;
  onClose?: () => void;
  className?: string;
  tooltip?: SelectTooltip;
  /** Forwarded to the trigger as data-testid — value-agnostic e2e selector. */
  testId?: string;
  /** Tab order of the trigger, for forms that sequence focus explicitly. */
  tabIndex?: number;
};

export function PrioritySelect(props: PrioritySelectProps) {
  const {
    value,
    onChange,
    variant,
    disabled = false,
    placeholder = "",
    onClose,
    className,
    tooltip,
    testId,
    tabIndex,
  } = props;

  const current = normalizePriority(value ?? DEFAULT_PRIORITY);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<number>(current);
  const [inputText, setInputText] = useState<string>(formatPriority(current));

  useEffect(() => {
    if (!open) {
      setDraft(current);
      setInputText(formatPriority(current));
    }
  }, [current, open]);

  const commit = (next: number, closeAfter = false) => {
    const normalized = normalizePriority(next);
    setDraft(normalized);
    setInputText(formatPriority(normalized));
    if (normalized !== current) {
      onChange(normalized);
    }
    if (closeAfter) {
      setOpen(false);
      onClose?.();
    }
  };

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen && open) {
      const parsed = Number(inputText);
      if (Number.isFinite(parsed)) {
        const normalized = normalizePriority(parsed);
        if (normalized !== current) onChange(normalized);
      }
      onClose?.();
    }
    setOpen(nextOpen);
  };

  const formatted = formatPriority(current);
  const tooltipOverride = typeof tooltip === "object" ? tooltip : undefined;
  const tooltipLabel = tooltipOverride?.heading ? `${tooltipOverride.heading}: ${formatted}` : formatted;

  const triggerNode = (
    <SelectTriggerChrome
      type="button"
      variant={variant}
      isActive={open}
      disabled={disabled}
      tabIndex={tabIndex}
      className={className}
      data-testid={testId}
      prependIcon={<PriorityIcon priority={current} />}
      label={formatted || placeholder}
    >
      <span className="min-w-0 grow truncate text-left tabular-nums">{formatted}</span>
    </SelectTriggerChrome>
  );

  if (disabled) {
    return tooltip ? (
      <Tooltip label={tooltipLabel} layout="stacked">
        {triggerNode}
      </Tooltip>
    ) : (
      triggerNode
    );
  }

  return (
    <BasePopover.Root open={open} onOpenChange={handleOpenChange}>
      {tooltip ? (
        <Tooltip label={tooltipLabel} layout="stacked" disabled={open}>
          <BasePopover.Trigger render={triggerNode} />
        </Tooltip>
      ) : (
        <BasePopover.Trigger render={triggerNode} />
      )}
      <BasePopover.Portal>
        <BasePopover.Positioner sideOffset={6} align="start" className="z-50">
          <BasePopover.Popup
            className="w-60 rounded-lg border border-subtle bg-layer-1 p-3 shadow-raised-200 outline-none"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-2.5 flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 text-body-xs-medium text-secondary">
                <PriorityIcon priority={draft} className="size-4" />
                <span>Priority</span>
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  className="flex h-6 w-6 items-center justify-center rounded border border-subtle bg-layer-2 text-body-xs-medium text-secondary hover:bg-layer-2-hover"
                  onClick={() => commit(draft - PRIORITY_STEP)}
                  aria-label="Decrease priority by 0.1"
                >
                  -
                </button>
                <input
                  type="number"
                  min={PRIORITY_MIN}
                  max={PRIORITY_MAX}
                  step={PRIORITY_STEP}
                  value={inputText}
                  onChange={(e) => {
                    setInputText(e.target.value);
                    const parsed = Number(e.target.value);
                    if (Number.isFinite(parsed)) {
                      setDraft(normalizePriority(parsed));
                    }
                  }}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      const parsed = Number(inputText);
                      commit(Number.isFinite(parsed) ? parsed : draft, true);
                    } else if (e.key === "Escape") {
                      setOpen(false);
                    }
                  }}
                  className="h-6 w-16 rounded border border-subtle bg-layer-2 px-1.5 text-center text-body-xs-medium text-primary tabular-nums outline-none focus:border-accent-strong"
                  aria-label="Priority value"
                />
                <button
                  type="button"
                  className="flex h-6 w-6 items-center justify-center rounded border border-subtle bg-layer-2 text-body-xs-medium text-secondary hover:bg-layer-2-hover"
                  onClick={() => commit(draft + PRIORITY_STEP)}
                  aria-label="Increase priority by 0.1"
                >
                  +
                </button>
              </div>
            </div>
            <input
              type="range"
              min={PRIORITY_MIN}
              max={PRIORITY_MAX}
              step={PRIORITY_STEP}
              value={draft}
              onChange={(e) => {
                const next = normalizePriority(Number(e.target.value));
                setDraft(next);
                setInputText(formatPriority(next));
              }}
              onMouseUp={() => commit(draft)}
              onTouchEnd={() => commit(draft)}
              onKeyUp={() => commit(draft)}
              className="accent-accent-primary w-full cursor-pointer"
              aria-label="Priority slider"
            />
            <div className="mt-2.5 flex items-center justify-between gap-1">
              {[...PRIORITY_PRESETS].toReversed().map((preset) => (
                <button
                  key={preset.key}
                  type="button"
                  onClick={() => commit(preset.key, true)}
                  className={cn(
                    "flex-1 rounded px-1.5 py-1 text-caption-sm-medium tabular-nums transition-colors",
                    draft === preset.key
                      ? "bg-accent-primary text-on-color"
                      : "bg-layer-2 text-secondary hover:bg-layer-2-hover"
                  )}
                >
                  {preset.title}
                </button>
              ))}
            </div>
          </BasePopover.Popup>
        </BasePopover.Positioner>
      </BasePopover.Portal>
    </BasePopover.Root>
  );
}
