/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { Menu, MenuContent, MenuGroup, MenuLabel, MenuTrigger } from "@makeplane/propel/components/menu";
import { ChevronDownOutline, HistoryOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TDescriptionVersion } from "@plane/types";
import { Loader } from "@plane/blocks/skeleton";
// hooks
import { ActionByline } from "@/components/common/action-byline";
// local imports
import { DescriptionVersionsDropdownItem } from "./dropdown-item";
import type { TDescriptionVersionEntityInformation } from "./root";

type Props = {
  loading: boolean;
  failed: boolean;
  onOpen: () => void;
  entityInformation: TDescriptionVersionEntityInformation;
  onVersionClick: (versionId: string) => void;
  versions: TDescriptionVersion[] | undefined;
};

export const DescriptionVersionsDropdown = observer(function DescriptionVersionsDropdown(props: Props) {
  const { loading, failed, onOpen, entityInformation, onVersionClick, versions } = props;
  // translation
  const { t } = useTranslation();

  return (
    <Menu
      onOpenChange={(open) => {
        if (open) onOpen();
      }}
    >
      <MenuTrigger
        render={
          <button
            type="button"
            className="flex h-7 cursor-pointer items-center justify-between gap-1.5 rounded-md bg-layer-transparent px-2 text-body-sm-regular whitespace-nowrap text-primary transition-colors outline-none hover:bg-layer-transparent-hover"
          />
        }
      >
        <div className="flex items-center gap-1 text-tertiary">
          <span className="grid size-4 flex-shrink-0 place-items-center">
            <HistoryOutline className="size-3.5" />
          </span>
          {entityInformation.bodyEdit ? (
            <ActionByline label={t("description_versions.last_edited_by")} action={entityInformation.bodyEdit} />
          ) : (
            <span className="text-caption-sm-regular">{t("page_navigation_pane.tabs.info.version_history.label")}</span>
          )}
        </div>
        <ChevronDownOutline className="size-4 flex-shrink-0" />
      </MenuTrigger>
      <MenuContent side="bottom" align="end">
        <MenuGroup>
          {loading ? (
            <Loader.Item width="120px" height="16px" />
          ) : failed ? (
            <MenuLabel>{t("something_went_wrong")}</MenuLabel>
          ) : versions?.length ? (
            <>
              <MenuLabel>{t("description_versions.previously_edited_by")}</MenuLabel>
              {versions.map((version) => (
                <DescriptionVersionsDropdownItem key={version.id} onClick={onVersionClick} version={version} />
              ))}
            </>
          ) : (
            <MenuLabel>{t("activity_empty_state.no_history")}</MenuLabel>
          )}
        </MenuGroup>
      </MenuContent>
    </Menu>
  );
});
