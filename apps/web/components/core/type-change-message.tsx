/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

export function TypeChangeMessage({ oldValue, newValue }: { oldValue?: string | null; newValue?: string | null }) {
  if (!newValue) return <>removed the type</>;
  return (
    <>
      {oldValue ? (
        <>
          changed the type from <span className="font-medium text-primary">{oldValue}</span> to
        </>
      ) : (
        <>set the type to</>
      )}{" "}
      <span className="font-medium text-primary">{newValue}</span>
    </>
  );
}
