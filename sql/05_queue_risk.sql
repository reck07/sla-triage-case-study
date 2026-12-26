-- Unresponded open tickets ranked against a fixed snapshot (not now()).
-- Breached tickets are counted separately and excluded from the next-breach pick.
use sla_case_study;

with params as (
    select cast('2026-03-18 09:42:00' as datetime) as as_of
),
unresponded as (
    select
        t.ticket_id,
        q.queue_name,
        t.created_at,
        timestampdiff(minute, t.created_at, p.as_of) / 60 as age_hrs,
        timestampdiff(
            minute,
            p.as_of,
            date_add(t.created_at, interval q.sla_first_response_hrs hour)
        ) / 60 as hrs_left
    from fact_tickets t
    join dim_queue q on q.queue_id = t.queue_id
    cross join params p
    where t.status in ('OPEN', 'PENDING')
      and t.first_response_at is null
),
ranked as (
    select
        u.*,
        row_number() over (
            partition by queue_name, case when hrs_left >= 0 then 1 else 0 end
            order by hrs_left
        ) as rn
    from unresponded u
)
select
    queue_name,
    count(*) as unresponded,
    sum(hrs_left < 0) as breached,
    sum(hrs_left >= 0 and hrs_left < 4) as at_risk_4h,
    round(avg(age_hrs), 1) as avg_age_hrs,
    max(case when hrs_left >= 0 and rn = 1 then ticket_id end) as next_ticket,
    round(max(case when hrs_left >= 0 and rn = 1 then hrs_left end), 1) as next_breach_hrs
from ranked
group by queue_name
order by at_risk_4h desc, next_breach_hrs;
