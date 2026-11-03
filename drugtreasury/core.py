"""Exact decimal calculations; append-only, balanced SQLite journal."""
import csv
from contextlib import contextmanager
import hashlib
import io
import json
import re
import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path


from .arithmetic import number, money, ndc, hcpcs


SCHEMA = '''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS sources (
 id INTEGER PRIMARY KEY, kind TEXT NOT NULL, sha256 TEXT NOT NULL,
 origin TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,
 UNIQUE(kind,sha256,start,end));
CREATE TABLE IF NOT EXISTS prices (
 source_id INTEGER REFERENCES sources(id), hcpcs TEXT NOT NULL,
 payment_limit TEXT NOT NULL, PRIMARY KEY(source_id,hcpcs));
CREATE TABLE IF NOT EXISTS mappings (
 source_id INTEGER REFERENCES sources(id), ndc TEXT NOT NULL,
 hcpcs TEXT NOT NULL, units_per_package TEXT NOT NULL,
 PRIMARY KEY(source_id,ndc,hcpcs));
CREATE TABLE IF NOT EXISTS rejected_rows (
 source_id INTEGER REFERENCES sources(id), row_number INTEGER NOT NULL,
 raw_json TEXT NOT NULL, reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS remittance_registry (
 claim_id TEXT NOT NULL, line_id TEXT NOT NULL,
 event_id TEXT NOT NULL REFERENCES events(id), payload_sha256 TEXT NOT NULL,
 PRIMARY KEY(claim_id,line_id));
CREATE TABLE IF NOT EXISTS entries (
 event_id TEXT REFERENCES events(id), account TEXT NOT NULL,
 debit_cents INTEGER NOT NULL CHECK(debit_cents>=0),
 credit_cents INTEGER NOT NULL CHECK(credit_cents>=0));
'''


class Ledger:
    def __init__(self, path=':memory:'):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        for table in ('sources', 'prices', 'mappings', 'events', 'entries', 'rejected_rows', 'remittance_registry'):
            for action in ('UPDATE', 'DELETE'):
                self.db.execute(f'''CREATE TRIGGER IF NOT EXISTS immutable_{table}_{action}
                    BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'append-only'); END''')

    @contextmanager
    def atomic(self):
        self.db.execute("SAVEPOINT ledger_operation")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK TO ledger_operation")
            self.db.execute("RELEASE ledger_operation")
            raise
        else:
            self.db.execute("RELEASE ledger_operation")

    def close(self):
        self.db.close()

    def import_csv(self, path, kind, start, end, origin, quarantine=False):
        """Import normalized CMS CSV exports, including CMS column names/preamble.

        Crosswalk quantities must explicitly mean HCPCS units per purchased package.
        Conflicting releases remain visible and cause ambiguous lookup failure.
        """
        if kind not in ('prices', 'mappings'):
            raise ValueError('Unknown import kind')
        if date.fromisoformat(start) > date.fromisoformat(end):
            raise ValueError('Invalid date interval')
        raw = Path(path).read_bytes()
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = raw.decode('cp1252')
        rows = list(csv.reader(io.StringIO(text)))
        aliases = {
            'hcpcs': 'hcpcs', 'hcpcs code': 'hcpcs',
            'payment limit': 'payment_limit', 'payment allowance limits': 'payment_limit',
            'payment limit per unit': 'payment_limit', 'payment_limit': 'payment_limit',
            'ndc': 'ndc', 'ndc2': 'ndc', 'ndc code': 'ndc',
            'units_per_package': 'units_per_package',
            'billing units per package': 'units_per_package',
            'billunitspkg': 'units_per_package',
        }
        required = {'hcpcs', 'payment_limit'} if kind == 'prices' else {'ndc', 'hcpcs', 'units_per_package'}
        for i, row in enumerate(rows):
            header = [('hcpcs' if re.fullmatch(r'_\d{4}_code', c.strip().lower()) else aliases.get(c.strip().lower(), c.strip().lower())) for c in row]
            if required <= set(header):
                break
        else:
            raise ValueError(f'Missing columns: {sorted(required)}')
        parsed, rejected = [], []
        for row in rows[i + 1:]:
            if not any(c.strip() for c in row):
                continue
            if len(row) != len(header):
                raise ValueError('Malformed CSV row; normalize footnotes before importing')
            item = dict(zip(header, row))
            try:
                code = hcpcs(item['hcpcs'])
                if kind == 'prices':
                    parsed.append((code, str(number(item['payment_limit'].replace('$', '').replace(',', ''), True))))
                else:
                    parsed.append((ndc(item['ndc']), code, str(number(item['units_per_package'], True))))
            except ValueError as error:
                if not quarantine:
                    raise
                rejected.append((len(parsed) + len(rejected) + i + 2, json.dumps(item, sort_keys=True), str(error)))
        if not parsed:
            raise ValueError('Empty import')
        digest = hashlib.sha256(raw).hexdigest()
        with self.atomic():
            found = self.db.execute('SELECT id FROM sources WHERE kind=? AND sha256=? AND start=? AND end=?', (kind, digest, start, end)).fetchone()
            if found:
                return found['id']
            cursor = self.db.execute('INSERT INTO sources(kind,sha256,origin,start,end) VALUES(?,?,?,?,?)', (kind, digest, origin, start, end))
            source_id = cursor.lastrowid
            self.db.executemany("INSERT INTO rejected_rows VALUES(?,?,?,?)", [(source_id, *r) for r in rejected])
            placeholders = '?,?,?' if kind == 'prices' else '?,?,?,?'
            self.db.executemany(f'INSERT INTO {kind} VALUES({placeholders})', [(source_id, *r) for r in parsed])
        return source_id

    def lookup(self, table, key, value, service_date, source_id=None):
        date.fromisoformat(service_date)
        if (table, key) not in (('prices', 'hcpcs'), ('mappings', 'ndc')):
            raise ValueError('Invalid lookup')
        clause = ''
        params = [value, service_date, service_date]
        if source_id is not None:
            if isinstance(source_id, bool) or str(int(source_id)) != str(source_id) or int(source_id) <= 0:
                raise ValueError('Invalid source ID')
            clause = ' AND s.id=?'
            params.append(int(source_id))
        rows = self.db.execute(f'''SELECT t.*,s.origin,s.sha256,s.start,s.end FROM {table} t
            JOIN sources s ON s.id=t.source_id WHERE t.{key}=? AND s.start<=? AND s.end>=?''' + clause,
            params).fetchall()
        if len(rows) != 1:
            raise ValueError(f'Missing or ambiguous {table}: {value} on {service_date}')
        return dict(rows[0])

    def post(self, event_id, kind, payload, entries):
        if not event_id or not entries:
            raise ValueError('Event ID and entries required')
        normalized = []
        for account, debit, credit in entries:
            d, c = int(money(debit) * 100), int(money(credit) * 100)
            if not account or (d and c):
                raise ValueError('Invalid entry')
            normalized.append((account, d, c))
        if sum(e[1] - e[2] for e in normalized) != 0:
            raise ValueError('Unbalanced journal')
        encoded = json.dumps(payload, sort_keys=True, separators=(',', ':'))
        with self.atomic():
            prior = self.db.execute('SELECT kind,payload FROM events WHERE id=?', (event_id,)).fetchone()
            if prior:
                existing = [tuple(r) for r in self.db.execute('SELECT account,debit_cents,credit_cents FROM entries WHERE event_id=? ORDER BY rowid', (event_id,))]
                if tuple(prior) != (kind, encoded) or existing != normalized:
                    raise ValueError('Conflicting duplicate event')
                return False
            self.db.execute('INSERT INTO events VALUES(?,?,?)', (event_id, kind, encoded))
            self.db.executemany('INSERT INTO entries VALUES(?,?,?,?)', [(event_id, *e) for e in normalized])
        return True

    def invoice(self, item):
        date.fromisoformat(item['invoice_date'])
        normalized = dict(item, ndc=ndc(item['ndc']))
        number(item['packages'], True)
        total = money(number(item['packages'], True) * number(item['cost_per_package']))
        self.post(item['invoice_line_id'], 'invoice', normalized,
                  [('inventory', total, '0'), ('accounts_payable', '0', total)])
        return total

    def remittance(self, text, source_id):
        """Strict synthetic 835 subset: ST, CLP, SVC, CAS, DTM, REF, SE.

        Supports one ST/SE transaction, positive payments, service-level CAS,
        and REF*6R line IDs. Rejects production envelopes, reversals and PLB.
        """
        segments = [s.strip().split('*') for s in text.strip().split('~') if s.strip()]
        if not segments or segments[0][:2] != ['ST', '835'] or segments[-1][0] != 'SE':
            raise ValueError('Expected synthetic ST/SE 835 transaction')
        if int(segments[-1][1]) != len(segments) or segments[-1][2] != segments[0][2]:
            raise ValueError('Invalid transaction count/control')
        claim, lines, current = None, [], None
        for s in segments[1:-1]:
            if s[0] == 'CLP':
                if claim is not None or s[2] != '1':
                    raise ValueError('Only one positive primary claim supported')
                claim = s
            elif s[0] == 'SVC':
                if claim is None or not s[1].startswith('HC:'):
                    raise ValueError('Expected HCPCS service')
                current = {'hcpcs': hcpcs(s[1].split(':')[1]), 'charge': str(number(s[2])), 'paid': str(number(s[3])), 'units': str(number(s[5], True)), 'adjustments': []}
                lines.append(current)
            elif s[0] == 'CAS':
                if current is None or s[1] not in ('PR', 'CO', 'OA', 'PI') or (len(s)-2) % 3:
                    raise ValueError('Unsupported CAS')
                for i in range(2, len(s), 3):
                    current['adjustments'].append({'group': s[1], 'reason': s[i], 'amount': str(number(s[i+1]))})
            elif s[0] == 'REF' and s[1] == '6R' and current is not None:
                if 'line_id' in current:
                    raise ValueError('Duplicate line reference')
                current['line_id'] = s[2]
            elif s[0] == 'DTM' and s[1] == '472' and current is not None:
                current['service_date'] = date.fromisoformat(s[2]).isoformat()
            else:
                raise ValueError(f'Unsupported segment {s[0]}')
        if not claim or not lines:
            raise ValueError('Missing claim/services')
        if sum(number(l['charge']) for l in lines) != number(claim[3]) or sum(number(l['paid']) for l in lines) != number(claim[4]):
            raise ValueError('Claim totals disagree with services')
        if sum(number(a['amount']) for l in lines for a in l['adjustments'] if a['group']=='PR') != number(claim[5]):
            raise ValueError('Patient responsibility mismatch')
        if len({line.get('line_id') for line in lines}) != len(lines):
            raise ValueError('Duplicate service line reference in transaction')
        with self.atomic():
            for line in lines:
                if not {'line_id','service_date'} <= line.keys():
                    raise ValueError('Service date and line reference required')
                adjustment = sum((number(a['amount']) for a in line['adjustments']), Decimal(0))
                if number(line['charge']) != number(line['paid']) + adjustment:
                    raise ValueError('Unbalanced service adjudication')
                entries = [('payer_cash', line['paid'], '0'), ('billed_receivable', '0', line['charge'])]
                entries += [('patient_receivable' if a['group']=='PR' else 'adjustment_'+a['group']+'_'+a['reason'], a['amount'], '0') for a in line['adjustments']]
                encoded = json.dumps(line, sort_keys=True, separators=(',', ':'))
                digest = hashlib.sha256(encoded.encode()).hexdigest()
                registry = self.db.execute('SELECT event_id,payload_sha256 FROM remittance_registry WHERE claim_id=? AND line_id=?',
                                           (claim[1], line['line_id'])).fetchone()
                if registry:
                    if registry['payload_sha256'] != digest:
                        raise ValueError('Conflicting primary remittance; reversal/secondary workflow required')
                    line['event_id'] = registry['event_id']
                    continue
                suffix = ':' + claim[1] + ':' + line['line_id']
                legacy = [r for r in self.db.execute("SELECT id,payload FROM events WHERE kind='835_service'") if r['id'].endswith(suffix)]
                if len(legacy) > 1 or (legacy and legacy[0]['payload'] != encoded):
                    raise ValueError('Pre-existing duplicate/conflicting remittance requires reconciliation')
                event_id = legacy[0]['id'] if legacy else source_id + suffix
                self.post(event_id, '835_service', line, entries)
                self.db.execute('INSERT INTO remittance_registry VALUES(?,?,?,?)', (claim[1], line['line_id'], event_id, digest))
                line['event_id'] = event_id
        return lines


def margin(payment_limit, billing_units, cost_per_package, units_per_package,
           consumed_units, payer_cash='0', patient_cash='0', rebate_cash='0'):
    """Gross drug contribution only. Cash inputs are actual collections.

    No assumed patient collections or automatic ASP/sequestration multiplier.
    Consumed units must include any discarded inventory, billed or unbilled.
    """
    bill, consumed = number(billing_units, True), number(consumed_units, True)
    if bill > consumed:
        raise ValueError('Billed units exceed consumed inventory units')
    cost = money(number(cost_per_package) * consumed / number(units_per_package, True))
    benchmark = money(number(payment_limit) * bill)
    cash = money(number(payer_cash) + number(patient_cash) + number(rebate_cash))
    return {'cms_benchmark': str(benchmark), 'acquisition_cost': str(cost),
            'benchmark_contribution': str(benchmark-cost), 'collected_cash': str(cash),
            'cash_contribution': str(cash-cost), 'underwater_on_cash': cash < cost}
