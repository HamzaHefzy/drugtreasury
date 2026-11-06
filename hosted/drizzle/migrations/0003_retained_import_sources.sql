-- Commit is a database boundary: browser upload ordering is not evidence of retention.
-- This checks Storage's catalog, not the contents or authenticity of its object bytes.
create function public.dt_require_retained_source() returns trigger
language plpgsql security definer set search_path=pg_catalog,public as $$
declare source_name text;
begin
  if new.status='committed' and old.status is distinct from 'committed' then
    source_name:=new.clinic_id::text||'/'||new.id::text||'/source.'||
      case when new.kind in ('cases','quotes','outcomes') then 'csv' else 'json' end;
    -- The row lock prevents a concurrent catalog delete until commit completes.
    perform 1 from storage.objects where bucket_id='sources' and name=source_name for key share;
    if not found then
      raise exception 'Preserve the original source file before committing this import'
        using errcode='55000';
    end if;
  end if;
  return new;
end $$;
revoke all on function public.dt_require_retained_source() from public,anon,authenticated,service_role;
create trigger retained_financial_import_source before update of status on public.financial_imports
  for each row execute function public.dt_require_retained_source();
create trigger retained_legacy_import_source before update of status on public.imports
  for each row execute function public.dt_require_retained_source();

-- One immutable source name per staged import. Deny alternate names and subdirectories.
create or replace function public.can_upload_source(_name text) returns boolean
language plpgsql stable security definer set search_path=pg_catalog,public as $$
declare cid uuid; iid uuid;
begin
  if _name is null or _name !~ '^[0-9a-f-]{36}/[0-9a-f-]{36}/source\.(csv|json)$' then return false; end if;
  begin cid:=split_part(_name,'/',1)::uuid; iid:=split_part(_name,'/',2)::uuid;
    exception when invalid_text_representation then return false;
  end;
  if not public.is_clinic_member(cid) then return false; end if;
  return exists(select 1 from public.imports where clinic_id=cid and id=iid and status='staged' and created_by=auth.uid()
      and _name=cid::text||'/'||iid::text||'/source.'||case when kind in ('cases','quotes') then 'csv' else 'json' end)
    or exists(select 1 from public.financial_imports where clinic_id=cid and id=iid and status='staged' and created_by=auth.uid()
      and _name=cid::text||'/'||iid::text||'/source.'||case when kind in ('cases','quotes','outcomes') then 'csv' else 'json' end);
end $$;
revoke all on function public.can_upload_source(text) from public,anon,authenticated,service_role;
grant execute on function public.can_upload_source(text) to authenticated;

-- Restrictive guards also survive unrelated permissive Storage policies.
create policy "Source uploads remain staged and owned" on storage.objects as restrictive
  for insert to authenticated with check (bucket_id<>'sources' or public.can_upload_source(name));
create policy "Source reads remain clinic isolated" on storage.objects as restrictive
  for select to authenticated using (bucket_id<>'sources' or public.can_read_source(name));
create policy "Retained sources cannot be overwritten" on storage.objects as restrictive
  for update to authenticated using (bucket_id<>'sources') with check (bucket_id<>'sources');
create policy "Retained sources cannot be deleted" on storage.objects as restrictive
  for delete to authenticated using (bucket_id<>'sources');
