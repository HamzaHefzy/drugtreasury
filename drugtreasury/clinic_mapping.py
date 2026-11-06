"""Explicit, stateless source CSV mapping; no inferred units or persistence."""
import csv
import hashlib
import io
import json
from datetime import datetime

from .clinic_imports import MAX_BYTES, validate_import
from .intake import CASE_FIELDS, QUOTE_FIELDS, OUTCOME_FIELDS

FIELDS = {'cases': CASE_FIELDS, 'quotes': QUOTE_FIELDS, 'outcomes': OUTCOME_FIELDS}
DATE_FORMATS = {'%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y%m%d'}
MAX_ROWS = 5000
ALIASES = {'case_id': {'caseid', 'case id', 'id'}, 'quote_id': {'quoteid', 'quote id'},
           'ndc': {'ndc11', 'ndc code'}, 'supplier': {'supplier name', 'vendor'}}


def _source_headers(header):
    if not header or any(not h.strip() for h in header) or len(set(header)) != len(header):
        raise ValueError('Source header must contain unique nonempty column names')
    allowed = {f for fields in FIELDS.values() for f in fields}
    allowed.update(alias for aliases in ALIASES.values() for alias in aliases)
    if any(h.strip().lower() not in allowed for h in header):
        raise ValueError('Source contains unsupported columns. Remove patient identifiers, notes and all other unsupported columns from the source file before continuing; ignoring or mapping them does not make the original safe to upload')


def inspect_clinic_csv(request):
    """Inspect headers locally; never return source data cells or persist content.

    Recognized headers are an input allowlist, not proof of deidentification.
    """
    output = dict(status='blocked', can_import=False, source_allowed=False,
                  headers=[], fields=[], suggestions=[], suggested_kind=None, diagnostics=[])
    try:
        if not isinstance(request, dict) or not {'csv', 'inspect'} <= set(request) or set(request) - {'csv', 'inspect', 'kind', 'delimiter'} or request['inspect'] is not True:
            raise ValueError('Supply csv, inspect:true and optional kind and delimiter')
        content, delimiter, kind = request['csv'], request.get('delimiter', ','), request.get('kind')
        if not isinstance(content, str) or len(content.encode('utf-8')) > MAX_BYTES:
            raise ValueError('CSV must be valid UTF-8 text of at most 1 MiB')
        if delimiter not in (',', '\t', ';', '|'):
            raise ValueError('Choose comma, tab, semicolon or pipe delimiter explicitly')
        if kind is not None and (not isinstance(kind, str) or kind not in FIELDS):
            raise ValueError('Choose cases, quotes or outcomes')
        reader = csv.reader(io.StringIO(content.removeprefix('\ufeff'), newline=''), delimiter=delimiter, strict=True)
        header = next(reader, [])
        _source_headers(header)
        output['headers'] = header
        # Recommend only a unique best header match; users must confirm the kind.
        matches = {k: suggest_columns(k, header) for k in FIELDS}
        scores = {k: len(v) for k, v in matches.items()}
        best = max(scores.values())
        winners = [k for k, score in scores.items() if score == best]
        suggested = winners[0] if best and len(winners) == 1 else None
        selected = kind or suggested
        output.update(status='inspected', source_allowed=True, suggested_kind=suggested,
                      fields=list(FIELDS[selected]) if selected else [],
                      suggestions=matches[selected] if selected else [])
    except (ValueError, TypeError, UnicodeError, csv.Error):
        output['diagnostics'].append({'row': 0, 'message': 'Check the file format and delimiter. Use only recognized financial columns; remove patient identifiers, notes and unsupported columns from the source before uploading. Header checks do not establish deidentification.'})
    return output


def _hash(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def _csv(fields, rows):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(fields)
    writer.writerows(rows)
    return stream.getvalue()


def suggest_columns(kind, headers):
    """Return review-only exact aliases; ambiguous targets receive no suggestion."""
    if kind not in FIELDS or not isinstance(headers, list) or any(not isinstance(h, str) for h in headers):
        return []
    aliases = ALIASES
    candidates = []
    for header in headers:
        key = header.strip().lower()
        targets = [f for f in FIELDS[kind] if key == f or key in aliases.get(f, set())]
        if len(targets) == 1:
            candidates.append({'source': header, 'canonical': targets[0],
                               'confidence': 'exact' if key == targets[0] else 'alias',
                               'requires_confirmation': True})
    return [c for c in candidates if sum(x['canonical'] == c['canonical'] for x in candidates) == 1]


def preview_clinic_csv(request):
    """Validate a complete explicitly mapped batch without saving it.

    Diagnostic rows are physical source lines at the end of each CSV record.
    Neither diagnostics nor lineage contain source cell values.
    """
    if isinstance(request, dict) and request.get('inspect') is True:
        return inspect_clinic_csv(request)
    output = {'can_import': False, 'status': 'blocked', 'rows': [], 'normalized_csv': None,
              'source_sha256': None, 'mapping_sha256': None, 'normalized_sha256': None,
              'row_count': 0, 'diagnostics': [], 'lineage': [], 'mapping_preview': []}

    def issue(row, message):
        output['diagnostics'].append({'row': row, 'message': message})

    try:
        if not isinstance(request, dict) or set(request) != {'kind', 'csv', 'mapping'}:
            raise ValueError('Supply exactly kind, csv and mapping')
        kind, content, mapping = request['kind'], request['csv'], request['mapping']
        if not isinstance(kind, str) or kind not in FIELDS:
            raise ValueError('Choose cases, quotes or outcomes')
        if not isinstance(content, str):
            raise ValueError('CSV content must be UTF-8 text')
        try:
            size = len(content.encode('utf-8'))
            output['source_sha256'] = _hash(content)
        except UnicodeError:
            raise ValueError('CSV content must be valid UTF-8 text') from None
        if size > MAX_BYTES:
            raise ValueError('Upload exceeds the 1 MiB limit')
        allowed = {'delimiter', 'columns', 'constants', 'ignored_columns', 'date_formats'}
        if not isinstance(mapping, dict) or set(mapping) - allowed:
            raise ValueError('Mapping contains unsupported fields')
        delimiter = mapping.get('delimiter', ',')
        columns = mapping.get('columns', {})
        constants = mapping.get('constants', {})
        ignored = mapping.get('ignored_columns', [])
        dates = mapping.get('date_formats', {})
        if delimiter not in (',', '\t', ';', '|'):
            raise ValueError('Choose comma, tab, semicolon or pipe delimiter explicitly')
        if any(not isinstance(obj, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in obj.items()) for obj in (columns, constants, dates)):
            raise ValueError('Columns, constants and date formats must be text-to-text objects')
        if not isinstance(ignored, list) or any(not isinstance(v, str) for v in ignored) or len(set(ignored)) != len(ignored):
            raise ValueError('Ignored columns must be a unique list of source headers')
        fields = FIELDS[kind]
        targets = list(columns.values()) + list(constants)
        if len(set(targets)) != len(targets):
            raise ValueError('Mapping collision: supply each canonical field once, by column or constant')
        if set(targets) != set(fields):
            raise ValueError('Map or supply a constant for exactly these fields: ' + ', '.join(fields))
        if any(k not in fields or not (k.endswith('_date') or k == 'valid_through') or v not in DATE_FORMATS for k, v in dates.items()):
            raise ValueError('Date formats must name a canonical date field and a supported explicit format')
        output['mapping_sha256'] = _hash(json.dumps({'delimiter': delimiter, 'columns': columns,
            'constants': constants, 'ignored_columns': sorted(ignored), 'date_formats': dates}, sort_keys=True, ensure_ascii=True))
        reader = csv.reader(io.StringIO(content.removeprefix('\ufeff'), newline=''), delimiter=delimiter, strict=True)
        header = next(reader, [])
        _source_headers(header)
        if set(columns) & set(ignored) or set(columns) | set(ignored) != set(header):
            raise ValueError('Explicitly map or ignore every source column exactly once; remove unknown mapping columns')
        output['mapping_preview'] = [{'canonical': f, 'source_column': next((h for h, target in columns.items() if target == f), None),
            'uses_constant': f in constants, 'date_format': dates.get(f)} for f in fields]
        normalized = []
        normalized_bytes = len(_csv(fields, []).encode('utf-8'))
        physical = {}
        for values in reader:
            line = reader.line_num
            if len(normalized) >= MAX_ROWS:
                issue(line, 'Batch exceeds 5000 data rows; split the export')
                break
            if len(values) != len(header):
                issue(line, 'Row has a different column count; check delimiter and CSV quoting')
                # Count malformed records against the same limit.
                normalized.append([''] * len(fields))
                physical[len(normalized) + 1] = line
                continue
            source = dict(zip(header, values))
            row = dict(constants)
            row.update({target: source[h] for h, target in columns.items()})
            for field, fmt in dates.items():
                try:
                    value = row[field].strip()
                    parsed = datetime.strptime(value, fmt)
                    if parsed.strftime(fmt) != value:
                        raise ValueError()
                    row[field] = parsed.date().isoformat()
                except ValueError:
                    issue(line, field + ': use the explicitly selected date format')
            normalized_values = [row[f] for f in fields]
            normalized_bytes += len(_csv([], [normalized_values]).encode('utf-8'))
            if normalized_bytes > MAX_BYTES:
                issue(line, 'Normalized batch exceeds 1 MiB; split the export or shorten constants')
                break
            normalized.append(normalized_values)
            physical[len(normalized) + 1] = line
            output['lineage'].append({'source_row': line, 'normalized_row': len(normalized) + 1})
        output['row_count'] = len(normalized)
        if not normalized:
            issue(1, 'Upload must contain at least one data row')
        if output['diagnostics']:
            return output
        canonical = _csv(fields, normalized)
        # Mapping/constants can expand a bounded upload; retain the canonical validator limit.
        validation = validate_import(kind, canonical)
        for diagnostic in validation['diagnostics']:
            message = diagnostic['message']
            # Canonical validation can include input in engine exceptions. Only expose
            # known structural messages; never relay arbitrary exception text.
            safe = ('Decision must precede service', 'Billable units exceed consumed units',
                    'Downside rate exceeds base rate', 'Duplicate record identifier; supply one record per identifier',
                    'quote dates: validity and availability must not precede quoted_date')
            if message not in safe:
                field = next((f for f in fields if message.startswith(f + ':')), None)
                message = ((field + ': ') if field else '') + 'Check required values, normalized identifiers, ISO dates and plain decimal units against the import guide'
            issue(physical.get(diagnostic['row'], 0), message)
        if validation['status'] == 'validated':
            output.update(can_import=True, status='validated', rows=validation['rows'],
                          normalized_csv=canonical, normalized_sha256=_hash(canonical))
    except UnicodeError:
        issue(0, 'Mapping constants must contain valid UTF-8 text')
    except (ValueError, TypeError, csv.Error) as exc:
        # Our ValueErrors are fixed messages; csv.Error text may include source data.
        issue(0, 'Malformed CSV; check quoting and delimiter' if isinstance(exc, csv.Error) else
              str(exc) if isinstance(exc, ValueError) else 'Invalid mapping types; review the mapping schema')
    return output
