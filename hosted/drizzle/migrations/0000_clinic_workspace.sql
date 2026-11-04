create extension if not exists pgcrypto with schema extensions;

-- ---------- Profiles ----------
create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  display_name text not null default '' check (char_length(display_name) <= 80),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
grant select, update on public.profiles to authenticated;
grant all on public.profiles to service_role;
alter table public.profiles enable row level security;
create policy "Own profile read" on public.profiles for select to authenticated using (id = auth.uid());
create policy "Own profile update" on public.profiles for update to authenticated using (id = auth.uid()) with check (id = auth.uid());

create function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, display_name)
  values (new.id, left(coalesce(new.raw_user_meta_data->>'display_name', ''), 80))
  on conflict (id) do nothing;
  return new;
end $$;
create trigger on_auth_user_created after insert on auth.users
for each row execute function public.handle_new_user();

-- ---------- Clinics and memberships ----------
create table public.clinics (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(btrim(name)) between 2 and 120),
  state_code text check (state_code ~ '^[A-Z]{2}$'),
  created_by uuid not null,
  created_at timestamptz not null default now()
);
create table public.clinic_members (
  clinic_id uuid not null references public.clinics(id) on delete cascade,
  user_id uuid not null,
  role text not null default 'member' check (role in ('owner', 'member')),
  created_at timestamptz not null default now(),
  primary key (clinic_id, user_id)
);
create index clinic_members_user_idx on public.clinic_members(user_id);

create function public.is_clinic_member(_clinic uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.clinic_members where clinic_id = _clinic and user_id = auth.uid())
$$;

-- ---------- Imports ----------
create table public.imports (
  id uuid primary key default gen_random_uuid(),
  clinic_id uuid not null references public.clinics(id) on delete cascade,
  kind text not null check (kind in ('cases', 'quotes', 'invoice', 'underpayment', 'rebate')),
  filename text not null check (char_length(filename) between 1 and 200),
  source_sha256 text not null check (source_sha256 ~ '^[0-9a-f]{64}$'),
  byte_size integer not null check (byte_size between 1 and 1048576),
  status text not null check (status in ('staged', 'committed', 'rejected', 'discarded')),
  row_count integer not null default 0,
  errors jsonb not null default '[]'::jsonb,
  created_by uuid not null,
  created_at timestamptz not null default now(),
  decided_at timestamptz
);
create unique index imports_active_source_uq on public.imports(clinic_id, source_sha256) where status in ('staged', 'committed');
create index imports_clinic_idx on public.imports(clinic_id, created_at desc);

create table public.staged_rows (
  import_id uuid not null references public.imports(id) on delete cascade,
  clinic_id uuid not null references public.clinics(id) on delete cascade,
  row_no integer not null,
  payload jsonb not null,
  primary key (import_id, row_no)
);

-- ---------- Canonical financial records ----------
create table public.cases (
  clinic_id uuid not null references public.clinics(id) on delete cascade,
  case_id text not null check (case_id ~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$'),
  import_id uuid not null references public.imports(id),
  ndc text not null check (ndc ~ '^[0-9]{11}$'),
  hcpcs text not null check (hcpcs ~ '^[A-Z][0-9]{4}$'),
  package_units numeric(12,3) not null check (package_units > 0),
  units_per_administration numeric(12,3) not null check (units_per_administration > 0),
  payer_allowed_per_unit numeric(14,4) not null check (payer_allowed_per_unit >= 0 and payer_allowed_per_unit < 10000000),
  service_date date not null,
  created_at timestamptz not null default now(),
  primary key (clinic_id, case_id)
);
create table public.quotes (
  clinic_id uuid not null references public.clinics(id) on delete cascade,
  quote_id text not null check (quote_id ~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$'),
  case_id text not null,
  import_id uuid not null references public.imports(id),
  ndc text not null check (ndc ~ '^[0-9]{11}$'),
  supplier text not null check (char_length(supplier) between 2 and 80),
  package_units numeric(12,3) not null check (package_units > 0),
  package_price numeric(14,4) not null check (package_price >= 0 and package_price < 10000000),
  quote_date date not null,
  valid_until date not null check (valid_until >= quote_date),
  created_at timestamptz not null default now(),
  primary key (clinic_id, quote_id),
  foreign key (clinic_id, case_id) references public.cases(clinic_id, case_id)
);
create table public.financial_documents (
  id uuid primary key default gen_random_uuid(),
  clinic_id uuid not null references public.clinics(id) on delete cascade,
  import_id uuid not null references public.imports(id),
  kind text not null check (kind in ('invoice', 'underpayment', 'rebate')),
  doc_ref text not null check (doc_ref ~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$'),
  payload jsonb not null,
  created_at timestamptz not null default now(),
  unique (clinic_id, kind, doc_ref)
);

create table public.audit_events (
  id bigint generated always as identity primary key,
  clinic_id uuid references public.clinics(id) on delete cascade,
  actor uuid not null,
  action text not null,
  detail jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index audit_events_clinic_idx on public.audit_events(clinic_id, created_at desc);

-- ---------- Grants: read-only to signed-in users; all writes go through RPCs ----------
grant select on public.clinics, public.clinic_members, public.imports, public.staged_rows,
  public.cases, public.quotes, public.financial_documents, public.audit_events to authenticated;
grant all on public.clinics, public.clinic_members, public.imports, public.staged_rows,
  public.cases, public.quotes, public.financial_documents, public.audit_events to service_role;

alter table public.clinics enable row level security;
alter table public.clinic_members enable row level security;
alter table public.imports enable row level security;
alter table public.staged_rows enable row level security;
alter table public.cases enable row level security;
alter table public.quotes enable row level security;
alter table public.financial_documents enable row level security;
alter table public.audit_events enable row level security;

create policy "Members read clinic" on public.clinics for select to authenticated using (public.is_clinic_member(id));
create policy "Members read memberships" on public.clinic_members for select to authenticated using (public.is_clinic_member(clinic_id));
create policy "Members read imports" on public.imports for select to authenticated using (public.is_clinic_member(clinic_id));
create policy "Members read staged rows" on public.staged_rows for select to authenticated using (public.is_clinic_member(clinic_id));
create policy "Members read cases" on public.cases for select to authenticated using (public.is_clinic_member(clinic_id));
create policy "Members read quotes" on public.quotes for select to authenticated using (public.is_clinic_member(clinic_id));
create policy "Members read documents" on public.financial_documents for select to authenticated using (public.is_clinic_member(clinic_id));
create policy "Members read audit" on public.audit_events for select to authenticated using (public.is_clinic_member(clinic_id));

-- ---------- Validation helpers ----------
create function public.dt_kind_fields(_kind text) returns text[]
language sql immutable set search_path = public as $$
  select case _kind
    when 'cases' then array['case_id','ndc','hcpcs','package_units','units_per_administration','payer_allowed_per_unit','service_date']
    when 'quotes' then array['quote_id','case_id','ndc','supplier','package_units','package_price','quote_date','valid_until']
    when 'invoice' then array['invoice_id','supplier','invoice_date','lines']
    when 'invoice_line' then array['quote_id','ndc','quantity','unit_price']
    when 'underpayment' then array['remittance_id','case_id','payer','service_date','hcpcs','units','contract_allowed','paid_amount','contract_reference']
    when 'rebate' then array['rebate_id','program','ndc','period_start','period_end','qualifying_units','credited_amount','contract_reference']
  end
$$;

create function public.dt_field_error(_field text, _val text) returns text
language plpgsql stable set search_path = public as $$
declare re text;
begin
  if _val is null or _val = '' then return _field || ' is required'; end if;
  re := case
    when _field in ('case_id','quote_id','invoice_id','remittance_id','rebate_id') then '^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$'
    when _field = 'ndc' then '^[0-9]{11}$'
    when _field = 'hcpcs' then '^[A-Z][0-9]{4}$'
    when _field in ('package_units','units_per_administration','quantity','units','qualifying_units') then '^[0-9]{1,6}(\.[0-9]{1,3})?$'
    when _field in ('payer_allowed_per_unit','package_price','unit_price','contract_allowed','paid_amount','credited_amount') then '^[0-9]{1,7}(\.[0-9]{1,4})?$'
    when _field in ('service_date','quote_date','valid_until','invoice_date','period_start','period_end') then '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
    when _field in ('supplier','payer','program') then '^[A-Za-z0-9][A-Za-z0-9 .,&()''-]{1,79}$'
    when _field = 'contract_reference' then '^[A-Za-z0-9][A-Za-z0-9 ._#/-]{0,79}$'
    else null end;
  if re is null then return 'unknown field ' || _field; end if;
  if _val !~ re then return _field || ' has an invalid format'; end if;
  if _field in ('package_units','units_per_administration','quantity','units','qualifying_units') and _val::numeric <= 0 then
    return _field || ' must be greater than zero';
  end if;
  if _field in ('service_date','quote_date','valid_until','invoice_date','period_start','period_end') then
    begin
      perform _val::date;
    exception when others then
      return _field || ' is not a real date';
    end;
  end if;
  return null;
end $$;

create function public.dt_object_errors(_obj jsonb, _kind text, _label text) returns text[]
language plpgsql stable set search_path = public as $$
declare errs text[] := '{}'; allowed text[] := public.dt_kind_fields(_kind); k text; f text; e text;
begin
  if _obj is null or jsonb_typeof(_obj) <> 'object' then return array[_label || ': must be an object']; end if;
  for k in select jsonb_object_keys(_obj) loop
    if not (k = any(allowed)) then errs := errs || (_label || ': unknown field ' || k); end if;
  end loop;
  foreach f in array allowed loop
    if f = 'lines' then continue; end if;
    if not (_obj ? f) then
      errs := errs || (_label || ': missing ' || f);
    elsif jsonb_typeof(_obj->f) <> 'string' then
      errs := errs || (_label || ': ' || f || ' must be a decimal or text string');
    else
      e := public.dt_field_error(f, _obj->>f);
      if e is not null then errs := errs || (_label || ': ' || e); end if;
    end if;
  end loop;
  if cardinality(errs) = 0 then
    if _kind = 'quotes' and (_obj->>'valid_until')::date < (_obj->>'quote_date')::date then
      errs := errs || (_label || ': valid_until is before quote_date');
    elsif _kind = 'rebate' and (_obj->>'period_end')::date < (_obj->>'period_start')::date then
      errs := errs || (_label || ': period_end is before period_start');
    end if;
  end if;
  return errs;
end $$;

create function public.dt_audit(_clinic uuid, _action text, _detail jsonb) returns void
language sql security definer set search_path = public as $$
  insert into public.audit_events (clinic_id, actor, action, detail) values (_clinic, auth.uid(), _action, coalesce(_detail, '{}'::jsonb))
$$;

-- ---------- RPC: create clinic with caller as owner, atomically ----------
create function public.create_clinic(p_name text, p_state_code text default null) returns uuid
language plpgsql security definer set search_path = public as $$
declare uid uuid := auth.uid(); cid uuid;
begin
  if uid is null then raise exception 'Sign in required' using errcode = '42501'; end if;
  insert into public.clinics (name, state_code, created_by)
  values (btrim(p_name), nullif(upper(btrim(coalesce(p_state_code, ''))), ''), uid)
  returning id into cid;
  insert into public.clinic_members (clinic_id, user_id, role) values (cid, uid, 'owner');
  perform public.dt_audit(cid, 'clinic_created', jsonb_build_object('name', btrim(p_name)));
  return cid;
end $$;

-- ---------- RPC: validate and stage a source file ----------
create function public.stage_import(p_clinic uuid, p_kind text, p_filename text, p_content text) returns jsonb
language plpgsql security definer set search_path = public, extensions as $$
declare
  uid uuid := auth.uid(); h text; ex record; imp uuid;
  errs text[] := '{}'; rws jsonb[] := '{}';
  lns text[]; header text[]; cells text[]; obj jsonb; parsed jsonb; doc jsonb; f text; i int; j int;
begin
  if uid is null then raise exception 'Sign in required' using errcode = '42501'; end if;
  if p_clinic is null or not public.is_clinic_member(p_clinic) then
    raise exception 'You are not a member of this clinic' using errcode = '42501';
  end if;
  if p_kind is null or p_kind not in ('cases','quotes','invoice','underpayment','rebate') then raise exception 'Unknown source type'; end if;
  if p_filename is null or char_length(p_filename) not between 1 and 200 then raise exception 'Invalid file name'; end if;
  if p_content is null or octet_length(p_content) = 0 then raise exception 'File is empty'; end if;
  if octet_length(p_content) > 1048576 then raise exception 'File exceeds the 1 MiB limit'; end if;

  h := encode(digest(convert_to(p_content, 'UTF8'), 'sha256'), 'hex');
  select id, status into ex from public.imports
   where clinic_id = p_clinic and source_sha256 = h and status in ('staged','committed') limit 1;
  if found then
    perform public.dt_audit(p_clinic, 'import_duplicate_source', jsonb_build_object('import_id', ex.id, 'sha256', h));
    return jsonb_build_object('import_id', ex.id, 'status', ex.status, 'duplicate', true, 'errors', '[]'::jsonb);
  end if;

  if p_kind in ('cases','quotes') then
    if position('"' in p_content) > 0 then
      errs := errs || 'Quoted CSV fields are not accepted; use the canonical plain format'::text;
    else
      lns := regexp_split_to_array(regexp_replace(p_content, '(\r?\n)+$', ''), '\r?\n');
      header := string_to_array(regexp_replace(lns[1], '^\uFEFF', ''), ',');
      for j in 1..cardinality(header) loop
        header[j] := btrim(header[j]);
        if not (header[j] = any(public.dt_kind_fields(p_kind))) then errs := errs || ('Unknown column ' || header[j]); end if;
      end loop;
      if (select count(*) from unnest(header) x) <> (select count(distinct x) from unnest(header) x) then
        errs := errs || 'Duplicate column in header'::text;
      end if;
      foreach f in array public.dt_kind_fields(p_kind) loop
        if not (f = any(header)) then errs := errs || ('Missing column ' || f); end if;
      end loop;
      if cardinality(lns) < 2 then errs := errs || 'No data rows'::text; end if;
      if cardinality(lns) > 5001 then errs := errs || 'More than 5000 data rows'::text; end if;
      if cardinality(errs) = 0 then
        for i in 2..cardinality(lns) loop
          cells := string_to_array(lns[i], ',');
          if cardinality(cells) <> cardinality(header) then
            errs := errs || ('Row ' || (i - 1) || ': expected ' || cardinality(header) || ' values');
            continue;
          end if;
          obj := '{}'::jsonb;
          for j in 1..cardinality(header) loop
            obj := obj || jsonb_build_object(header[j], btrim(cells[j]));
          end loop;
          errs := errs || public.dt_object_errors(obj, p_kind, 'Row ' || (i - 1));
          rws := rws || obj;
        end loop;
      end if;
    end if;
  else
    begin
      parsed := p_content::jsonb;
    exception when others then
      errs := errs || 'File is not valid JSON'::text;
    end;
    if parsed is not null then
      if jsonb_typeof(parsed) <> 'array' then
        errs := errs || 'Top level must be an array of documents'::text;
      elsif jsonb_array_length(parsed) not between 1 and 500 then
        errs := errs || 'File must contain 1 to 500 documents'::text;
      else
        for i in 0..jsonb_array_length(parsed) - 1 loop
          doc := parsed->i;
          errs := errs || public.dt_object_errors(doc, p_kind, 'Document ' || (i + 1));
          if p_kind = 'invoice' and jsonb_typeof(doc) = 'object' then
            if coalesce(jsonb_typeof(doc->'lines'), '') <> 'array' then
              errs := errs || ('Document ' || (i + 1) || ': lines must be an array');
            elsif jsonb_array_length(doc->'lines') not between 1 and 200 then
              errs := errs || ('Document ' || (i + 1) || ': lines must hold 1 to 200 lines');
            else
              for j in 0..jsonb_array_length(doc->'lines') - 1 loop
                errs := errs || public.dt_object_errors(doc->'lines'->j, 'invoice_line', 'Document ' || (i + 1) || ' line ' || (j + 1));
              end loop;
            end if;
          end if;
          rws := rws || doc;
        end loop;
      end if;
    end if;
  end if;

  if cardinality(errs) > 0 then
    insert into public.imports (clinic_id, kind, filename, source_sha256, byte_size, status, row_count, errors, created_by, decided_at)
    values (p_clinic, p_kind, p_filename, h, octet_length(p_content), 'rejected', 0, to_jsonb(errs[1:50]), uid, now())
    returning id into imp;
    perform public.dt_audit(p_clinic, 'import_rejected_validation', jsonb_build_object('import_id', imp, 'sha256', h, 'error_count', cardinality(errs)));
    return jsonb_build_object('import_id', imp, 'status', 'rejected', 'duplicate', false, 'errors', to_jsonb(errs[1:50]));
  end if;

  insert into public.imports (clinic_id, kind, filename, source_sha256, byte_size, status, row_count, created_by)
  values (p_clinic, p_kind, p_filename, h, octet_length(p_content), 'staged', cardinality(rws), uid)
  returning id into imp;
  insert into public.staged_rows (import_id, clinic_id, row_no, payload)
  select imp, p_clinic, t.ord, t.r from unnest(rws) with ordinality as t(r, ord);
  perform public.dt_audit(p_clinic, 'import_staged', jsonb_build_object('import_id', imp, 'sha256', h, 'rows', cardinality(rws)));
  return jsonb_build_object('import_id', imp, 'status', 'staged', 'duplicate', false, 'errors', '[]'::jsonb);
end $$;

-- ---------- RPC: atomic commit of a staged import ----------
create function public.commit_import(p_import uuid) returns jsonb
language plpgsql security definer set search_path = public as $$
declare uid uuid := auth.uid(); imp public.imports%rowtype; bad text; n int; msg text;
begin
  if uid is null then raise exception 'Sign in required' using errcode = '42501'; end if;
  select * into imp from public.imports where id = p_import for update;
  if not found or not public.is_clinic_member(imp.clinic_id) then raise exception 'Import not found' using errcode = '42501'; end if;
  if imp.status <> 'staged' then raise exception 'Only staged imports can be committed (this one is %)', imp.status; end if;
  select count(*) into n from public.staged_rows where import_id = imp.id;

  begin
    if imp.kind = 'cases' then
      insert into public.cases (clinic_id, case_id, import_id, ndc, hcpcs, package_units, units_per_administration, payer_allowed_per_unit, service_date)
      select imp.clinic_id, p->>'case_id', imp.id, p->>'ndc', p->>'hcpcs', (p->>'package_units')::numeric,
             (p->>'units_per_administration')::numeric, (p->>'payer_allowed_per_unit')::numeric, (p->>'service_date')::date
      from (select payload p, row_no from public.staged_rows where import_id = imp.id) s order by row_no;
    elsif imp.kind = 'quotes' then
      select s.payload->>'quote_id' into bad from public.staged_rows s
        left join public.cases c on c.clinic_id = imp.clinic_id and c.case_id = s.payload->>'case_id'
       where s.import_id = imp.id and (c.case_id is null or c.ndc <> s.payload->>'ndc') limit 1;
      if bad is not null then raise exception 'Quote % does not match a saved case with the same 11-digit NDC in this clinic', bad; end if;
      insert into public.quotes (clinic_id, quote_id, case_id, import_id, ndc, supplier, package_units, package_price, quote_date, valid_until)
      select imp.clinic_id, p->>'quote_id', p->>'case_id', imp.id, p->>'ndc', p->>'supplier', (p->>'package_units')::numeric,
             (p->>'package_price')::numeric, (p->>'quote_date')::date, (p->>'valid_until')::date
      from (select payload p, row_no from public.staged_rows where import_id = imp.id) s order by row_no;
    else
      if imp.kind = 'underpayment' then
        select s.payload->>'remittance_id' into bad from public.staged_rows s
          left join public.cases c on c.clinic_id = imp.clinic_id and c.case_id = s.payload->>'case_id'
         where s.import_id = imp.id and c.case_id is null limit 1;
        if bad is not null then raise exception 'Remittance % refers to a case that is not saved in this clinic', bad; end if;
      elsif imp.kind = 'invoice' then
        select s.payload->>'invoice_id' into bad from public.staged_rows s
          cross join lateral jsonb_array_elements(s.payload->'lines') l
          left join public.quotes q on q.clinic_id = imp.clinic_id and q.quote_id = l->>'quote_id'
         where s.import_id = imp.id and (q.quote_id is null or q.ndc <> l->>'ndc') limit 1;
        if bad is not null then raise exception 'Invoice % has a line that does not match a saved quote with the same NDC in this clinic', bad; end if;
      end if;
      insert into public.financial_documents (clinic_id, import_id, kind, doc_ref, payload)
      select imp.clinic_id, imp.id, imp.kind,
             p->>(case imp.kind when 'invoice' then 'invoice_id' when 'underpayment' then 'remittance_id' else 'rebate_id' end), p
      from (select payload p, row_no from public.staged_rows where import_id = imp.id) s order by row_no;
    end if;
    update public.imports set status = 'committed', decided_at = now() where id = imp.id;
    perform public.dt_audit(imp.clinic_id, 'import_committed', jsonb_build_object('import_id', imp.id, 'rows', n));
    return jsonb_build_object('status', 'committed', 'rows', n);
  exception
    when unique_violation or foreign_key_violation or check_violation or raise_exception
      or invalid_text_representation or numeric_value_out_of_range or invalid_datetime_format then
      msg := case when sqlstate = '23505'
        then 'Duplicate record: an ID in this file already exists for this clinic or appears twice in the file. Nothing was saved.'
        else sqlerrm || ' Nothing was saved.' end;
      update public.imports set status = 'rejected', errors = jsonb_build_array(msg), decided_at = now() where id = imp.id;
      perform public.dt_audit(imp.clinic_id, 'import_commit_rolled_back', jsonb_build_object('import_id', imp.id, 'reason', msg));
      return jsonb_build_object('status', 'rejected', 'error', msg);
  end;
end $$;

create function public.discard_import(p_import uuid) returns void
language plpgsql security definer set search_path = public as $$
declare imp public.imports%rowtype;
begin
  if auth.uid() is null then raise exception 'Sign in required' using errcode = '42501'; end if;
  select * into imp from public.imports where id = p_import for update;
  if not found or not public.is_clinic_member(imp.clinic_id) then raise exception 'Import not found' using errcode = '42501'; end if;
  if imp.status <> 'staged' then raise exception 'Only staged imports can be discarded'; end if;
  update public.imports set status = 'discarded', decided_at = now() where id = imp.id;
  perform public.dt_audit(imp.clinic_id, 'import_discarded', jsonb_build_object('import_id', imp.id));
end $$;

-- ---------- Storage: original source files, clinic-scoped ----------
create function public.can_upload_source(_name text) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.imports i
    where split_part(_name, '/', 1) ~ '^[0-9a-f-]{36}$'
      and split_part(_name, '/', 2) ~ '^[0-9a-f-]{36}$'
      and i.clinic_id = split_part(_name, '/', 1)::uuid
      and i.id = split_part(_name, '/', 2)::uuid
      and i.status = 'staged' and i.created_by = auth.uid()
      and public.is_clinic_member(i.clinic_id)
  )
$$;
create function public.can_read_source(_name text) returns boolean
language sql stable security definer set search_path = public as $$
  select split_part(_name, '/', 1) ~ '^[0-9a-f-]{36}$' and public.is_clinic_member(split_part(_name, '/', 1)::uuid)
$$;
create policy "Members upload staged source" on storage.objects for insert to authenticated
  with check (bucket_id = 'sources' and public.can_upload_source(name));
create policy "Members read clinic sources" on storage.objects for select to authenticated
  using (bucket_id = 'sources' and public.can_read_source(name));

-- ---------- Function privileges ----------
revoke execute on function public.create_clinic(text, text), public.stage_import(uuid, text, text, text),
  public.commit_import(uuid), public.discard_import(uuid), public.dt_audit(uuid, text, jsonb),
  public.is_clinic_member(uuid), public.can_upload_source(text), public.can_read_source(text),
  public.handle_new_user() from public, anon;
grant execute on function public.create_clinic(text, text), public.stage_import(uuid, text, text, text),
  public.commit_import(uuid), public.discard_import(uuid), public.is_clinic_member(uuid),
  public.can_upload_source(text), public.can_read_source(text) to authenticated;

