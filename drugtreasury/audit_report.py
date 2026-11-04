"""Portable, read-only audit packet; lifecycle opportunities are never summed."""
from html import escape
import hashlib
import json
from .invoice_variance import check_invoice
from .underpayments import review_underpayments
from .rebate_tracker import evaluate_rebates


def assemble_audit(request):
    fields = {'report_id', 'prepared_for', 'evidence_type', 'invoice_checks', 'underpayments', 'rebates'}
    if not isinstance(request, dict) or set(request) != fields:
        raise ValueError('Audit fields do not match schema')
    for field in ('report_id', 'prepared_for'):
        if not isinstance(request[field], str) or not request[field].strip() or len(request[field]) > 200:
            raise ValueError('Supply a short report identity and practice label')
    if request['evidence_type'] not in ('synthetic', 'operator_entered'):
        raise ValueError('Unknown audit evidence type')
    if not isinstance(request['invoice_checks'], list) or not 1 <= len(request['invoice_checks']) <= 100:
        raise ValueError('Supply one to one hundred invoice checks')
    children = request['invoice_checks'] + [request['underpayments'], request['rebates']]
    for child in children:
        if not isinstance(child, dict) or (child.get('evidence_type') == 'synthetic') != (request['evidence_type'] == 'synthetic'):
            raise ValueError('Do not mix synthetic and entered evidence')
    raw = json.dumps(request, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return {
        'version': 'audit-packet-1', 'report_id': request['report_id'], 'prepared_for': request['prepared_for'],
        'evidence_type': request['evidence_type'], 'input_sha256': hashlib.sha256(raw.encode()).hexdigest(),
        'invoice_reports': [check_invoice(q) for q in request['invoice_checks']],
        'underpayment_report': review_underpayments(request['underpayments']),
        'rebate_report': evaluate_rebates(request['rebates']),
        'verified_recovery': '0.00', 'market_validated': False,
        'boundaries': [
            'Read-only checks of entered evidence; no supplier, payer or bank connection.',
            'Invoice discrepancies, allowed shortfalls and rebate lifecycle amounts are separate; no combined recovery total.',
            'Source references and digests do not independently authenticate documents.',
            'No order, claim, appeal, rebate submission or clinical decision is made.',
        ],
    }


def render_audit(report):
    """Standalone, escaped, printable HTML using the engine's returned amounts only."""
    e = lambda value: escape(str(value), quote=True)
    def table(headers, rows):
        return '<div class="scroll"><table><thead><tr>' + ''.join('<th>'+e(h)+'</th>' for h in headers) + '</tr></thead><tbody>' + ''.join('<tr>'+''.join('<td>'+e(v)+'</td>' for v in row)+'</tr>' for row in rows) + '</tbody></table></div>'
    invoices = table(['Invoice', 'Evidence status', 'Potential discrepancy', 'Issued credit', 'Remaining discrepancy'], [
        [r['invoice_reference'], r['status'], r['potential_overcharge'] or 'Withheld', r['documented_issued_credit'] or 'Withheld', r['remaining_potential_overcharge'] or 'Withheld']
        for r in report['invoice_reports']])
    u = report['underpayment_report']
    under = table(['Claim / line', 'Status', 'Potential allowed shortfall', 'Deadline', 'Review reasons'], [
        [str(r.get('claim_id'))+' / '+str(r.get('line_id')), r.get('status'), r.get('potential_underpayment') if r.get('potential_underpayment') is not None else 'Withheld', str(r.get('filing_deadline') or 'Not documented')+' · '+str(r.get('deadline_priority')), '; '.join(r.get('reasons', []))]
        for r in u['lines']])
    rebates = table(['Program', 'Administrative state', 'Potential earned', 'Claimed', 'Issued', 'Entered received', 'Next review'], [
        [r['rebate_id'], r['administrative_state'], r['potential_earned_amount'] if r['potential_earned_amount'] is not None else 'Withheld', r['documented_claimed_amount'], r['documented_issued_amount'], r['entered_received_amount'], '; '.join(a['detail'] for a in r['actions'])]
        for r in report['rebate_report']['programs']])
    label = 'FICTIONAL EXAMPLE · NOT CLINIC RESULTS' if report['evidence_type'] == 'synthetic' else 'ENTERED EVIDENCE · NOT EXTERNALLY VERIFIED'
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DrugTreasury audit packet</title><style>
body{font:16px/1.6 system-ui,sans-serif;color:#152e47;background:#fff;margin:0}main{max-width:1060px;margin:auto;padding:48px 28px}header{border-bottom:3px solid #1760a9;padding-bottom:24px}h1,h2{font-family:Georgia,serif;font-weight:400;line-height:1.15}h1{font-size:42px;margin:24px 0 12px}h2{font-size:28px;margin-top:44px}small,.note{color:#526477}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;vertical-align:top;padding:12px;border-bottom:1px solid #dce4ec}th{background:#f1f6fa}.scroll{overflow:auto}.notice{padding:16px 20px;background:#f1f6fa;border-left:3px solid #1760a9}.hash{font:11px/1.5 monospace;overflow-wrap:anywhere}footer{margin-top:40px;border-top:1px solid #dce4ec;padding-top:16px;font-size:13px}@media print{main{padding:10px}h2{break-after:avoid}tr{break-inside:avoid}.scroll{overflow:visible}table{font-size:10px}}</style><main><header><b>DrugTreasury</b><br><small>Independent practice financial review</small><h1>Purchase, payment &amp; rebate evidence.</h1><p>'''+e(report['prepared_for'])+' · '+e(report['report_id'])+'''</p></header><p class="notice">'''+label+'''<br>Amounts below are USD review figures, not verified recoveries. Lifecycle amounts overlap and must not be added.</p><h2>01 · Quote-to-invoice review</h2><p>Investigate documented all-in pricing differences. Issued credit is separate from bank-confirmed cash.</p>'''+invoices+'''<h2>02 · Contract-payment exceptions</h2><p>Compare documented contract allowance with the matched final adjudication. Patient responsibility is not a payer underpayment.</p>'''+under+'''<h2>03 · Rebate closeout</h2><p>Track entered terms, filing conditions, claims, credits and receipts as separate stages.</p>'''+rebates+'<footer><ul>'+''.join('<li>'+e(x)+'</li>' for x in report['boundaries'])+'</ul><p class="hash">Packet input SHA-256 '+e(report['input_sha256'])+'</p><p>Retain original source files and the paired JSON report for the full calculations, exceptions, source digests and deadlines. This packet is not accounting, legal or clinical approval.</p></footer></main></html>'
