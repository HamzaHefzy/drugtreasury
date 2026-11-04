"""Evidence inventory for a local clinic pilot; never a production readiness claim."""
from .algorithm import evaluate, backtest
from .invoice_variance import check_invoice
from .underpayments import review_underpayments
from .rebate_tracker import evaluate_rebates


def assess_readiness(overview, records=None):
    """Assess committed payloads, grouped by kind, without mutating inputs.

    The caller must enforce clinic membership and supply only committed records.
    Counts/import metadata alone never establish usable evidence. Eligibility means
    at least one supported unit can be reviewed; blockers expose incomplete units.
    """
    kinds = ('purchasing', 'outcome_validation', 'invoice', 'underpayments', 'rebates')
    gates = {kind: {'status': 'blocked', 'supported_units': 0,
                    'blocked_units': 0, 'blockers': []} for kind in kinds}
    warnings = ['Local pilot only; authentication, hosting, backups and access controls require operational review.',
                'Entered evidence is not independently verified; this report proves no savings, collections or market value.']
    imports = overview.get('imports', [])
    if any(item.get('status') == 'blocked' for item in imports):
        warnings.append('Blocked imports require correction before they can be committed.')
    if any(item.get('status') == 'validated' for item in imports):
        warnings.append('Validated previews are not committed evidence and are excluded.')
    if not overview.get('reviews'):
        warnings.append('No saved clinic review exists; generate and inspect a review after committing evidence.')
    result = {'gates': gates, 'operational_warnings': warnings,
              'source_verification': 'caller_supplied_unverified',
              'verified_market_value': False}
    if records is None:
        for gate in gates.values():
            gate['blockers'].append('Committed record payloads were not supplied; counts cannot establish evidence quality.')
        return result

    def block(kind, message, count=1):
        gates[kind]['blocked_units'] += count
        if message not in gates[kind]['blockers']:
            gates[kind]['blockers'].append(message)

    cases = {row['case_id']: row for row in records.get('cases', [])}
    quotes = records.get('quotes', [])
    joined = {}
    for identity, case in cases.items():
        joined[identity] = {**case, 'quotes': [dict(q) for q in quotes if q.get('case_id') == identity]}
        if not joined[identity]['quotes']:
            block('purchasing', 'Cases need matching supplier quotes.')
            continue
        try:
            evaluate(joined[identity])
            gates['purchasing']['supported_units'] += 1
        except (ValueError, TypeError, KeyError, ArithmeticError):
            block('purchasing', 'Case and quote evidence failed purchasing validation.')
    if not cases:
        block('purchasing', 'Import cases and matching supplier quotes.', 0)
    if any(q.get('case_id') not in cases for q in quotes):
        block('purchasing', 'Quotes reference missing cases.')

    outcomes = records.get('outcomes', [])
    for row in outcomes:
        if row.get('collections_complete') not in (True, 'true', 'True'):
            block('outcome_validation', 'Complete collections evidence is required before outcome scoring.')
            continue
        case = joined.get(row.get('case_id'))
        if case is None:
            block('outcome_validation', 'Outcomes reference missing cases.')
            continue
        try:
            backtest([{'case': case, **{k: v for k, v in row.items() if k != 'case_id'}, 'collections_complete': True}])
            gates['outcome_validation']['supported_units'] += 1
        except (ValueError, TypeError, KeyError, ArithmeticError):
            block('outcome_validation', 'Outcome evidence needs a matching observed quote, valid chronology and complete financial values.')
    missing = len(set(cases) - {row.get('case_id') for row in outcomes})
    if missing:
        block('outcome_validation', 'Cases lack observed outcomes.', missing)
    if not outcomes:
        block('outcome_validation', 'Import observed outcomes linked to cases and observed quotes.', 0)

    for kind, engine in (('invoice', check_invoice), ('underpayments', review_underpayments), ('rebates', evaluate_rebates)):
        requests = records.get(kind, [])
        if not requests:
            block(kind, {'invoice': 'Import selected purchase terms, eligibility and matching invoice evidence.',
                         'underpayments': 'Import claim lines, matching contract terms and final adjudication evidence.',
                         'rebates': 'Import rebate terms, eligibility, purchase and lifecycle evidence.'}[kind], 0)
        for request in requests:
            try:
                audit = engine(request)
                if kind == 'invoice':
                    supported = int(audit['status'] == 'checked' and not audit['issues'])
                    unsupported = 1 - supported
                elif kind == 'underpayments':
                    supported = audit['comparable_line_count']
                    unsupported = audit['manual_review_count']
                else:
                    supported = sum(bool(p['evidence_complete']) for p in audit['programs'])
                    unsupported = len(audit['programs']) - supported
                gates[kind]['supported_units'] += supported
                if unsupported or not supported:
                    block(kind, 'Evidence remains incomplete or requires manual review in the detailed audit.', max(unsupported, 1))
                if request.get('evidence_type') == 'synthetic':
                    message = 'Synthetic evidence is present; eligibility is for demonstration review only.'
                    if message not in warnings:
                        warnings.append(message)
            except (ValueError, TypeError, KeyError, AttributeError, ArithmeticError):
                block(kind, 'Evidence failed the detailed audit schema or validation checks.')
    for gate in gates.values():
        if gate['supported_units']:
            gate['status'] = 'eligible_for_review'
    return result
