"""Explicit contract scenarios; no inferred coverage, deductible or payment rules."""
import hashlib
import json
from datetime import date
from .algorithm import evaluate
from .core import hcpcs, number

FIELDS={'contract_id','payer_id','hcpcs','valid_from','valid_through','known_on','basis','rate',
        'payer_share','payer_collection_fraction','patient_collection_fraction',
        'downside_payer_collection_fraction','downside_patient_collection_fraction','source_reference'}
FRACTIONS=['payer_share','payer_collection_fraction','patient_collection_fraction',
           'downside_payer_collection_fraction','downside_patient_collection_fraction']


class ContractBook:
    def __init__(self,ledger):self.ledger=ledger

    def save(self,contract):
        if set(contract)!=FIELDS:raise ValueError('Contract fields must match documented schema')
        c=dict(contract)
        for key in ('contract_id','payer_id','source_reference'):
            if not isinstance(c[key],str) or not c[key].strip():raise ValueError('Contract identity and source required')
        if date.fromisoformat(c['valid_from'])>date.fromisoformat(c['valid_through']):raise ValueError('Invalid contract interval')
        date.fromisoformat(c['known_on'])
        c['hcpcs']=hcpcs(c['hcpcs'])
        if c['basis'] not in ('fixed_per_unit','cms_limit_multiplier'):raise ValueError('Unsupported rate basis')
        c['rate']=str(number(c['rate'],True))
        for field in FRACTIONS:
            value=number(c[field])
            if value>1:raise ValueError('Collection and payer-share fractions must be within [0,1]')
            c[field]=str(value)
        if number(c['downside_payer_collection_fraction'])>number(c['payer_collection_fraction']) or number(c['downside_patient_collection_fraction'])>number(c['patient_collection_fraction']):
            raise ValueError('Downside collections exceed base')
        self.ledger.post('contract:'+c['contract_id'],'payer_contract',c,[('contract_control','0','0')])
        return c

    def resolve(self,payer_id,code,service_date,decision_date,contract_id=None):
        date.fromisoformat(service_date);date.fromisoformat(decision_date)
        code=hcpcs(code)
        found=[]
        for row in self.ledger.db.execute("SELECT payload FROM events WHERE kind='payer_contract'"):
            c=json.loads(row['payload'])
            if c['payer_id']==payer_id and c['hcpcs']==code and c['valid_from']<=service_date<=c['valid_through'] and c['known_on']<=decision_date and (contract_id is None or c['contract_id']==contract_id):
                found.append(c)
        if len(found)!=1:raise ValueError('Missing or ambiguous effective-dated payer contract')
        return found[0]

    def rates(self,case):
        contract=self.resolve(case['payer_id'],case['hcpcs'],case['service_date'],case['decision_date'],case.get('contract_id'))
        allowed=number(contract['rate'])
        if date.fromisoformat(case['mapping_published_date'])>date.fromisoformat(case['decision_date']):
            raise ValueError('Mapping not known at decision time')
        from .core import ndc
        mapping=self.ledger.lookup('mappings','ndc',ndc(case['ndc']),case['service_date'],case.get('mapping_source_id'))
        if mapping['hcpcs']!=contract['hcpcs'] or number(case['units_per_package'],True)!=number(mapping['units_per_package'],True):
            raise ValueError('Contract code/package does not match selected NDC')
        evidence={'mapping_source_id':mapping['source_id'],'mapping_sha256':mapping['sha256']}
        if contract['basis']=='cms_limit_multiplier':
            if date.fromisoformat(case['price_published_date'])>date.fromisoformat(case['decision_date']):
                raise ValueError('CMS price not known at decision time')
            price=self.ledger.lookup('prices','hcpcs',contract['hcpcs'],case['service_date'],case.get('price_source_id'))
            allowed*=number(price['payment_limit'],True)
            evidence={**evidence,'price_source_id':price['source_id'],'price_sha256':price['sha256'],'price_origin':price['origin']}
        payer=number(contract['payer_share']);patient=1-payer
        base=allowed*(payer*number(contract['payer_collection_fraction'])+patient*number(contract['patient_collection_fraction']))
        downside=allowed*(payer*number(contract['downside_payer_collection_fraction'])+patient*number(contract['downside_patient_collection_fraction']))
        evidence={**evidence,'contract_id':contract['contract_id'],
            'source_reference':contract['source_reference'],'known_on':contract['known_on'],
            'contract_sha256':hashlib.sha256(json.dumps(contract,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
            'rate_basis':contract['basis'],'allowed_per_unit':str(allowed),
            'scope':'Explicit allowed-amount and collection scenarios; coverage/deductible verification remains external.'}
        return {'net_collectible_per_unit':str(base),'downside_net_collectible_per_unit':str(downside),
                'evidence':evidence}

    def evaluate(self,case):
        rates=self.rates(case)
        result=evaluate({**case,'net_collectible_per_unit':rates['net_collectible_per_unit'],
                         'downside_net_collectible_per_unit':rates['downside_net_collectible_per_unit']})
        result['contract_evidence']=rates['evidence']
        return result

    def portfolio(self,request):
        from .portfolio import plan_portfolio
        cases=[];evidence={}
        for case in request['cases']:
            rates=self.rates({**case,'decision_date':request['decision_date']})
            cases.append({**case,'net_collectible_per_unit':rates['net_collectible_per_unit'],
                          'downside_net_collectible_per_unit':rates['downside_net_collectible_per_unit']})
            evidence[case['case_id']]=rates['evidence']
        result=plan_portfolio({**request,'cases':cases})
        result['contract_evidence_by_case']=evidence
        return result
