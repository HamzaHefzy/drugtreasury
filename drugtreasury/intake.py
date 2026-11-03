"""CSV intake for a practice pilot, with explicit join keys and no patient fields."""
import csv
import json
from pathlib import Path
from .algorithm import evaluate, backtest

CASE_FIELDS = ['case_id','decision_date','service_date','ndc','billable_units','consumed_units',
               'units_per_package','available_inventory_units','inventory_cost_per_unit',
               'net_collectible_per_unit','downside_net_collectible_per_unit',
               'minimum_contribution','capital_limit']
QUOTE_FIELDS = ['case_id','quote_id','supplier','ndc','quoted_date','valid_through','available_date',
                'available_packages','landed_cost_per_package']
OUTCOME_FIELDS = ['case_id','observed_quote_id','outcome_date','collections_complete',
                  'actual_consumed_cost','actual_collected_revenue','cms_payment_limit']


def read_csv(path, fields):
    with Path(path).open(newline='',encoding='utf-8-sig') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames != fields:
            raise ValueError(f'Expected columns: {fields}')
        result=[]
        for row in reader:
            if None in row or any(value is None or not value.strip() for value in row.values()):
                raise ValueError('Incomplete or malformed CSV row')
            result.append({key:value.strip() for key,value in row.items()})
        return result


def run_pilot(cases_path,quotes_path,output_dir,outcomes_path=None):
    cases={}
    for row in read_csv(cases_path,CASE_FIELDS):
        if row['case_id'] in cases: raise ValueError('Duplicate case ID')
        cases[row['case_id']]={**row,'quotes':[]}
    if not cases: raise ValueError('No pilot cases')
    for row in read_csv(quotes_path,QUOTE_FIELDS):
        case_id=row.pop('case_id')
        if case_id not in cases: raise ValueError('Quote refers to unknown case')
        cases[case_id]['quotes'].append(row)
    decisions=[evaluate(case) for case in cases.values()]
    report=None
    if outcomes_path:
        records=[]
        for row in read_csv(outcomes_path,OUTCOME_FIELDS):
            case_id=row.pop('case_id')
            if case_id not in cases: raise ValueError('Outcome refers to unknown case')
            if row['collections_complete'].lower() not in ('true','false'):
                raise ValueError('collections_complete must be true or false')
            row['collections_complete']=row['collections_complete'].lower()=='true'
            records.append({'case':cases[case_id],**row})
        report=backtest(records)
    output=Path(output_dir);output.mkdir(parents=True,exist_ok=True)
    (output/'decisions.json').write_text(json.dumps(decisions,indent=2)+'\n')
    if report is not None:
        (output/'outcome_validation.json').write_text(json.dumps(report,indent=2)+'\n')
    return {'cases':len(cases),'output_dir':str(output),'outcomes_scored':report['cases'] if report else 0}
