"""Local aggregates, no external telemetry and no student payloads."""
from pathlib import Path
from shutil import disk_usage
from datetime import datetime
from flask import current_app
from app.models.user import identity_db
from app.services.authentication_service import now
from desktop.packaging_runtime import used_bytes

LABELS={'institutional.new_case':'Crear estudio','institutional.save':'Guardar formulario','institutional.close_study':'Cerrar estudio','institutional.word':'Descarga Word','institutional.excel':'Descarga Excel','institutional.bulk_excel':'Descarga Excel múltiple','institutional.archive':'Archivar','institutional.restore':'Recuperar','desktop_permissions.assign':'Asignar','desktop_permissions.unassign':'Retirar acceso'}

def percent(n,d): return round(n*100/d,1) if d else 0.0

def institutional_activity():
    placeholders=','.join('?' for _ in LABELS)
    with identity_db() as con:
        rows=con.execute(f'SELECT e.happened_at,e.endpoint,e.target_id,u.username FROM security_events e LEFT JOIN users u ON u.id=e.actor_id WHERE e.endpoint IN ({placeholders}) AND e.status>=200 AND e.status<400 AND e.actor_id IS NOT NULL ORDER BY e.id DESC LIMIT 50',tuple(LABELS)).fetchall()
    # HTTP success/redirect alone is not proof of an operation; present as request history.
    return [dict(r,label=LABELS[r['endpoint']]) for r in rows]

def snapshot():
    root=Path(current_app.config['IPPLIAP_DATA_ROOT']); disk=disk_usage(root); t=now(); since=t-86400
    with identity_db() as con:
        counts={r[0]:r[1] for r in con.execute('SELECT status,count(*) FROM security_events WHERE happened_at>=? GROUP BY status',(since,))}
        hist=con.execute('SELECT CAST((happened_at-?)/14400 AS INTEGER) AS bucket,count(*) AS n,sum(CASE WHEN status>=500 THEN 1 ELSE 0 END) AS errors FROM security_events WHERE happened_at>=? AND happened_at<=? GROUP BY bucket',(since,since,t)).fetchall()
        accounts=con.execute('SELECT count(*) FROM users WHERE active=1 AND (expires_at IS NULL OR expires_at>?)',(t,)).fetchone()[0]
        sessions=con.execute('SELECT count(DISTINCT s.user_id) FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.last_seen>? AND s.created_at>? AND u.active=1 AND (u.expires_at IS NULL OR u.expires_at>?)',(t-900,t-28800,t)).fetchone()[0]
        recent=[dict(r) for r in con.execute('SELECT e.*,u.username FROM security_events e LEFT JOIN users u ON u.id=e.actor_id ORDER BY e.id DESC LIMIT 200')]
    totals=[sum(n for status,n in counts.items() if lo<=status<=hi) for lo,hi in [(200,299),(300,399),(400,499),(500,599)]]
    total=sum(counts.values()); errors=totals[3]; rejected=sum(counts.get(k,0) for k in (401,403,429))
    bins=[{'label':datetime.fromtimestamp(since+14400*i).strftime('%H:%M'),'n':0,'errors':0} for i in range(6)]
    for r in hist:
        b=min(5,max(0,r['bucket']));bins[b]['n']+=r['n'];bins[b]['errors']+=r['errors'] or 0
    peak=max([b['n'] for b in bins]+[1]); bins=[dict(b,height=percent(b['n'],peak)) for b in bins]
    folders=[]
    for key,label in [('instance','Base de datos y expedientes'),('uploads','Archivos adjuntos'),('exports','Exportaciones'),('backups','Respaldos'),('logs','Registros'),('config','Configuración')]:
        sub=root/key; n=used_bytes(sub) if sub.is_dir() and not sub.is_symlink() and not getattr(sub.lstat(),'st_file_attributes',0)&1024 else 0
        folders.append({'label':label,'bytes':n,'mib':round(n/1024**2,2)})
    used=used_bytes(root)
    for f in folders:f['pct']=percent(f['bytes'],used)
    resources=None
    try:
        import psutil
        memory=psutil.virtual_memory(); proc=psutil.Process()
        resources={'ram_pct':memory.percent,'ram_total_gib':round(memory.total/1024**3,2),'ram_available_gib':round(memory.available/1024**3,2),'server_rss_mib':round(proc.memory_info().rss/1024**2,2),'cpu_pct':psutil.cpu_percent(interval=0.1)}
    except (ImportError,OSError,RuntimeError):
        pass
    health='Revisar errores registrados' if errors else 'Sin errores HTTP 5xx registrados'
    if disk.free<1024**3: health='Espacio libre bajo: revisar almacenamiento'
    return dict(resources=resources,events=recent,counts=counts,total=total,errors=errors,rejected=rejected,error_pct=percent(errors,total),success_pct=percent(totals[0],total),rejected_pct=percent(rejected,total),groups=[dict(label=label,n=n,pct=percent(n,total)) for label,n in zip(['2xx · Correctas','3xx · Redirecciones','4xx · Cliente / acceso','5xx · Servidor'],totals)],bins=bins,folders=folders,used_mib=round(used/1024**2,2),used_gib=round(used/1024**3,4),free_gib=round(disk.free/1024**3,2),total_gib=round(disk.total/1024**3,2),disk_pct=percent(disk.used,disk.total),accounts=accounts,sessions=sessions,health=health,asof=datetime.fromtimestamp(t).strftime('%d/%m/%Y %H:%M:%S'))
