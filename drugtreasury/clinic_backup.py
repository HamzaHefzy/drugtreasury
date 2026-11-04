"""Consistent SQLite snapshots and restore checks for a controlled local pilot."""
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile


def _source(path):
    path=Path(path).resolve()
    if not path.is_file():raise ValueError('Source database must exist')
    return path


def _inspect(path):
    connection=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    try:
        checks=[r[0] for r in connection.execute('PRAGMA integrity_check')]
        if checks!=['ok']:raise ValueError('Database integrity check failed')
        if connection.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Database has foreign key violations')
        tables={row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required={'clinic_users','clinic_profiles','clinic_members','clinic_imports','clinic_records','clinic_reviews','clinic_events','clinic_sessions'}
        if not required<=tables:raise ValueError('Not a complete clinic workspace database')
        return {'integrity':'ok','clinic_count':connection.execute('SELECT count(*) FROM clinic_profiles').fetchone()[0],
                'import_count':connection.execute('SELECT count(*) FROM clinic_imports').fetchone()[0],
                'review_count':connection.execute('SELECT count(*) FROM clinic_reviews').fetchone()[0]}
    finally:connection.close()


def snapshot(source,destination,expected_sha256=None,revoke_sessions=False):
    """Create a new destination only. Never overwrite an existing database.

    Use SQLite's backup API for a consistent copy even with a running writer.
    Restore additionally pins the backup hash and revokes old browser sessions.
    This does not encrypt files or send them to an external storage service.
    """
    source=_source(source);destination=Path(destination).absolute()
    if source==destination.resolve():raise ValueError('Source and destination must differ')
    if expected_sha256 is not None:
        with source.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if not isinstance(expected_sha256,str) or actual!=expected_sha256:raise ValueError('Backup SHA-256 does not match')
    _inspect(source)
    if not destination.parent.is_dir():raise ValueError('Destination directory must exist')
    # Work privately in the destination filesystem, then publish without replacement.
    descriptor,temporary=tempfile.mkstemp(prefix='.clinic-snapshot-',dir=destination.parent)
    os.close(descriptor);temporary=Path(temporary)
    try:
        reader=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)
        writer=sqlite3.connect(temporary)
        try:
            reader.backup(writer)
            if revoke_sessions:
                with writer:writer.execute('DELETE FROM clinic_sessions')
        finally:writer.close();reader.close()
        report=_inspect(temporary)
        with temporary.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
        # Hard link is atomic and fails if the destination was created concurrently.
        os.link(temporary,destination)
        report.update(destination=str(destination),sha256=checksum,sessions_revoked=revoke_sessions,
                      encrypted=False,offsite=False)
        return report
    finally:temporary.unlink(missing_ok=True)


def backup(source,destination):
    return snapshot(source,destination)


def restore(source,destination,expected_sha256):
    return snapshot(source,destination,expected_sha256,revoke_sessions=True)
