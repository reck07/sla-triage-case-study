-- Data-quality gates checked before the extract is loaded into fact_tickets.
use sla_case_study;

select 'duplicate_rows' as check_name, count(*) - count(distinct ticket_id) as n
from stg_tickets_raw
where ticket_id in (
    select ticket_id from stg_tickets_raw
    where ticket_id is not null
    group by ticket_id having count(*) > 1
)
union all
select 'null_or_unknown_dimensions', count(*)
from stg_tickets_raw
where queue_id is null
   or queue_id not in (select queue_id from dim_queue)
   or agent_id is null
   or agent_id not in (select agent_id from dim_agent)
   or priority not in ('Low', 'Medium', 'High', 'Urgent')
   or status not in ('OPEN', 'PENDING', 'RESOLVED', 'CLOSED')
union all
select 'impossible_timestamps', count(*)
from stg_tickets_raw
where created_at is null
   or first_response_at < created_at
   or resolved_at < first_response_at
   or resolved_at < created_at
union all
select 'raw_rows', count(*) from stg_tickets_raw
union all
select 'clean_rows', count(*) from fact_tickets
union all
select 'quarantined_rows', count(*) from dq_quarantine;
