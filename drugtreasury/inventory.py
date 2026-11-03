"""Explicit invoice-to-claim allocation; no inferred treatment or lot selection."""
import json
from datetime import date
from decimal import Decimal
from .core import hcpcs, money, number


class Inventory:
    def __init__(self, ledger):
        self.ledger = ledger

    def event(self, event_id, kind):
        row = self.ledger.db.execute('SELECT kind,payload FROM events WHERE id=?', (event_id,)).fetchone()
        if row is None or row['kind'] != kind:
            raise ValueError(f'Missing {kind}: {event_id}')
        return json.loads(row['payload'])

    def claims(self):
        return [json.loads(row['payload']) for row in self.ledger.db.execute(
            "SELECT payload FROM events WHERE kind='inventory_claim' ORDER BY id")]

    def receive(self, invoice_line_id):
        """Snapshot acquisition-date conversion. Invoice UOM must be a CMS package."""
        with self.ledger.atomic():
            invoice = self.event(invoice_line_id, 'invoice')
            mapping = self.ledger.lookup('mappings', 'ndc', invoice['ndc'], invoice['invoice_date'])
            units = number(invoice['packages'], True) * number(mapping['units_per_package'], True)
            total = money(number(invoice['packages'], True) * number(invoice['cost_per_package']))
            lot = {'invoice_line_id': invoice_line_id, 'ndc': invoice['ndc'],
                   'hcpcs': mapping['hcpcs'], 'received_date': invoice['invoice_date'],
                   'units': str(units), 'cost': str(total), 'mapping_source_id': mapping['source_id']}
            # Invoice already posted inventory/AP. Receipt registers quantity without double posting cost.
            self.ledger.post('receipt:'+invoice_line_id, 'inventory_receipt', lot,
                             [('inventory_quantity_control', '0', '0')])
            return lot

    def balance(self, invoice_line_id):
        lot = self.event('receipt:'+invoice_line_id, 'inventory_receipt')
        used, cost = Decimal(0), Decimal(0)
        for claim in self.claims():
            for allocation in claim['allocations']:
                if allocation['invoice_line_id'] == invoice_line_id:
                    used += number(allocation['consumed_units'])
                    cost += number(allocation['cost'])
        return {**lot, 'remaining_units': str(number(lot['units'])-used),
                'remaining_cost': str(number(lot['cost'])-cost)}

    def claim(self, claim_id, line_id, service_date, code, billed_units, charge, allocations):
        """Book a claim and explicit consumption, including unbilled discarded units.

        Cost allocations use cumulative cent rounding so the final unit exhausts
        the invoice's recorded inventory value exactly.
        """
        date.fromisoformat(service_date)
        code = hcpcs(code)
        billed = number(billed_units, True)
        charged = money(charge)
        if not claim_id or not line_id or not allocations:
            raise ValueError('Claim, line and allocations required')
        requested = []
        for allocation in allocations:
            requested.append({'invoice_line_id': allocation['invoice_line_id'],
                              'consumed_units': str(number(allocation['consumed_units'], True))})
        requested.sort(key=lambda x: x['invoice_line_id'])
        if len({a['invoice_line_id'] for a in requested}) != len(requested):
            raise ValueError('Duplicate invoice allocation')
        identity = json.dumps([claim_id,line_id], separators=(',', ':'))
        event_id = 'claim:'+identity
        intent = {'claim_id': claim_id, 'line_id': line_id, 'service_date': service_date,
                  'hcpcs': code, 'billed_units': str(billed), 'charge': str(charged),
                  'requested_allocations': requested}
        with self.ledger.atomic():
            prior = self.ledger.db.execute('SELECT kind,payload FROM events WHERE id=?', (event_id,)).fetchone()
            if prior:
                payload = json.loads(prior['payload'])
                if prior['kind'] != 'inventory_claim' or payload['intent'] != intent:
                    raise ValueError('Conflicting duplicate claim')
                return payload
            resolved, total_units, total_cost = [], Decimal(0), Decimal(0)
            for allocation in requested:
                lot = self.balance(allocation['invoice_line_id'])
                if lot['hcpcs'] != code or lot['received_date'] > service_date:
                    raise ValueError('Inventory code/date does not match claim')
                # Verify that this NDC still maps to the billed code on service date.
                mapping = self.ledger.lookup('mappings','ndc',lot['ndc'],service_date)
                if mapping['hcpcs'] != code:
                    raise ValueError('Service-date mapping does not match claim')
                consumed = number(allocation['consumed_units'], True)
                remaining = number(lot['remaining_units'])
                if consumed > remaining:
                    raise ValueError('Insufficient inventory')
                original_units, original_cost = number(lot['units'], True), number(lot['cost'])
                used_before = original_units-remaining
                cost_before = original_cost-number(lot['remaining_cost'])
                cost = money(original_cost*(used_before+consumed)/original_units)-cost_before
                resolved.append({**allocation, 'cost': str(cost), 'ndc': lot['ndc']})
                total_units += consumed
                total_cost += cost
            if billed > total_units:
                raise ValueError('Billed units exceed allocated consumption')
            price = self.ledger.lookup('prices','hcpcs',code,service_date)
            payload = {**intent, 'intent': intent, 'allocations': resolved,
                       'consumed_units': str(total_units), 'cost': str(total_cost),
                       'benchmark': str(money(number(price['payment_limit'])*billed)),
                       'price_source_id': price['source_id']}
            self.ledger.post(event_id, 'inventory_claim', payload,
                             [('billed_receivable',charged,'0'), ('drug_revenue','0',charged),
                              ('drug_cogs',total_cost,'0'), ('inventory','0',total_cost)])
            return payload

    def report(self, claim_id, line_id, remittance_event_id=None):
        identity = json.dumps([claim_id,line_id], separators=(',', ':'))
        claim = self.event('claim:'+identity, 'inventory_claim')
        result = {'claim_id': claim_id, 'line_id': line_id, 'cost': claim['cost'],
                  'cms_benchmark': claim['benchmark'],
                  'benchmark_contribution': str(Decimal(claim['benchmark'])-Decimal(claim['cost'])),
                  'remittance_status': 'unmatched', 'payer_cash': None,
                  'payer_cash_contribution': None, 'patient_receivable': None}
        if remittance_event_id is not None:
            service = self.event(remittance_event_id, '835_service')
            registered=self.ledger.db.execute('SELECT event_id FROM remittance_registry WHERE claim_id=? AND line_id=?',(claim_id,line_id)).fetchone()
            matches=(registered['event_id']==remittance_event_id) if registered else remittance_event_id.endswith(':'+claim_id+':'+line_id)
            if not matches:
                raise ValueError('Remittance claim/line identity mismatch')
            if (service['line_id'],service['hcpcs'],service['service_date'],number(service['units']),money(service['charge'])) != (
                    line_id,claim['hcpcs'],claim['service_date'],number(claim['billed_units']),money(claim['charge'])):
                raise ValueError('Remittance does not match claim')
            patient = sum((number(a['amount']) for a in service['adjustments'] if a['group']=='PR'), Decimal(0))
            result.update(remittance_status='matched', payer_cash=str(money(service['paid'])),
                          payer_cash_contribution=str(money(service['paid'])-Decimal(claim['cost'])),
                          patient_receivable=str(money(patient)))
        return result
