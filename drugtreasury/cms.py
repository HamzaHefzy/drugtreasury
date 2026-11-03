"""Import the relevant accessible CSV member of an official CMS ZIP download."""
import hashlib
import tempfile
import zipfile
from pathlib import Path


def import_zip(ledger, path, kind, start, end, origin):
    raw = Path(path).read_bytes()
    with zipfile.ZipFile(path) as archive:
        candidates = [name for name in archive.namelist() if name.lower().endswith('.csv') and (
            ('medicare part b payment limit file ' in name.lower()) if kind == 'prices'
            else ('asp ndc-hcpcs crosswalk' in name.lower()))]
        if len(candidates) != 1:
            raise ValueError('Expected exactly one CMS payment-limit or ASP crosswalk CSV')
        member = candidates[0]
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp)/'cms.csv'
            csv_path.write_bytes(archive.read(member))
            source_id = ledger.import_csv(csv_path, kind, start, end, origin+'#'+member, quarantine=True)
    count = ledger.db.execute(f'SELECT count(*) FROM {kind} WHERE source_id=?', (source_id,)).fetchone()[0]
    rejected = ledger.db.execute('SELECT row_number,raw_json,reason FROM rejected_rows WHERE source_id=?', (source_id,)).fetchall()
    return {'rejected_rows': [dict(r) for r in rejected], 'source_id': source_id, 'kind': kind, 'rows': count,
            'archive_sha256': hashlib.sha256(raw).hexdigest(), 'origin': origin,
            'member': member, 'effective_start': start, 'effective_end': end}
