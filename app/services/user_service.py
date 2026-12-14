"""Responsible-only account management. No deletion of identity history."""
import sqlite3
from app.models.user import identity_db
from app.services.authentication_service import (HASHER, now, username_value, name_value,
    password_value, revoke_user, verify)
ROLES={'trabajo_social','practicante','soporte'}

def users():
    with identity_db() as con:
        return [dict(r) for r in con.execute('SELECT id,username,full_name,role,active,expires_at,must_change FROM users ORDER BY id')]

def create_user(username, full_name, role, password):
    username=username_value(username); full_name=name_value(full_name)
    if role not in ROLES: raise ValueError('Seleccione un rol permitido.')
    encoded=HASHER.hash(password_value(password,username))
    try:
        with identity_db(True) as con:
            cur=con.execute('INSERT INTO users(username,full_name,password_hash,role,must_change,created_at) VALUES(?,?,?,?,1,?)',(username,full_name,encoded,role,now()))
            return cur.lastrowid
    except sqlite3.IntegrityError as exc: raise ValueError('El nombre de usuario ya existe.') from exc

def update_user(user_id, full_name, role, active):
    full_name=name_value(full_name)
    if role not in ROLES: raise ValueError('Seleccione un rol permitido.')
    with identity_db(True) as con:
        row=con.execute('SELECT * FROM users WHERE id=?',(user_id,)).fetchone()
        if not row or row['role']=='responsable': raise ValueError('Esta cuenta no puede modificarse aquí.')
        if (row['role']=='soporte') != (role=='soporte'): raise ValueError('Cree una cuenta técnica individual; no convierta cuentas existentes.')
        if row['expires_at'] is not None and role!='practicante': raise ValueError('Una cuenta temporal no puede adquirir permisos de Trabajo Social.')
        if active and row['expires_at'] is not None and row['expires_at']<=now(): raise ValueError('Cuenta vencida; genere una nueva invitación.')
        con.execute('UPDATE users SET full_name=?,role=?,active=? WHERE id=?',(full_name,role,int(active),user_id))
        revoke_user(con,user_id)

def reset_user(user_id,password):
    with identity_db(True) as con:
        row=con.execute('SELECT * FROM users WHERE id=?',(user_id,)).fetchone()
        if not row or row['role']=='responsable': raise ValueError('No se puede restablecer esta cuenta desde aquí.')
        encoded=HASHER.hash(password_value(password,row['username']))
        con.execute('UPDATE users SET password_hash=?,must_change=1 WHERE id=?',(encoded,user_id))
        revoke_user(con,user_id)

def change_own_password(user_id,old,new):
    with identity_db(True) as con:
        row=con.execute('SELECT * FROM users WHERE id=?',(user_id,)).fetchone()
        if not row or not verify(row['password_hash'],old): raise ValueError('Contraseña actual incorrecta.')
        if old==new: raise ValueError('La contraseña nueva debe ser diferente.')
        encoded=HASHER.hash(password_value(new,row['username']))
        con.execute('UPDATE users SET password_hash=?,must_change=0 WHERE id=?',(encoded,user_id))
        revoke_user(con,user_id)
