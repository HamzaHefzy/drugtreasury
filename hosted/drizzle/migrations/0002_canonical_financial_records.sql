-- Forward-only canonical intake. Legacy tables and RPCs remain unchanged.
create table public.financial_imports (
  id uuid primary key default gen_random_uuid(),
  clinic_id uuid not null references public.clinics(id),
  kind text not null check (kind in ('cases','quotes','outcomes','invoice','underpayments','rebates')),
  filename text not null check (char_length(filename) between 1 and 200),
  source_sha256 text not null check (source_sha256 ~ '^[0-9a-f]{64}$'),
  normalized_sha256 text check (normalized_sha256 ~ '^[0-9a-f]{64}$'),
  source_text text not null check (octet_length(source_text) between 1 and 1048576),
  normalized_payload jsonb,
  status text not null check (status in ('staged','committed','rejected')),
  row_count integer not null check (row_count between 0 and 5000),
  diagnostics jsonb not null default '[]',
  created_by uuid not null,
  created_at timestamptz not null default now(),
  decided_at timestamptz,
  unique (clinic_id,kind,source_sha256),
  unique (clinic_id,kind,normalized_sha256)
);
create table public.financial_records (
  clinic_id uuid not null references public.clinics(id),
  kind text not null check (kind in ('cases','quotes','outcomes','invoice','underpayments','rebates')),
  record_key text not null,
  payload jsonb not null,
  import_id uuid not null references public.financial_imports(id),
  created_at timestamptz not null default now(),
  primary key (clinic_id,kind,record_key)
);
create table public.financial_reviews (
  id uuid primary key default gen_random_uuid(),
  clinic_id uuid not null references public.clinics(id),
  snapshot jsonb not null check (jsonb_typeof(snapshot)='object' and octet_length(snapshot::text)<=1048576),
  engine_version text not null check (char_length(engine_version) between 1 and 120),
  engine_manifest_sha256 text not null check (engine_manifest_sha256 ~ '^[0-9a-f]{64}$'),
  input_sha256 text not null check (input_sha256 ~ '^[0-9a-f]{64}$'),
  source_import_ids uuid[] not null check (cardinality(source_import_ids) between 1 and 5000),
  externally_verified boolean not null default false check (externally_verified=false),
  created_by uuid not null,
  created_at timestamptz not null default now()
);
create index financial_imports_clinic_created on public.financial_imports(clinic_id,created_at desc);
create index financial_records_import on public.financial_records(import_id);
create index financial_reviews_clinic_created on public.financial_reviews(clinic_id,created_at desc);
alter table public.financial_imports enable row level security;
alter table public.financial_records enable row level security;
alter table public.financial_reviews enable row level security;
revoke all on public.financial_imports,public.financial_records,public.financial_reviews from public,anon,authenticated,service_role;
grant select on public.financial_imports,public.financial_records,public.financial_reviews to authenticated;
create policy "Members read canonical imports" on public.financial_imports for select to authenticated using(public.is_clinic_member(clinic_id));
create policy "Members read canonical records" on public.financial_records for select to authenticated using(public.is_clinic_member(clinic_id));
create policy "Members read canonical reviews" on public.financial_reviews for select to authenticated using(public.is_clinic_member(clinic_id));

-- JSON, not JSONB: repeated keys must be rejected before their values disappear.
create function public.dt_financial_json_guard(p_value json,p_depth integer default 0) returns void
language plpgsql immutable set search_path=pg_catalog,public as $$
declare item json; typ text:=json_typeof(p_value);
begin
  if p_depth>32 then raise exception 'JSON nesting exceeds 32 levels'; end if;
  if typ='object' then
    if exists(select 1 from json_each(p_value) group by key having count(*)>1) then
      raise exception 'Duplicate JSON keys are not permitted';
    end if;
    for item in select value from json_each(p_value) loop
      perform public.dt_financial_json_guard(item,p_depth+1);
    end loop;
  elsif typ='array' then
    if json_array_length(p_value)>5000 then raise exception 'Array exceeds 5000 rows'; end if;
    for item in select value from json_array_elements(p_value) loop
      perform public.dt_financial_json_guard(item,p_depth+1);
    end loop;
  elsif typ='number' and p_value::text !~ '^-?[0-9]+$' then
    raise exception 'JSON floats are not accepted; use decimal strings';
  end if;
end $$;

-- Allowlists mirror intake.py and clinic_imports.py and evidence engine constants.
create function public.dt_financial_fields(p_schema text) returns text[]
language sql immutable set search_path=pg_catalog,public as $$
select case p_schema
 when 'cases' then array['available_inventory_units','billable_units','capital_limit','case_id','consumed_units','decision_date','downside_net_collectible_per_unit','inventory_cost_per_unit','minimum_contribution','ndc','net_collectible_per_unit','service_date','units_per_package']
 when 'quotes' then array['available_date','available_packages','case_id','landed_cost_per_package','ndc','quote_id','quoted_date','supplier','valid_through']
 when 'outcomes' then array['actual_collected_revenue','actual_consumed_cost','case_id','cms_payment_limit','collections_complete','observed_quote_id','outcome_date']
 when 'invoice' then array['credits','evidence_type','invoice','purchase_eligibility','selected','selected_reference']
 when 'underpayments' then array['as_of','evidence_type','lines']
 when 'rebates' then array['as_of_date','evidence_type','programs','warning_days']
 when 'underpayment_line' then array['adjudication','billing_unit','claim_id','contract','currency','filing_deadline','line_id','modifiers','network_id','payer_id','plan_id','service_code','service_date','site_id','subsequent_adjustments','units']
 when 'underpayment_contract' then array['billing_unit','currency','effective_from','effective_through','expected_allowed','known_on','modifiers','network_id','payer_id','plan_id','rate_basis','service_code','site_id','source','source_sha256','terms_complete','units']
 when 'adjudication' then array['adjudicated_on','allowed_amount','billing_unit','cas','claim_id','coordination_complete','currency','denied','known_on','line_id','modifiers','network_id','patient_responsibility','payer_id','payer_paid','payer_role','plan_id','recoupment','reversal','service_code','service_date','site_id','source','source_line_reference','source_sha256','status','units','version']
 when 'filing_deadline' then array['date','known_on','source','source_sha256']
 when 'adjustment' then array['adjudication_version','adjustment_id','allowed_increase','claim_id','currency','effective_on','known_on','line_id','source','source_sha256','status']
 when 'cas' then array['amount','group','reason','scope']
 when 'program' then array['aggregate_commitment','claim','contract_id','contract_source','credits','currency','deadline','deadline_source','eligibility_confirmed','eligibility_from','eligibility_source','eligibility_through','expected_credit_by','minimum_paid_packages','ndc','package_unit','period_end','period_start','purchases','rebate_id','receipts','site','supplier','terms_complete','tiers','units_per_package']
 when 'purchase' then array['contract_id','currency','eligibility_source','eligible','eligible_spend','ndc','net_of_returns','package_unit','paid_on','paid_packages','payment_source','purchase_id','purchased_on','site','source_reference','supplier','units_per_package']
 when 'claim' then array['amount','claim_id','source_reference','submitted_on']
 when 'rebate_credit' then array['amount','claim_id','credit_id','issued_on','source_reference']
 when 'receipt' then array['amount','credit_id','receipt_id','received_on','source_reference']
 when 'tier' then array['max_packages','method','min_packages','rate']
 when 'eligibility' then array['basis','effective_from','effective_through','eligible','recorded_at','source_reference']
 when 'invoice_credit' then array['amount','currency','date','invoice_reference','source_reference','status']
 when 'selected' then array['contingent_rebate','contract','currency','effective_from','effective_through','fees','freight','issued_on','kind','ndc','package_size','package_unit','packages','site','source_reference','supplier','tier_max_packages','tier_min_packages','unconditional_discount','unit_price']
 when 'invoice_document' then array['contingent_rebate','contract','currency','fees','freight','invoice_date','ndc','package_size','package_unit','packages','purchase_date','site','source_reference','supplier','unconditional_discount','unit_price']
end
$$;

-- Structural validator only: no financial engine pass is asserted by SQL.
create function public.dt_financial_object(p_obj jsonb,p_schema text,p_exact boolean default false) returns void
language plpgsql stable set search_path=pg_catalog,public as $$
declare allowed text[]:=public.dt_financial_fields(p_schema); k text; v jsonb; child text; item jsonb; s text; typ text;
  decimals text[]:=array['billable_units','consumed_units','units_per_package','available_inventory_units','inventory_cost_per_unit','net_collectible_per_unit','downside_net_collectible_per_unit','minimum_contribution','capital_limit','available_packages','landed_cost_per_package','actual_consumed_cost','actual_collected_revenue','cms_payment_limit','units','package_size','unit_price','freight','fees','unconditional_discount','contingent_rebate','amount','allowed_amount','expected_allowed','payer_paid','patient_responsibility','allowed_increase','minimum_paid_packages','paid_packages','eligible_spend','min_packages','max_packages','rate'];
  booleans text[]:=array['collections_complete','eligible','eligibility_confirmed','terms_complete','net_of_returns','denied','reversal','recoupment','coordination_complete'];
begin
  if allowed is null or p_obj is null or jsonb_typeof(p_obj)<>'object' then raise exception 'Expected a supported object'; end if;
  if p_exact and not (p_obj ?& allowed) then raise exception 'Missing required fields'; end if;
  for k,v in select * from jsonb_each(p_obj) loop
    if not(k=any(allowed)) then raise exception 'Unsupported field in %',p_schema; end if;
    typ:=jsonb_typeof(v); child:=null;
    -- Nested containers are matched by their parent schema, never by generic key name alone.
    if p_schema='invoice' then
      child:=case k when 'selected' then 'selected' when 'invoice' then 'invoice_document' when 'purchase_eligibility' then 'eligibility' when 'credits' then 'invoice_credit[]' end;
    elsif p_schema='underpayments' and k='lines' then child:='underpayment_line[]';
    elsif p_schema='underpayment_line' then
      child:=case k when 'contract' then 'underpayment_contract' when 'adjudication' then 'adjudication' when 'filing_deadline' then 'filing_deadline' when 'subsequent_adjustments' then 'adjustment[]' end;
    elsif p_schema='adjudication' and k='cas' then child:='cas[]';
    elsif p_schema='rebates' and k='programs' then child:='program[]';
    elsif p_schema='program' then
      child:=case k when 'tiers' then 'tier[]' when 'purchases' then 'purchase[]' when 'claim' then 'claim' when 'credits' then 'rebate_credit[]' when 'receipts' then 'receipt[]' end;
    end if;
    if child is not null then
      if typ='null' and ((p_schema='program' and k='claim') or (p_schema='underpayment_line' and k in ('contract','adjudication','filing_deadline'))) then continue; end if;
      if right(child,2)='[]' then
        if typ<>'array' or jsonb_array_length(v)>5000 then raise exception 'Expected bounded array'; end if;
        for item in select value from jsonb_array_elements(v) loop
          perform public.dt_financial_object(item,left(child,length(child)-2),false);
        end loop;
      else perform public.dt_financial_object(v,child,false);
      end if;
    elsif k='modifiers' then
      if typ<>'array' or jsonb_array_length(v)>100 then raise exception 'Expected modifiers array'; end if;
      for item in select value from jsonb_array_elements(v) loop
        if jsonb_typeof(item)<>'string' or (item#>>'{}') !~ '^[A-Z0-9]{2}$' then raise exception 'Invalid modifier'; end if;
      end loop;
    elsif k=any(booleans) then
      if typ<>'boolean' and not(k in ('eligible','eligibility_confirmed') and typ='null') then raise exception 'Expected boolean'; end if;
    elsif k in ('packages','tier_min_packages','tier_max_packages','warning_days') then
      if typ<>'number' or v::text !~ '^[0-9]{1,10}$' or (v::text)::numeric>1000000000 then raise exception 'Expected bounded whole integer'; end if;
    else
      if typ<>'string' then raise exception 'Expected text or decimal string'; end if;
      s:=v#>>'{}';
      if char_length(s)>500 or s ~ '[[:cntrl:]]' then raise exception 'Text exceeds bounds or contains control characters'; end if;
      if k=any(decimals) then
        if s !~ '^[0-9]{1,12}(\.[0-9]{1,6})?$' then raise exception 'Expected bounded nonnegative decimal string'; end if;
      elsif k='ndc' and s !~ '^[0-9]{11}$' then raise exception 'NDC must be 11 digits';
      elsif k='source_sha256' and s !~ '^[0-9a-f]{64}$' then raise exception 'Expected SHA-256';
      elsif k='recorded_at' then
        if s !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T.*(Z|[+-][0-9]{2}:[0-9]{2})$' then raise exception 'Expected timestamp with timezone'; end if;
        perform s::timestamptz;
      elsif k ~ '(_date|_on)$' or k in ('valid_through','effective_from','effective_through','period_start','period_end','eligibility_from','eligibility_through','deadline','expected_credit_by','as_of','date') then
        if s !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' then raise exception 'Expected ISO date'; end if;
        if to_char(s::date,'YYYY-MM-DD')<>s then raise exception 'Expected real ISO date'; end if;
      elsif k in ('case_id','quote_id','observed_quote_id') and s !~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$' then raise exception 'Invalid canonical identifier';
      end if;
      if p_schema in ('cases','quotes','outcomes') and s='' then raise exception 'Canonical fields must not be empty'; end if;
    end if;
  end loop;
end $$;

create function public.stage_financial_import(p_clinic uuid,p_kind text,p_filename text,p_content text) returns jsonb
language plpgsql security definer set search_path=pg_catalog,public,extensions as $$
declare uid uuid:=auth.uid(); sh text; nh text; parsed json; payload jsonb; item jsonb;
  imp public.financial_imports%rowtype; state text:='staged'; diagnostics jsonb:='[]'; n integer:=0;
begin
  if uid is null or not public.is_clinic_member(p_clinic) then raise exception 'Clinic access denied' using errcode='42501'; end if;
  if p_kind is null or p_kind not in ('cases','quotes','outcomes','invoice','underpayments','rebates') then raise exception 'Unsupported financial import kind'; end if;
  if p_filename is null or char_length(p_filename) not between 1 and 200 then raise exception 'Invalid filename'; end if;
  if p_content is null or octet_length(p_content) not between 1 and 1048576 then raise exception 'Content must be 1 byte to 1 MiB'; end if;
  sh:=encode(extensions.digest(convert_to(p_content,'UTF8'),'sha256'),'hex');
  begin
    parsed:=p_content::json;
    perform public.dt_financial_json_guard(parsed);
    payload:=parsed::jsonb;
    if p_kind in ('cases','quotes','outcomes') then
      if jsonb_typeof(payload)<>'array' or jsonb_array_length(payload) not between 1 and 5000 then raise exception 'Expected 1 to 5000 canonical rows'; end if;
      n:=jsonb_array_length(payload);
      for item in select value from jsonb_array_elements(payload) loop perform public.dt_financial_object(item,p_kind,true); end loop;
    else
      perform public.dt_financial_object(payload,p_kind,true);
      n:=1;
    end if;
    nh:=encode(extensions.digest(convert_to(payload::text,'UTF8'),'sha256'),'hex');
  exception when others then
    state:='rejected'; payload:=null; nh:=null; n:=0;
    diagnostics:=jsonb_build_array(jsonb_build_object('row',0,'message','Invalid canonical JSON structure; review fields, types, dates, decimal strings and duplicate keys'));
  end;
  insert into public.financial_imports(clinic_id,kind,filename,source_sha256,normalized_sha256,source_text,normalized_payload,status,row_count,diagnostics,created_by,decided_at)
  values(p_clinic,p_kind,p_filename,sh,nh,p_content,payload,state,n,diagnostics,uid,case when state='rejected' then now() end)
  on conflict do nothing returning * into imp;
  if not found then
    select * into imp from public.financial_imports where clinic_id=p_clinic and kind=p_kind and (source_sha256=sh or normalized_sha256=nh) order by created_at limit 1;
    return jsonb_build_object('import_id',imp.id,'status',imp.status,'duplicate',true,'row_count',imp.row_count,'diagnostics',imp.diagnostics,'source_sha256',imp.source_sha256,'normalized_sha256',imp.normalized_sha256,'validation_scope','structure_only');
  end if;
  perform public.dt_audit(p_clinic,'financial_import_'||state,jsonb_build_object('import_id',imp.id,'kind',p_kind,'source_sha256',sh,'normalized_sha256',nh));
  return jsonb_build_object('import_id',imp.id,'status',imp.status,'duplicate',false,'row_count',imp.row_count,'diagnostics',imp.diagnostics,'source_sha256',sh,'normalized_sha256',nh,'validation_scope','structure_only');
end $$;

create function public.commit_financial_import(p_import uuid) returns jsonb
language plpgsql security definer set search_path=pg_catalog,public,extensions as $$
declare imp public.financial_imports%rowtype; row jsonb; k text; c jsonb; q jsonb; commit_errors jsonb;
begin
  if auth.uid() is null then raise exception 'Sign in required' using errcode='42501'; end if;
  select * into imp from public.financial_imports where id=p_import for update;
  if not found or not public.is_clinic_member(imp.clinic_id) then raise exception 'Import not found' using errcode='42501'; end if;
  if imp.status<>'staged' then return jsonb_build_object('import_id',imp.id,'status',imp.status,'rows',case when imp.status='committed' then imp.row_count else 0 end,'diagnostics',imp.diagnostics); end if;
  -- Clinic-scoped lock serializes cross-reference checks and batch commits.
  perform pg_advisory_xact_lock(hashtextextended(imp.clinic_id::text, 78103));
  begin
    for row in select value from jsonb_array_elements(case when imp.kind in ('cases','quotes','outcomes') then imp.normalized_payload else jsonb_build_array(imp.normalized_payload) end) loop
      k:=case when imp.kind='quotes' then jsonb_build_array(row->>'case_id',row->>'quote_id')::text
              when imp.kind in ('cases','outcomes') then row->>'case_id'
              else encode(extensions.digest(convert_to(row::text,'UTF8'),'sha256'),'hex') end;
      if imp.kind in ('quotes','outcomes') then
        select payload into c from public.financial_records where clinic_id=imp.clinic_id and kind='cases' and record_key=row->>'case_id';
        if c is null then raise exception 'A referenced canonical case is not committed in this clinic'; end if;
        if imp.kind='quotes' and c->>'ndc'<>row->>'ndc' then raise exception 'Quote NDC differs from the canonical case'; end if;
        if imp.kind='outcomes' then
          select payload into q from public.financial_records where clinic_id=imp.clinic_id and kind='quotes' and record_key=jsonb_build_array(row->>'case_id',row->>'observed_quote_id')::text;
          if q is null then raise exception 'Observed quote is not committed for this case'; end if;
          if (row->>'outcome_date')::date<(c->>'service_date')::date then raise exception 'Outcome precedes service date'; end if;
          if (row->>'collections_complete')::boolean and (q->>'quoted_date')::date>(c->>'decision_date')::date then raise exception 'Completed outcome uses a quote unknown at decision date'; end if;
        end if;
      end if;
      insert into public.financial_records(clinic_id,kind,record_key,payload,import_id) values(imp.clinic_id,imp.kind,k,row,imp.id);
    end loop;
    update public.financial_imports set status='committed',decided_at=now() where id=imp.id;
    perform public.dt_audit(imp.clinic_id,'financial_import_committed',jsonb_build_object('import_id',imp.id,'rows',imp.row_count));
    return jsonb_build_object('import_id',imp.id,'status','committed','rows',imp.row_count,'diagnostics','[]'::jsonb);
  exception when unique_violation or raise_exception or invalid_text_representation or invalid_datetime_format or datetime_field_overflow then
    commit_errors:=jsonb_build_array(jsonb_build_object('row',0,'message','Batch rejected: duplicate canonical key or missing/inconsistent case, quote or outcome chronology. Nothing was committed.'));
    update public.financial_imports set status='rejected',diagnostics=commit_errors,decided_at=now() where id=imp.id;
    perform public.dt_audit(imp.clinic_id,'financial_import_commit_rolled_back',jsonb_build_object('import_id',imp.id));
    return jsonb_build_object('import_id',imp.id,'status','rejected','rows',0,'diagnostics',commit_errors);
  end;
end $$;

create function public.save_financial_review(p_clinic uuid,p_snapshot jsonb,p_engine_version text,p_engine_manifest_sha256 text,p_input_sha256 text,p_source_import_ids uuid[]) returns uuid
language plpgsql security definer set search_path=pg_catalog,public as $$
declare rid uuid;
begin
  if auth.uid() is null or not public.is_clinic_member(p_clinic) then raise exception 'Clinic access denied' using errcode='42501'; end if;
  if p_source_import_ids is null or cardinality(p_source_import_ids) not between 1 and 5000 or array_position(p_source_import_ids,null) is not null then raise exception 'Committed source imports are required'; end if;
  if exists(select 1 from unnest(p_source_import_ids) s(id) left join public.financial_imports i on i.id=s.id and i.clinic_id=p_clinic and i.status='committed' where i.id is null) then raise exception 'Every source must be a committed import in this clinic' using errcode='42501'; end if;
  if p_snapshot is null or jsonb_typeof(p_snapshot)<>'object' or octet_length(p_snapshot::text)>1048576 then raise exception 'Expected bounded snapshot object'; end if;
  -- Client outputs are assertions, not independent verification. Refuse false verification labels.
  if jsonb_path_exists(p_snapshot,'strict $.**.externally_verified ? (@ == true)') then raise exception 'Client verification claims are not accepted'; end if;
  insert into public.financial_reviews(clinic_id,snapshot,engine_version,engine_manifest_sha256,input_sha256,source_import_ids,externally_verified,created_by)
    values(p_clinic,p_snapshot,p_engine_version,p_engine_manifest_sha256,p_input_sha256,p_source_import_ids,false,auth.uid()) returning id into rid;
  perform public.dt_audit(p_clinic,'financial_review_saved',jsonb_build_object('review_id',rid,'source_import_ids',p_source_import_ids,'externally_verified',false));
  return rid;
end $$;

-- Preserve legacy upload conditions and add the same conditions for canonical imports.
create or replace function public.can_upload_source(_name text) returns boolean
language plpgsql stable security definer set search_path=pg_catalog,public as $$
declare cid uuid; iid uuid;
begin
  if split_part(_name,'/',1) !~ '^[0-9a-f-]{36}$' or split_part(_name,'/',2) !~ '^[0-9a-f-]{36}$' then return false; end if;
  begin cid:=split_part(_name,'/',1)::uuid; iid:=split_part(_name,'/',2)::uuid; exception when invalid_text_representation then return false; end;
  if not public.is_clinic_member(cid) then return false; end if;
  return exists(select 1 from public.imports where clinic_id=cid and id=iid and status='staged' and created_by=auth.uid())
    or exists(select 1 from public.financial_imports where clinic_id=cid and id=iid and status='staged' and created_by=auth.uid());
end $$;
-- Preserve the prior member-only clinic namespace read semantics, including old files.
create or replace function public.can_read_source(_name text) returns boolean
language plpgsql stable security definer set search_path=pg_catalog,public as $$
declare cid uuid;
begin
  if split_part(_name,'/',1) !~ '^[0-9a-f-]{36}$' then return false; end if;
  begin cid:=split_part(_name,'/',1)::uuid; exception when invalid_text_representation then return false; end;
  return public.is_clinic_member(cid);
end $$;

-- Explicitly override ambient/default function grants in hosted and test environments.
revoke all on function public.dt_financial_json_guard(json,integer),public.dt_financial_fields(text),public.dt_financial_object(jsonb,text,boolean) from public,anon,authenticated,service_role;
revoke all on function public.stage_financial_import(uuid,text,text,text),public.commit_financial_import(uuid),public.save_financial_review(uuid,jsonb,text,text,text,uuid[]) from public,anon,authenticated,service_role;
grant execute on function public.stage_financial_import(uuid,text,text,text),public.commit_financial_import(uuid),public.save_financial_review(uuid,jsonb,text,text,text,uuid[]) to authenticated;
revoke all on function public.can_upload_source(text),public.can_read_source(text) from public,anon,authenticated,service_role;
grant execute on function public.can_upload_source(text),public.can_read_source(text) to authenticated;
