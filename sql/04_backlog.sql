-- All tickets still open or pending, whether or not first response has happened.
use sla_case_study;

select count(*) as open_backlog
from fact_tickets
where status in ('OPEN', 'PENDING');
