-- Queue-level first-response SLA attainment for responded tickets.
use sla_case_study;

select
    q.queue_name,
    round(100 * avg(t.first_response_at <= date_add(t.created_at, interval q.sla_first_response_hrs hour)), 1) as sla_attainment_pct
from fact_tickets t
join dim_queue q on q.queue_id = t.queue_id
where t.first_response_at is not null
group by q.queue_name
order by sla_attainment_pct;
