-- Daily created vs resolved counts for the 14 full days before the snapshot.
use sla_case_study;

with days as (
    select date('2026-03-04') + interval n day as day
    from (
        select 0 as n union all select 1 union all select 2 union all select 3
        union all select 4 union all select 5 union all select 6 union all select 7
        union all select 8 union all select 9 union all select 10 union all select 11
        union all select 12 union all select 13
    ) nums
),
created as (
    select date(created_at) as day, count(*) as created
    from fact_tickets
    where created_at >= '2026-03-04' and created_at < '2026-03-18'
    group by date(created_at)
),
resolved as (
    select date(resolved_at) as day, count(*) as resolved
    from fact_tickets
    where resolved_at >= '2026-03-04' and resolved_at < '2026-03-18'
    group by date(resolved_at)
)
select
    days.day,
    coalesce(c.created, 0) as created,
    coalesce(r.resolved, 0) as resolved
from days
left join created c on c.day = days.day
left join resolved r on r.day = days.day
order by days.day;
