## Context

The change `public-organizations-api` introduced public groups and the JSON endpoint. The list at `/organizations/` still renders one line per organization with a link to its page; that page doubles as the place where members manage the organization. Images exist elsewhere in the project (resources, lending items) as plain `ImageField`s on the public storage, stored as uploaded.

The decisions on logos are recorded in [ADR 33](../../../docs/ADR/0033-Organization-Logos.md).

## Goals / Non-Goals

**Goals:**

- Whatever is uploaded, the stored logo is small and safe to publish.
- One page shows everything public about every organization and can be narrowed quickly.
- The list, the organization page and the API show the same logo.

**Non-Goals:**

- An image pipeline with several sizes, cropping or a CDN.
- Hiding the page of an organization that is public but not confirmed; it stays reachable by its address.

## Decisions

**Re-encode in `Organization.save()`.** A newly uploaded file is passed through `resize_image(file, 512)` in `re_sharing/utils/images.py` before it is stored: longer edge at most 512 pixels, WebP, transparency kept, camera orientation applied, metadata dropped, first frame of an animation. The form would be the place the style guide prefers, but then the admin and imports store originals; in `save()` every path stores the same kind of file. A stored logo is recognised by the file being committed and is left alone.

**WebP at 512 pixels, one size.** One format for photos and flat graphics with transparency; 512 pixels serve the 80 pixel box on dense screens and a larger use on other websites. Alternatives: keeping PNG and JPEG apart (two code paths, larger files), a thumbnail library (a dependency for one field).

**Validation.** Extension out of PNG, JPEG, WebP, GIF and at most 5 MB on the model; the form's image field checks that Pillow reads the file. SVG is refused.

**Random file name on the public storage.** `organization_logos/<random>.webp`: the uploaded name is not published and a replaced logo gets a new address.

**Deleting old files.** `update_organization` knows from the form that the logo changed and deletes the previous file; `Organization.delete()` deletes the logo. Both through `transaction.on_commit`, because requests are atomic and a rolled back request must keep its file. No signals, which the project does not use.

**Cards rendered on the server, filtered with htmx.** The view reads `name`, `area`, `city` and repeated `group` from the query string and returns the whole page, or for an htmx request the list partial. The filter form submits as a normal GET form without JavaScript, and `hx-push-url` keeps the address shareable. Alternative: filtering in the browser over the JSON endpoint — rejected, it would make the page depend on JavaScript and duplicate the card markup.

**Filter semantics.** Every filter narrows the list. Name: part of the name, any case. Area: the slug used by the API, now `ActivityArea.slug` on the model; an unknown slug does not filter. City: equal without regard to case; the options are the cities of the listed organizations, each once. Groups: only public groups are options and only they filter, so membership in an internal group cannot be probed through the address; several groups mean member of all of them.

**Confirmed organizations only.** The list showed every public organization whatever its status, so a rejected organization was presented to the public. With full cards that is no longer acceptable. The list and the API now start from the same queryset, confirmed and public; the API additionally leaves out excluded groups.

**Selectors.** `get_listed_organizations(name, area, city, groups)` and `get_listed_organization_cities()` replace the service `filter_organizations`, which only read.

**Long descriptions.** A description is cut after six lines with CSS and a "Show more" button, wired by a few lines in `project.js` that also run after an htmx swap. Without JavaScript the whole text is shown.

**Link to the organization's page for logged-in users only.** That page carries the request for a booking permission, so the card keeps a link to it for users who can use it.

## Risks / Trade-offs

- [All organizations on one page] → Logos load lazily and weigh a few kilobytes; three queries whatever the number. Pagination is the next step if the list grows much.
- [City is free text: "Springfield" and "Springfield (Illinois)" are two options] → Upper and lower case are merged; cleaning the data is not part of this change.
- [`_committed` is not public Django API] → Django's own `FileField.pre_save` uses the same test; covered by tests.
- [A logo exists in the public storage before the organization is public] → The address is random and published nowhere until the organization is listed.
- [Links with `organization_name` stop filtering] → They still open the list; the parameter was only produced by the search field.

## Migration Plan

Deploy and migrate. No organization has a logo until one is uploaded. Rollback: revert the migration, which drops the column; uploaded files stay in the storage and can be removed by prefix.
