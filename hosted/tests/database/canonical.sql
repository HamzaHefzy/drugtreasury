-- Run after bootstrap.sql and all migrations in an isolated disposable database.
-- psql -v ON_ERROR_STOP=1 ... -f canonical.sql
\set ON_ERROR_STOP on
begin;
\o /dev/null
create function pg_temp.assert_true(ok boolean,message text) returns void language plpgsql as $$
begin if ok is distinct from true then raise exception 'ASSERTION FAILED: %',message; end if; end $$;
create function pg_temp.commit_with_source(iid uuid) returns jsonb language plpgsql as $$
declare imp public.financial_imports%rowtype; path text;
begin
  select * into imp from public.financial_imports where id=iid;
  if found and imp.status='staged' then
    path:=imp.clinic_id::text||'/'||iid::text||'/source.'||case when imp.kind in ('cases','quotes','outcomes') then 'csv' else 'json' end;
    if not exists(select 1 from storage.objects where bucket_id='sources' and name=path) then
      insert into storage.objects(bucket_id,name) values('sources',path);
    end if;
  end if;
  return public.commit_financial_import(iid);
end $$;
insert into auth.users(id) values('11111111-1111-4111-8111-111111111111'),('22222222-2222-4222-8222-222222222222');
-- Simulate an unrelated broad policy: source guards must remain restrictive.
create policy "QA ambient storage access" on storage.objects for all to authenticated using(true) with check(true);
set local role authenticated;
select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',true);
select set_config('dt.clinic_a',public.create_clinic('Canonical test A')::text,true);
select set_config('request.jwt.claim.sub','22222222-2222-4222-8222-222222222222',true);
select set_config('dt.clinic_b',public.create_clinic('Canonical test B')::text,true);
select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',true);
select set_config('dt.fixture_cases',$fixture$[{"case_id": "SYNTHETIC-OUTCOME-1", "decision_date": "2026-10-05", "service_date": "2026-10-15", "ndc": "00000111122", "billable_units": "10", "consumed_units": "10", "units_per_package": "10", "available_inventory_units": "0", "inventory_cost_per_unit": "0", "net_collectible_per_unit": "100", "downside_net_collectible_per_unit": "75", "minimum_contribution": "0", "capital_limit": "1500"}, {"case_id": "SYNTHETIC-OUTCOME-2", "decision_date": "2026-10-05", "service_date": "2026-10-15", "ndc": "00000111122", "billable_units": "10", "consumed_units": "10", "units_per_package": "10", "available_inventory_units": "0", "inventory_cost_per_unit": "0", "net_collectible_per_unit": "80", "downside_net_collectible_per_unit": "75", "minimum_contribution": "0", "capital_limit": "1500"}, {"case_id": "SYNTHETIC-OUTCOME-3", "decision_date": "2026-10-05", "service_date": "2026-10-15", "ndc": "00000111122", "billable_units": "10", "consumed_units": "10", "units_per_package": "10", "available_inventory_units": "0", "inventory_cost_per_unit": "0", "net_collectible_per_unit": "95", "downside_net_collectible_per_unit": "75", "minimum_contribution": "0", "capital_limit": "1500"}]$fixture$,true);
select set_config('dt.fixture_quotes',$fixture$[{"case_id": "SYNTHETIC-OUTCOME-1", "quote_id": "A", "supplier": "SYNTHETIC-A", "ndc": "00000111122", "quoted_date": "2026-10-04", "valid_through": "2026-10-10", "available_date": "2026-10-08", "available_packages": "10", "landed_cost_per_package": "900"}, {"case_id": "SYNTHETIC-OUTCOME-1", "quote_id": "B", "supplier": "SYNTHETIC-B", "ndc": "00000111122", "quoted_date": "2026-10-04", "valid_through": "2026-10-10", "available_date": "2026-10-08", "available_packages": "10", "landed_cost_per_package": "800"}, {"case_id": "SYNTHETIC-OUTCOME-2", "quote_id": "A", "supplier": "SYNTHETIC-A", "ndc": "00000111122", "quoted_date": "2026-10-04", "valid_through": "2026-10-10", "available_date": "2026-10-08", "available_packages": "10", "landed_cost_per_package": "900"}, {"case_id": "SYNTHETIC-OUTCOME-2", "quote_id": "B", "supplier": "SYNTHETIC-B", "ndc": "00000111122", "quoted_date": "2026-10-04", "valid_through": "2026-10-10", "available_date": "2026-10-08", "available_packages": "10", "landed_cost_per_package": "800"}, {"case_id": "SYNTHETIC-OUTCOME-3", "quote_id": "A", "supplier": "SYNTHETIC-A", "ndc": "00000111122", "quoted_date": "2026-10-04", "valid_through": "2026-10-10", "available_date": "2026-10-08", "available_packages": "10", "landed_cost_per_package": "900"}, {"case_id": "SYNTHETIC-OUTCOME-3", "quote_id": "B", "supplier": "SYNTHETIC-B", "ndc": "00000111122", "quoted_date": "2026-10-04", "valid_through": "2026-10-10", "available_date": "2026-10-08", "available_packages": "10", "landed_cost_per_package": "800"}]$fixture$,true);
select set_config('dt.fixture_outcomes',$fixture$[{"case_id": "SYNTHETIC-OUTCOME-1", "observed_quote_id": "A", "outcome_date": "2026-11-01", "collections_complete": true, "actual_consumed_cost": "900", "actual_collected_revenue": "980", "cms_payment_limit": "120.123"}, {"case_id": "SYNTHETIC-OUTCOME-2", "observed_quote_id": "A", "outcome_date": "2026-11-01", "collections_complete": true, "actual_consumed_cost": "900", "actual_collected_revenue": "780", "cms_payment_limit": "120.123"}, {"case_id": "SYNTHETIC-OUTCOME-3", "observed_quote_id": "A", "outcome_date": "2026-11-01", "collections_complete": true, "actual_consumed_cost": "900", "actual_collected_revenue": "940", "cms_payment_limit": "120.123"}]$fixture$,true);
select set_config('dt.fixture_invoice',$fixture${"selected_reference": "SYNTHETIC-QUOTE-001", "purchase_eligibility": {"eligible": true, "source_reference": "SYNTHETIC-ELIGIBILITY-001", "basis": "Named site authorized for selected supplier and contract on purchase date; no conflicting obligation in this synthetic example.", "effective_from": "2026-10-01", "effective_through": "2026-10-31", "recorded_at": "2026-10-01T00:00:00Z"}, "selected": {"kind": "firm_quote", "source_reference": "SYNTHETIC-QUOTE-001", "ndc": "12345678901", "package_size": "10", "currency": "USD", "supplier": "Synthetic Supplier", "contract": "SYNTHETIC-CONTRACT-A", "site": "SYNTHETIC-SITE-A", "packages": 10, "tier_min_packages": 10, "tier_max_packages": 19, "effective_from": "2026-10-01", "effective_through": "2026-10-31", "unit_price": "100.00", "freight": "20.00", "fees": "5.00", "unconditional_discount": "10.00", "contingent_rebate": "50.00", "package_unit": "single-dose vials x 100 mg", "issued_on": "2026-10-01"}, "invoice": {"source_reference": "SYNTHETIC-INVOICE-001", "ndc": "12345678901", "package_size": "10", "currency": "USD", "supplier": "Synthetic Supplier", "contract": "SYNTHETIC-CONTRACT-A", "site": "SYNTHETIC-SITE-A", "packages": 10, "purchase_date": "2026-10-15", "invoice_date": "2026-10-16", "unit_price": "105.00", "freight": "25.00", "fees": "5.00", "unconditional_discount": "10.00", "contingent_rebate": "50.00", "package_unit": "single-dose vials x 100 mg"}, "credits": [{"source_reference": "SYNTHETIC-CREDIT-001", "invoice_reference": "SYNTHETIC-INVOICE-001", "date": "2026-10-20", "currency": "USD", "status": "issued", "amount": "20.00"}], "evidence_type": "synthetic"}$fixture$,true);
select set_config('dt.fixture_underpayments',$fixture${"as_of": "2026-11-04", "evidence_type": "synthetic", "lines": [{"claim_id": "SYNTHETIC-CLAIM-SHORTFALL", "line_id": "1", "service_date": "2026-10-01", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "contract": {"source": "SYNTHETIC contract SHORTFALL", "source_sha256": "7b03943feece2506f84e81851086d569ea4da0ddb788e2e42f677d984c462e8a", "known_on": "2026-09-01", "effective_from": "2026-01-01", "effective_through": "2026-12-31", "expected_allowed": "1000.00", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": [], "terms_complete": true, "rate_basis": "fixed_total_no_adjustments"}, "adjudication": {"source": "SYNTHETIC ERA line SHORTFALL", "source_sha256": "a06a92c898107508e005e60b64d63c3bc6932f199b72caea24c208acc5600021", "version": "1", "adjudicated_on": "2026-10-15", "known_on": "2026-10-16", "status": "final", "coordination_complete": true, "payer_role": "primary", "recoupment": false, "reversal": false, "allowed_amount": "900.00", "payer_paid": "720.00", "patient_responsibility": "180.00", "service_date": "2026-10-01", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "cas": [{"group": "PR", "reason": "2", "amount": "180.00", "scope": "within_allowed"}, {"group": "CO", "reason": "45", "amount": "100.00", "scope": "outside_allowed"}], "denied": false, "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": [], "claim_id": "SYNTHETIC-CLAIM-SHORTFALL", "line_id": "1", "source_line_reference": "SYNTHETIC-CLAIM-SHORTFALL#service-line-1"}, "subsequent_adjustments": [{"source": "SYNTHETIC final allowance correction SHORTFALL", "source_sha256": "eefa5f2bb4e73395241673aac5896687965d4e3f62bf14feacb1b4512ba8e06b", "adjustment_id": "SYNTHETIC-ADJUSTMENT-1", "claim_id": "SYNTHETIC-CLAIM-SHORTFALL", "line_id": "1", "adjudication_version": "1", "status": "final", "currency": "USD", "effective_on": "2026-10-20", "known_on": "2026-10-21", "allowed_increase": "25.00"}], "filing_deadline": {"source": "SYNTHETIC filing clause SHORTFALL", "source_sha256": "ec18c055a5a047dbfb6457e46ecfb9f1cf043c1fbb8c93059e654e86152b8cda", "date": "2026-11-15", "known_on": "2026-09-01"}, "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": []}, {"claim_id": "SYNTHETIC-CLAIM-CORRECT", "line_id": "1", "service_date": "2026-10-01", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "contract": {"source": "SYNTHETIC contract CORRECT", "source_sha256": "aa7666b75433f94768c68a290384696589b4621acdeee268951564ea78618ef0", "known_on": "2026-09-01", "effective_from": "2026-01-01", "effective_through": "2026-12-31", "expected_allowed": "1000.00", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": [], "terms_complete": true, "rate_basis": "fixed_total_no_adjustments"}, "adjudication": {"source": "SYNTHETIC ERA line CORRECT", "source_sha256": "ce70a0bbcc8510cf6699fa342b6daf171b0026e097ad4f45c80da9b38c2e4f5c", "version": "1", "adjudicated_on": "2026-10-15", "known_on": "2026-10-16", "status": "final", "coordination_complete": true, "payer_role": "primary", "recoupment": false, "reversal": false, "allowed_amount": "1000.00", "payer_paid": "1000.00", "patient_responsibility": "0.00", "service_date": "2026-10-01", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "cas": [{"group": "CO", "reason": "45", "amount": "100.00", "scope": "outside_allowed"}], "denied": false, "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": [], "claim_id": "SYNTHETIC-CLAIM-CORRECT", "line_id": "1", "source_line_reference": "SYNTHETIC-CLAIM-CORRECT#service-line-1"}, "subsequent_adjustments": [], "filing_deadline": {"source": "SYNTHETIC filing clause CORRECT", "source_sha256": "8ac9adf05a6aec5fbd27e315a7fbfecf7badcd6f8f3dcb4edddfe80c7c9c1cde", "date": "2027-01-01", "known_on": "2026-09-01"}, "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": []}, {"claim_id": "SYNTHETIC-CLAIM-PATIENT-RESPONSIBILITY", "line_id": "1", "service_date": "2026-10-01", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "contract": {"source": "SYNTHETIC contract PATIENT-RESPONSIBILITY", "source_sha256": "66c84b9d85c51b9d34758617c9a2dbcbe2d065a451cd82320d60487075b379a7", "known_on": "2026-09-01", "effective_from": "2026-01-01", "effective_through": "2026-12-31", "expected_allowed": "1000.00", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": [], "terms_complete": true, "rate_basis": "fixed_total_no_adjustments"}, "adjudication": {"source": "SYNTHETIC ERA line PATIENT-RESPONSIBILITY", "source_sha256": "028b07022996d9ca2e6cfdb30213031009cda933288f31cd710cf5353c7d6e38", "version": "1", "adjudicated_on": "2026-10-15", "known_on": "2026-10-16", "status": "final", "coordination_complete": true, "payer_role": "primary", "recoupment": false, "reversal": false, "allowed_amount": "1000.00", "payer_paid": "800.00", "patient_responsibility": "200.00", "service_date": "2026-10-01", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "cas": [{"group": "PR", "reason": "2", "amount": "200.00", "scope": "within_allowed"}, {"group": "CO", "reason": "45", "amount": "100.00", "scope": "outside_allowed"}], "denied": false, "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": [], "claim_id": "SYNTHETIC-CLAIM-PATIENT-RESPONSIBILITY", "line_id": "1", "source_line_reference": "SYNTHETIC-CLAIM-PATIENT-RESPONSIBILITY#service-line-1"}, "subsequent_adjustments": [], "filing_deadline": {"source": "SYNTHETIC filing clause PATIENT-RESPONSIBILITY", "source_sha256": "27f7c220583a76140bb89514d6324806558bd5d1f274702e364c9a55df4ac8df", "date": "2026-11-01", "known_on": "2026-09-01"}, "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": []}, {"claim_id": "SYNTHETIC-CLAIM-MISSING-CONTRACT", "line_id": "1", "service_date": "2026-10-01", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "contract": null, "adjudication": {"source": "SYNTHETIC ERA line MISSING-CONTRACT", "source_sha256": "d5ac364d871c7d759ebb3331898d19564eb21459413d7ebfc9e12aa0e648db8d", "version": "1", "adjudicated_on": "2026-10-15", "known_on": "2026-10-16", "status": "final", "coordination_complete": true, "payer_role": "primary", "recoupment": false, "reversal": false, "allowed_amount": "900.00", "payer_paid": "720.00", "patient_responsibility": "180.00", "service_date": "2026-10-01", "payer_id": "SYNTHETIC-PAYER", "site_id": "SYNTHETIC-SITE", "service_code": "J0000", "billing_unit": "one documented billing unit", "units": "10", "currency": "USD", "cas": [{"group": "PR", "reason": "2", "amount": "180.00", "scope": "within_allowed"}, {"group": "CO", "reason": "45", "amount": "100.00", "scope": "outside_allowed"}], "denied": false, "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": [], "claim_id": "SYNTHETIC-CLAIM-MISSING-CONTRACT", "line_id": "1", "source_line_reference": "SYNTHETIC-CLAIM-MISSING-CONTRACT#service-line-1"}, "subsequent_adjustments": [], "filing_deadline": {"source": "SYNTHETIC filing clause MISSING-CONTRACT", "source_sha256": "8e36b8ba4bceffcb526ca8b5425908c8910ee332fe5f7325452bf16e65f9ea3e", "date": "2026-12-01", "known_on": "2026-09-01"}, "plan_id": "SYNTHETIC-PLAN", "network_id": "SYNTHETIC-NETWORK", "modifiers": []}]}$fixture$,true);
select set_config('dt.fixture_rebates',$fixture${"as_of_date": "2026-11-04", "evidence_type": "synthetic", "warning_days": 14, "programs": [{"site": "SYNTHETIC-SITE-A", "supplier": "SYNTHETIC-SUPPLIER", "contract_id": "SYNTHETIC-CONTRACT-A", "ndc": "00069023801", "units_per_package": "10", "package_unit": "vial", "currency": "USD", "rebate_id": "SYNTHETIC-REBATE-A", "period_start": "2026-07-01", "period_end": "2026-09-30", "contract_source": "SYNTHETIC-CONTRACT-A#terms", "eligibility_source": "SYNTHETIC-ELIGIBILITY-A", "eligibility_confirmed": true, "eligibility_from": "2026-07-01", "eligibility_through": "2026-09-30", "terms_complete": true, "aggregate_commitment": "none", "minimum_paid_packages": "10", "tiers": [{"min_packages": "10", "max_packages": "100", "method": "per_package", "rate": "5.00"}], "deadline": "2026-11-10", "deadline_source": "SYNTHETIC-CONTRACT-A#filing", "expected_credit_by": "2026-11-01", "purchases": [{"site": "SYNTHETIC-SITE-A", "supplier": "SYNTHETIC-SUPPLIER", "contract_id": "SYNTHETIC-CONTRACT-A", "ndc": "00069023801", "units_per_package": "10", "package_unit": "vial", "currency": "USD", "purchase_id": "SYNTHETIC-LINE-A", "source_reference": "SYNTHETIC-INVOICE-A#line1", "purchased_on": "2026-08-15", "paid_on": "2026-09-01", "paid_packages": "20", "eligible_spend": "1000.00", "payment_source": "SYNTHETIC-PAYMENT-A", "eligibility_source": "SYNTHETIC-ELIGIBILITY-A", "eligible": true, "net_of_returns": true}], "claim": null, "credits": [], "receipts": []}, {"site": "SYNTHETIC-SITE-A", "supplier": "SYNTHETIC-SUPPLIER", "contract_id": "SYNTHETIC-CONTRACT-A", "ndc": "00069023801", "units_per_package": "10", "package_unit": "vial", "currency": "USD", "rebate_id": "SYNTHETIC-REBATE-B", "period_start": "2026-07-01", "period_end": "2026-09-30", "contract_source": "SYNTHETIC-CONTRACT-B#terms", "eligibility_source": "SYNTHETIC-ELIGIBILITY-B", "eligibility_confirmed": true, "eligibility_from": "2026-07-01", "eligibility_through": "2026-09-30", "terms_complete": true, "aggregate_commitment": "none", "minimum_paid_packages": "10", "tiers": [{"min_packages": "10", "max_packages": "100", "method": "per_package", "rate": "6.00"}], "deadline": "2026-10-15", "deadline_source": "SYNTHETIC-CONTRACT-B#filing", "expected_credit_by": "2026-11-01", "purchases": [{"site": "SYNTHETIC-SITE-A", "supplier": "SYNTHETIC-SUPPLIER", "contract_id": "SYNTHETIC-CONTRACT-A", "ndc": "00069023801", "units_per_package": "10", "package_unit": "vial", "currency": "USD", "purchase_id": "SYNTHETIC-LINE-B", "source_reference": "SYNTHETIC-INVOICE-B#line1", "purchased_on": "2026-08-15", "paid_on": "2026-09-01", "paid_packages": "20", "eligible_spend": "1000.00", "payment_source": "SYNTHETIC-PAYMENT-B", "eligibility_source": "SYNTHETIC-ELIGIBILITY-B", "eligible": true, "net_of_returns": true}], "claim": {"claim_id": "SYNTHETIC-CLAIM-B", "source_reference": "SYNTHETIC-SUBMISSION-B", "submitted_on": "2026-10-10", "amount": "120.00"}, "credits": [], "receipts": []}, {"site": "SYNTHETIC-SITE-A", "supplier": "SYNTHETIC-SUPPLIER", "contract_id": "SYNTHETIC-CONTRACT-A", "ndc": "00069023801", "units_per_package": "10", "package_unit": "vial", "currency": "USD", "rebate_id": "SYNTHETIC-REBATE-C", "period_start": "2026-07-01", "period_end": "2026-09-30", "contract_source": "SYNTHETIC-CONTRACT-C#terms", "eligibility_source": "SYNTHETIC-ELIGIBILITY-C", "eligibility_confirmed": true, "eligibility_from": "2026-07-01", "eligibility_through": "2026-09-30", "terms_complete": true, "aggregate_commitment": "none", "minimum_paid_packages": "10", "tiers": [{"min_packages": "10", "max_packages": "100", "method": "per_package", "rate": "5.00"}], "deadline": "2026-11-10", "deadline_source": "SYNTHETIC-CONTRACT-C#filing", "expected_credit_by": "2026-11-01", "purchases": [{"site": "SYNTHETIC-SITE-A", "supplier": "SYNTHETIC-SUPPLIER", "contract_id": "SYNTHETIC-CONTRACT-A", "ndc": "00069023801", "units_per_package": "10", "package_unit": "vial", "currency": "USD", "purchase_id": "SYNTHETIC-LINE-C", "source_reference": "SYNTHETIC-INVOICE-C#line1", "purchased_on": "2026-08-15", "paid_on": "2026-09-01", "paid_packages": "15", "eligible_spend": "1000.00", "payment_source": "SYNTHETIC-PAYMENT-C", "eligibility_source": "SYNTHETIC-ELIGIBILITY-C", "eligible": true, "net_of_returns": true}], "claim": {"claim_id": "SYNTHETIC-CLAIM-C", "source_reference": "SYNTHETIC-SUBMISSION-C", "submitted_on": "2026-10-10", "amount": "75.00"}, "credits": [{"credit_id": "SYNTHETIC-CREDIT-C", "claim_id": "SYNTHETIC-CLAIM-C", "source_reference": "SYNTHETIC-MEMO-C", "issued_on": "2026-10-20", "amount": "70.00"}], "receipts": [{"receipt_id": "SYNTHETIC-RECEIPT-C", "credit_id": "SYNTHETIC-CREDIT-C", "source_reference": "SYNTHETIC-RECEIPT-REPORT-C", "received_on": "2026-10-25", "amount": "70.00"}]}]}$fixture$,true);
do $$
declare clinic uuid:=current_setting('dt.clinic_a')::uuid; other uuid:=current_setting('dt.clinic_b')::uuid;
  staged jsonb; again jsonb; committed jsonb; bad jsonb; modified jsonb; rid uuid; kind text; source text; n integer;
begin
  perform pg_temp.assert_true(not has_function_privilege('authenticated','public.dt_audit(uuid,text,jsonb)','execute'),'audit helper not browser callable');
  staged:=public.stage_import(clinic,'cases','legacy.csv',E'case_id,ndc,hcpcs,package_units,units_per_administration,payer_allowed_per_unit,service_date\nLEGACY,00000111122,J0000,10,10,100,2026-10-01\n');
  perform pg_temp.assert_true(staged->>'status'='staged','legacy fixture stages');
  begin perform public.commit_import((staged->>'import_id')::uuid); raise exception 'Legacy missing source accepted';
    exception when object_not_in_prerequisite_state then null; end;
  perform pg_temp.assert_true((select count(*) from public.cases)=0,'legacy missing source rolls back records');
  insert into storage.objects(bucket_id,name) values('sources',clinic::text||'/'||(staged->>'import_id')||'/source.csv');
  perform pg_temp.assert_true(public.commit_import((staged->>'import_id')::uuid)->>'status'='committed','legacy commits after retention');

  perform pg_temp.assert_true(not has_function_privilege('service_role','public.dt_financial_object(jsonb,text,boolean)','execute'),'default service helper execute revoked');
  perform pg_temp.assert_true(not has_function_privilege('authenticated','public.dt_financial_json_guard(json,integer)','execute'),'JSON helper execute revoked');
  perform pg_temp.assert_true(not has_table_privilege('authenticated','public.financial_records','INSERT'),'no direct canonical writes');
  perform pg_temp.assert_true(not has_function_privilege('anon','public.stage_financial_import(uuid,text,text,text)','execute'),'anonymous staging RPC denied');
  perform pg_temp.assert_true(not has_table_privilege('service_role','public.financial_imports','UPDATE'),'no ambient service writes');
  begin perform public.dt_audit(clinic,'forged','{}'); raise exception 'Audit call unexpectedly allowed'; exception when insufficient_privilege then null; end;
  begin perform public.stage_financial_import(other,'cases','wrong.json',current_setting('dt.fixture_cases')); raise exception 'Other clinic stage allowed'; exception when insufficient_privilege then null; end;
  staged:=public.stage_financial_import(clinic,'cases','cases.json',current_setting('dt.fixture_cases'));
  perform pg_temp.assert_true(staged->>'status'='staged','canonical case fixture stages');
  perform pg_temp.assert_true(staged->>'validation_scope'='structure_only','structure only label');
  perform set_config('dt.cases_import',staged->>'import_id',true);
  perform pg_temp.assert_true((select source_text=current_setting('dt.fixture_cases') and source_sha256=encode(sha256(convert_to(source_text,'UTF8')),'hex') and normalized_sha256=encode(sha256(convert_to(normalized_payload::text,'UTF8')),'hex') from public.financial_imports where id=(staged->>'import_id')::uuid),'server source and normalized provenance hashes');
  again:=public.stage_financial_import(clinic,'cases','alias.json',(current_setting('dt.fixture_cases')::jsonb)::text);
  perform pg_temp.assert_true(again->>'import_id'=staged->>'import_id' and (again->>'duplicate')::boolean,'normalized whitespace/key-order alias dedup');
  perform pg_temp.assert_true(public.can_upload_source(clinic::text||'/'||(staged->>'import_id')||'/source.csv'),'canonical staged private upload');
  perform pg_temp.assert_true(not public.can_upload_source(other::text||'/'||(staged->>'import_id')||'/source.csv'),'private upload clinic isolation');
  perform pg_temp.assert_true(not public.can_upload_source('not-a-uuid/bad/file'),'invalid storage path safely denied');
  -- Direct RPC cannot bypass retention; failure leaves the batch retryable and atomic.
  begin
    perform public.commit_financial_import((staged->>'import_id')::uuid);
    raise exception 'Missing source accepted';
  exception when object_not_in_prerequisite_state then null; end;
  perform pg_temp.assert_true((select status='staged' from public.financial_imports where id=(staged->>'import_id')::uuid),'missing source remains retryable');
  perform pg_temp.assert_true((select count(*) from public.financial_records)=0,'missing source rolls back canonical inserts');
  perform pg_temp.assert_true(not public.can_upload_source(clinic::text||'/'||(staged->>'import_id')||'/extra/source.csv'),'extra path denied');
  perform pg_temp.assert_true(not public.can_upload_source(clinic::text||'/'||(staged->>'import_id')||'/source.json'),'wrong extension denied');
  committed:=pg_temp.commit_with_source((staged->>'import_id')::uuid);
  perform pg_temp.assert_true(committed->>'status'='committed','canonical case fixture commits');
  perform pg_temp.assert_true(pg_temp.commit_with_source((staged->>'import_id')::uuid)=committed,'commit idempotence');
  perform pg_temp.assert_true(not public.can_upload_source(clinic::text||'/'||(staged->>'import_id')||'/source.csv'),'committed source cannot upload');
  perform pg_temp.assert_true(public.can_read_source(clinic::text||'/'||(staged->>'import_id')||'/source.csv'),'committed source readable by member');
  delete from storage.objects where bucket_id='sources' and name=clinic::text||'/'||(staged->>'import_id')||'/source.csv';
  update storage.objects set name=name||'.tampered' where bucket_id='sources' and name=clinic::text||'/'||(staged->>'import_id')||'/source.csv';
  perform pg_temp.assert_true(exists(select 1 from storage.objects where bucket_id='sources' and name=clinic::text||'/'||(staged->>'import_id')||'/source.csv'),'retained source cannot be deleted or renamed');

  foreach kind in array array['quotes','outcomes','invoice','underpayments','rebates'] loop
    source:=current_setting('dt.fixture_'||kind);
    staged:=public.stage_financial_import(clinic,kind,kind||'.json',source);
    perform pg_temp.assert_true(staged->>'status'='staged',kind||' canonical fixture stages: '||staged::text);
    committed:=pg_temp.commit_with_source((staged->>'import_id')::uuid);
    perform pg_temp.assert_true(committed->>'status'='committed',kind||' canonical fixture commits: '||committed::text);
  end loop;
  perform pg_temp.assert_true((select count(*) from public.financial_records fr where fr.kind='quotes' and payload->>'quote_id'='A')>1,'same quote ID accepted for different cases');
  -- New first row followed by an existing key must roll the whole batch back.
  modified:=jsonb_set(current_setting('dt.fixture_cases')::jsonb->0,'{case_id}','"ROLLBACK-NEW"');
  staged:=public.stage_financial_import(clinic,'cases','rollback.json',jsonb_build_array(modified,current_setting('dt.fixture_cases')::jsonb->0)::text);
  committed:=pg_temp.commit_with_source((staged->>'import_id')::uuid);
  perform pg_temp.assert_true(committed->>'status'='rejected','duplicate batch rejected');
  perform pg_temp.assert_true(not exists(select 1 from public.financial_records where record_key='ROLLBACK-NEW'),'batch first insert rolled back');
  -- Repeated keys within one new batch also roll back atomically.
  staged:=public.stage_financial_import(clinic,'cases','repeated-new.json',jsonb_build_array(modified,modified)::text);
  perform pg_temp.assert_true(pg_temp.commit_with_source((staged->>'import_id')::uuid)->>'status'='rejected','within-batch duplicate rejected');
  perform pg_temp.assert_true(not exists(select 1 from public.financial_records where record_key='ROLLBACK-NEW'),'within-batch duplicate leaves nothing');
  -- New synthetic cases allow independent outcome chronology failures.
  modified:=jsonb_set(current_setting('dt.fixture_cases')::jsonb->0,'{case_id}','"OUTCOME-TIMING"');
  staged:=public.stage_financial_import(clinic,'cases','timing-case.json',jsonb_build_array(modified)::text);
  perform pg_temp.assert_true(pg_temp.commit_with_source((staged->>'import_id')::uuid)->>'status'='committed','timing case committed');
  modified:=jsonb_set(current_setting('dt.fixture_quotes')::jsonb->0,'{case_id}','"OUTCOME-TIMING"');
  modified:=jsonb_set(modified,'{quoted_date}','"2026-10-06"');
  staged:=public.stage_financial_import(clinic,'quotes','timing-quote.json',jsonb_build_array(modified)::text);
  perform pg_temp.assert_true(pg_temp.commit_with_source((staged->>'import_id')::uuid)->>'status'='committed','future-known quote retained as structurally valid evidence');
  modified:=jsonb_set(current_setting('dt.fixture_outcomes')::jsonb->0,'{case_id}','"OUTCOME-TIMING"');
  staged:=public.stage_financial_import(clinic,'outcomes','unknown-at-decision.json',jsonb_build_array(modified)::text);
  perform pg_temp.assert_true(pg_temp.commit_with_source((staged->>'import_id')::uuid)->>'status'='rejected','completed outcome must use quote known at decision');
  modified:=jsonb_set(modified,'{outcome_date}','"2026-10-14"');
  modified:=jsonb_set(modified,'{collections_complete}','false');
  staged:=public.stage_financial_import(clinic,'outcomes','before-service.json',jsonb_build_array(modified)::text);
  perform pg_temp.assert_true(pg_temp.commit_with_source((staged->>'import_id')::uuid)->>'status'='rejected','outcome must not precede service even if incomplete');
  modified:=jsonb_set(modified,'{outcome_date}','"2026-11-01"');
  modified:=jsonb_set(modified,'{observed_quote_id}','"UNKNOWN"');
  staged:=public.stage_financial_import(clinic,'outcomes','missing-observed-quote.json',jsonb_build_array(modified)::text);
  perform pg_temp.assert_true(pg_temp.commit_with_source((staged->>'import_id')::uuid)->>'status'='rejected','outcome requires exact observed quote');
  -- NDC mismatch and missing relationship are checked at commit, not waved through.
  modified:=jsonb_set(current_setting('dt.fixture_quotes')::jsonb->0,'{quote_id}','"NDC-MISMATCH"');
  modified:=jsonb_set(modified,'{ndc}','"99999999999"');
  staged:=public.stage_financial_import(clinic,'quotes','ndc.json',jsonb_build_array(modified)::text);
  perform pg_temp.assert_true(staged->>'status'='staged','valid shape stages before relationship check');
  perform pg_temp.assert_true(pg_temp.commit_with_source((staged->>'import_id')::uuid)->>'status'='rejected','NDC mismatch rejected');
  modified:=jsonb_set(current_setting('dt.fixture_quotes')::jsonb->0,'{case_id}','"MISSING-CASE"');
  staged:=public.stage_financial_import(clinic,'quotes','missing.json',jsonb_build_array(modified)::text);
  perform pg_temp.assert_true(pg_temp.commit_with_source((staged->>'import_id')::uuid)->>'status'='rejected','missing case rejected');
  -- Recursive duplicate keys must not be erased by jsonb.
  bad:=public.stage_financial_import(clinic,'underpayments','duplicate.json','{"as_of":"2026-11-01","evidence_type":"synthetic","lines":[{"contract":{"units":"1","units":"2"}}]}');
  perform pg_temp.assert_true(bad->>'status'='rejected','recursive duplicate keys rejected');
  bad:=public.stage_financial_import(clinic,'cases','float.json',replace(current_setting('dt.fixture_cases'),'"100"','100.0'));
  perform pg_temp.assert_true(bad->>'status'='rejected','floating point money rejected');
  bad:=public.stage_financial_import(clinic,'cases','nan.json',replace(current_setting('dt.fixture_cases'),'"100"','"NaN"'));
  perform pg_temp.assert_true(bad->>'status'='rejected','NaN decimal string rejected');
  modified:=jsonb_set(current_setting('dt.fixture_cases')::jsonb,'{0,ndc}','"123"');
  perform pg_temp.assert_true(public.stage_financial_import(clinic,'cases','short-ndc.json',modified::text)->>'status'='rejected','NDC11 required');
  modified:=jsonb_set(current_setting('dt.fixture_cases')::jsonb,'{0,service_date}','"2026-02-30"');
  perform pg_temp.assert_true(public.stage_financial_import(clinic,'cases','bad-date.json',modified::text)->>'status'='rejected','real dates required');
  modified:=current_setting('dt.fixture_invoice')::jsonb||'{"unknown":true}';
  perform pg_temp.assert_true(public.stage_financial_import(clinic,'invoice','unknown.json',modified::text)->>'status'='rejected','unknown root rejected');
  modified:=jsonb_set(current_setting('dt.fixture_invoice')::jsonb,'{invoice,unknown}','true');
  perform pg_temp.assert_true(public.stage_financial_import(clinic,'invoice','unknown-nested.json',modified::text)->>'status'='rejected','unknown nested rejected');
  -- Financially inconsistent context is stored only as structure, never a financial pass.
  modified:=jsonb_set(current_setting('dt.fixture_invoice')::jsonb,'{invoice,currency}','"EUR"');
  staged:=public.stage_financial_import(clinic,'invoice','context-mismatch.json',modified::text);
  perform pg_temp.assert_true(staged->>'status'='staged' and staged->>'validation_scope'='structure_only','financial context is left to Python engine');
  begin perform public.stage_financial_import(clinic,'cases','huge.json',repeat('x',1048577)); raise exception 'Oversize input accepted'; exception when raise_exception then if sqlerrm='Oversize input accepted' then raise; end if; end;
  source:=(select jsonb_agg('{}'::jsonb)::text from generate_series(1,5001));
  perform pg_temp.assert_true(public.stage_financial_import(clinic,'cases','too-many-rows.json',source)->>'status'='rejected','more than 5000 rows rejected');
  begin
    insert into public.financial_records(clinic_id,kind,record_key,payload,import_id) values(clinic,'cases','FORGED','{}',current_setting('dt.cases_import')::uuid);
    raise exception 'Direct financial record insert allowed';
  exception when insufficient_privilege then null; end;
  -- Source references are mandatory, same-clinic and committed; snapshots stay unverified.
  rid:=public.save_financial_review(clinic,'{"financial_engine_status":"withheld"}','test-engine',repeat('a',64),repeat('b',64),array[current_setting('dt.cases_import')::uuid]);
  perform pg_temp.assert_true((select externally_verified=false from public.financial_reviews where id=rid),'review forced unverified');
  begin perform public.save_financial_review(clinic,'{"externally_verified":true}','test-engine',repeat('a',64),repeat('b',64),array[current_setting('dt.cases_import')::uuid]); raise exception 'Client verification accepted'; exception when raise_exception then if sqlerrm='Client verification accepted' then raise; end if; end;
  begin perform public.save_financial_review(clinic,'{"nested":{"externally_verified":true}}','test-engine',repeat('a',64),repeat('b',64),array[current_setting('dt.cases_import')::uuid]); raise exception 'Nested verification accepted'; exception when raise_exception then if sqlerrm='Nested verification accepted' then raise; end if; end;
  begin perform public.save_financial_review(clinic,'{}','test-engine',repeat('a',64),repeat('b',64),array[(staged->>'import_id')::uuid]); raise exception 'Staged source accepted'; exception when insufficient_privilege then null; end;
end $$;
-- Privacy minimization is enforced even when clients bypass browser validation.
do $$
declare cid uuid:=current_setting('dt.clinic_a')::uuid; staged jsonb; row public.financial_imports%rowtype;
begin
  staged:=public.stage_financial_import(cid,'underpayments','SENSITIVE-LOCAL-NAME.json','{"as_of":"2026-11-01","evidence_type":"synthetic","lines":[{"patient_name":"DO-NOT-RETAIN-SENTINEL"}]}');
  select * into row from public.financial_imports where id=(staged->>'import_id')::uuid;
  perform pg_temp.assert_true(row.status='rejected' and row.source_text='[Rejected source content omitted]' and row.normalized_payload is null,'rejected raw payload is not retained');
  perform pg_temp.assert_true(row.filename='underpayments.json' and row.diagnostics::text not like '%DO-NOT-RETAIN-SENTINEL%' and row.diagnostics::text like '%Patient-identifying fields%','patient field rejection without filename or value retention');
  staged:=public.stage_financial_import(cid,'cases','PRIVATE-NAME.csv','not json DO-NOT-RETAIN-SENTINEL');
  perform pg_temp.assert_true((select filename='cases.csv' and source_text='[Rejected source content omitted]' from public.financial_imports where id=(staged->>'import_id')::uuid),'malformed content omitted without parsing assumption');
  staged:=public.stage_import(cid,'cases','PRIVATE-NAME.csv',E'patient_name\nDO-NOT-RETAIN-SENTINEL\n');
  perform pg_temp.assert_true((select filename='cases.csv' and errors::text not like '%patient_name%' and errors::text not like '%DO-NOT-RETAIN-SENTINEL%' from public.imports where id=(staged->>'import_id')::uuid),'legacy rejected diagnostics omit untrusted headers');
  perform pg_temp.assert_true(not has_function_privilege('authenticated','public.dt_has_patient_identifier_key(jsonb,integer)','execute'),'privacy helper not exposed');
end $$;

-- Follow-through is a bounded human queue, not verification of recovery.
do $$
declare cid uuid:=current_setting('dt.clinic_a')::uuid; rid uuid; other_review uuid;
  task jsonb; again jsonb; changed jsonb; tid uuid; history_count integer;
begin
  rid:=public.save_financial_review(cid,'{"queue_test":true}','test-engine',repeat('a',64),repeat('b',64),array[current_setting('dt.cases_import')::uuid]);
  other_review:=public.save_financial_review(cid,'{"queue_test":"second"}','test-engine',repeat('a',64),repeat('b',64),array[current_setting('dt.cases_import')::uuid]);
  perform set_config('dt.task_review',rid::text,true);
  perform pg_temp.assert_true(not has_function_privilege('anon','public.create_follow_up_task(uuid,uuid,text,text,text,text,uuid)','execute'),'anonymous create denied');
  perform pg_temp.assert_true(not has_function_privilege('anon','public.update_follow_up_task(uuid,integer,text,uuid,text,text)','execute'),'anonymous update denied');
  perform pg_temp.assert_true(not has_function_privilege('anon','public.list_clinic_task_members(uuid)','execute'),'anonymous directory denied');
  perform pg_temp.assert_true(not has_table_privilege('anon','public.follow_up_tasks','SELECT'),'anonymous task read denied');
  perform pg_temp.assert_true(not has_table_privilege('service_role','public.follow_up_task_events','INSERT'),'ambient service event write denied');
  task:=public.create_follow_up_task(cid,rid,'underpayments:line-1','Review supporting terms','Synthetic follow-through','review/line-1',auth.uid());
  tid:=(task->>'task_id')::uuid;
  perform set_config('dt.task_id',tid::text,true);
  perform pg_temp.assert_true(task->>'revision'='1' and task->>'duplicate'='false','new task revision');
  perform pg_temp.assert_true((select created_by=auth.uid() and review_id=rid and not closure_verified from public.follow_up_tasks where id=tid),'creator and review recorded, closure unverified');
  again:=public.create_follow_up_task(cid,rid,'underpayments:line-1','Changed title','Changed description','different source',null);
  perform pg_temp.assert_true(again->>'task_id'=tid::text and again->>'duplicate'='true','stable finding key idempotency');
  perform pg_temp.assert_true((select title='Review supporting terms' and source_reference='review/line-1' and assigned_to=auth.uid() and revision=1 from public.follow_up_tasks where id=tid),'duplicate never mutates task or source');
  perform pg_temp.assert_true((select count(*) from public.follow_up_task_events where task_id=tid)=1,'duplicate emits no history');
  begin perform public.create_follow_up_task(cid,other_review,'underpayments:line-1','Other','Other','other-source',null); raise exception 'Crossreview key accepted'; exception when raise_exception then if sqlerrm='Crossreview key accepted' then raise; end if; end;
  begin perform public.create_follow_up_task(cid,rid,'bad-assignee','Other','Other','source','22222222-2222-4222-8222-222222222222'); raise exception 'Bad assignee accepted'; exception when insufficient_privilege then null; end;
  perform pg_temp.assert_true((select count(*) from public.list_clinic_task_members(cid))=1,'member directory scoped');
  changed:=public.update_follow_up_task(tid,1,'in_progress',null,'Requested contract terms','');
  perform pg_temp.assert_true(changed->>'revision'='2' and changed->>'status'='in_progress','revision increments');
  begin perform public.update_follow_up_task(tid,1,'dismissed',null,'stale','source'); raise exception 'Stale revision accepted'; exception when serialization_failure then null; end;
  begin perform public.update_follow_up_task(tid,2,'resolved',null,'','source'); raise exception 'Missing closure note accepted'; exception when raise_exception then if sqlerrm='Missing closure note accepted' then raise; end if; end;
  begin perform public.update_follow_up_task(tid,2,'dismissed',null,'reason',' '); raise exception 'Missing closure evidence accepted'; exception when raise_exception then if sqlerrm='Missing closure evidence accepted' then raise; end if; end;
  begin perform public.update_follow_up_task(tid,2,'bogus',null,'',''); raise exception 'Invalid status accepted'; exception when raise_exception then if sqlerrm='Invalid status accepted' then raise; end if; end;
  begin perform public.update_follow_up_task(tid,2,'in_progress','22222222-2222-4222-8222-222222222222','',''); raise exception 'Invalid updated assignee accepted'; exception when insufficient_privilege then null; end;
  perform pg_temp.assert_true((select revision=2 from public.follow_up_tasks where id=tid),'failed changes preserve revision');
  changed:=public.update_follow_up_task(tid,2,'resolved',auth.uid(),'Human reviewer reports completion','contract/SYNTHETIC-1');
  perform pg_temp.assert_true(changed->>'revision'='3' and changed->>'closure_verified'='false','closed task remains unverified');
  perform pg_temp.assert_true((select count(*) from public.follow_up_task_events where task_id=tid)=3,'one event per successful revision');
  perform pg_temp.assert_true((select previous_status='in_progress' and status='resolved' and actor=auth.uid() and assigned_to=auth.uid() and evidence_reference='contract/SYNTHETIC-1' from public.follow_up_task_events where task_id=tid and revision=3),'event captures actor, transition and evidence');
  begin insert into public.follow_up_task_events(task_id,clinic_id,actor,revision,event_type,status,note,evidence_reference) values(tid,cid,'22222222-2222-4222-8222-222222222222',4,'updated','open','',''); raise exception 'Spoofed event accepted'; exception when insufficient_privilege then null; end;
  begin update public.follow_up_task_events set note='tampered' where task_id=tid; raise exception 'Event update accepted'; exception when insufficient_privilege then null; end;
  begin delete from public.follow_up_task_events where task_id=tid; raise exception 'Event delete accepted'; exception when insufficient_privilege then null; end;
  begin update public.follow_up_tasks set closure_verified=true where id=tid; raise exception 'Direct task update accepted'; exception when insufficient_privilege then null; end;
  perform set_config('request.jwt.claim.sub','',true);
  begin perform public.update_follow_up_task(tid,3,'open',null,'',''); raise exception 'Unauthenticated update accepted'; exception when insufficient_privilege then null; end;
  perform set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',true);
end $$;

-- A second actual JWT principal sees no first-clinic rows and cannot commit its imports.
select set_config('request.jwt.claim.sub','22222222-2222-4222-8222-222222222222',true);
do $$
declare staged jsonb; cid uuid:=current_setting('dt.clinic_b')::uuid;
begin
  perform pg_temp.assert_true((select count(*) from storage.objects where bucket_id='sources')=0,'Storage RLS hides other clinic even with ambient policy');
  perform pg_temp.assert_true((select count(*) from public.financial_records)=0,'RLS records hide other clinic');
  perform pg_temp.assert_true((select count(*) from public.financial_imports)=0,'RLS imports hide other clinic');
  perform pg_temp.assert_true((select count(*) from public.financial_reviews)=0,'RLS reviews hide other clinic');
  perform pg_temp.assert_true((select count(*) from public.follow_up_tasks)=0,'RLS tasks hide other clinic');
  perform pg_temp.assert_true((select count(*) from public.follow_up_task_events)=0,'RLS events hide other clinic');
  begin perform public.update_follow_up_task(current_setting('dt.task_id')::uuid,3,'open',null,'',''); raise exception 'Crossclinic task update accepted'; exception when insufficient_privilege then null; end;
  begin perform public.create_follow_up_task(cid,current_setting('dt.task_review')::uuid,'foreign-review','Other','Other','source',null); raise exception 'Crossclinic review accepted'; exception when insufficient_privilege then null; end;
  begin perform public.create_follow_up_task(current_setting('dt.clinic_a')::uuid,current_setting('dt.task_review')::uuid,'nonmember','Other','Other','source',null); raise exception 'Nonmember task create accepted'; exception when insufficient_privilege then null; end;
  begin perform public.list_clinic_task_members(current_setting('dt.clinic_a')::uuid); raise exception 'Nonmember directory accepted'; exception when insufficient_privilege then null; end;

  begin perform pg_temp.commit_with_source(current_setting('dt.cases_import')::uuid); raise exception 'Cross-clinic commit allowed'; exception when insufficient_privilege then null; end;
  begin perform public.save_financial_review(cid,'{}','test-engine',repeat('a',64),repeat('b',64),array[current_setting('dt.cases_import')::uuid]); raise exception 'Cross-clinic source allowed'; exception when insufficient_privilege then null; end;
  perform pg_temp.assert_true(not public.can_read_source(current_setting('dt.clinic_a')||'/'||current_setting('dt.cases_import')||'/source.csv'),'private storage cross-clinic read denied');
  staged:=public.stage_financial_import(cid,'cases','same-keys.json',current_setting('dt.fixture_cases'));
  perform pg_temp.assert_true(pg_temp.commit_with_source((staged->>'import_id')::uuid)->>'status'='committed','same canonical keys isolated between clinics');
end $$;
reset role;
rollback;
\o
\echo Canonical database contract tests passed.
