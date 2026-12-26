-- First-response SLA attainment across tickets that have received a response.
use sla_case_study;

select
    count(*) as responded_tickets,
    round(100 * avg(first_response_at <= date_add(t.created_at, interval q.sla_first_response_hrs hour)), 1) as sla_attainment_pct,
    round(avg(timestampdiff(minute, t.created_at, t.first_response_at)) / 60, 1) as avg_first_response_hrs
from fact_tickets t
join dim_queue q on q.queue_id = t.queue_id
where t.first_response_at is not null;
