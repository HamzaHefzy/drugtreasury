"""Stateless, atomic validation of clinic uploads before workspace staging."""
import csv
import hashlib
import io
import json
import re
from datetime import date
from decimal import Decimal, DecimalException

from .algorithm import evaluate
from .intake import CASE_FIELDS, QUOTE_FIELDS, OUTCOME_FIELDS
from .underpayments import review_underpayments, LINE_FIELDS, CONTRACT_FIELDS, ACTUAL_FIELDS
from .rebate_tracker import evaluate_rebates
from .invoice_variance import check_invoice, CONTEXT

MAX_BYTES = 1024 * 1024


def _day(value, field):
    try:
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError()
    except (ValueError, TypeError):
        raise ValueError(field + ': use YYYY-MM-DD') from None


def _decimal(value, field, positive=False, whole=False):
    if not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,6})?', value):
        raise ValueError(field + ': use a bounded nonnegative decimal (up to six decimal places)')
    amount = Decimal(value)
    if positive and amount == 0 or whole and amount != amount.to_integral_value():
        raise ValueError(field + ': use a ' + ('positive ' if positive else '') + ('whole number' if whole else 'number'))


def _identifier(value, field):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}', value):
        raise ValueError(field + ': use a nonempty identifier of up to 128 letters, digits, underscores, periods, colons or hyphens')


def _csv_row(kind, row):
    for key, value in row.items():
        if key.endswith('_id'):
            _identifier(value, key)
        if key.endswith('_date') or key == 'valid_through':
            _day(value, key)
    if 'ndc' in row and not re.fullmatch(r'[0-9]{11}', row['ndc']):
        raise ValueError('ndc: use exactly 11 normalized digits')
    if kind == 'cases':
        for field in CASE_FIELDS[4:]:
            _decimal(row[field], field, positive=field in ('billable_units', 'consumed_units', 'units_per_package'))
        try:
            evaluate({**row, 'quotes': []})
        except ValueError as exc:
            if str(exc) != 'At least one quote required':
                raise
    elif kind == 'quotes':
        if len(row['supplier']) > 500 or any(ord(c) < 32 for c in row['supplier']):
            raise ValueError('supplier: use nonempty text up to 500 characters')
        _decimal(row['available_packages'], 'available_packages', whole=True)
        _decimal(row['landed_cost_per_package'], 'landed_cost_per_package')
        if row['valid_through'] < row['quoted_date'] or row['available_date'] < row['quoted_date']:
            raise ValueError('quote dates: validity and availability must not precede quoted_date')
    else:
        if row['collections_complete'].lower() not in ('true', 'false'):
            raise ValueError('collections_complete: use true or false')
        row['collections_complete'] = row['collections_complete'].lower() == 'true'
        for field in OUTCOME_FIELDS[4:]:
            _decimal(row[field], field)


def _keys(obj, allowed):
    if not isinstance(obj, dict) or set(obj) - set(allowed):
        raise ValueError('Object contains unsupported fields or is not an object; use the published schema')


def _json_schema(kind, request):
    if kind == 'underpayments':
        _keys(request, {'as_of', 'evidence_type', 'lines'})
        for line in request.get('lines', []):
            _keys(line, LINE_FIELDS)
            for field, allowed in [('contract', CONTRACT_FIELDS), ('adjudication', ACTUAL_FIELDS),
                                   ('filing_deadline', {'date', 'known_on', 'source', 'source_sha256'})]:
                if field in line:
                    _keys(line[field], allowed)
            for obj in line.get('subsequent_adjustments', []):
                _keys(obj, {'adjustment_id', 'claim_id', 'line_id', 'adjudication_version', 'status', 'currency', 'source', 'source_sha256', 'effective_on', 'known_on', 'allowed_increase'})
            for obj in line.get('adjudication', {}).get('cas', []):
                _keys(obj, {'group', 'reason', 'amount', 'scope'})
    elif kind == 'invoice':
        _keys(request, {'evidence_type', 'selected_reference', 'purchase_eligibility', 'selected', 'invoice', 'credits'})
        common = set(CONTEXT) | {'source_reference', 'packages', 'unit_price', 'freight', 'fees', 'unconditional_discount', 'contingent_rebate'}
        _keys(request.get('selected'), common | {'kind', 'issued_on', 'effective_from', 'effective_through', 'tier_min_packages', 'tier_max_packages'})
        _keys(request.get('invoice'), common | {'purchase_date', 'invoice_date'})
        _keys(request.get('purchase_eligibility'), {'eligible', 'source_reference', 'basis', 'recorded_at', 'effective_from', 'effective_through'})
        for credit in request.get('credits', []):
            _keys(credit, {'source_reference', 'date', 'invoice_reference', 'currency', 'status', 'amount'})


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON keys are not permitted')
        result[key] = value
    return result


def _no_float(value):
    raise ValueError('Use decimal strings instead of JSON floating point or nonfinite numbers')


def validate_import(kind, content):
    """Return staged rows only when every row passes; never persist upload data.

    CSV diagnostics use physical line numbers (header is line 1); JSON uses row 1.
    Cross-file relationships are intentionally checked by the workspace.
    """
    output = {'status': 'blocked', 'row_count': 0, 'rows': [], 'diagnostics': [], 'source_sha256': None}
    if not isinstance(content, str):
        output['diagnostics'].append({'row': 0, 'message': 'Upload content must be text'})
        return output
    try:
        encoded = content.encode('utf-8')
    except UnicodeError:
        output['diagnostics'].append({'row': 0, 'message': 'Upload must contain valid UTF-8 text'})
        return output
    output['source_sha256'] = hashlib.sha256(encoded).hexdigest()
    if len(encoded) > MAX_BYTES:
        output['diagnostics'].append({'row': 0, 'message': 'Upload exceeds the 1 MiB limit'})
        return output
    rows = []
    try:
        if kind in ('cases', 'quotes', 'outcomes'):
            fields = {'cases': CASE_FIELDS, 'quotes': QUOTE_FIELDS, 'outcomes': OUTCOME_FIELDS}[kind]
            reader = csv.reader(io.StringIO(content.lstrip('\ufeff'), newline=''), strict=True)
            header = next(reader, [])
            if header != fields:
                raise ValueError('Use exactly these CSV columns in order: ' + ','.join(fields))
            seen = set()
            for values in reader:
                line = reader.line_num
                try:
                    if len(values) != len(fields) or any(not value.strip() for value in values):
                        raise ValueError('Every row must supply exactly one nonempty value per column')
                    row = dict(zip(fields, (value.strip() for value in values)))
                    _csv_row(kind, row)
                    identity = (row['case_id'], row['quote_id']) if kind == 'quotes' else row['case_id']
                    if identity in seen:
                        raise ValueError('Duplicate record identifier; supply one record per identifier')
                    seen.add(identity)
                    rows.append(row)
                except (ValueError, DecimalException) as exc:
                    output['diagnostics'].append({'row': line, 'message': str(exc)})
            if not rows and not output['diagnostics']:
                raise ValueError('Upload must contain at least one data row')
        elif kind in ('underpayments', 'rebates', 'invoice'):
            request = json.loads(content, object_pairs_hook=_pairs, parse_float=_no_float, parse_constant=_no_float)
            _json_schema(kind, request)
            result = {'underpayments': review_underpayments, 'rebates': evaluate_rebates, 'invoice': check_invoice}[kind](request)
            if kind == 'invoice' and result['issues']:
                raise ValueError('Invoice evidence has invalid or missing fields; review required fields, types and chronology')
            if kind == 'underpayments' and any(any(reason.startswith('invalid_or_missing_') or reason.startswith('unknown_') or reason.startswith('duplicate_') for reason in line['reasons']) for line in result['lines']):
                raise ValueError('Underpayment evidence has invalid, missing, duplicate or unsupported fields; review the published schema')
            if kind == 'rebates' and any(action['code'].startswith('duplicate_') for program in result['programs'] for action in program['actions']):
                raise ValueError('Duplicate rebate evidence identifiers')
            rows = [request]
            output['result'] = result
        else:
            raise ValueError('Unsupported import kind')
    except (ValueError, TypeError, KeyError, AttributeError, DecimalException, csv.Error, RecursionError, OverflowError):
        # JSON decoder and evidence engines may include raw input in their errors.
        message = 'Invalid upload; review the required schema, identifiers, dates and decimal strings'
        if kind in ('cases', 'quotes', 'outcomes'):
            message = 'Invalid CSV; use the exact required header and properly quoted, complete rows'
        output['diagnostics'].append({'row': 1, 'message': message})
    output['row_count'] = len(rows)
    if not output['diagnostics']:
        output.update(status='validated', rows=rows)
    else:
        output.pop('result', None)
    return output


def preview_clinic_import(request):
    """Validate source text and emit canonical JSON for hosted structural staging.

    Original-source hashing stays distinct from canonical JSON/database hashes.
    This never persists data or establishes external verification.
    """
    if not isinstance(request, dict) or set(request) != {'kind', 'content'}:
        raise ValueError('Supply exactly kind and content')
    kind, content = request['kind'], request['content']
    if not isinstance(kind, str):
        raise ValueError('Choose a supported record kind')
    result = validate_import(kind, content)
    result['canonical_content'] = None
    if result['status'] == 'validated':
        rows = result['rows']
        payload = rows if kind in ('cases', 'quotes', 'outcomes') else rows[0]
        result['canonical_content'] = json.dumps(payload, allow_nan=False, ensure_ascii=True)
    return result
