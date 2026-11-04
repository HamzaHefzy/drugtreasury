import tempfile
from pathlib import Path
import unittest
from drugtreasury.clinic_workspace import Workspace
from drugtreasury.clinic_backup import backup,restore

class BackupTests(unittest.TestCase):
    def test_consistent_snapshot_restoration_and_session_revocation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'source.sqlite3'
            book=Workspace(source)
            book.add_user('one@example.test','long local test password')
            token=book.login('one@example.test','long local test password')
            user=book.session(token)['user_id']
            clinic=book.create(user,{'name':'Practice','specialty':'Rheumatology','currency':'USD'})
            saved=backup(source,root/'backup.sqlite3')
            self.assertEqual(saved['clinic_count'],1)
            self.assertEqual((root/'backup.sqlite3').stat().st_mode & 0o777,0o600)
            book.close()
            result=restore(root/'backup.sqlite3',root/'restored.sqlite3',saved['sha256'])
            self.assertTrue(result['sessions_revoked'])
            restored=Workspace(root/'restored.sqlite3')
            with self.assertRaises(PermissionError):restored.session(token)
            new=restored.login('one@example.test','long local test password')
            self.assertEqual(restored.clinics(restored.session(new)['user_id'])[0]['clinic_id'],clinic['clinic_id'])
            restored.close()
            with self.assertRaises(FileExistsError):backup(source,root/'backup.sqlite3')
            with self.assertRaises(ValueError):restore(root/'backup.sqlite3',root/'bad.sqlite3','0'*64)
            self.assertFalse((root/'bad.sqlite3').exists())

    def test_missing_or_unrelated_source_never_creates_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with self.assertRaises(ValueError):backup(root/'missing',root/'output')
            self.assertFalse((root/'missing').exists())
            self.assertFalse((root/'output').exists())
