-- Read-only comparison of the converted lending data with the old data.
-- Run after the first deployment (and on a migrated copy of production before it):
--   docker exec -i re_sharing_postgres psql -U postgres -d <database> -P pager=off -q < production-compare.sql
-- Every "expect 0" must be 0 and every pair of numbers must be equal.

\echo === counts: old and new must be equal
select (select count(*) from resources_resource where type = 'lendable_item') as lendable_resources,
       (select count(*) from lending_item) as items,
       (select count(*) from resources_resourceimage i join resources_resource r on r.id = i.resource_id
         where r.type = 'lendable_item') as resource_images,
       (select count(*) from lending_itemimage) as item_images;
select (select count(*) from bookings_bookinggroup g
         where exists (select 1 from bookings_booking b where b.booking_group_id = g.id)) as booking_groups,
       (select count(*) from lending_loan) as loans,
       (select count(*) from bookings_booking b join resources_resource r on r.id = b.resource_id
         where b.is_item_booking or r.type = 'lendable_item') as item_bookings,
       (select count(*) from lending_loanline) as lines;
select (select count(*) from providers_lendingtimeslot) as old_slots,
       (select count(*) from lending_lendingtimeslot) as slots,
       (select count(distinct x.resourcerestriction_id) from resources_resourcerestriction_resources x
         join resources_resource r on r.id = x.resource_id where r.type = 'lendable_item') as item_restrictions,
       (select count(*) from lending_lendingclosure) as closures;

\echo === amounts: old and new must be equal
select (select sum(coalesce(b.total_amount, 0)) from bookings_booking b where b.is_item_booking) as booked,
       (select sum(total_amount) from lending_loanline) as lent,
       (select sum(coalesce(b.total_amount, 0)) from bookings_booking b
         where b.is_item_booking and b.status not in (3, 4)) as booked_not_cancelled,
       (select sum(total_amount) from lending_loanline where cancelled_at is null) as lent_active;

\echo === items differing from their resource: expect 0
select count(*) from resources_resource r left join lending_item i on i.uuid = r.uuid
where r.type = 'lendable_item'
  and (i.id is null or i.name <> r.name or i.slug <> r.slug or i.description <> coalesce(r.description, '')
       or i.quantity <> coalesce(r.quantity_available, 0) or i.managers_only <> r.is_private);

\echo === items whose price is not the daily rate of a compensation of their resource: expect 0
select count(*) from resources_resource r join lending_item i on i.uuid = r.uuid
where r.type = 'lendable_item'
  and not exists (select 1 from resources_compensation_resource cr
                  join resources_compensation c on c.id = cr.compensation_id
                  where cr.resource_id = r.id and c.daily_rate is not distinct from i.daily_rate)
  and (i.daily_rate is not null
       or exists (select 1 from resources_compensation_resource cr
                  join resources_compensation c on c.id = cr.compensation_id
                  where cr.resource_id = r.id and c.daily_rate is not null));

\echo === item images differing from the resource images: expect 0
select count(*) from resources_resourceimage ri join resources_resource r on r.id = ri.resource_id
where r.type = 'lendable_item'
  and not exists (select 1 from lending_itemimage ii join lending_item i on i.id = ii.item_id
                  where i.uuid = r.uuid and ii.image = ri.image and ii.description = ri.description);

\echo === loans differing from their booking group (slug, organization, user, status, period, times, total): expect 0
select count(*) from (
  select g.id, g.uuid, g.slug, g.organization_id, g.user_id, g.status, g.created, g.updated,
         min(lower(b.timespan)) as pickup_from, max(upper(b.timespan)) as return_until,
         sum(coalesce(b.total_amount, 0)) as total
  from bookings_bookinggroup g join bookings_booking b on b.booking_group_id = g.id
  group by g.id) g
left join (
  select l.*, (select coalesce(sum(total_amount), 0) from lending_loanline x where x.loan_id = l.id) as total
  from lending_loan l) l on l.uuid = g.uuid
where l.id is null or l.slug <> g.slug or l.organization_id <> g.organization_id or l.user_id <> g.user_id
   or l.status <> g.status or l.pickup_from <> g.pickup_from or l.return_until <> g.return_until
   or l.created <> g.created or l.updated <> g.updated or l.total <> g.total;

\echo === lines differing from their booking (loan, item, quantity, amount, cancelled, times): expect 0
select count(*) from bookings_booking b
join resources_resource r on r.id = b.resource_id
left join bookings_bookinggroup g on g.id = b.booking_group_id
left join lending_loanline ll on ll.uuid = b.uuid
left join lending_loan l on l.id = ll.loan_id
left join lending_item i on i.id = ll.item_id
where (b.is_item_booking or r.type = 'lendable_item')
  and (ll.id is null or l.uuid <> coalesce(g.uuid, b.uuid) or i.uuid <> r.uuid
       or ll.quantity <> b.quantity or ll.total_amount <> coalesce(b.total_amount, 0)
       or (ll.cancelled_at is not null) <> (b.status in (3, 4))
       or ll.created <> b.created or ll.updated <> b.updated);

\echo === lines with and without the daily rate as booked
select count(*) filter (where daily_rate is not null) as with_daily_rate,
       count(*) filter (where daily_rate is null) as without_daily_rate,
       count(*) filter (where daily_rate is not null
                        and total_amount <> daily_rate * quantity
                            * ((l.return_until at time zone 'Europe/Berlin')::date
                               - (l.pickup_from at time zone 'Europe/Berlin')::date + 1)) as rate_not_explaining_amount
from lending_loanline ll join lending_loan l on l.id = ll.loan_id;

\echo === loans per status, old and new
select g.status, count(*) as booking_groups,
       (select count(*) from lending_loan l where l.status = g.status) as loans
from bookings_bookinggroup g group by g.status order by g.status;

\echo === time slots and closures
select slot_type, weekday, start_time, end_time, is_active from lending_lendingtimeslot order by 1, 2;
select id, start_date, end_date, days_of_week, is_active, length(message) as message_characters
from lending_lendingclosure order by id;

\echo === organization groups that may borrow, with their organizations
select g.id, g.can_borrow_equipment,
       (select count(*) from organizations_organization_organization_groups og
         where og.organizationgroup_id = g.id) as organizations
from organizations_organizationgroup g where g.can_borrow_equipment order by g.id;

\echo === availability: periods in which more is lent than in stock (was the case before, for information)
select count(*) as lines_in_overbooked_periods from lending_loanline ll
join lending_loan l on l.id = ll.loan_id and l.status = 2
join lending_item i on i.id = ll.item_id
where ll.cancelled_at is null
  and (select sum(x.quantity) from lending_loanline x join lending_loan y on y.id = x.loan_id
       where x.item_id = ll.item_id and x.cancelled_at is null and y.status = 2
         and y.pickup_from < l.return_until and y.return_until > l.pickup_from) > i.quantity;
