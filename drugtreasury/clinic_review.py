"""Stateless review of caller-authorized committed canonical clinic records.

This function validates evidence shape, not authorization or commitment in a DB.
Callers must load records and import identities from their authorized workspace.
"""
import csv
import hashlib
import io
import json
import re

from .algorithm import evaluate, backtest
from .clinic_imports import MAX_BYTES, validate_import
from .intake import CASE_FIELDS, QUOTE_FIELDS, OUTCOME_FIELDS

FIELDS = {'cases': CASE_FIELDS, 'quotes': QUOTE_FIELDS, 'outcomes': OUTCOME_FIELDS}
KINDS = set(FIELDS) | {'underpayments', 'rebates', 'invoice'}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _hash(value):
    return hashlib.sha256(_canonical(value).encode('utf-8')).hexdigest()


def _json_types(value, depth=0):
    if depth > 24:
        raise ValueError('Review nesting exceeds the supported limit')
    if isinstance(value, float) or not isinstance(value, (dict, list, str, int, bool, type(None))):
        raise ValueError('Use JSON values and decimal strings; floating point amounts are not supported')
    if isinstance(value, dict):
        if any(not isinstance(k, str) for k in value):
            raise ValueError('Object keys must be strings')
        for item in value.values():
            _json_types(item, depth+1)
    elif isinstance(value, list):
        if len(value) > 5000:
            raise ValueError('A review list exceeds 5000 entries')
        for item in value:
            _json_types(item, depth+1)


def _import_id(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}', value)


def review_clinic_records(request):
    """Return shared-engine results and exact input provenance, with no writes.

    Input: {financial_records:[{kind,payload,import_id}], source_imports:[id,...]}.
    Input rows must come from the caller's committed records, never browser drafts.
    """
    if not isinstance(request, dict) or set(request) != {'financial_records', 'source_imports'}:
        raise ValueError('Supply exactly financial_records and source_imports')
    _json_types(request)
    try:
        if len(_canonical(request).encode('utf-8')) > MAX_BYTES:
            raise ValueError('Review exceeds the 1 MiB limit')
    except UnicodeError:
        raise ValueError('Review must contain valid UTF-8 text') from None
    records, sources = request['financial_records'], request['source_imports']
    if not isinstance(records, list) or len(records) > 5000 or not isinstance(sources, list):
        raise ValueError('Use at most 5000 canonical records and an import ID list')
    if any(not _import_id(source) for source in sources) or len(set(sources)) != len(sources):
        raise ValueError('Source import IDs must be valid and unique')
    by_kind = {kind: [] for kind in KINDS}
    provenance, identities, nested_ids, import_kinds = [], set(), set(), {}
    for index, envelope in enumerate(records, 1):
        if not isinstance(envelope, dict) or set(envelope) != {'kind', 'payload', 'import_id'}:
            raise ValueError('Every record must contain exactly kind, payload and import_id')
        kind, payload, source = envelope['kind'], envelope['payload'], envelope['import_id']
        if not isinstance(kind, str) or kind not in KINDS or not isinstance(payload, dict) or not _import_id(source):
            raise ValueError('Record kind, payload object or import ID is invalid')
        if source in import_kinds and import_kinds[source] != kind:
            raise ValueError('A source import cannot represent multiple import kinds')
        import_kinds[source] = kind
        if kind in FIELDS:
            if set(payload) != set(FIELDS[kind]):
                raise ValueError('Canonical record fields must exactly match the selected import schema')
            for field, value in payload.items():
                if not isinstance(value, str) and not (kind == 'outcomes' and field == 'collections_complete' and type(value) is bool):
                    raise ValueError('Canonical CSV fields must be strings except the outcome completion boolean')
            identity = [payload['case_id'], payload['quote_id']] if kind == 'quotes' else payload['case_id']
        else:
            identity = _hash(payload)
            # Reject reused canonical audit identities across documents in this review.
            keys = []
            if kind == 'underpayments' and isinstance(payload.get('lines'), list):
                keys = [(line.get('claim_id'), line.get('line_id')) for line in payload['lines'] if isinstance(line, dict)]
            elif kind == 'rebates' and isinstance(payload.get('programs'), list):
                keys = [(program.get('rebate_id'),) for program in payload['programs'] if isinstance(program, dict)]
            elif kind == 'invoice' and isinstance(payload.get('invoice'), dict):
                keys = [(payload['invoice'].get('source_reference'),)]
            for key in keys:
                nested = (kind, _canonical(key))
                if nested in nested_ids:
                    raise ValueError('Duplicate canonical audit identity in review')
                nested_ids.add(nested)
        unique = (kind, _canonical(identity))
        if unique in identities:
            raise ValueError('Duplicate canonical record identity in review')
        identities.add(unique)
        provenance.append(dict(kind=kind, record_identity=identity, import_id=source, payload_sha256=_hash(payload)))
        by_kind[kind].append((payload, source))
    if set(sources) != set(import_kinds):
        raise ValueError('source_imports must exactly match the canonical records supplied')

    validated = {}
    for kind, fields in FIELDS.items():
        if not by_kind[kind]:
            validated[kind] = []
            continue
        stream = io.StringIO(newline='')
        writer = csv.writer(stream)
        writer.writerow(fields)
        for payload, _ in by_kind[kind]:
            writer.writerow([str(payload[f]).lower() if type(payload[f]) is bool else payload[f] for f in fields])
        checked = validate_import(kind, stream.getvalue())
        if checked['status'] != 'validated':
            raise ValueError(kind + ': canonical records failed schema, identifier, date or decimal validation')
        validated[kind] = checked['rows']
    audits = []
    for kind in ('underpayments', 'rebates', 'invoice'):
        for payload, source in by_kind[kind]:
            checked = validate_import(kind, _canonical(payload))
            if checked['status'] != 'validated':
                raise ValueError(kind + ': canonical audit evidence failed validation')
            audits.append(dict(kind=kind, import_id=source, payload_sha256=_hash(payload),
                               result=checked['result'], externally_verified=False))
    cases = {row['case_id']: {**row, 'quotes': []} for row in validated['cases']}
    for quote in validated['quotes']:
        if quote['case_id'] not in cases:
            raise ValueError('Quote references a missing case')
        if quote['ndc'] != cases[quote['case_id']]['ndc']:
            raise ValueError('Quote NDC must match its referenced case')
        cases[quote['case_id']]['quotes'].append({k: v for k, v in quote.items() if k != 'case_id'})
    pending, scored, decisions = [], [], []
    for outcome in validated['outcomes']:
        case = cases.get(outcome['case_id'])
        if case is None:
            raise ValueError('Outcome references a missing case')
        if outcome['outcome_date'] < case['service_date']:
            raise ValueError('Outcome date must not precede service date')
        if not any(q['quote_id'] == outcome['observed_quote_id'] for q in case['quotes']):
            raise ValueError('Outcome observed quote must exist for the same case')
        if outcome['collections_complete']:
            scored.append({'case': case, **{k: v for k, v in outcome.items() if k != 'case_id'}})
        else:
            pending.append(dict(case_id=outcome['case_id'], reason='collections_incomplete'))
    for case_id in sorted(cases):
        case = cases[case_id]
        case['quotes'].sort(key=lambda q: q['quote_id'])
        if case['quotes']:
            decisions.append(evaluate(case))
        else:
            pending.append(dict(case_id=case_id, reason='quotes_required'))
    return dict(version='clinic-review-shared-1', engine_version='clinic-review-shared-1', decisions=decisions, pending=pending,
        outcome_validation=backtest(scored) if scored else None, audits=audits,
        source_imports=sorted(sources), source_provenance=provenance, input_sha256=_hash(request),
        externally_verified=False, verified_market_value=False,
        source_authorization='caller_must_supply_authorized_committed_records',
        limitations=['No persistence or permission check is performed by this calculation.',
                     'Entered sources and outcomes are not independently verified; reports do not establish cash savings.'])
