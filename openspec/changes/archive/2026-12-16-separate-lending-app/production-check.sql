-- Read-only checks of the lending data before the conversion.
-- Run on a restored copy of production:
--   docker exec -i re_sharing_postgres psql -U postgres -d <copy> -P pager=off -q < production-check.sql

\echo === counts
select (select count(*) from bookings_bookinggroup) as groups,
       (select count(*) from bookings_booking b join resources_resource r on r.id = b.resource_id
         where b.is_item_booking or r.type = 'lendable_item') as item_bookings,
       (select count(*) from resources_resource where type = 'lendable_item') as lendable_resources,
       (select count(*) from resources_resourceimage i join resources_resource r on r.id = i.resource_id
         where r.type = 'lendable_item') as images,
       (select count(*) from providers_lendingtimeslot) as slots;

\echo === flag, resource type and group: expect one row (t, lendable_item, t)
select b.is_item_booking as flag, r.type, (b.booking_group_id is not null) as has_group, count(*)
from bookings_booking b join resources_resource r on r.id = b.resource_id
where b.is_item_booking or r.type = 'lendable_item' or b.booking_group_id is not null
group by 1, 2, 3 order by 1, 2, 3;

\echo === status of group and booking
select g.status as group_status, b.status as booking_status, count(*)
from bookings_booking b join bookings_bookinggroup g on g.id = b.booking_group_id
group by 1, 2 order by 1, 2;

\echo === groups: without bookings, duplicate slug or uuid, bookings differing in timespan, organization or user: expect 0
select (select count(*) from bookings_bookinggroup g
         where not exists (select 1 from bookings_booking b where b.booking_group_id = g.id)) as without_bookings,
       (select count(*) - count(distinct slug) from bookings_bookinggroup) as duplicate_slugs,
       (select count(*) - count(distinct uuid) from bookings_bookinggroup) as duplicate_uuids,
       count(*) filter (where n_timespans > 1) as differing_timespan,
       count(*) filter (where organization_differs) as differing_organization,
       count(*) filter (where user_differs) as differing_user
from (select g.id, count(distinct b.timespan) as n_timespans,
             bool_or(b.organization_id <> g.organization_id) as organization_differs,
             bool_or(b.user_id <> g.user_id) as user_differs
      from bookings_bookinggroup g join bookings_booking b on b.booking_group_id = g.id group by g.id) s;

\echo === item bookings: expect 0 except messages (decision needed) and sum_amount (compare after the conversion)
select count(*) filter (where exists (select 1 from bookings_bookingmessage m where m.booking_id = b.id)) as with_messages,
       count(*) filter (where b.invoice_number <> '') as with_invoice_number,
       count(*) filter (where b.invoice_address::text not in ('{}', '""', 'null')) as with_invoice_address,
       count(*) filter (where b.uses_free_booking) as uses_free_booking,
       count(*) filter (where b.booking_series_id is not null) as in_series,
       count(*) filter (where b.total_amount is null) as empty_amount,
       sum(b.total_amount) as sum_amount
from bookings_booking b join resources_resource r on r.id = b.resource_id
where b.is_item_booking or r.type = 'lendable_item';

\echo === series on lendable resources: expect 0
select count(*) from bookings_bookingseries s join resources_resource r on r.id = s.resource_id
where r.type = 'lendable_item';

\echo === daily rates per lendable resource: expect only rows with distinct_daily_rates = 1
select n_daily as distinct_daily_rates, n_compensations as linked_compensations, count(*) as items
from (select r.id, count(distinct c.daily_rate) filter (where c.daily_rate is not null) as n_daily,
             count(c.id) as n_compensations
      from resources_resource r
      left join resources_compensation_resource cr on cr.resource_id = r.id
      left join resources_compensation c on c.id = cr.compensation_id
      where r.type = 'lendable_item' group by r.id) s
group by 1, 2 order by 1, 2;

\echo === compensations with a daily rate: deleted by the cleanup when hourly_rate is empty and room_* and series are 0
select c.id, c.daily_rate, c.hourly_rate,
       (select count(*) from resources_compensation_organization_groups og where og.compensation_id = c.id) as org_groups,
       (select count(*) from resources_compensation_resource cr join resources_resource r on r.id = cr.resource_id
         where cr.compensation_id = c.id and r.type <> 'lendable_item') as room_resources,
       (select count(*) from bookings_booking b where b.compensation_id = c.id and not b.is_item_booking) as room_bookings,
       (select count(*) from bookings_bookingseries s
         where s.compensation_id = c.id or s.fallback_compensation_id = c.id) as series
from resources_compensation c where c.daily_rate is not null order by c.id;

\echo === amounts: rate x quantity x days (both days counted) or not, by month of creation
select to_char(b.created, 'YYYY-MM') as created,
       count(*) filter (where b.total_amount = c.daily_rate * b.quantity * ((b.end_date - b.start_date) + 1)) as explained,
       count(*) filter (where b.total_amount is distinct from c.daily_rate * b.quantity * ((b.end_date - b.start_date) + 1)) as not_explained
from bookings_booking b join resources_compensation c on c.id = b.compensation_id
where b.is_item_booking group by 1 order by 1;

\echo === lendable resources: empty stock, private, distinct locations
select count(*) filter (where quantity_available is null) as empty_stock,
       count(*) filter (where is_private) as private,
       count(distinct location_id) as locations
from resources_resource where type = 'lendable_item';

\echo === restrictions on lendable resources
select rr.id, rr.is_active, rr.start_date, rr.end_date, rr.days_of_week,
       count(*) filter (where r.type = 'lendable_item') as lendable_resources,
       count(*) filter (where r.type <> 'lendable_item') as room_resources,
       (select count(*) from resources_resourcerestriction_exempt_organization_groups e
         where e.resourcerestriction_id = rr.id) as exempt_groups
from resources_resourcerestriction rr
join resources_resourcerestriction_resources x on x.resourcerestriction_id = rr.id
join resources_resource r on r.id = x.resource_id
group by rr.id having count(*) filter (where r.type = 'lendable_item') > 0 order by rr.id;

\echo === time slots
select slot_type, weekday, start_time, end_time, is_active from providers_lendingtimeslot order by 1, 2;

\echo === organization groups named in the code, and borrowing organizations outside of them
select g.id,
       (select count(*) from organizations_organization_organization_groups og
         where og.organizationgroup_id = g.id) as organizations
from organizations_organizationgroup g where g.id in (1, 4) order by 1;
select count(distinct g.organization_id) as borrowing_organizations,
       count(distinct g.organization_id) filter (where not exists (
           select 1 from organizations_organization_organization_groups og
           where og.organization_id = g.organization_id and og.organizationgroup_id in (1, 4))) as outside_the_groups
from bookings_bookinggroup g;

\echo === messages on item bookings (decision needed)
select m.id, b.booking_group_id, m.created::date as created, length(m.text) as characters
from bookings_bookingmessage m join bookings_booking b on b.id = m.booking_id
where b.is_item_booking order by m.id;
