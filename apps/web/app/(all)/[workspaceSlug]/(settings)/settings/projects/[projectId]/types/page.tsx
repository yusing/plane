/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { setToast } from "@plane/blocks/toast";
import type { TIssueType } from "@plane/types";
// components
import { NotAuthorizedView } from "@/components/auth-screens/not-authorized-view";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
// hooks
import { useIssueType } from "@/hooks/store/use-issue-type";
import { useProject } from "@/hooks/store/use-project";
import { useUserPermissions } from "@/hooks/store/user";
// local imports
import { TypesProjectSettingsHeader } from "./header";

const DEFAULT_COLOR = "#3A82F6";

function TypesSettingsPage() {
  const { workspaceSlug, projectId } = useParams();
  const { currentProjectDetails } = useProject();
  const { workspaceUserInfo, allowPermissions } = useUserPermissions();
  const { getProjectIssueTypes, fetchProjectIssueTypes, createIssueType, updateIssueType, deleteIssueType } =
    useIssueType();

  const [newName, setNewName] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newColor, setNewColor] = useState(DEFAULT_COLOR);
  const [submitting, setSubmitting] = useState(false);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [editColor, setEditColor] = useState(DEFAULT_COLOR);

  const workspaceSlugStr = workspaceSlug?.toString() ?? "";
  const projectIdStr = projectId?.toString() ?? "";

  useEffect(() => {
    if (workspaceSlugStr && projectIdStr) {
      void fetchProjectIssueTypes(workspaceSlugStr, projectIdStr);
    }
  }, [workspaceSlugStr, projectIdStr, fetchProjectIssueTypes]);

  const canPerformProjectMemberActions = allowPermissions(
    [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
    EUserPermissionsLevel.PROJECT
  );

  if (workspaceUserInfo && !canPerformProjectMemberActions) {
    return <NotAuthorizedView section="settings" isProjectView className="h-auto" />;
  }

  const issueTypes = getProjectIssueTypes(projectIdStr) ?? [];
  const pageTitle = currentProjectDetails?.name ? `${currentProjectDetails.name} - Work item Types` : undefined;

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newName.trim();
    if (!trimmed || !workspaceSlugStr || !projectIdStr) return;
    setSubmitting(true);
    try {
      await createIssueType(workspaceSlugStr, projectIdStr, {
        name: trimmed,
        description: newDescription.trim(),
        logo_props: { color: newColor },
      });
      setNewName("");
      setNewDescription("");
      setNewColor(DEFAULT_COLOR);
      setToast({ type: "success", title: "Type created", message: `"${trimmed}" has been added.` });
    } catch {
      setToast({ type: "error", title: "Error", message: "Could not create work item type." });
    } finally {
      setSubmitting(false);
    }
  };

  const startEdit = (item: TIssueType) => {
    setEditingId(item.id);
    setEditName(item.name);
    setEditDescription(item.description ?? "");
    setEditColor(typeof item.logo_props?.color === "string" ? item.logo_props.color : DEFAULT_COLOR);
  };

  const handleSaveEdit = async (typeId: string) => {
    const trimmed = editName.trim();
    if (!trimmed || !workspaceSlugStr || !projectIdStr) return;
    setSubmitting(true);
    try {
      await updateIssueType(workspaceSlugStr, projectIdStr, typeId, {
        name: trimmed,
        description: editDescription.trim(),
        logo_props: { color: editColor },
      });
      setEditingId(null);
      setToast({ type: "success", title: "Type updated", message: `"${trimmed}" has been updated.` });
    } catch {
      setToast({ type: "error", title: "Error", message: "Could not update work item type." });
    } finally {
      setSubmitting(false);
    }
  };

  const handleSetDefault = async (item: TIssueType) => {
    if (!workspaceSlugStr || !projectIdStr || item.is_default) return;
    try {
      await updateIssueType(workspaceSlugStr, projectIdStr, item.id, { is_default: true });
      await fetchProjectIssueTypes(workspaceSlugStr, projectIdStr);
      setToast({ type: "success", title: "Default updated", message: `"${item.name}" is now the default type.` });
    } catch {
      setToast({ type: "error", title: "Error", message: "Could not update default type." });
    }
  };

  const handleDelete = async (item: TIssueType) => {
    if (!workspaceSlugStr || !projectIdStr) return;
    try {
      await deleteIssueType(workspaceSlugStr, projectIdStr, item.id);
      setToast({ type: "success", title: "Type deleted", message: `"${item.name}" has been deleted.` });
    } catch {
      setToast({ type: "error", title: "Error", message: "Could not delete work item type." });
    }
  };

  return (
    <SettingsContentWrapper header={<TypesProjectSettingsHeader />}>
      <PageHead title={pageTitle} />
      <div className="flex flex-col gap-6 py-6">
        <div>
          <h3 className="text-h3-semibold text-primary">Work item Types</h3>
          <p className="mt-1 text-body-xs-regular text-tertiary">Define work item types available in this project.</p>
        </div>

        <form
          onSubmit={handleCreate}
          className="flex flex-wrap items-center gap-2 rounded-md border border-subtle bg-surface-2 p-3"
        >
          <input
            type="color"
            value={newColor}
            onChange={(e) => setNewColor(e.target.value)}
            aria-label="Type color"
            className="h-8 w-8 cursor-pointer rounded border border-subtle bg-transparent p-0.5"
          />
          <input
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Type name (e.g. BUG, FEATURE)"
            className="h-8 min-w-44 flex-1 rounded border border-subtle bg-surface-1 px-2.5 text-body-xs-regular text-primary focus:border-accent-strong focus:outline-none"
          />
          <input
            type="text"
            value={newDescription}
            onChange={(e) => setNewDescription(e.target.value)}
            placeholder="Description (optional)"
            className="h-8 min-w-48 flex-1 rounded border border-subtle bg-surface-1 px-2.5 text-body-xs-regular text-primary focus:border-accent-strong focus:outline-none"
          />
          <Button
            type="submit"
            variant="primary"
            size="sm"
            stretch="auto"
            label="Add type"
            disabled={submitting || !newName.trim()}
          />
        </form>

        <div className="divide-y divide-subtle rounded-md border border-subtle bg-surface-1">
          {issueTypes.length === 0 ? (
            <div className="p-4 text-body-xs-regular text-tertiary">No work item types configured.</div>
          ) : (
            issueTypes.map((item) => {
              const color = typeof item.logo_props?.color === "string" ? item.logo_props.color : DEFAULT_COLOR;
              const isEditing = editingId === item.id;
              return (
                <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                  {isEditing ? (
                    <div className="flex flex-1 flex-wrap items-center gap-2">
                      <input
                        type="color"
                        value={editColor}
                        onChange={(e) => setEditColor(e.target.value)}
                        aria-label="Edit type color"
                        className="h-7 w-7 cursor-pointer rounded border border-subtle bg-transparent p-0.5"
                      />
                      <input
                        type="text"
                        value={editName}
                        onChange={(e) => setEditName(e.target.value)}
                        className="h-8 min-w-36 rounded border border-subtle bg-surface-2 px-2 text-body-xs-regular text-primary"
                      />
                      <input
                        type="text"
                        value={editDescription}
                        onChange={(e) => setEditDescription(e.target.value)}
                        placeholder="Description"
                        className="h-8 min-w-44 flex-1 rounded border border-subtle bg-surface-2 px-2 text-body-xs-regular text-primary"
                      />
                      <Button
                        type="button"
                        variant="primary"
                        size="sm"
                        stretch="auto"
                        label="Save"
                        disabled={submitting || !editName.trim()}
                        onClick={() => handleSaveEdit(item.id)}
                      />
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        stretch="auto"
                        label="Cancel"
                        onClick={() => setEditingId(null)}
                      />
                    </div>
                  ) : (
                    <>
                      <div className="flex min-w-0 items-center gap-3">
                        <span
                          className="inline-block size-3 shrink-0 rounded-full"
                          style={{ backgroundColor: color }}
                        />
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="text-body-xs-medium text-primary">{item.name}</span>
                            {item.is_default && (
                              <span className="rounded bg-layer-2 px-1.5 py-0.5 text-[10px] font-medium text-tertiary">
                                Default
                              </span>
                            )}
                          </div>
                          {item.description && (
                            <p className="truncate text-caption-sm-regular text-tertiary">{item.description}</p>
                          )}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        {!item.is_default && (
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            stretch="auto"
                            label="Set default"
                            onClick={() => handleSetDefault(item)}
                          />
                        )}
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          stretch="auto"
                          label="Edit"
                          onClick={() => startEdit(item)}
                        />
                        {!item.is_default && (
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            stretch="auto"
                            label="Delete"
                            onClick={() => handleDelete(item)}
                          />
                        )}
                      </div>
                    </>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </SettingsContentWrapper>
  );
}

export default observer(TypesSettingsPage);
