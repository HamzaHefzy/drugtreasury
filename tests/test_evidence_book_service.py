"""Authenticated real-clock boundary for prospective, locally stored pilot evidence."""
from datetime import datetime, timedelta, timezone
import http.client
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

from drugtreasury.service import create_server

ROOT = Path(__file__).resolve().parents[1]
TOKEN = 'evidence-boundary-test-token-123456789'


class EvidenceBookServiceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.db = Path(self.directory.name) / 'evidence.sqlite3'
        self.server = create_server(str(self.db), TOKEN)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        now = datetime.now(timezone.utc)
        stamp = lambda hours: (now + timedelta(hours=hours)).isoformat()
        self.cycle = json.loads((ROOT / 'fixtures/pilot_value_example.json').read_text())
        self.cycle.update(cycle_id='future-http-cycle', cycle_started_at=stamp(1), cycle_ended_at=stamp(4))
        self.cycle['acceptance']['agreed_at'] = stamp(-1)
        row = self.cycle['purchases'][0]
        row.update(advice_at=stamp(2), executed_at=stamp(3))
        row['actual'].update(eligibility_effective_at=stamp(1), eligibility_expires_at=stamp(4))
        self.cycle['recovered_credits'] = []
        baseline = dict(row['counterfactual'])
        baseline.pop('recorded_at')
        self.intent = {'practice_id': 'synthetic-http-practice', 'event_id': row['event_id'],
                       'counterfactual': baseline, 'advice_at': row['advice_at']}

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=10)
        self.directory.cleanup()

    def post(self, endpoint, payload, token=TOKEN):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=10)
        headers = {'Content-Type': 'application/json'}
        if token is not None:
            headers['Authorization'] = 'Bearer ' + token
        try:
            connection.request('POST', '/v1/pilot-evidence/' + endpoint, json.dumps(payload), headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_authenticated_prospective_freeze_and_no_future_outcome(self):
        practice = {'practice_id': self.intent['practice_id']}
        self.assertEqual(self.post('report', practice, token=None)[0], 401)
        status, empty = self.post('report', practice)
        self.assertEqual(status, 200, empty)
        self.assertEqual(empty['cycles'], [])
        self.assertEqual(empty['intents'], [])
        self.assertEqual(self.post('intents', self.intent, token='wrong')[0], 401)
        status, frozen = self.post('intents', self.intent)
        self.assertEqual(status, 200, frozen)
        self.assertTrue(frozen['intent_id'])
        self.assertEqual(self.post('intents', self.intent), (200, frozen))
        status, report = self.post('report', practice)
        self.assertEqual(status, 200, report)
        self.assertEqual(len(report['intents']), 1)
        self.assertEqual(report['cycles'], [])
        request = json.loads(json.dumps(self.cycle))
        del request['purchases'][0]['counterfactual']
        payload = dict(practice, request=request,
                       intent_ids={self.intent['event_id']: frozen['intent_id']})
        self.assertEqual(self.post('cycles', payload)[0], 422, 'Future execution must not become recorded evidence')
        self.assertEqual(self.post('report', practice)[1]['cycles'], [])
        other = {'practice_id': 'other-practice'}
        self.assertEqual(self.post('report', other)[1]['intents'], [])
        self.assertEqual(self.post('report', dict(practice, cycle_id='unknown'))[0], 422)

    def test_http_rejects_wrapper_extras_and_clock_injection(self):
        practice = {'practice_id': self.intent['practice_id']}
        for endpoint, payload in [('intents', self.intent), ('report', practice),
                                  ('cycles', dict(practice, request=self.cycle, intent_ids={}))]:
            for extra in ('clock', 'now', 'extra'):
                with self.subTest(endpoint=endpoint, extra=extra):
                    self.assertEqual(self.post(endpoint, dict(payload, **{extra: '2000-01-01T00:00:00Z'}))[0], 422)
            with self.subTest(endpoint=endpoint):
                self.assertEqual(self.post(endpoint, {'request': payload})[0], 422)
        self.assertEqual(self.post('report', practice)[1]['cycles'], [])

    def test_cli_uses_same_persisted_practice_book(self):
        input_path = Path(self.directory.name) / 'intent.json'
        input_path.write_text(json.dumps(self.intent))
        def command(*arguments):
            result = subprocess.run([sys.executable, '-m', 'drugtreasury', '--db', str(self.db), *arguments],
                                    cwd=ROOT, check=True, capture_output=True, text=True, timeout=15)
            return json.loads(result.stdout)
        receipt = command('freeze-purchase-intent', str(input_path))
        self.assertEqual(self.post('intents', self.intent), (200, receipt))
        report = command('pilot-evidence-report', self.intent['practice_id'])
        self.assertEqual(report, self.post('report', {'practice_id': self.intent['practice_id']})[1])
        self.assertEqual(len(report['intents']), 1)
        self.assertEqual(report['cycles'], [])


if __name__ == '__main__':
    unittest.main()
