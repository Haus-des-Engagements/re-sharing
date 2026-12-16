## Context

Lending was added in ADR 0022 by extending the room models. Today:

- An item is a `resources.Resource` of type `lendable_item` with `quantity_available`. Its price is the `daily_rate` of the first `Compensation` linked to it.
- A loan is a `bookings.BookingGroup`. Each borrowed item is a `Booking` with `is_item_booking`, `quantity` and `booking_group`. The room fields are filled with placeholders: title from the item name, one attendee, "Equipment loan" as activity, a generated access code nobody sees, a compensation picked automatically.
- Pickup and return slots are `providers.LendingTimeSlot`. Closure days are `ResourceRestriction` rows attached to any lendable item, read with the time ignored.
- Who may borrow is `ITEM_BOOKING_ELIGIBLE_GROUP_IDS = [1, 4]` in `bookings/services_item_bookings.py`.

Where room code knows about items, and where it does not:

| Place | Today |
|---|---|
| Invoice list, bundled invoices (`bookings/services.py`, `views.py`, `tasks.py`) | excludes items |
| Reminder and monthly overview commands | exclude items |
| Resource list of a user (`users/models.py`) | excludes items |
| Dashboard bookings (`dashboards/services.py`) | excludes items, lists groups separately, for managers only |
| Bookings list of a user (`filter_bookings_list`) | shows item lines as bookings |
| Booking page, cancel, message (`/bookings/<slug>/`) | work on an item line |
| Home statistics | counts item lines as bookings |
| Custom email counts without resource filter | count item lines |
| Report (`reporting_view`) | offers `lendable_item` as a resource type |
| Quota transition | does not skip items |
| Manager resource management | creates and edits items, with stock and daily rate |

Two markers are in use for "this is an item booking": `is_item_booking` and the resource type. `mark_items_picked_up` and `mark_items_returned` write fields that do not exist and are called nowhere.

Decided with the product owner: hiding lending in the user interface is enough for now, items have the same price for everyone, loans get their own invoices, and lending must stay restricted to certain organization groups.

## Goals / Non-Goals

**Goals:**

- Lending has its own models and code. Bookings and resources know nothing about it.
- Users and managers can do what they can do today.
- Every place of the table above ends up either without lending or with a lending counterpart.
- No existing lending data is lost.
- A deployment can switch lending off.

**Non-Goals:**

- Invoices, manager editing, comments, emails, pickup and return tracking for loans.
- Making the app uninstallable.
- Changing the look or the wording of the pages.

## Decisions

### 1. App `re_sharing/lending` with a one-way dependency

`lending` imports from `users`, `organizations`, `providers` (the manager decorator) and `utils`. It does not import from `bookings` or `resources`. No app imports from `lending` except `dashboards`, which already composes several apps for the user dashboard (ADR 0015), and `config`. A test scans the imports and fails on a violation, so the separation does not erode.

Migrations are the one exception: the conversion reads the old tables through historical models, and the cleanup migrations of `bookings`, `resources` and `providers` depend on it.

The name deviates from the convention "plural of the main model" (ADR 0008). The app is the feature that is switched on and off as a whole and holds items as much as loans; `loans` would name half of it.

*Alternatives:* keeping the shared tables and only moving the code leaves every exclude in place and the room fields faked. Own loans on shared `Resource` and `Compensation` keeps the item type, stock and daily rate in the room models, so the platform would still carry lending.

### 2. Models

```
Item                         Loan                            LoanLine
  uuid, name, slug             uuid, slug                      uuid
  description (HTML)           organization (protect)          loan  -> Loan (cascade)
  quantity                     user (protect)                  item  -> Item (protect)
  daily_rate (null = free)     status                          quantity
  managers_only                pickup_from, return_until       daily_rate (as booked)
                               invoice_number                  total_amount
                                                               cancelled_at (null = active)
ItemImage
  item, image, description   LendingTimeSlot (as today)      LendingClosure
                               slot_type, weekday,             start_date, end_date (optional)
                               start_time, end_time,           days_of_week, message,
                               is_active                       is_active

organizations.OrganizationGroup
  + can_borrow_equipment (default: no)
```

- **The loan carries the period, not the lines.** `pickup_from` is the start of the pickup slot on the pickup day, `return_until` the end of the return slot on the return day. Today every line repeats the same timespan. Pickup and return date are the local dates of the two values.
- **`Loan.Status`** is pending, confirmed, cancelled with the values 1, 2, 3 of `BookingStatus`, so the status badges keep working and the conversion copies the value. A line is active or cancelled (`cancelled_at`); it has no status of its own. Confirming a loan therefore no longer revives cancelled lines.
- **`LoanLine.daily_rate` and `total_amount` are stored**, so a later price change does not alter existing loans and the follow-up change can let managers overwrite an amount. The total of a loan is the sum of its active lines.
- **`Loan.invoice_number`** exists although invoicing is a later change: item bookings may carry invoice numbers typed in the admin, and the report shows what is not invoiced.
- `Loan` and `LoanLine` are registered with the audit log.
- **Item, loan and line carry a unique uuid.** The conversion copies it from the resource, the booking group and the booking. That is how it recognises what is already converted, without lending pointing at a booking.

### 3. Price on the item

`Item.daily_rate` replaces the compensation. Prices per organization group are not needed, and today the user never chooses a compensation for an item; the code takes the first one with a daily rate.

One function returns the number of days (calendar days from pickup to return date, both included, as ADR 0022 defined and as stored today) and one the line amount. Preview and creation both use them. Today the preview counts one day less than what is stored.

### 4. Eligibility is a flag on the organization group

`OrganizationGroup.can_borrow_equipment` marks the groups whose organizations may borrow. It sits next to the group's rooms (`auto_confirmed_resources`, `bookable_private_resources`), so everything a group is allowed to do is edited in one place. No marked group means nobody but managers can lend. Managers lend to any organization, as today. The user needs a confirmed booking permission for the organization, as today.

The flag is a plain field: `organizations` does not import from `lending`, and `lending` reads it through the organization, so the dependency of decision 1 holds. The price is that `organizations` carries one field that only lending reads, and that the group's admin form shows it when lending is switched off.

*Alternatives:* a table of eligible groups in `lending` keeps `organizations` free of lending but splits the settings of a group over two admin pages. Linking groups to single items, as it is done for private rooms, would make `organizations` depend on `lending` and was not asked for; today the restriction is global. A setting with ids keeps ids in configuration.

`Item.managers_only` replaces `is_private`: today private items are only listed for managers.

### 5. Closure days instead of reinterpreted restrictions

`LendingClosure` has the shape of a restriction without the time: an optional date range, weekdays, a message, active. It applies to the pickup and the return date of every item and has no exemptions, which is what the code does with restrictions today.

### 6. The switch

`LENDING_ENABLED = env.bool("LENDING_ENABLED", default=True)`. The default keeps the existing deployment working without a change to its environment.

When it is off, every lending view answers 404 through a decorator, and a context processor gives templates `lending_enabled` for the navigation and the dashboard. The URLs stay registered, so templates never fail on a missing route and tests can toggle the setting. A test walks all lending routes and expects 404 with the switch off, so a new view cannot forget the decorator. The admin keeps showing the lending models.

*Alternative:* including the URLs only when the setting is on makes every `{% url %}` a possible error and cannot be toggled in a test.

### 7. Services and selectors

`lending/services.py` holds the writes (`create_loan`, `cancel_loan`, `cancel_loan_line`, the manager variants, item and image changes), `lending/selectors.py` the reads (items for a user, availability, slots, closures, eligibility, loan lists, report, dashboard loans). Views stay thin. The preview keeps its data in the session as today.

`create_loan` locks the selected items with `select_for_update`, ordered by id, before it checks availability. Today the second check runs without a lock.

### 8. URLs

| Route | Name |
|---|---|
| `/lending/` | `create-loan` |
| `/lending/preview/` | `preview-loan` |
| `/lending/loans/` | `list-loans` |
| `/lending/loans/<slug>/` | `show-loan` |
| `/lending/loans/<slug>/cancel/` | `cancel-loan` |
| `/lending/loans/<slug>/lines/<id>/cancel/` | `cancel-loan-line` |
| `/lending/manager/loans/` and `<slug>/`, `confirm/`, `cancel/`, `lines/<id>/cancel/` | `manager-list-loans`, `manager-show-loan`, … |
| `/lending/manager/items/` and `new/`, `<slug>/`, `edit/`, `images/…` | `manager-list-items`, … |
| `/lending/manager/report/` | `show-report` |

A loan keeps the slug of its booking group. The old GET routes under `/bookings/items/` and `/bookings/manager/items/` redirect permanently. The redirects live in `config/urls.py`, so `bookings` does not refer to lending.

### 9. Dashboard, list of loans, report, home statistics

- **Dashboard:** `dashboards.services` asks `lending.selectors` for the loans. The section is shown when lending is on and the user is a manager or one of their organizations may borrow. Today it is shown to managers only, and other users find their loans in the bookings list, where they will no longer be.
- **List of loans:** new page with all loans of the user's organizations, linked from the dashboard section. It replaces what the bookings list showed by accident.
- **Report:** the existing report offers rooms and parking lots. Lending gets a report page of its own with the same figures per item and month (lines, amount, not invoiced), for staff like the existing one, linked from the reports page.
- **Home statistics:** count bookings of rooms. The number drops by the item lines counted so far.

### 10. What happens to each old field

| Old | New |
|---|---|
| lendable `Resource`: name, slug, uuid, description, `quantity_available`, `is_private` | `Item`: same, `quantity` (0 if empty), `managers_only` |
| daily rate of its compensations | `Item.daily_rate`: the compensation with a daily rate and without organization groups, first by name; otherwise the first with a daily rate; otherwise empty |
| `ResourceImage` | `ItemImage` with the same file path |
| `BookingGroup`: uuid, slug, organization, user, status, created, updated | `Loan`: same |
| timespan of its bookings | `pickup_from`, `return_until` (earliest start, latest end) |
| item `Booking`: resource, quantity, `total_amount`, created, updated | `LoanLine`: item, quantity, `total_amount` (0 if empty) |
| its compensation's daily rate | `LoanLine.daily_rate` if it explains the amount (rate × quantity × days), otherwise empty |
| its status cancelled or unavailable | `cancelled_at` (time of the last update) |
| invoice numbers of the bookings of a group | `Loan.invoice_number`, distinct values joined |
| item booking without group | a loan of its own with the booking's uuid |
| `LendingTimeSlot` | copied |
| restriction with at least one lendable item | `LendingClosure`; the restriction keeps its rooms. Its exempt groups and times are dropped; the item code never read them |
| group ids 1 and 4 in the code | `can_borrow_equipment` set on these groups, where they exist |
| title, attendees, activity, access code, compensation, `uses_free_booking`, series, import id, invoice address | dropped: placeholders |
| location of a lendable resource | dropped: not shown for items, and all items share one |
| messages on item bookings | not carried over; the cleanup deletes them with their item bookings, see "Messages on item bookings" |
| audit log entries of item bookings and groups | stay in the log under the old ids |

An item booking is a booking with `is_item_booking` or on a lendable resource. A booking with the flag on a room stops the conversion, because it has no item to refer to; the check of decision 11 finds none on production. A booking group without item bookings has no period and is not converted.

After the cleanup, a compensation is deleted when it has a daily rate, no hourly rate and no booking, series or resource refers to it any more. All others stay and lose the column; the check constraint on the free bookings flag is rewritten without it.

### 11. Report first, convert, then clean up

1. **Check on a copy of production.** The queries in `production-check.sql` count what the conversion will meet: groups, item bookings and items, items with several different daily rates, item bookings with messages, invoice numbers or a filled invoice address, bookings where flag and resource type disagree, series on lendable items, lines of one group with different timespans or organizations. They are run on a restored dump, and the conversion itself is run on that copy before each deployment. A command for production was planned first and dropped: the dump answers the same questions without a deployment of its own.
2. **Conversion** (first deployment). `lending/conversion.py`, written against historical models and called by the migration, converts everything of decision 10. It skips what is already converted (matched by uuid; time slots and closures by their content) and never changes an existing item, loan or line, so it can run again after lending has been used. After it ran it checks that every item booking has a line and that the lines it made amount to the sum of their bookings; otherwise the migration fails and nothing is kept. `production-compare.sql` then compares old and new tables field by field, on the copy and on production.
3. **Cleanup** (second deployment). Converts items, loans and lines once more for anything created in between, but not the configuration: slots, closures and eligible groups may have been changed on purpose since. It refuses to continue if an item booking has no line or a lendable resource has no item, then deletes the old rows and drops the fields. The check runs again in each migration that deletes, so a row added between two steps stops the cleanup as well. A booking of a room that belongs to a booking group is no loan: it is detached from the group and kept. Data changes and schema changes are separate migrations: Postgres refuses to alter a table with pending deferred foreign key checks from the same transaction.

*Alternative:* one deployment that converts and deletes at once is less work, but a conversion mistake is then only fixable from a backup. With two steps the old rows stay until the new ones have been looked at.

### 12. Room code after the cleanup

- `bookings`: `services_item_bookings.py`, `views_item_bookings.py`, their routes, templates and tests are gone; `BookingGroup`, its admin and the booking inline are gone; `Booking` loses three fields and one index; the overlap constraint applies to every confirmed booking.
- The excludes of the table in the context are removed, and so is `CUSTOM_EMAIL_RESOURCE_TYPES`.
- `resources`: the type choice, `quantity_available` and `daily_rate` leave models, forms, admin and the manager templates.
- `providers`: `LendingTimeSlot` and its admin are gone.
- `add-manager-edit-item-bookings` is rewritten against `Loan` afterwards. Its changes to the quota are no longer needed.

## Risks / Trade-offs

- [The conversion loses or distorts data] → checked and rehearsed on a copy of production; counts and sums compared inside the migration; old rows kept until the second deployment; database backup before each.
- [Between the two deployments the old item bookings are stale copies] → the first deployment hides them from the user's bookings list; the remaining places (home statistics, custom email counts, old report type) show the same figures as today. The second deployment follows within days.
- [Between the two deployments the old configuration is still editable but no longer read] → the admin of the old time slots goes with the first deployment. Lendable resources stay listed in resource management until the cleanup; a change made there no longer reaches lending, a new one is converted by the cleanup.
- [The overlap constraint cannot be created because a flagged booking on a room overlaps another one] → the check finds none on production; the cleanup stops if one appears.
- [After a rollback of the first deployment, loans made in the meantime exist only in the new tables] → fix forward instead of rolling back; the conversion and the old data stay available to compare.
- [Duplicated code for lists, confirm and cancel] → accepted. Only what both sides really share stays shared: organizations, permissions, managers, the accounting client later.
- [A deployment forgets to mark eligible groups] → the conversion marks the groups named in today's code; without a marked group lending is closed, not open to everyone.
- [The home statistics show fewer bookings] → intended; mentioned in the release notes.

## Migration Plan

1. Run `production-check.sql` and the conversion on a fresh copy of production.
2. Backup. First deployment: `lending` with models, conversion, pages, redirects, navigation and dashboard. The old item pages are gone; the old tables are untouched.
3. Compare loans, lines and totals with the old data on production. Use lending for some days.
4. Backup. Second deployment: cleanup migrations and removal of the item code in `bookings`, `resources`, `providers`.
5. Rewrite `add-manager-edit-item-bookings`.

Rollback of step 2: redeploy the previous version; the new tables stay unused. Rollback of step 4: restore the backup.

## Production data

Checked on a copy of production of 2026-12-08:

- 137 booking groups (127 confirmed, 10 cancelled) with 334 item bookings, 29 lendable resources with 72 images, 4 time slots. Slugs and uuids of the groups are unique.
- Every item booking has the flag, a lendable resource and a group. No booking has the flag on a room, no series is on a lendable resource, and the bookings of a group never differ in timespan, organization or user.
- Every item has exactly one compensation, with a daily rate and without organization groups. The four compensations with a daily rate have no hourly rate and are used by items only, so the cleanup deletes them.
- No item booking has an invoice number, an invoice address, a free booking or an empty amount. The amounts sum to 2716.25 €.
- 266 amounts equal rate × quantity × days with both days counted. The other 68 were all created until March 2026 under earlier prices; they are kept as stored, without a daily rate on the line.
- One restriction covers all items and no room (a closure of two weeks). It has two exempt groups, which the item code ignores.
- Return slots end when the pickup slot of the same day starts (12:00 and 15:00). A period that ends at 12:00 and one that starts at 12:00 must not count as overlapping.
- The organization groups 1 and 4 exist. 3 of the 43 borrowing organizations are in neither; their loans were made by managers.
- 16 confirmed item bookings lie in periods where more is lent than the stock of today. The conversion copies loans without checking availability.
- 116 rows link managers to lendable resources. They go with the resources.
- 3 messages exist on item bookings, written by borrowers on 2 loans.

The conversion was run on a copy of this dump: 29 items with 72 images, 137 loans (127 confirmed, 10 cancelled), 334 lines of which 266 carry a daily rate, 4 time slots, 1 closure, groups 1 and 4 marked. Old and new amounts are 2716.25 € in total and 1817.25 € without cancelled lines. `production-compare.sql` found no item, image, loan or line that differs from its source, and a second run changed nothing.

First deployment on production on 2026-12-15. Checked on a dump of production of 2026-12-16: 29 items with 72 images, 140 loans (130 confirmed, 10 cancelled), 346 lines of which 278 carry a daily rate, 4 time slots, 1 closure, groups 1 and 4 marked. Old and new amounts are 2808.75 € in total and 1909.75 € without cancelled lines. `production-compare.sql` found no item, image, loan or line that differs from its source. Lending has been paused since the deployment, so no loan, line or item and no old item booking or booking group has been created or changed after the conversion.

The cleanup was run on that dump on 2026-12-16; its migrations took five seconds. It deleted the 346 item bookings with their 3 messages, the 140 booking groups, the 29 lendable resources with their 72 images, the 4 old time slots, the restriction that covered items only and the 4 compensations with a daily rate. Compared before and after by count and by a checksum over their fields: the 32902 bookings of rooms and parking lots, the 17 resources with their 15 images, the other 17 compensations and their links to rooms, the other 9 restrictions, the 638 messages on room bookings, the managers' links to rooms, the booking series, the email log and all lending tables are unchanged. The home page, the bookings, invoice and resource pages of the managers, the booking report, the custom email page and the lending pages open on the result.

## Messages on item bookings

Decided on 2026-12-16: the messages on item bookings are not carried over. The cleanup deletes them together with their item bookings.

Checked again on a dump of production of 2026-12-16: there are still exactly 3, of 641 booking messages in total, on 2 confirmed loans. All were written by the borrower and ask about pickup and return of a loan whose period has ended; none has a stored reply. Loans have no messages, and nothing else in lending holds one.

*Alternatives:* building the comments of the follow-up change first, only to carry over three questions that are settled, delays the cleanup for nothing a user would look up. A file kept next to the application would be a second place to care for; the database backup taken before the cleanup holds the messages anyway.

A message written on an item booking before the cleanup is deleted in the same way. Few are expected: after the first deployment the bookings list no longer shows item bookings, so their pages are only reached by an old link.

## Open Questions

None.
