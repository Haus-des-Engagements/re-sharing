# 33. Organization logos

Date: 2026-12-21

## Status

Accepted

Extends [32. Public organizations API](0032-Public-Organizations-API.md)

## Context

The public list of organizations and the public API should show a logo for every organization that has one. Organizations upload whatever they have: a print file with several thousand pixels, a photo from a phone, a small PNG. The list shows a few hundred logos on one page, and other websites load them through the API.

## Decision

**A logo is an image field on the organization**, optional, uploaded by the administrators of the organization in the organization form and by staff in the admin. It is accepted as PNG, JPEG, WebP or GIF with at most 5 MB. SVG is not accepted: it can carry scripts and cannot be re-encoded with Pillow.

**Every upload is re-encoded before it is stored.** `Organization.save()` passes a newly uploaded file through `resize_image()` in `re_sharing/utils/images.py`: the longer edge is scaled down to at most 512 pixels, smaller images keep their size, the result is a WebP file. Transparency is kept, the orientation set by a camera is applied, all metadata is dropped, and of an animation only the first frame is kept. The original is never stored.

The step lives in `save()` and not in the form, so the form, the admin and an import all store the same kind of file. A logo that is already stored is not touched again.

**One format, one size.** WebP handles photos and flat graphics with transparency in one format and is read by every current browser. 512 pixels cover the 80 pixel box of the list on dense screens and leave room for a larger presentation on other websites; typical logos end up at a few kilobytes. We store no second size.

**Public storage, new name for every upload.** Logos go to the default (public) storage under `organization_logos/` with a random name. The name of the uploaded file is not published, and a replaced logo is not served from a cache under the old address.

**Files of removed logos are deleted.** When a logo is replaced or removed in the organization form, and when the organization is deleted, the old file is deleted once the transaction is committed.

## Consequences

- The logo is part of what an organization publishes with "listed publicly"; the consent text names it. Before that switch is set, the file already lies in the public storage under an address nobody is told.
- The API field `logo` is the absolute address of the file, or `null`.
- A logo replaced in the admin or deleted in bulk leaves its old file in the storage.
- An organization cannot get its original file back; it has to keep it itself.
- Animated logos become still images.
