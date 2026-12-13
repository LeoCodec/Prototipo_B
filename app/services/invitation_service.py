"""One-use invitation codes, stored as hashes, and time-limited accounts."""
import secrets
import sqlite3
from app.models.user import identity_db
from app.services.authentication_service import (HASHER, now, digest, username_value, name_value,
    password_value, revoke_user)

def init_invitations():
    with identity_db(True) as con:
        con.execute('''CREATE TABLE IF NOT EXISTS invitations (
          id INTEGER PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE, label TEXT NOT NULL,
          created_by INTEGER NOT NULL REFERENCES users(id), created_at INTEGER NOT NULL,
          expires_at INTEGER NOT NULL, account_expires_at INTEGER NOT NULL,
          redeemed_by INTEGER REFERENCES users(id), revoked INTEGER NOT NULL DEFAULT 0)''')

def issue(label, days, actor):
    label=name_value(label)
    if not 1<=days<=180: raise ValueError('La vigencia debe ser de 1 a 180 días.')
    token=secrets.token_urlsafe(32); t=now()
    with identity_db(True) as con:
        con.execute('INSERT INTO invitations(token_hash,label,created_by,created_at,expires_at,account_expires_at) VALUES(?,?,?,?,?,?)',(digest(token),label,actor,t,t+min(86400,days*86400),t+days*86400))
    return token

def redeem(token, username, full_name, password):
    token=token.strip()
    if not 35<=len(token)<=80: raise ValueError('Invitación inválida o vencida.')
    username=username_value(username); full_name=name_value(full_name)
    password=password_value(password,username)
    try:
        with identity_db(True) as con:
            t=now(); invitation=con.execute('SELECT * FROM invitations WHERE token_hash=?',(digest(token),)).fetchone()
            if not invitation or invitation['revoked'] or invitation['redeemed_by'] is not None or invitation['expires_at']<=t or invitation['account_expires_at']<=t:
                raise ValueError('Invitación inválida o vencida.')
            encoded=HASHER.hash(password)
            cur=con.execute('INSERT INTO users(username,full_name,password_hash,role,expires_at,created_at) VALUES(?,?,?,?,?,?)',(username,full_name,encoded,'practicante',invitation['account_expires_at'],t))
            con.execute('UPDATE invitations SET redeemed_by=? WHERE id=?',(cur.lastrowid,invitation['id']))
            return cur.lastrowid
    except sqlite3.IntegrityError as exc: raise ValueError('No se pudo crear la cuenta; elija otro usuario.') from exc

def revoke(invitation_id):
    with identity_db(True) as con:
        row=con.execute('SELECT redeemed_by FROM invitations WHERE id=?',(invitation_id,)).fetchone()
        if not row: raise ValueError('Invitación no encontrada.')
        con.execute('UPDATE invitations SET revoked=1 WHERE id=?',(invitation_id,))
        if row['redeemed_by'] is not None:
            con.execute('UPDATE users SET active=0, expires_at=? WHERE id=?',(now(),row['redeemed_by']))
            revoke_user(con,row['redeemed_by'])

def invitations():
    with identity_db() as con:
        return [dict(r) for r in con.execute('SELECT id,label,created_at,expires_at,account_expires_at,redeemed_by,revoked FROM invitations ORDER BY id DESC')]
