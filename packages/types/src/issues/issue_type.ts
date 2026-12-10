/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

export type TAgentSignature = {
  harness?: string;
  session_id?: string;
  model?: string;
  reasoning_effort?: string;
  signed_at?: string;
};

export type TActionAttribution = {
  actor_id: string | null;
  display_name: string | null;
  at: string;
  signature: TAgentSignature | null;
};

export type TIssueType = {
  id: string;
  name: string;
  description?: string | null;
  is_epic?: boolean;
  is_default: boolean;
  is_active: boolean;
  level?: number;
  logo_props?: Record<string, unknown>;
  workspace_id?: string;
  project_ids?: string[];
  created_at?: string;
  updated_at?: string;
};
