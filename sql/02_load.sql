use sla_case_study;

set foreign_key_checks = 0;
truncate table dq_quarantine;
truncate table fact_tickets;
truncate table stg_tickets_raw;
truncate table dim_agent;
truncate table dim_queue;
set foreign_key_checks = 1;

load data local infile 'data/dim_queue.csv'
into table dim_queue
fields terminated by ',' optionally enclosed by '"'
lines terminated by '\n'
ignore 1 lines
(queue_id, queue_name, sla_first_response_hrs);

load data local infile 'data/dim_agent.csv'
into table dim_agent
fields terminated by ',' optionally enclosed by '"'
lines terminated by '\n'
ignore 1 lines
(agent_id, agent_name, team, shift);

load data local infile 'data/fact_tickets.csv'
into table fact_tickets
fields terminated by ',' optionally enclosed by '"'
lines terminated by '\n'
ignore 1 lines
(ticket_id, queue_id, agent_id, priority, status, created_at, @first_response_at, @resolved_at)
set first_response_at = nullif(@first_response_at, ''),
    resolved_at = nullif(@resolved_at, '');

load data local infile 'data/stg_tickets_raw.csv'
into table stg_tickets_raw
fields terminated by ',' optionally enclosed by '"'
lines terminated by '\n'
ignore 1 lines
(ticket_id, @queue_id, @agent_id, priority, status, @created_at, @first_response_at, @resolved_at)
set queue_id = nullif(@queue_id, ''),
    agent_id = nullif(@agent_id, ''),
    created_at = nullif(@created_at, ''),
    first_response_at = nullif(@first_response_at, ''),
    resolved_at = nullif(@resolved_at, '');

load data local infile 'data/dq_quarantine.csv'
into table dq_quarantine
fields terminated by ',' optionally enclosed by '"'
lines terminated by '\n'
ignore 1 lines
(issue_id, ticket_id, check_name, severity, quarantined_at);
