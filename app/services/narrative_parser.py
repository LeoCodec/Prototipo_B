"""Conservative, local Spanish dictation proposals. No external service."""
import re
import unicodedata
from datetime import datetime

EXPENSES={
 'predial_anual':('impuesto predial','predial'), 'gastos_anuales':('otros gastos anuales','gastos anuales'), 'vacaciones_anual':('vacaciones',),
 'renta':('renta','alquiler'), 'luz':('luz','electricidad'), 'agua':('agua',), 'telefono_gasto':('telefono','internet'), 'gas':('gas',), 'alimentos':('alimentos','comida','despensa'), 'automovil':('automovil','coche','carro'), 'pasajes':('pasajes','transporte'), 'colegiaturas':('colegiaturas','colegiatura'), 'vestido':('vestido','ropa'), 'medico_medicinas':('medico y medicinas','medicinas','medicamentos'), 'muebles_hogar':('muebles del hogar','muebles'), 'creditos_personales':('creditos personales','credito personal'), 'otros_gastos':('otros gastos',),
}
EXTRAS={'Implante':('implantes','implante'), 'Terapia':('terapias','terapia'), 'Tratamiento':('tratamientos','tratamiento'), 'Aparato auditivo':('aparato auditivo','auxiliar auditivo'), 'Prótesis':('protesis',)}
REL={'padre':'Padre','papa':'Padre','madre':'Madre','mama':'Madre','abuelo':'Abuelo','abuela':'Abuela','hermano':'Hermano','hermana':'Hermana','tio':'Tío','tia':'Tía','tutor':'Tutor','tutora':'Tutora'}
STUDENT=('alumno','alumna','estudiante','nino','nina')
PERIODS={'mensual':'mensual','al mes':'mensual','por mes':'mensual','cada mes':'mensual','bimestral':'bimestral','cada dos meses':'bimestral','cada 2 meses':'bimestral','trimestral':'trimestral','cada tres meses':'trimestral','cada 3 meses':'trimestral','cuatrimestral':'cuatrimestral','cada cuatro meses':'cuatrimestral','cada 4 meses':'cuatrimestral','semestral':'semestral','cada seis meses':'semestral','cada 6 meses':'semestral','anual':'anual','al ano':'anual','por ano':'anual','cada ano':'anual','semanal':'semanal','por semana':'semanal','cada semana':'semanal','quincenal':'quincenal','cada quincena':'quincenal'}
NUM={'cero':0,'un':1,'uno':1,'una':1,'dos':2,'tres':3,'cuatro':4,'cinco':5,'seis':6,'siete':7,'ocho':8,'nueve':9,'diez':10,'once':11,'doce':12,'trece':13,'catorce':14,'quince':15,'dieciseis':16,'diecisiete':17,'dieciocho':18,'diecinueve':19,'veinte':20,'veintiuno':21,'veintidos':22,'veintitres':23,'veinticuatro':24,'veinticinco':25,'veintiseis':26,'veintisiete':27,'veintiocho':28,'veintinueve':29,'treinta':30,'cuarenta':40,'cincuenta':50,'sesenta':60,'setenta':70,'ochenta':80,'noventa':90,'cien':100,'ciento':100,'doscientos':200,'trescientos':300,'cuatrocientos':400,'quinientos':500,'seiscientos':600,'setecientos':700,'ochocientos':800,'novecientos':900}

def fold(s):
 return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if not unicodedata.combining(c))
def alt(xs): return '|'.join(re.escape(x) for x in sorted(xs,key=len,reverse=True))
PER=r'(?:'+alt(PERIODS)+r')(?:mente|es)?'
WORDS=r'(?:'+alt([*NUM,'mil'])+r')'
AMOUNT=r'(?:\d+(?:[.,]\d+)*(?:\s+mil\b)?|'+WORDS+r'(?:\s+(?:y\s+)?'+WORDS+r'){0,6})'

def number(raw):
 raw=raw.strip(); mult=1000 if raw.endswith(' mil') and raw[0].isdigit() else 1
 if mult==1000:raw=raw[:-4]
 if raw[0].isdigit():
  if ',' in raw and '.' in raw: raw=raw.replace(',','') if raw.rfind('.')>raw.rfind(',') else raw.replace('.','').replace(',','.')
  elif ',' in raw: raw=raw.replace(',','.') if len(raw.split(',')[-1])==2 and raw.count(',')==1 else raw.replace(',','')
  elif '.' in raw and len(raw.split('.')[-1])==3: return None # ambiguous decimal/thousands
  try:return round(float(raw)*mult,2)
  except ValueError:return None
 total=group=0; seen_mil=False
 for w in raw.split():
  if w=='y':continue
  if w=='mil':
   if seen_mil:return None
   total+=(group or 1)*1000;group=0;seen_mil=True
  elif w in NUM:group+=NUM[w]
  else:return None
 return total+group

def period(raw,default):
 raw=(raw or '').strip();raw=raw.removesuffix('mente'); raw=raw[:-2] if raw.endswith('ales') else raw
 return PERIODS.get(raw,default)

def monetary(text,aliases,default,verb=False):
 # Local, bounded phrase: no arbitrary scan for the next number.
 pattern=rf'\b(?:{alt(aliases)})\b\s*(?:(?:un\s+)?(?:ingreso|sueldo|salario|cantidad)\s+)?(?:de\s+|a\s+(?=\$|\d)|es\s+de\s+|son\s+|cuesta\s+|pagan\s+|paga\s+|:\s*)?(?:({PER})\s+(?:de\s+)?)?\$?\s*({AMOUNT})(?![\w]|[.,]\d)(?:\s+(?:pesos|mxn)\b)?(?:\s+({PER})\b)?'
 matches=[]
 for m in re.finditer(pattern,text):
  if re.search(r'\b(?:no|sin|no paga(?:n)?|no tiene(?:n)?)\s+(?:de\s+)?$',text[max(0,m.start()-35):m.start()]):continue
  if re.match(r'\s*(?:millones?|mil|años|anos|horas?|minutos?|kilometros?|diarios?|por dia|cada dia|por quincena)\b',text[m.end():]):continue
  if m[2] in {'un','una','uno'} and not (m[1] or m[3] or re.search(r'\b(?:pesos|mxn)\b',m[0])):continue
  v=number(m[2]); p1=period(m[1],default); p2=period(m[3],default)
  if v is None or v<0 or (m[1] and m[3] and p1!=p2):continue
  matches.append((v,p2 if m[3] else p1))
 if not matches:return None
 if len(set(matches))>1:return None
 return matches[0]

SUBJECT=r'\b(?:(?:el|la|su)\s+)(?:'+alt([*REL,*STUDENT])+r')\b'
# Recognize an explicit person clause and cut at next subject even without punctuation.
# Expense markers with direct amounts stop a person clause, to prevent borrowing expense values.
EXP_MARK=r'\b(?:'+alt([a for vals in [*EXPENSES.values(),*EXTRAS.values()] for a in vals])+r')\b\s*(?:de\s+|es\s+de\s+|:\s*)?(?:'+PER+r'\s+(?:de\s+)?)?\$?\s*'+AMOUNT
STOP_NAME=r'\b(?:y|tiene|edad|vive|cursa|solicita|trabaja|gana|percibe|recibe|ingresa|aporta|contribuye|es|responsable|de\s+edad|estudia|turno)\b'

def person_name(original,normalized):
 m=re.match(r'\s*(?:se llama|nombre(?: completo)?(?: es)?)\s+',normalized)
 if not m:return ''
 end=re.search(STOP_NAME+r'|[;,.\n\d$]',normalized[m.end():])
 raw=original[m.end():m.end()+end.start()] if end else original[m.end():]
 raw=raw.strip(); parts=raw.split()
 if not 1<=len(parts)<=6 or not all(re.fullmatch(r"[\wÁÉÍÓÚÜÑáéíóúüñ'-]+",x) and not any(c.isdigit() for c in x) for x in parts):return ''
 return ' '.join(x.capitalize() if x.lower() not in {'de','del','la','las','los'} else x.lower() for x in parts)

def age_of(text):
 m=re.search(r'\b(?:tiene|edad(?: de)?)\s+(\d{1,3}|'+WORDS+r')\s+anos\b',text)
 if not m:return ''
 n=number(m[1]);return str(int(n)) if n is not None and 0<=n<=120 else ''

def interpret_dictation(text):
 original=unicodedata.normalize('NFC',str(text or '')).strip(); f=fold(original)
 data={'dictado_original':original}; family=[]; income=[]; extras=[]; detected=[]; warnings=[]
 def put(k,v,label):
  if v not in ('',None):data[k]=v; detected.append(f'{label}: {v}')
 if not original:return dict(data=data,family_members=[],income_rows=[],extra_expenses=[],detected=[],warnings=['No se recibió texto.'])
 for phrase,v in [('renovacion','Renovación'),('solicitud nueva','Nueva'),('nueva solicitud','Nueva')]:
  if re.search(r'\b'+phrase+r'\b',f):put('solicitud_tipo',v,'Solicitud');break
 for phrase,v in [('matutino','Matutino'),('turno de la manana','Matutino'),('vespertino','Vespertino'),('turno de la tarde','Vespertino')]:
  if re.search(r'\b'+phrase+r'\b',f):put('turno',v,'Turno');break
 count=re.search(r'\b(?:familia|hogar)\s+(?:esta\s+)?(?:integrada?|integrado|compuesta?|compuesto)\s+por\s+(\d+|'+WORDS+r')\s+(?:personas|integrantes|miembros)',f)
 if count:detected.append(f'Integrantes declarados: {number(count[1])} (verificar lista completa)')
 subjects=list(re.finditer(SUBJECT,f)); seen={}; conflicts=set(); student_seen=False
 for i,m in enumerate(subjects):
  role=m[0].split()[-1]; end=subjects[i+1].start() if i+1<len(subjects) else len(f)
  tail=f[m.end():end]; punct=re.search(r'(?<!\d)\.|\.(?!\d)|[;\n]',tail); expense=re.search(EXP_MARK,tail)
  limit=min([len(tail)]+[x.start() for x in [punct,expense] if x]); s=tail[:limit]; raw=original[m.end():m.end()+limit]
  if re.search(r'\b(?:no vive|no forma parte|no convive|fallecio)\b',s):warnings.append('Se mencionó una persona que podría no integrar el hogar; revise manualmente.');continue
  name=person_name(raw,s); age=age_of(s)
  if role in STUDENT:
   if student_seen:continue
   student_seen=True
   if name:
    parts=name.split()
    if len(parts)>=3:put('nombre_alumno',' '.join(parts[:-2]),'Nombre del alumno');put('apellido_paterno_alumno',parts[-2],'Apellido paterno');put('apellido_materno_alumno',parts[-1],'Apellido materno')
    elif len(parts)==2:put('nombre_alumno',parts[0],'Nombre del alumno');put('apellido_paterno_alumno',parts[1],'Apellido paterno')
    else:put('nombre_alumno',name,'Nombre del alumno')
   put('edad',age,'Edad del alumno');continue
  rel=REL[role]
  g=monetary(s,('gana','ingresa','percibe','recibe','sueldo','salario'), 'mensual',True)
  a=monetary(s,('aporta','contribuye con','coopera con','apoya con'), 'mensual',True)
  occ=re.search(r'\b(?:trabaja como|ocupacion es|se dedica a)\s+(.+?)(?=\s+(?:y\s+)?(?:gana|percibe|recibe|aporta|ingresa|tiene|es responsable)\b|[,;.]|$)',s)
  occupation=raw[occ.start(1):occ.end(1)].strip() if occ else ''
  if not (name or age or g or a or occupation or re.search(r'\bes responsable\b',s)):continue
  if not name:warnings.append(f'{rel}: nombre no reconocido con claridad; confirme su identidad.')
  name=name or rel
  row={'nombre':name,'parentesco':rel,'edad':age,'ocupacion':occupation,'responsable':bool(re.search(r'\bes responsable\b|\bprincipal sosten\b',s) and not re.search(r'\bno es responsable\b',s))}
  ir={'integrante':name,'lugar_trabajo':'','antiguedad':'','puesto':occupation,'ingreso_mensual':g[0] if g and g[1]=='mensual' else '', 'aportacion_mensual':a[0] if a and a[1]=='mensual' else ''}
  if any(x and x[1]!='mensual' for x in (g,a)):warnings.append(f'{rel}: ingreso no mensual; convierta y confirme manualmente.')
  key=(fold(name),rel)
  if key in seen and seen[key]!=(row,ir):conflicts.add(key)
  else:seen[key]=(row,ir)
 for key,(row,ir) in seen.items():
  if key in conflicts:warnings.append('Datos familiares contradictorios; revisar manualmente.');continue
  family.append(row)
  if ir['ingreso_mensual']!='' or ir['aportacion_mensual']!='':income.append(ir)
 # Match the longest overlapping expense label first (e.g. otros gastos anuales).
 f_exp=f
 for field,aliases in sorted(EXPENSES.items(),key=lambda kv:max(map(len,kv[1])),reverse=True):
  default='anual' if field.endswith('_anual') or field=='gastos_anuales' else 'mensual'
  val=monetary(f_exp,aliases,default)
  if val:
   v,p=val
   if p in {'semanal','quincenal'}:warnings.append(f'{aliases[0]}: periodicidad no compatible; revisar manualmente.')
   else:data[field]=v;data[field+'_periodo']=p;detected.append(f'{aliases[0]}: {v:g} ({p})')
  f_exp=re.sub(r'\b(?:'+alt(aliases)+r')\b',lambda m:' ' * len(m[0]),f_exp)
 for concept,aliases in EXTRAS.items():
  val=monetary(f,aliases,'mensual')
  if val and val[1] not in {'semanal','quincenal'}:
   extras.append({'concepto':concept,'monto_mensual':val[0],'periodicidad':val[1],'detalle':'Confirmar importe y periodicidad.'});detected.append(f'{concept}: {val[0]:g} ({val[1]})')
 # Explicit labels / tightly bounded descriptions. Never infer medical diagnoses or assessment.
 for field,pattern,label in [
 ('grado',r'\b(?:grado|solicita)\s+([1-6])\b','Grado'),('beca_actual_pct',r'\bbeca(?: actual)?\s+(?:de\s+)?(\d{1,3})\s*(?:%|por ciento)','Beca actual'),
 ('habitaciones',r'\b(?:tiene|cuenta con)\s+(\d+|'+WORDS+r')\s+habitaciones\b','Habitaciones'),('dormitorios',r'\b(?:tiene|cuenta con)\s+(\d+|'+WORDS+r')\s+dormitorios\b','Dormitorios')]:
  m=re.search(pattern,f)
  if m:
   n=number(m[1]);
   if n is not None and (field!='beca_actual_pct' or n<=100):put(field,str(int(n))+('°' if field=='grado' else ''),label)
 date=re.search(r'\bfecha de entrevista\s*(?::|es|el)?\s*(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b',f)
 if date:
  try:put('fecha',datetime(int(date[3]),int(date[2]),int(date[1])).date().isoformat(),'Fecha de entrevista')
  except ValueError:warnings.append('Fecha de entrevista inválida.')
 housing=re.search(r'\b(?:vivienda|casa|departamento)\s+(?:es\s+)?(propia|rentada|prestada|invadida)\b',f)
 if housing and not re.search(r'\bno\s*$',f[max(0,housing.start()-10):housing.start()]):put('vivienda_tenencia',housing[1].capitalize(),'Tenencia')
 kind=re.search(r'\b(?:vive[n]? en (?:una?\s+)?|tipo de vivienda\s*:?\s*)(casa|departamento|cuarto|vecindad)\b',f)
 if kind:put('vivienda_tipo',kind[1].capitalize(),'Tipo de vivienda')
 # Explicitly labeled notes. Keep source text, not generated summaries. End at punctuation or another label.
 notes={'razon_apoyo':'razon por la cual solicita ayuda financiera|razon de apoyo|motivo de solicitud','observaciones':'observaciones','contexto_sociofamiliar':'contexto sociofamiliar','servicio_medico':'servicio medico','enfermedades_cronicas':'enfermedades cronicas','tiempo_libre':'tiempo libre','referencias':'referencias del domicilio','solicitante_nombre':'nombre del solicitante','calle':'calle','colonia':'colonia','estado':'estado','solicitante_parentesco':'parentesco del solicitante','solicitante_edad':'edad del solicitante','solicitante_ocupacion':'ocupacion del solicitante','solicitante_escolaridad':'escolaridad del solicitante','paredes':'material de paredes','techos':'material de techos','pisos':'material de pisos','servicios_vivienda':'servicios de la vivienda','bienes_hogar':'bienes del hogar','zona':'caracteristicas de la zona','comunidad':'servicios de la comunidad','transporte':'transporte que utiliza','espacios_vivienda':'espacios de la vivienda'}
 for field,phrase in notes.items():
  m=re.search(r'\b(?:'+phrase+r')\s*(?::|es|son)\s*([^;\n.]+)',f)
  if m:
   # A new explicit subject or label terminates a free-text field.
   val=m[1]; stop=re.search(SUBJECT+r'|\b(?:'+ '|'.join(notes.values())+r')\s*(?::|es|son)\s*',val)
   size=stop.start() if stop else len(val)
   if size:
    value=original[m.start(1):m.start(1)+size].strip()
    if field!='solicitante_edad' or re.fullmatch(r'\d{1,3}',value):put(field,value,field.replace('_',' '))
 for key, label, pattern in [
  ('telefono','Teléfono del alumno',r'\btelefono del alumno\s*(?::|es)?\s*(\d{10})\b'),
  ('celular','Celular del alumno',r'\bcelular del alumno\s*(?::|es)?\s*(\d{10})\b'),
  ('solicitante_telefono','Teléfono del solicitante',r'\btelefono del solicitante\s*(?::|es)?\s*(\d{10})\b'),
  ('codigo_postal','Código postal',r'\bcodigo postal\s*(?::|es)?\s*(\d{5})\b')]:
  m=re.search(pattern,f)
  if m:put(key,m[1],label)
 if not family:warnings.append('No se reconocieron integrantes con datos suficientes.')
 if not income:warnings.append('No se reconocieron ingresos o aportaciones mensuales con claridad.')
 if count:warnings.append('Compare el número declarado de integrantes con las filas reales; el sistema no crea personas faltantes.')
 warnings.append('La transcripción completa se conserva. Los campos no detectados no se inventan; confirme los datos antes de aplicar.')
 return dict(data=data,family_members=family,income_rows=income,extra_expenses=extras,detected=detected,warnings=list(dict.fromkeys(warnings)))
