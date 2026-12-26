create database if not exists sla_case_study;
use sla_case_study;

drop table if exists dq_quarantine;
drop table if exists fact_tickets;
drop table if exists stg_tickets_raw;
drop table if exists dim_agent;
drop table if exists dim_queue;

create table dim_queue (
    queue_id int primary key,
    queue_name varchar(40) not null,
    sla_first_response_hrs int not null
);

create table dim_agent (
    agent_id int primary key,
    agent_name varchar(60) not null,
    team varchar(40) not null,
    shift varchar(20) not null
);

create table stg_tickets_raw (
    ticket_id varchar(12) null,
    queue_id int null,
    agent_id int null,
    priority varchar(20) null,
    status varchar(20) null,
    created_at datetime null,
    first_response_at datetime null,
    resolved_at datetime null
);

create table fact_tickets (
    ticket_id varchar(12) primary key,
    queue_id int not null,
    agent_id int null,
    priority varchar(10) not null,
    status varchar(10) not null,
    created_at datetime not null,
    first_response_at datetime null,
    resolved_at datetime null,
    key idx_tickets_queue (queue_id),
    key idx_tickets_status (status),
    key idx_tickets_created (created_at),
    key idx_tickets_resolved (resolved_at),
    constraint fk_tickets_queue foreign key (queue_id) references dim_queue (queue_id),
    constraint fk_tickets_agent foreign key (agent_id) references dim_agent (agent_id)
);

create table dq_quarantine (
    issue_id int primary key,
    ticket_id varchar(12) not null,
    check_name varchar(50) not null,
    severity varchar(10) not null,
    quarantined_at datetime not null
);
