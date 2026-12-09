/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { set, sortBy } from "lodash-es";
import { action, computed, makeObservable, observable, runInAction } from "mobx";
import { computedFn } from "mobx-utils";
// types
import type { TIssueType } from "@plane/types";
// services
import { IssueTypeService } from "@/services/issue";
// store
import type { CoreRootStore } from "./root.store";

export interface IIssueTypeStore {
  fetchedMap: Record<string, boolean>;
  issueTypeMap: Record<string, TIssueType>;
  projectIssueTypeIdsMap: Record<string, string[]>;
  // computed
  projectIssueTypes: TIssueType[] | undefined;
  // computed actions
  getProjectIssueTypes: (projectId: string | undefined | null) => TIssueType[] | undefined;
  getProjectDefaultIssueTypeId: (projectId: string | undefined | null) => string | undefined;
  getIssueTypeById: (typeId: string | undefined | null) => TIssueType | undefined;
  // fetch actions
  fetchProjectIssueTypes: (workspaceSlug: string, projectId: string) => Promise<TIssueType[]>;
  // crud actions
  createIssueType: (workspaceSlug: string, projectId: string, data: Partial<TIssueType>) => Promise<TIssueType>;
  updateIssueType: (
    workspaceSlug: string,
    projectId: string,
    typeId: string,
    data: Partial<TIssueType>
  ) => Promise<TIssueType>;
  deleteIssueType: (workspaceSlug: string, projectId: string, typeId: string) => Promise<void>;
}

export class IssueTypeStore implements IIssueTypeStore {
  rootStore: CoreRootStore;
  issueTypeMap: Record<string, TIssueType> = {};
  projectIssueTypeIdsMap: Record<string, string[]> = {};
  fetchedMap: Record<string, boolean> = {};
  issueTypeService: IssueTypeService;

  constructor(_rootStore: CoreRootStore) {
    makeObservable(this, {
      issueTypeMap: observable,
      projectIssueTypeIdsMap: observable,
      fetchedMap: observable,
      projectIssueTypes: computed,
      fetchProjectIssueTypes: action,
      createIssueType: action,
      updateIssueType: action,
      deleteIssueType: action,
    });

    this.rootStore = _rootStore;
    this.issueTypeService = new IssueTypeService();
  }

  get projectIssueTypes() {
    const projectId = this.rootStore.router.projectId;
    if (!projectId) return undefined;
    return this.getProjectIssueTypes(projectId);
  }

  getProjectIssueTypes = computedFn((projectId: string | undefined | null): TIssueType[] | undefined => {
    if (!projectId || !this.fetchedMap[projectId]) return undefined;
    const ids = this.projectIssueTypeIdsMap[projectId] ?? [];
    const items = ids
      .map((id) => this.issueTypeMap[id])
      .filter((item): item is TIssueType => !!item && item.is_active !== false);
    return sortBy(items, ["level", "name"]);
  });

  getProjectDefaultIssueTypeId = computedFn((projectId: string | undefined | null): string | undefined => {
    const types = this.getProjectIssueTypes(projectId);
    if (!types || types.length === 0) return undefined;
    return types.find((item) => item.is_default)?.id ?? types[0]?.id;
  });

  getIssueTypeById = computedFn((typeId: string | undefined | null): TIssueType | undefined => {
    if (!typeId) return undefined;
    return this.issueTypeMap[typeId];
  });

  fetchProjectIssueTypes = async (workspaceSlug: string, projectId: string): Promise<TIssueType[]> => {
    const response = await this.issueTypeService.listProjectIssueTypes(workspaceSlug, projectId);
    runInAction(() => {
      const ids: string[] = [];
      for (const issueType of response) {
        set(this.issueTypeMap, [issueType.id], issueType);
        ids.push(issueType.id);
      }
      set(this.projectIssueTypeIdsMap, [projectId], ids);
      set(this.fetchedMap, [projectId], true);
    });
    return response;
  };

  createIssueType = async (
    workspaceSlug: string,
    projectId: string,
    data: Partial<TIssueType>
  ): Promise<TIssueType> => {
    const response = await this.issueTypeService.createProjectIssueType(workspaceSlug, projectId, data);
    runInAction(() => {
      set(this.issueTypeMap, [response.id], response);
      const existing = this.projectIssueTypeIdsMap[projectId] ?? [];
      if (!existing.includes(response.id)) {
        set(this.projectIssueTypeIdsMap, [projectId], [...existing, response.id]);
      }
    });
    return response;
  };

  updateIssueType = async (
    workspaceSlug: string,
    projectId: string,
    typeId: string,
    data: Partial<TIssueType>
  ): Promise<TIssueType> => {
    const response = await this.issueTypeService.updateProjectIssueType(workspaceSlug, projectId, typeId, data);
    runInAction(() => {
      set(this.issueTypeMap, [response.id], response);
    });
    return response;
  };

  deleteIssueType = async (workspaceSlug: string, projectId: string, typeId: string): Promise<void> => {
    await this.issueTypeService.deleteProjectIssueType(workspaceSlug, projectId, typeId);
    runInAction(() => {
      const existing = this.projectIssueTypeIdsMap[projectId] ?? [];
      set(
        this.projectIssueTypeIdsMap,
        [projectId],
        existing.filter((id) => id !== typeId)
      );
    });
  };
}
