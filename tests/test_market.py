import csv
import io
import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from drugtreasury.market import Registry,discover,parse_prices,monitor,next_quarter
class MarketTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.registry=Registry(str(Path(self.tmp.name)/'test.sqlite3'))
        with (Path(__file__).resolve().parents[1]/'data/public/cms_history.csv').open() as f:self.history=list(csv.DictReader(f))
    def tearDown(self):self.registry.close();self.tmp.cleanup()
    def archive(self,multiplier=1,dosage=None):
        from decimal import Decimal
        f=io.StringIO();writer=csv.writer(f);writer.writerow(['HCPCS Code','Payment Limit','HCPCS Code Dosage'])
        for r in self.history:
            if r['quarter']=='2026-10-01':writer.writerow([r['hcpcs'],str(Decimal(r['payment_limit'])*Decimal(str(multiplier))),dosage or r['dosage']])
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:z.writestr(zipfile.ZipInfo('section 508 Medicare Part B Payment Limit File test.csv',date_time=(2026,1,1,0,0,0)),f.getvalue())
        return out.getvalue()
    def seed(self):
        self.registry.capture(self.archive(),'https://www.cms.gov/files/zip/synthetic.zip','2026-10-01','2026-11-03T14:00:00+00:00')
    def test_initial_freeze_repeat_source_and_repeat_predictions_are_not_new_observations(self):
        self.seed();a=self.registry.freeze(self.history,'2026-11-03T14:01:00+00:00')
        self.assertEqual(a['created'],14);self.assertEqual(a['target_quarter'],'2027-01-01')
        self.assertFalse(self.registry.capture(self.archive(),'same URL','2026-10-01','2026-11-10T14:00:00+00:00')['new'])
        self.assertEqual(self.registry.freeze(self.history,'2026-11-10T14:01:00+00:00')['created'],0)
        r=self.registry.report();self.assertEqual(r['awaiting_outcomes'],14);self.assertEqual(r['scored_outcomes'],0);self.assertIsNone(r['metrics']['tail_warning']['recall'])
        self.assertEqual(self.registry.db.execute('SELECT count(*) FROM datasets').fetchone()[0],1)
    def test_known_target_blocks_retroactive_prediction(self):
        self.seed();self.registry.capture(self.archive('.9'),'synthetic target','2027-01-01','2026-12-15T12:00:00+00:00')
        r=self.registry.freeze(self.history,'2026-12-16T12:00:00+00:00');self.assertEqual(r['reason'],'target_already_observed')
        self.assertEqual(self.registry.report()['frozen_predictions'],0)
    def test_initial_outcome_is_stable_across_revisions_and_repeated_scoring(self):
        self.seed();self.registry.freeze(self.history,'2026-11-03T14:01:00+00:00')
        self.registry.capture(self.archive('.9'),'target first','2027-01-01','2026-12-15T12:00:00+00:00')
        self.assertEqual(self.registry.match_outcomes(),14);first=self.registry.report()
        self.registry.capture(self.archive('1.1'),'target revised','2027-01-01','2027-01-17T12:00:00+00:00')
        self.assertEqual(self.registry.match_outcomes(),14);self.assertEqual(self.registry.match_outcomes(),0)
        second=self.registry.report();self.assertEqual(first['metrics'],second['metrics']);self.assertEqual(second['scored_outcomes'],14)
        self.assertEqual(self.registry.db.execute('SELECT count(*) FROM outcomes').fetchone()[0],28)
    def test_unit_change_cannot_be_scored_as_a_price_decline(self):
        self.seed();self.registry.freeze(self.history,'2026-11-03T14:01:00+00:00')
        self.registry.capture(self.archive('.1',dosage='different unit'),'target','2027-01-01','2026-12-15T12:00:00+00:00')
        self.assertEqual(self.registry.match_outcomes(),0)
    def test_immutable_evidence_and_missing_or_mismatched_anchor(self):
        with self.assertRaises(ValueError):self.registry.freeze(self.history,'2026-11-03T14:01:00+00:00')
        self.seed();self.registry.freeze(self.history,'2026-11-03T14:01:00+00:00')
        with self.assertRaises(sqlite3.IntegrityError):self.registry.db.execute("DELETE FROM predictions")
        self.registry.db.rollback()
        with self.assertRaises(sqlite3.IntegrityError):self.registry.db.execute("UPDATE sources SET url='different'")
        changed=[dict(r) for r in self.history];next(r for r in changed if r['quarter']=='2026-10-01')['payment_limit']='999'
        with self.assertRaises(ValueError):self.registry.freeze(changed,'2026-11-03T15:01:00+00:00')
    def test_discovery_excludes_vaccines_crosswalk_and_transmittals(self):
        html='''<a href="/files/zip/october-2026-medicare-part-b-payment-limit-files-final.zip">October 2026 Medicare Part B Payment Limit Files</a><a href="/files/zip/october-2026-ndc-hcpcs-crosswalk-final.zip">October 2026 NDC-HCPCS crosswalk</a><a href="/files/zip/january-2027-vaccine-payment-limit.zip">January 2027 vaccine</a><a href="/files/document/january-2027.pdf">January 2027 ASP Pricing</a>'''
        links=discover(html);self.assertEqual(len(links),1);self.assertEqual(links[0]['quarter'],'2026-10-01')
        self.assertEqual(next_quarter('2026-10-01'),'2027-01-01')
        with self.assertRaises(ValueError):discover('<html>No usable data</html>')
    def test_network_failure_is_recorded_as_error_not_no_change(self):
        path=Path(self.tmp.name)/'monitor'
        with patch('drugtreasury.market.download',side_effect=OSError('offline')):
            with self.assertRaises(OSError):monitor(Path(__file__).resolve().parents[1]/'data/public/cms_history.csv',path)
        report=json.loads((path/'report.json').read_text());self.assertEqual(report['last_check']['status'],'error');self.assertEqual(report['frozen_predictions'],0)
    def test_multiple_protocols_do_not_inflate_current_protocol_score(self):
        self.seed();self.registry.freeze(self.history,'2026-11-03T14:01:00+00:00')
        with patch('drugtreasury.market.VERSION','next-test-protocol'):self.registry.freeze(self.history,'2026-11-04T14:01:00+00:00')
        self.registry.capture(self.archive('.9'),'target','2027-01-01','2026-12-15T12:00:00+00:00');self.registry.match_outcomes()
        r=self.registry.report();self.assertEqual(r['frozen_predictions'],28);self.assertEqual(r['unique_target_events'],14)
        self.assertEqual(r['metrics']['tail_warning']['scored'],14)
    def test_export_restore_checksum_and_no_overwrite(self):
        self.seed();self.registry.freeze(self.history,'2026-11-03T14:01:00+00:00')
        path=Path(self.tmp.name)/'snapshot.json';self.registry.export_state(path)
        other=Registry(str(Path(self.tmp.name)/'restored.sqlite3'))
        try:
            other.restore_state(path);self.assertEqual(other.report(),self.registry.report())
            with self.assertRaises(ValueError):other.restore_state(path)
        finally:other.close()
        doc=json.loads(path.read_text());doc['tables']['predictions'][0]['created_at']='2027-01-01';path.write_text(json.dumps(doc))
        other=Registry(str(Path(self.tmp.name)/'corrupt.sqlite3'))
        try:
            with self.assertRaises(ValueError):other.restore_state(path)
        finally:other.close()
    def test_failed_freeze_rolls_back_the_entire_batch(self):
        self.seed();changed=[dict(r) for r in self.history]
        last=max(r['hcpcs'] for r in changed)
        next(r for r in changed if r['quarter']=='2026-10-01' and r['hcpcs']==last)['payment_limit']='999'
        with self.assertRaises(ValueError):self.registry.freeze(changed,'2026-11-03T14:01:00+00:00')
        self.assertEqual(self.registry.report()['frozen_predictions'],0)
