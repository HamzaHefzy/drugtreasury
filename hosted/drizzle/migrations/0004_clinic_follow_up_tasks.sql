-- Human follow-through only. A closed task never verifies financial recovery.
create table public.follow_up_tasks (
  id uuid primary key default gen_random_uuid(),
  clinic_id uuid not null references public.clinics(id),
  review_id uuid not null references public.financial_reviews(id),
  finding_key text not null check(char_length(finding_key) between 1 and 200 and finding_key !~ '[[:cntrl:]]'),
  title text not null check(char_length(btrim(title)) between 1 and 200),
  description text not null check(char_length(description)<=4000),
  source_reference text not null check(char_length(btrim(source_reference)) between 1 and 1000),
  status text not null default 'open' check(status in ('open','in_progress','resolved','dismissed')),
  assigned_to uuid,
  revision integer not null default 1 check(revision>0),
  closure_verified boolean not null default false check(closure_verified=false),
  created_by uuid not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(clinic_id,finding_key),
  unique(clinic_id,id)
);
create table public.follow_up_task_events (
  id uuid primary key default gen_random_uuid(),
  task_id uuid not null,
  clinic_id uuid not null,
  actor uuid not null,
  revision integer not null check(revision>0),
  event_type text not null check(event_type in ('created','updated')),
  previous_status text check(previous_status in ('open','in_progress','resolved','dismissed')),
  status text not null check(status in ('open','in_progress','resolved','dismissed')),
  assigned_to uuid,
  note text not null check(char_length(note)<=4000),
  evidence_reference text not null check(char_length(evidence_reference)<=1000),
  created_at timestamptz not null default now(),
  foreign key(clinic_id,task_id) references public.follow_up_tasks(clinic_id,id),
  unique(task_id,revision),
  check(status not in ('resolved','dismissed') or (char_length(btrim(note))>0 and char_length(btrim(evidence_reference))>0))
);
create index follow_up_tasks_queue on public.follow_up_tasks(clinic_id,status,updated_at desc);
create index follow_up_tasks_review on public.follow_up_tasks(clinic_id,review_id);
alter table public.follow_up_tasks enable row level security;
alter table public.follow_up_task_events enable row level security;
revoke all on public.follow_up_tasks,public.follow_up_task_events from public,anon,authenticated,service_role;
grant select on public.follow_up_tasks,public.follow_up_task_events to authenticated;
create policy "Members read follow up tasks" on public.follow_up_tasks for select to authenticated using(public.is_clinic_member(clinic_id));
create policy "Members read follow up history" on public.follow_up_task_events for select to authenticated using(public.is_clinic_member(clinic_id));

create function public.create_follow_up_task(p_clinic uuid,p_review uuid,p_finding_key text,p_title text,p_description text,p_source_reference text,p_assigned_to uuid default null) returns jsonb
language plpgsql security definer set search_path=pg_catalog,public as $$
declare task public.follow_up_tasks%rowtype;
begin
  if auth.uid() is null or not public.is_clinic_member(p_clinic) then raise exception 'Clinic access denied' using errcode='42501'; end if;
  if not exists(select 1 from public.financial_reviews where id=p_review and clinic_id=p_clinic) then raise exception 'Review not found in this clinic' using errcode='42501'; end if;
  -- Serialize same key creation, including concurrent retries and conflicting review links.
  if p_finding_key is null or char_length(btrim(p_finding_key)) not between 1 and 200 or p_finding_key ~ '[[:cntrl:]]' then raise exception 'Invalid finding key'; end if;
  perform pg_advisory_xact_lock(hashtextextended(p_clinic::text||':'||btrim(p_finding_key),78104));
  select * into task from public.follow_up_tasks where clinic_id=p_clinic and finding_key=btrim(p_finding_key);
  if found then
    if task.review_id<>p_review then raise exception 'Finding key already belongs to another review; choose a new key'; end if;
    return jsonb_build_object('task_id',task.id,'revision',task.revision,'duplicate',true);
  end if;
  if p_assigned_to is not null and not exists(select 1 from public.clinic_members where clinic_id=p_clinic and user_id=p_assigned_to) then raise exception 'Assignee must be a current clinic member' using errcode='42501'; end if;
  if p_title is null or char_length(btrim(p_title)) not between 1 and 200 or p_title ~ '[[:cntrl:]]'
    or p_description is null or char_length(p_description)>4000
    or p_source_reference is null or char_length(btrim(p_source_reference)) not between 1 and 1000 or p_source_reference ~ '[[:cntrl:]]' then raise exception 'Invalid task title, description or source reference'; end if;
  insert into public.follow_up_tasks(clinic_id,review_id,finding_key,title,description,source_reference,assigned_to,created_by)
    values(p_clinic,p_review,btrim(p_finding_key),btrim(p_title),p_description,btrim(p_source_reference),p_assigned_to,auth.uid()) returning * into task;
  insert into public.follow_up_task_events(task_id,clinic_id,actor,revision,event_type,status,assigned_to,note,evidence_reference)
    values(task.id,task.clinic_id,auth.uid(),task.revision,'created','open',task.assigned_to,'','');
  perform public.dt_audit(p_clinic,'follow_up_task_created',jsonb_build_object('task_id',task.id,'review_id',p_review));
  return jsonb_build_object('task_id',task.id,'revision',task.revision,'duplicate',false);
end $$;

create function public.update_follow_up_task(p_task uuid,p_expected_revision integer,p_status text,p_assigned_to uuid,p_note text,p_evidence_reference text) returns jsonb
language plpgsql security definer set search_path=pg_catalog,public as $$
declare task public.follow_up_tasks%rowtype;
begin
  if auth.uid() is null then raise exception 'Sign in required' using errcode='42501'; end if;
  select * into task from public.follow_up_tasks where id=p_task for update;
  if not found or not public.is_clinic_member(task.clinic_id) then raise exception 'Task not found' using errcode='42501'; end if;
  if p_expected_revision is null or p_expected_revision<>task.revision then raise exception 'Task changed; reload before updating' using errcode='40001'; end if;
  if p_status is null or p_status not in ('open','in_progress','resolved','dismissed') then raise exception 'Invalid task status'; end if;
  if p_note is null or char_length(p_note)>4000 or p_evidence_reference is null or char_length(p_evidence_reference)>1000 or p_evidence_reference ~ '[[:cntrl:]]' then raise exception 'Invalid note or evidence reference'; end if;
  if p_status in ('resolved','dismissed') and (btrim(p_note)='' or btrim(p_evidence_reference)='') then raise exception 'Closure requires a note and evidence reference; closure remains unverified'; end if;
  if p_assigned_to is not null and not exists(select 1 from public.clinic_members where clinic_id=task.clinic_id and user_id=p_assigned_to) then raise exception 'Assignee must be a current clinic member' using errcode='42501'; end if;
  update public.follow_up_tasks set status=p_status,assigned_to=p_assigned_to,revision=revision+1,updated_at=now() where id=task.id;
  insert into public.follow_up_task_events(task_id,clinic_id,actor,revision,event_type,previous_status,status,assigned_to,note,evidence_reference)
    values(task.id,task.clinic_id,auth.uid(),task.revision+1,'updated',task.status,p_status,p_assigned_to,p_note,btrim(p_evidence_reference));
  perform public.dt_audit(task.clinic_id,'follow_up_task_updated',jsonb_build_object('task_id',task.id,'revision',task.revision+1,'status',p_status,'closure_verified',false));
  return jsonb_build_object('task_id',task.id,'revision',task.revision+1,'status',p_status,'closure_verified',false);
end $$;

create function public.list_clinic_task_members(p_clinic uuid) returns table(user_id uuid,display_label text,role text)
language plpgsql stable security definer set search_path=pg_catalog,public as $$
begin
  if auth.uid() is null or not public.is_clinic_member(p_clinic) then raise exception 'Clinic access denied' using errcode='42501'; end if;
  return query select m.user_id,coalesce(nullif(btrim(p.display_name),''),'Clinic member'),m.role
    from public.clinic_members m left join public.profiles p on p.id=m.user_id where m.clinic_id=p_clinic order by m.created_at,m.user_id;
end $$;
revoke all on function public.create_follow_up_task(uuid,uuid,text,text,text,text,uuid),public.update_follow_up_task(uuid,integer,text,uuid,text,text),public.list_clinic_task_members(uuid) from public,anon,authenticated,service_role;
grant execute on function public.create_follow_up_task(uuid,uuid,text,text,text,text,uuid),public.update_follow_up_task(uuid,integer,text,uuid,text,text),public.list_clinic_task_members(uuid) to authenticated;
