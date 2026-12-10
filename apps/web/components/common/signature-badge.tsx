/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TAgentSignature } from "@plane/types";
import { cn } from "@plane/utils";

type SignatureBadgeProps = {
  signature?: TAgentSignature | null;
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
  const { signature: primary, compact = false, className } = props;
  if (!hasSignatureData(primary)) return null;

  if (compact) {
    return (
      <span className={cn("text-tertiary", className)} title={formatSignatureTooltip(primary)}>
        · {primary.harness || "Agent"}
      </span>
    );
  }

  const modelLabel = formatModel(primary);
  const sessionLabel = shortSessionId(primary.session_id);

  return (
    <span
      title={formatSignatureTooltip(primary)}
      className={cn(
        "font-mono inline-flex items-center gap-1 rounded border border-subtle bg-layer-2 px-2 py-0.5 align-middle text-[11px] leading-tight text-tertiary",
        className
      )}
    >
      {primary.harness && <span className="font-medium text-secondary">{primary.harness}</span>}
      {primary.harness && modelLabel && <span className="text-placeholder">/</span>}
      {modelLabel && <span>{modelLabel}</span>}
      {sessionLabel && <span className="text-placeholder">#{sessionLabel}</span>}
    </span>
  );
}
