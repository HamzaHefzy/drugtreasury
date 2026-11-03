"""Explicit, atomic supplier-export adapter; standard-library browser compatible."""
import csv
import hashlib
import io
import json
from datetime import datetime
from .intake import QUOTE_FIELDS
from .pilot import import_quotes

DATES = {'quoted_date', 'valid_through', 'available_date'}
DATE_FORMATS = {'%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y%m%d'}


def preview_export(request):
    """Return diagnostics/provenance; expose normalized_csv only for a valid batch."""
    result = {'can_import': False, 'diagnostics': [], 'preview': [],
              'source_rows': [], 'original_headers': [], 'source_row_count': 0,
              'source_sha256': None, 'mapping_sha256': None}

    def error(message, row=None):
        result['diagnostics'].append({'severity': 'error', 'source_row': row, 'message': message})

    try:
        if not isinstance(request, dict):
            raise ValueError('Request must be an object')
        source = request.get('csv')
        if not isinstance(source, str):
            raise ValueError('csv must be UTF-8 text')
        result['source_sha256'] = hashlib.sha256(source.encode('utf-8')).hexdigest()
        if len(source.encode('utf-8')) > 100000:
            raise ValueError('Source export must be at most 100 KB')
        mapping = request.get('mapping')
        if not isinstance(mapping, dict) or set(mapping) - {'columns', 'constants', 'ignored_columns', 'date_formats', 'delimiter'}:
            raise ValueError('Supply mapping with columns, constants, ignored_columns, date_formats and delimiter')
        result['mapping_sha256'] = hashlib.sha256(json.dumps(mapping, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()
        columns = mapping.get('columns', {})
        constants = mapping.get('constants', {})
        ignored = mapping.get('ignored_columns', [])
        formats = mapping.get('date_formats', {})
        delimiter = mapping.get('delimiter')
        if delimiter not in (',', ';', '\t', '|'):
            raise ValueError('Explicit delimiter required: comma, semicolon, tab or pipe')
        if not all(isinstance(x, dict) for x in (columns, constants, formats)) or not isinstance(ignored, list):
            raise ValueError('Invalid mapping containers')
        if not all(isinstance(k, str) and isinstance(v, str) for d in (columns, constants, formats) for k, v in d.items()) or not all(isinstance(x, str) for x in ignored):
            raise ValueError('Mapping keys, values and ignored columns must be strings')
        targets = list(columns.values()) + list(constants)
        if len(targets) != len(set(targets)) or set(targets) != set(QUOTE_FIELDS):
            raise ValueError('Every canonical field needs exactly one column or constant; unknown targets forbidden')
        if set(formats) - DATES or any(v not in DATE_FORMATS for v in formats.values()):
            raise ValueError('Date formats must use supported date fields and explicit supported formats')
        reader = csv.reader(io.StringIO(source.lstrip('\ufeff'), newline=''), delimiter=delimiter, strict=True)
        headers = next(reader, None)
        result['original_headers'] = headers or []
        if not headers or len(set(headers)) != len(headers) or any(not h.strip() for h in headers):
            raise ValueError('Missing, empty or duplicate original headers')
        if len(set(ignored)) != len(ignored) or set(columns) & set(ignored) or set(headers) != set(columns) | set(ignored):
            raise ValueError('Every original header must be explicitly mapped or ignored; unknown source columns forbidden')
        rows = []
        previous_line = reader.line_num
        for ordinal, values in enumerate(reader, 1):
            lineage = {'source_row': ordinal, 'source_line_start': previous_line + 1, 'source_line_end': reader.line_num}
            previous_line = reader.line_num
            result['source_rows'].append(lineage)
            result['source_row_count'] = ordinal
            if ordinal > 200:
                raise ValueError('At most two hundred source records allowed')
            if len(values) != len(headers):
                error('Malformed record: field count differs from original headers', ordinal)
                continue
            raw = dict(zip(headers, values))
            row = dict(constants)
            row.update({target: raw[column] for column, target in columns.items()})
            if any(not value.strip() for value in row.values()):
                error('Empty mapped field or constant', ordinal)
                continue
            try:
                for target in DATES:
                    value = row[target].strip()
                    fmt = formats.get(target, '%Y-%m-%d')
                    parsed = datetime.strptime(value, fmt)
                    if parsed.strftime(fmt) != value:
                        raise ValueError('Date must exactly match declared format')
                    row[target] = parsed.date().isoformat()
            except ValueError as exc:
                error('Invalid date: ' + str(exc), ordinal)
                continue
            rows.append(row)
            result['preview'].append({**lineage, 'values': row})
        if not result['source_row_count']:
            error('No source records')
        if result['diagnostics']:
            return result
        output = io.StringIO(newline='')
        writer = csv.DictWriter(output, fieldnames=QUOTE_FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        normalized = output.getvalue()
        # Existing importer deep-copies cases and evaluates the complete batch atomically.
        imported = import_quotes({'csv': normalized, 'cases': request['cases']})
        result.update(can_import=True, normalized_csv=normalized,
                      normalized_sha256=imported['file_sha256'], imported_quotes=imported['imported_quotes'])
    except (ValueError, TypeError, KeyError, csv.Error, UnicodeError, OverflowError) as exc:
        error(str(exc))
    return result
