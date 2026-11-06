-- Minimize newly retained untrusted metadata/content. This is NOT de-identification.
-- Existing historical records require an authorized retention/remediation review.
create function public.dt_has_patient_identifier_key(p_value jsonb,p_depth integer default 0) returns boolean
language plpgsql immutable set search_path=pg_catalog,public as $$
declare k text; v jsonb;
begin
  if p_depth>32 then return true; end if;
  if jsonb_typeof(p_value)='object' then
    for k,v in select * from jsonb_each(p_value) loop
      if regexp_replace(lower(k),'[^a-z0-9]','','g')=any(array[
        'patient','patientname','patientid','patientidentifier','patientfirstname','patientlastname',
        'firstname','lastname','fullname','mrn','medicalrecordnumber','ssn','socialsecuritynumber',
        'dob','dateofbirth','birthdate','patientemail','patientphone','patientaddress','clinicalnotes'
      ]) then return true; end if;
      if public.dt_has_patient_identifier_key(v,p_depth+1) then return true; end if;
    end loop;
  elsif jsonb_typeof(p_value)='array' then
    for v in select value from jsonb_array_elements(p_value) loop
      if public.dt_has_patient_identifier_key(v,p_depth+1) then return true; end if;
    end loop;
  end if;
  return false;
end $$;

create function public.dt_minimize_import_metadata() returns trigger
language plpgsql security definer set search_path=pg_catalog,public as $$
declare patient_fields boolean:=false;
begin
  -- Never persist a user-supplied local filename; it can itself contain PHI.
  new.filename:=new.kind||case when new.kind in ('cases','quotes','outcomes') then '.csv' else '.json' end;
  if tg_table_name='financial_imports' and new.status='rejected' then
    begin patient_fields:=public.dt_has_patient_identifier_key(new.source_text::jsonb);
      exception when others then patient_fields:=false;
    end;
    new.source_text:='[Rejected source content omitted]';
    new.normalized_payload:=null;
    new.normalized_sha256:=null;
    new.diagnostics:=jsonb_build_array(jsonb_build_object('row',0,'message',case when patient_fields
      then 'Patient-identifying fields are not accepted. Prepare financial-only data locally; nothing from the rejected payload was retained.'
      else 'Invalid financial-only structure. Rejected source content was not retained.' end));
  elsif tg_table_name='imports' and new.status='rejected' then
    -- Legacy diagnostics may echo arbitrary untrusted CSV header names.
    new.errors:=jsonb_build_array('Invalid financial-only structure. Remove unsupported fields locally; no rejected source content is retained.');
  end if;
  return new;
end $$;
create trigger minimize_canonical_import_metadata before insert on public.financial_imports
  for each row execute function public.dt_minimize_import_metadata();
create trigger minimize_legacy_import_metadata before insert on public.imports
  for each row execute function public.dt_minimize_import_metadata();
revoke all on function public.dt_has_patient_identifier_key(jsonb,integer),public.dt_minimize_import_metadata() from public,anon,authenticated,service_role;
