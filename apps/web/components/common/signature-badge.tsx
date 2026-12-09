/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { TAgentSignature } from "@plane/types";
import { cn } from "@plane/utils";

type SignatureBadgeProps = {
  signature?: TAgentSignature | null;
  signatureHistory?: TAgentSignature[];
  compact?: boolean;
  className?: string;
};

function formatModel(sig: TAgentSignature): string {
  if (!sig.model) return "";
  return sig.reasoning_effort ? `${sig.model} (${sig.reasoning_effort})` : sig.model;
}

function shortSessionId(sessionId?: string | null): string {
  if (!sessionId) return "";
  return sessionId.length > 12 ? `${sessionId.slice(0, 8)}...` : sessionId;
}

function formatSignatureTooltip(sig: TAgentSignature): string {
  const parts: string[] = [];
  if (sig.harness) parts.push(`Harness: ${sig.harness}`);
  if (sig.model) parts.push(`Model: ${formatModel(sig)}`);
  if (sig.session_id) parts.push(`Session: ${sig.session_id}`);
  if (sig.signed_at) parts.push(`Signed: ${sig.signed_at}`);
  return parts.join("\n");
}

function hasSignatureData(sig?: TAgentSignature | null): sig is TAgentSignature {
  return Boolean(sig && (sig.harness || sig.model || sig.session_id || sig.reasoning_effort));
}

export function SignatureBadge(props: SignatureBadgeProps) {
  const { signature, signatureHistory, compact = false, className } = props;
  const [showHistory, setShowHistory] = useState(false);

  const history = (signatureHistory ?? []).filter(hasSignatureData);
  const primary = hasSignatureData(signature) ? signature : history[history.length - 1];

  if (!primary) return null;

  const modelLabel = formatModel(primary);
  const sessionLabel = shortSessionId(primary.session_id);
  const extraCount = history.length > 1 ? history.length - 1 : 0;

  return (
    <span className={cn("inline-flex flex-col gap-1 align-middle", className)}>
      <span className="inline-flex flex-wrap items-center gap-1">
        <span
          title={formatSignatureTooltip(primary)}
          className={cn(
            "font-mono inline-flex items-center gap-1 rounded border border-subtle bg-layer-2 text-tertiary",
            compact ? "px-1.5 py-0.5 text-[10px] leading-tight" : "px-2 py-0.5 text-[11px] leading-tight"
          )}
        >
          {primary.harness && <span className="font-medium text-secondary">{primary.harness}</span>}
          {primary.harness && modelLabel && <span className="text-placeholder">/</span>}
          {modelLabel && <span>{modelLabel}</span>}
          {sessionLabel && <span className="text-placeholder">#{sessionLabel}</span>}
        </span>
        {extraCount > 0 && (
          <button
            type="button"
            onClick={() => setShowHistory((prev) => !prev)}
            className="font-mono rounded border border-subtle bg-layer-1 px-1.5 py-0.5 text-[10px] leading-tight text-tertiary hover:bg-layer-2 hover:text-secondary"
            title="Toggle signature history"
          >
            {showHistory ? "hide history" : `+${extraCount} sig`}
          </button>
        )}
      </span>
      {showHistory && history.length > 1 && (
        <span className="flex flex-col gap-0.5 pl-1">
          {history.map((entry) => (
            <span
              key={`${entry.harness ?? ""}-${entry.session_id ?? ""}-${entry.model ?? ""}-${entry.signed_at ?? ""}`}
              title={formatSignatureTooltip(entry)}
              className="font-mono inline-flex w-fit items-center gap-1 rounded border border-subtle bg-layer-1 px-1.5 py-0.5 text-[10px] leading-tight text-tertiary"
            >
              {entry.harness && <span className="font-medium text-secondary">{entry.harness}</span>}
              {entry.harness && formatModel(entry) && <span className="text-placeholder">/</span>}
              {formatModel(entry) && <span>{formatModel(entry)}</span>}
              {entry.session_id && <span className="text-placeholder">#{shortSessionId(entry.session_id)}</span>}
            </span>
          ))}
        </span>
      )}
    </span>
  );
}
