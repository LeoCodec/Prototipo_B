"""Desktop identity schema, stored separately from institutional studies."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
from flask import current_app

SCHEMA = '''
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
 full_name TEXT NOT NULL, password_hash TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('responsable','trabajo_social','practicante','soporte')),
 active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)), expires_at INTEGER,
 must_change INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
 token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 created_at INTEGER NOT NULL, last_seen INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS login_limits (
 bucket TEXT PRIMARY KEY, failures INTEGER NOT NULL, window_start INTEGER NOT NULL, blocked_until INTEGER NOT NULL
);
'''

@contextmanager
def identity_db(write=False):
    path = Path(current_app.config['IPPLIAP_DATA_ROOT']) / 'instance' / 'identity.sqlite3'
    con = sqlite3.connect(path, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.execute('PRAGMA foreign_keys=ON')
        if write:
            con.execute('BEGIN IMMEDIATE')
        yield con
        if write:
            con.commit()
    except BaseException:
        if write:
            con.rollback()
        raise
    finally:
        con.close()

def init_identity():
    with identity_db() as con:
        con.executescript(SCHEMA)
        # PS85B: migrate the existing CHECK constraint without changing IDs or FK references.
        sql=con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='users'").fetchone()[0]
        if "'soporte'" not in sql:
            con.execute('PRAGMA foreign_keys=OFF')
            try:
                con.execute('BEGIN IMMEDIATE')
                cols='id,username,full_name,password_hash,role,active,expires_at,must_change,created_at'
                ddl=SCHEMA.split('CREATE TABLE IF NOT EXISTS sessions',1)[0].strip().replace('CREATE TABLE IF NOT EXISTS users','CREATE TABLE users_ps85b',1)
                con.execute(ddl)
                con.execute(f'INSERT INTO users_ps85b({cols}) SELECT {cols} FROM users')
                con.execute('DROP TABLE users')
                con.execute('ALTER TABLE users_ps85b RENAME TO users')
                if con.execute('PRAGMA foreign_key_check').fetchone(): raise RuntimeError('Migracion de usuarios: referencias invalidas')
                con.commit()
            except BaseException:
                con.rollback(); raise
            finally: con.execute('PRAGMA foreign_keys=ON')
