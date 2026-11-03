"""Persistent scheduled-treatment margin monitoring with material-change alerts."""
import hashlib
import json
from decimal import Decimal
from .algorithm import evaluate, evaluate_published_cms
from .core import number


class Monitor:
    def __init__(self,ledger):
        self.ledger=ledger

    def scan(self,run_id,cases,material_change='25.00'):
        """Snapshot inputs and alert only on a changed risk state or material decline.

        This records a signal for human review. It never orders drugs, changes
        treatment, or sends external notifications. Inputs require practice-owned
        quotes and independently reserved inventory for each scheduled case.
        """
        if not run_id or not cases: raise ValueError('Run ID and scheduled cases required')
        threshold=number(material_change,True)
        case_ids=[c['case_id'] for c in cases]
        if len(set(case_ids))!=len(case_ids):raise ValueError('Duplicate scheduled case')
        request={'cases':sorted(cases,key=lambda c:c['case_id']),'material_change':str(threshold)}
        digest=hashlib.sha256(json.dumps(request,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        with self.ledger.atomic():
            prior=self.ledger.db.execute('SELECT kind,payload FROM events WHERE id=?',('monitor:'+run_id,)).fetchone()
            if prior:
                prior_data=json.loads(prior['payload'])
                if prior['kind']!='monitor_run' or prior_data['input_sha256']!=digest:
                    raise ValueError('Conflicting duplicate monitoring run')
                return {**prior_data,'replayed':True,'alerts':[]}
            previous={}
            for row in self.ledger.db.execute("SELECT payload FROM events WHERE kind='monitor_run' ORDER BY rowid DESC"):
                for report in json.loads(row['payload'])['reports']:
                    previous.setdefault(report['case_id'],report)
            reports=[];alerts=[]
            for case in request['cases']:
                report=(evaluate_published_cms(self.ledger,case) if 'collection_fraction' in case else evaluate(case))
                review_quote_id=report['recommended_quote_id'] or report['best_obtainable_quote_id']
                recommended=next((q for q in report['quotes'] if q['quote_id']==review_quote_id),None)
                report['review_quote_id']=review_quote_id
                report['selected_base_contribution']=recommended['base_contribution'] if recommended else None
                report['selected_downside_contribution']=recommended['downside_contribution'] if recommended else None
                report['selected_base_economic_contribution']=recommended['base_economic_contribution'] if recommended else None
                report['selected_downside_economic_contribution']=recommended['downside_economic_contribution'] if recommended else None
                old=previous.get(case['case_id'])
                risk=report['decision']=='manual_review'
                old_risk=old is not None and old['decision']=='manual_review'
                reasons=sorted({reason for q in report['quotes'] for reason in q['reasons']})
                old_reasons=sorted({reason for q in old['quotes'] for reason in q['reasons']}) if old else []
                kind=None
                if risk and (old is None or not old_risk):kind='risk_started'
                elif risk and old_risk and reasons!=old_reasons:kind='risk_reasons_changed'
                elif not risk and old_risk:kind='risk_cleared'
                elif old and old['selected_base_contribution'] is not None and report['selected_base_economic_contribution'] is not None:
                    deterioration=Decimal(old.get('selected_base_economic_contribution',old['selected_base_contribution']))-Decimal(report['selected_base_economic_contribution'])
                    if deterioration>=threshold:kind='risk_deteriorated' if risk else 'contribution_deteriorated'
                if kind:
                    alerts.append({'case_id':case['case_id'],'kind':kind,'decision':report['decision'],
                        'recommended_quote_id':report['recommended_quote_id'],'review_quote_id':review_quote_id,
                        'base_contribution':report['selected_base_contribution'],
                        'downside_contribution':report['selected_downside_contribution'],
                        'base_economic_contribution':report['selected_base_economic_contribution'],
                        'downside_economic_contribution':report['selected_downside_economic_contribution'],
                        'reasons':reasons if risk else [], 'requires_human_review':True})
                reports.append(report)
            safe=[r for r in reports if r['decision']=='eligible_quote']
            result={'run_id':run_id,'input_sha256':digest,'replayed':False,'alerts':alerts,'reports':reports,
                    'summary':{'scheduled_cases':len(reports),'manual_review_cases':len(reports)-len(safe),
                        'purchase_cash_for_eligible_cases':str(sum((Decimal(next(q['purchase_cash'] for q in r['quotes'] if q['quote_id']==r['recommended_quote_id'])) for r in safe),Decimal(0))),
                        'base_contribution_for_eligible_cases':str(sum((Decimal(r['selected_base_contribution']) for r in safe),Decimal(0))),
                        'scope':'Sum of independently reserved case inputs; not a shared-inventory or shared-capital optimizer.'}}
            self.ledger.post('monitor:'+run_id,'monitor_run',result,[('monitor_control','0','0')])
            return result
