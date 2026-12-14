"""Conservative, local Spanish dictation proposals. No external service."""
import re
import unicodedata
from datetime import datetime

EXPENSES={
 'predial_anual':('impuesto predial','predial'), 'gastos_anuales':('otros gastos anuales','gastos anuales'), 'vacaciones_anual':('vacaciones',),
 'renta':('renta','alquiler'), 'luz':('luz','luces','electricidad'), 'agua':('agua',), 'telefono_gasto':('telefono','internet'), 'gas':('gas',), 'alimentos':('alimentos','comida','despensa'), 'automovil':('automovil','coche','carro'), 'pasajes':('pasajes','transporte'), 'colegiaturas':('colegiaturas','colegiatura'), 'vestido':('vestido','ropa'), 'medico_medicinas':('medico y medicinas','medicinas','medicamentos','medicamento'), 'muebles_hogar':('muebles del hogar','muebles'), 'creditos_personales':('creditos personales','credito personal'), 'otros_gastos':('otros gastos',),
}
EXTRAS={'Implante':('implantes','implante'), 'Terapia':('terapias','terapia'), 'Tratamiento':('tratamientos','tratamiento'), 'Aparato auditivo':('aparato auditivo','auxiliar auditivo'), 'Prótesis':('protesis',)}
REL={'padre':'Padre','papa':'Padre','madre':'Madre','mama':'Madre','abuelo':'Abuelo','abuela':'Abuela','hermano':'Hermano','hermana':'Hermana','tio':'Tío','tia':'Tía','tutor':'Tutor','tutora':'Tutora'}
STUDENT=('alumno','alumna','estudiante','nino','nina')
PERIODS={'mensual':'mensual','al mes':'mensual','por mes':'mensual','cada mes':'mensual','bimestral':'bimestral','cada dos meses':'bimestral','cada 2 meses':'bimestral','trimestral':'trimestral','cada tres meses':'trimestral','cada 3 meses':'trimestral','cuatrimestral':'cuatrimestral','cada cuatro meses':'cuatrimestral','cada 4 meses':'cuatrimestral','semestral':'semestral','cada seis meses':'semestral','cada 6 meses':'semestral','anual':'anual','al ano':'anual','por ano':'anual','cada ano':'anual','semanal':'semanal','por semana':'semanal','cada semana':'semanal','quincenal':'quincenal','cada quincena':'quincenal','cada dos semanas':'cada_dos_semanas','cada 2 semanas':'cada_dos_semanas','cada quince dias':'quincenal','cada 15 dias':'quincenal','por quincena':'quincenal'}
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
 pattern=rf'\b(?:{alt(aliases)})\b\s*(?:(?:un\s+)?(?:ingreso|sueldo|salario|cantidad)\s+)?(?:(?:que\s+)?(?:le\s+)?(?:es|son|esta[n]?|tiene[n]?|vale[n]?|cuesta[n]?|pagan|paga)\s+)?(?:(?:alrededor|aproximadamente|cerca)\s+(?:de\s+)?)?(?:de\s+|a\s+(?=\$|\d)|:\s*)?(?:({PER})\s+(?:de\s+)?)?\$?\s*({AMOUNT})(?![\w]|[.,]\d)(?:\s+(?:pesos|mxn)\b)?(?:\s+({PER})\b)?'
 matches=[]
 for m in re.finditer(pattern,text):
  if re.search(r'\b(?:no|sin|no paga(?:n)?|no tiene(?:n)?)\s+(?:de\s+)?$',text[max(0,m.start()-35):m.start()]):continue
  if re.match(r'\s*(?:millones?|mil|años|anos|horas?|minutos?|kilometros?|diarios?|por dia|cada dia|por quincena)\b',text[m.end():]):continue
  if m[2] in {'un','una','uno'} and not (m[1] or m[3] or re.search(r'\b(?:pesos|mxn)\b',m[0])):continue
  if re.match(r'\s+(?:\d+|'+WORDS+r')\b',text[m.end():]) and not m[3]:continue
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


# PS63: lenguaje natural, sin inventar identidades ni importes.
NAME_BOUNDARY = r'\b(?:ella|el|y|tiene|edad|vive[n]?|cursa|solicita|trabaja|gana|percibe|recibe|ingresa|aporta|contribuye|es|responsable|de\s+\d|estudia|turno|actualmente|se encarga|se hace cargo|no|son|cuenta|con|quien|que|paga|pagan|del?\s+turno|costo|gasto)\b'
NAME_BAD = set('semana mes ano anos casa hogar familia hijo hija padres papas padre madre hermano hermana esposo esposa estudiante alumno persona personas integrantes nombres nombre edad tiene es de su sus el la los las dinero pesos mensual trabajo vive viven salud turno beca quien que una un dos tres'.split())

def clean_name(raw):
 raw=raw.strip(' \t\r\n,.:;-'); parts=raw.split()
 if not 2<=len(parts)<=6 or any(not re.fullmatch(r"[^\W\d_]+(?:[-'][^\W\d_]+)*",p,re.UNICODE) for p in parts):return ''
 if any(fold(p) in NAME_BAD-{'de','la','los','las'} for p in parts):return ''
 return ' '.join(p.capitalize() if fold(p) not in {'de','del','la','los','las'} else p.lower() for p in parts)

def person_name(original,normalized):
 m=re.match(r'\s*(?:se llama|nombre(?: completo)?(?: es)?)\s+',normalized)
 start=m.end() if m else len(normalized)-len(normalized.lstrip())
 stop=re.search(NAME_BOUNDARY+r'|[;,.\n\d$]',normalized[start:])
 raw=original[start:start+stop.start()] if stop else original[start:]
 name=clean_name(raw)
 if not m and not stop:return '' # sin límite claro, no adivinar
 if not name and m and re.fullmatch(r'[^\W\d_]+',raw.strip(),re.UNICODE) and fold(raw.strip()) not in NAME_BAD:
  name=raw.strip().capitalize()
 return name

def age_of(text):
 m=re.search(r'\b(?:tiene|edad(?: de)?|de|es de)\s+(\d{1,3}|'+WORDS+r')\s+anos\b',text)
 if not m:return ''
 n=number(m[1]);return str(int(n)) if n is not None and 0<=n<=120 else ''

def natural_prepare(original):
 # Ajusta únicamente conectores inequívocos, conserva el dictado original aparte.
 s=original; warnings=[]
 # Nombre anterior a "es un estudiante de ..." al comienzo de la entrevista.
 m=re.match(r'^\s*(.{2,90}?)\s+es\s+(?:un[ao]?\s+)?(?:estudiante|alumn[oa]|niñ[oa])\s+de\s+(\d{1,3}|'+WORDS+r')\s+a[nñ]os\b',s,re.I)
 if m and clean_name(m[1]):
  s='El alumno se llama '+m[1]+' y tiene '+m[2]+' años'+s[m.end():]
 # Vincular esposo con padre solo si más adelante se menciona explícitamente
 # el mismo nombre seguido de la etiqueta papá/padre.
 m=re.search(r'\bsu esposo\s+(.+?)\s+(?:gana|trabaja|es|percibe|tiene)\b',s,re.I)
 if m and clean_name(m[1]):
  if re.search(re.escape(fold(m[1]))+r'\s+(?:el\s+)?(?:papa|padre)\b',fold(s[m.end():])):
   s=s[:m.start()]+'el padre '+s[m.start(1):]
  else:
   warnings.append('Se mencionó al esposo; confirme su parentesco y su ingreso antes de agregarlo.')
 # Reescribir edades expresadas después de un nombre SOLO con etiqueta explícita.
 s=re.sub(r'\bedad de (?:la|el)\s+(madre|mamá|mama|padre|papá|papa)\s+de\s+(.{2,70}?)\s+es de\s+(\d{1,3})\s+a[nñ]os\b',lambda m: 'La '+m[1]+' '+m[2]+' tiene '+m[3]+' años' if clean_name(m[2]) else m[0],s,flags=re.I)
 s=re.sub(r'\bedad de\s+(.{2,70}?)\s+(?:el|la)\s+(papá|papa|padre|mamá|mama|madre)\s+es de\s+(\d{1,3})\s+a[nñ]os\b',lambda m: 'El '+m[2]+' '+m[1]+' tiene '+m[3]+' años' if clean_name(m[1]) else m[0],s,flags=re.I)
 # El cambio de conectores conserva números, periodicidades y nombres originales.
 return s,warnings

def merge_person(existing, incoming):
 merged=dict(existing)
 for k,v in incoming.items():
  if k=='responsable':merged[k]=bool(merged.get(k) or v);continue
  if v in ('',None):continue
  old=merged.get(k,'')
  if old not in ('',None) and fold(str(old))!=fold(str(v)):return None
  merged[k]=v
 return merged

def interpret_dictation(text):
 source=unicodedata.normalize('NFC',str(text or '')).strip(); original,prep_warnings=natural_prepare(source); f=fold(original)
 data={'dictado_original':source}; family=[]; income=[]; extras=[]; detected=[]; warnings=list(prep_warnings)
 def put(k,v,label):
  if v not in ('',None):data[k]=v; detected.append(f'{label}: {v}')
 if not original:return dict(data=data,family_members=[],income_rows=[],extra_expenses=[],detected=[],warnings=['No se recibió texto.'])
 for phrase,v in [('renovacion','Renovación'),('solicitud nueva','Nueva'),('nueva solicitud','Nueva')]:
  if re.search(r'\b'+phrase+r'\b',f):put('solicitud_tipo',v,'Solicitud');break
 for phrase,v in [('matutino','Matutino'),('turno de la manana','Matutino'),('vespertino','Vespertino'),('turno de la tarde','Vespertino')]:
  if re.search(r'\b'+phrase+r'\b',f):put('turno',v,'Turno');break
 count=re.search(r'\b(?:(?:familia|hogar)\s+(?:esta\s+)?(?:integrada?|integrado|compuesta?|compuesto)\s+por\s+|viven\s+(?:en\s+(?:la\s+)?(?:casa|vivienda|hogar)\s+)?|son\s+(?:en\s+total\s+)?)(\d+|'+WORDS+r')\s+(?:personas|integrantes|miembros)',f)
 if count:detected.append(f'Integrantes declarados: {number(count[1])} (verificar lista completa)')

 subjects=list(re.finditer(SUBJECT,f)); persons=[]; student_records=[]
 for i,m in enumerate(subjects):
  role=m[0].split()[-1]; end=subjects[i+1].start() if i+1<len(subjects) else len(f)
  tail=f[m.end():end]; punct=re.search(r'(?<!\d)\.|\.(?!\d)|[;\n]',tail); expense=re.search(EXP_MARK,tail)
  limit=min([len(tail)]+[x.start() for x in [punct,expense] if x]); s=tail[:limit]; raw=original[m.end():m.end()+limit]
  # Avoid taking house/expense/third-party information for a person.
  boundary=re.search(r'\b(?:gasto de|gastos de|viven en|la casa|la vivienda|el hogar|la familia|en alimentos|edad de)\b',s)
  if boundary:s=s[:boundary.start()];raw=raw[:boundary.start()]
  if re.search(r'\b(?:no vive|no forma parte|no convive|fallecio)\b',s):warnings.append('Se mencionó una persona que podría no integrar el hogar; revise manualmente.');continue
  name=person_name(raw,s); age=age_of(s)
  if role in STUDENT:
   # PS85A: a narrative action is not an additional student.
   explicit=bool(re.match(r'\s*(?:se llama|nombre(?: completo)?(?: es)?)\s+',s))
   if age or (name and (explicit or re.match(r'\s*'+re.escape(fold(name))+r'\s+(?:vive|cursa|solicita|estudia|nacio|es)\b',s))):student_records.append((name,age))
   continue
  rel=REL[role]
  g=monetary(s,('gana','ingresa','percibe','recibe','sueldo','salario'), 'mensual',True)
  a=monetary(s,('aporta','contribuye con','coopera con','apoya con'), 'mensual',True)
  occ=re.search(r'\b(?:trabaja como|ocupacion es|se dedica a|(?:ella\s+)?es\s+(?=(?:ama de casa|contador[ae]?|licenciado[ae]?|estudiante|emplead[oa]|docente|maestr[oa]|jubilad[oa]|comerciante|ingenier[oa]|desemplead[oa])\b))\s*(.+?)(?=\s+(?:y\s+)?(?:gana|percibe|recibe|aporta|ingresa|tiene|es responsable|actualmente|de su|su esposo|su esposa)\b|[,;.]|$)',s)
  occupation=raw[occ.start(1):occ.end(1)].strip() if occ else ''
  occupation=re.sub(r'\s+(?:de|coma|y)$','',occupation,flags=re.I).strip()
  responsible=bool(re.search(r'\bes responsable\b|\bprincipal sosten\b|\b(?:es quien )?se encarga de los gastos\b|\bse hace cargo de los gastos\b',s) and not re.search(r'\bno (?:es responsable|se encarga|se hace cargo)\b',s))
  if not (name or age or g or a or occupation or responsible):continue
  row={'nombre':name,'parentesco':rel,'edad':age,'ocupacion':occupation,'responsable':responsible}
  ir={'integrante':name,'lugar_trabajo':'','antiguedad':'','puesto':occupation,'ingreso_mensual':g[0] if g and g[1]=='mensual' else '', 'aportacion_mensual':a[0] if a and a[1]=='mensual' else ''}
  if any(x and x[1]!='mensual' for x in (g,a)):warnings.append(f'{rel}: ingreso no mensual; convierta y confirme manualmente.')
  persons.append((row,ir))
 # Resolver menciones repetidas solo cuando la identidad es única. No fusionar hermanos distintos.
 named={}
 for row,ir in persons:
  if row['nombre']:named.setdefault(row['parentesco'],set()).add(row['nombre'])
 seen={}; conflicts=set()
 for row,ir in persons:
  rel=row['parentesco']; names=named.get(rel,set())
  if not row['nombre']:
   if len(names)==1 and rel in {'Padre','Madre','Tutor','Tutora'}:
    row['nombre']=ir['integrante']=next(iter(names))
   elif len(names)>0:
    warnings.append(f'{rel}: referencia sin nombre inequívoco; revise manualmente.');continue
   else:
    # No convertir una etiqueta de parentesco en identidad de una persona.
    details=[]
    if row['edad']:details.append('edad '+row['edad'])
    if ir['ingreso_mensual']!='':details.append('ingreso '+str(ir['ingreso_mensual']))
    if ir['aportacion_mensual']!='':details.append('aportación '+str(ir['aportacion_mensual']))
    warnings.append(f'{rel}: faltó un nombre claro; complete la fila manualmente. '+', '.join(details));continue
  key=(fold(row['nombre']),rel)
  if key in seen:
   old,oi=seen[key]; arow=merge_person(old,row); air=merge_person(oi,ir)
   if arow is None or air is None:conflicts.add(key)
   else:seen[key]=(arow,air)
  else:seen[key]=(row,ir)
 for key,(row,ir) in seen.items():
  if key in conflicts:warnings.append('Datos familiares contradictorios; revisar manualmente: '+row['nombre']);continue
  family.append(row)
  if ir['ingreso_mensual']!='' or ir['aportacion_mensual']!='':income.append(ir)
 # Un expediente corresponde a un alumno. No seleccionar arbitrariamente a uno de dos alumnos.
 snames={name for name,age in student_records if name}; sages={age for name,age in student_records if age}
 if len(snames)>1:
  warnings.append('Se reconocieron varios alumnos; prepare un expediente por alumno y confirme sus datos.')
 elif len(snames)==1:
  name=next(iter(snames)); parts=name.split(); age=next(iter(sages)) if len(sages)==1 else ''
  if len(parts)>=3:put('nombre_alumno',' '.join(parts[:-2]),'Nombre del alumno');put('apellido_paterno_alumno',parts[-2],'Apellido paterno');put('apellido_materno_alumno',parts[-1],'Apellido materno')
  elif len(parts)==2:put('nombre_alumno',parts[0],'Nombre del alumno');put('apellido_paterno_alumno',parts[1],'Apellido paterno')
  else:put('nombre_alumno',name,'Nombre del alumno')
  put('edad',age,'Edad del alumno')
  if len(sages)>1:warnings.append('Edad del alumno contradictoria; revise manualmente.')
  if count and not any(fold(row['nombre'])==fold(name) for row in family):
   n=number(count[1])
   if n is not None and len(family)<n:
    family.insert(0,{'nombre':name,'parentesco':'Alumno/a','edad':age,'ocupacion':'Estudiante','responsable':False})
    warnings.append('Se incluyó al alumno identificado en el hogar; confirme que reside allí.')
 elif len(sages)==1:
  # Edad sin nombre identificado no se atribuye si el caso menciona varios alumnos.
  put('edad',next(iter(sages)),'Edad del alumno (verificar)')
 if count:
  n=number(count[1]); detected.append(f'Integrantes identificados: {len(family)} de {n} declarados')
  if len(family)!=n:warnings.append(f'El hogar declara {n} integrantes y se identificaron {len(family)}. Complete o revise las filas; no se inventan personas.')
 # Match the longest overlapping expense label first (e.g. otros gastos anuales).
 f_exp=f
 for field,aliases in sorted(EXPENSES.items(),key=lambda kv:max(map(len,kv[1])),reverse=True):
  default='anual' if field.endswith('_anual') or field=='gastos_anuales' else 'mensual'
  val=monetary(f_exp,aliases,default)
  if val:
   v,p=val
   if p in {'semanal','quincenal','cada_dos_semanas'}:warnings.append(f'{aliases[0]}: importe {v:g}, periodicidad {p}; revisar y convertir manualmente.')
   else:data[field]=v;data[field+'_periodo']=p;detected.append(f'{aliases[0]}: {v:g} ({p})')
  f_exp=re.sub(r'\b(?:'+alt(aliases)+r')\b',lambda m:' ' * len(m[0]),f_exp)
 for concept,aliases in EXTRAS.items():
  val=monetary(f,aliases,'mensual')
  if val and val[1] not in {'semanal','quincenal','cada_dos_semanas'}:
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
 housing=re.search(r'\b(?:vivienda|casa|departamento|tenencia)\s+(?:es\s+)?(propia|rentada|prestada|invadida)\b',f)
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
 # PS63: vivienda narrada, con valores delimitados.
 for field,pattern,label in [
  ('paredes',r'\b(?:las?\s+)?paredes\s+(?:son|es)\s+(?:de\s+)?(concreto|ladrillo|tabique|block|madera|lamina|adobe)\b','Paredes'),
  ('pisos',r'\b(?:material de\s+)?(?:los?\s+)?pisos?\s+(?:son|es)\s+(?:de\s+)?(concreto|cemento|madera|loseta|tierra|ceramica|vinilo)\b','Pisos'),
  ('techos',r'\b(?:el\s+)?techos?\s+(?:son|es)\s+(?:de\s+)?(concreto|losa|lamina|madera|teja)\b','Techos')]:
  m=re.search(pattern,f)
  if m and field not in data:put(field,m[1].capitalize(),label)
 if 'dormitorios' not in data:
  m=re.search(r'\b(?:\d{1,2}|'+WORDS+r')\s+dormitorios\b',f)
  if m:
   v=number(m[0].split()[0]);
   if v is not None and 0<=v<=30:put('dormitorios',str(int(v)),'Dormitorios')
 if 'vivienda_tipo' not in data and re.search(r'\btipo de vivienda\s+(?:es\s+|de\s+)?(?:este\s+|un\s+)?apartamento\b',f):put('vivienda_tipo','Departamento','Tipo de vivienda')
 if re.search(r'\b(?:cada (?:dos|2) semanas|quincenal(?:mente)?|semanal(?:mente)?)\b',f):warnings.append('Se mencionó una frecuencia semanal/quincenal. Verifique el importe y conviértalo al periodo mensual si el formulario no admite esa frecuencia.')
 if re.search(r'\b(?:alrededor de|aproximadamente|cerca de)\s*\$?\s*\d',f):warnings.append('Hay importes aproximados. Confirme las cifras y las periodicidades antes de guardar.')
 if not family:warnings.append('No se reconocieron integrantes con datos suficientes.')
 if not income:warnings.append('No se reconocieron ingresos o aportaciones mensuales con claridad.')
 if count:warnings.append('Compare el número declarado de integrantes con las filas reales; el sistema no crea personas faltantes.')
 warnings.append('La transcripción completa se conserva. Los campos no detectados no se inventan; confirme los datos antes de aplicar.')
 return dict(data=data,family_members=family,income_rows=income,extra_expenses=extras,detected=detected,warnings=list(dict.fromkeys(warnings)))

# PS65: extraction of additional explicitly stated fields.
_ps63_interpret = interpret_dictation

def interpret_dictation(text):
 source=unicodedata.normalize('NFC',str(text or '')).strip()
 # Normalise spoken punctuation only where it clearly separates clauses.
 prepared=re.sub(r'\s+coma\s+(?=(?:el|la|los|las|su|sus|tiene|vive|gana|aporta)\b)', ', ', source, flags=re.I)
 prepared=re.sub(r'\s+punto y aparte\s+', '.\n', prepared, flags=re.I)
 # More natural expense connectors; no broad scan for numbers.
 prepared=re.sub(r'\b(?:los?\s+)?gastos? de autom[oó]vil,? incluyendo gasolina y mantenimiento,? son de\s+', 'automóvil de ', prepared, flags=re.I)
 prepared=re.sub(r'\b(?:representan?|equivalen? a|ascienden? a|cuyo gasto es de)\s+(?=\$?\s*\d)', 'de ', prepared, flags=re.I)
 prepared=re.sub(r'\b(?:aparato auditivo)\s+cuyo gasto es de\s+', 'aparato auditivo de ', prepared, flags=re.I)
 prepared=re.sub(r'\bterapia por un importe de\s+', 'terapia de ', prepared, flags=re.I)
 prepared=_ps85a_income_clauses(prepared)
 prepared=re.sub(r'\btel[eé]fono e internet\s+cuestan\s+(?=\$?\s*\d)', 'internet cuesta ', prepared, flags=re.I)
 prepared=re.sub(r'\bterapia especializada\s+de\s+(?=\$?\s*\d)', 'terapia de ', prepared, flags=re.I)
 prepared=re.sub(r'\bmantenimiento de un aparato auditivo\s+por\s+(?=\$?\s*\d)', 'aparato auditivo de ', prepared, flags=re.I)
 r=_ps63_interpret(prepared); d=r['data']; d['dictado_original']=source
 f=fold(source)
 def put(k,v):
  if v is not None and str(v).strip():
   if k in d and str(d[k])!=str(v):
    r['warnings'].append(f'{k}: hay una propuesta distinta; confirme el valor antes de guardar.')
   d[k]=v
   r['detected'].append(f'{k.replace("_"," ")}: {v}')
 def cap(p,txt=f):
  m=re.search(p,txt);return m
 def grab(k,p):
  m=cap(p)
  if m:put(k,source[m.start(1):m.end(1)].strip(' ,;\n'))
 # Preserve exact text for names and narrative fields.
 months='enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
 datepat=r'(\d{1,2})\s+de\s+('+'|'.join(months)+r')\s+de\s+(\d{4})\b'
 for k,p in [('fecha',r'\b(?:fecha de entrevista|la entrevista se realiza)\s*(?:es\s+|el\s+|dia\s+|:\s*)*'),('fecha_nacimiento',r'\b(?:fecha de nacimiento(?: del alumno)?|nacio)\s*(?:es\s+|el\s+|dia\s+|:\s*)*')]:
  # Birthdate only when unique, and not a different named relative's sentence.
  matches=list(re.finditer(p+datepat,f))
  if len(matches)==1:
   m=matches[0]
   if k=='fecha_nacimiento' and not (re.search(r'\b(?:alumno|alumna|estudiante|nino|nina)\b',f[max(0,m.start()-100):m.start()]) or 'fecha de nacimiento del alumno' in m[0]):continue
   try:put(k,datetime(int(m[3]),months.index(m[2])+1,int(m[1])).date().isoformat())
   except ValueError:r['warnings'].append('Fecha inválida: '+k)
  elif len(matches)>1:r['warnings'].append('Varias fechas mencionadas: confirme '+k)
 m=cap(r'\b(?:solicita ingresar a|grado que solicita(?: es)?|solicita)\s+(?:el\s+)?(primero|primer|segundo|tercero|tercer|cuarto|quinto|sexto|[1-6])\s*(?:de\s+|grado de\s+|grado\s+)?(preescolar|kinder|primaria|secundaria)\b')
 if m:
  n={'primero':1,'primer':1,'segundo':2,'tercero':3,'tercer':3,'cuarto':4,'quinto':5,'sexto':6}.get(m[1],m[1]);put('grado',f'Kinder {n}' if m[2] in ('preescolar','kinder') else f'{n}° de {m[2]}')
 m=cap(r'\bbeca actual(?: del alumno)?\s+(?:es\s+)?(?:del?\s+)?(\d{1,3}|cero)\s*(?:%|por ciento)')
 if m and 0<=number(m[1])<=100:put('beca_actual_pct',str(int(number(m[1]))))
 # Phone and address: no borrowing values from later subjects.
 grab('celular',r'\btelefono del alumno\s+(?:es\s+)?\d{10}\s+y\s+(?:el|su) celular\s+(?:es\s+)?(\d{10})\b')
 grab('celular',r'\bcelular del alumno\s*(?:es\s+|:\s*)?(\d{10})\b')
 grab('codigo_postal',r'\bcodigo postal(?: de prueba)?\s*(?:es\s+|:\s*)?(\d{5})\b')
 m=cap(r'\b(?:vive en|domicilio(?: del alumno)?(?: es)?|direccion(?: de referencia)?)\s+(?:la\s+)?(?:calle\s+(?:de\s+)?)?([^,;\n.]{2,80}),\s*(?:numero\s+)?([0-9]+(?:\s*[-/]?\s*[a-z])?),\s*(?:colonia\s+)?([^,;\n.]{2,65}),\s*(?:alcaldia\s+)?([^,;\n.]{2,65})(?:,\s*(\d{5}))?,\s*(ciudad de mexico|cdmx)\b')
 if m:
  for k,i in [('calle',1),('numero',2),('colonia',3),('alcaldia_municipio',4),('estado',6)]:put(k,source[m.start(i):m.end(i)].strip())
  if m[5]:put('codigo_postal',m[5])
  put('maps_query',source[m.start(1):m.end(6)].strip())
 # Applicant is identified only when explicitly designated.
 m=cap(r'\b(?:la persona que solicita la beca es|(?:la|el) solicitante(?: de la beca)? es)\s+(?:su\s+)?(?:la\s+|el\s+)?(madre|mama|padre|papa|tutor|tutora)\s*,?\s+([^,;\n.]{2,80}?)(?=,|\s+tiene\b|\s+de\s+\d|[.;\n]|$)')
 if m:
  name=clean_name(source[m.start(2):m.end(2)]);rel=REL[m[1]]
  if name:
   put('solicitante_nombre',name);put('solicitante_parentesco',rel)
   member=next((x for x in r['family_members'] if fold(x['nombre'])==fold(name)),None)
   if member:
    if member.get('edad'):put('solicitante_edad',member['edad'])
    if member.get('ocupacion'):put('solicitante_ocupacion',re.sub(r'\s+(?:y no|desde hace)\b.*$','',member['ocupacion'],flags=re.I))
   # Limit pronouns to applicant paragraph, not subsequent family members.
   end=re.search(r'\n\s*\n|(?<=[.!?])\s+(?=(?:la razon|la familia|el alumno|el padre|la madre)\b)',f[m.end():]);stop=m.end()+end.start() if end else min(len(f),m.end()+700)
   # Explicit employment paragraph directly after the applicant description.
   continuation=re.match(r'\n\s*\n\s*trabaja en\b',f[stop:])
   if continuation:
    tail=f[stop+continuation.end():]
    boundary=re.search(r'\n\s*\n|(?<=[.!?])\s+(?=(?:la razon|la familia|el alumno|el padre|la madre)\b)',tail)
    stop=stop+continuation.end()+(boundary.start() if boundary else min(len(tail),500))
   a=f[m.end():stop]; raw=source[m.end():stop]
   for key,pat in [('solicitante_edad',r'^\s*,?\s*(?:de|tiene)\s+(\d{1,3})\s+anos'),('solicitante_telefono',r'\bsu telefono\s+(?:es\s+)?(\d{10})'),('solicitante_celular',r'\bsu celular\s+(?:es\s+)?(\d{10})'),('solicitante_escolaridad',r'\b(?:su escolaridad es|tiene escolaridad de)\s+([^.;\n]+?)(?=\s+y\s+(?:su ocupacion|trabaja)\b|[.;\n]|$)'),('solicitante_ocupacion',r'\bsu ocupacion es\s+([^.;\n]+)'),('solicitante_correo',r'\b(?:su correo electronico(?: de prueba)? es)\s+\[?([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})'),('solicitante_trabajo',r'\b(?:su lugar de trabajo es|trabaja en)\s+([^.;\n]+)'),('solicitante_trabajo_telefono',r'\b(?:telefono del trabajo es)\s+(\d{10})')]:
    x=re.search(pat,a)
    if x:put(key,raw[x.start(1):x.end(1)].strip())
   if 'su domicilio es el mismo que el del alumno' in a and d.get('maps_query'):put('solicitante_domicilio',d['maps_query'])
 # Recover explicit, unambiguous tuition and utility phrases missed by the first pass.
 for key,aliases in [('telefono_gasto',('telefono e internet','internet','telefono')),('vivienda_tipo',())]:
  if key=='vivienda_tipo':
   m=cap(r'\btipo de vivienda\s+(?:es\s+)?(casa|departamento|cuarto|vecindad)\b')
   if m:put(key,m[1].capitalize())
   continue
  if key in d:continue
  matches=list(re.finditer(r'\b(?:'+alt(aliases)+r')\s+(?:cuestan?|es de|vale)\s+\$?\s*(\d+(?:[,.]\d+)*)\s+pesos\s+('+PER+r')\b',f))
  vals={(number(m[1]),period(m[2],'mensual')) for m in matches if not re.search(r'\b(?:no|sin)\s*$',f[max(0,m.start()-12):m.start()])}
  if len(vals)==1:
   v,p=next(iter(vals))
   if v is not None and p in {'mensual','bimestral','trimestral','cuatrimestral','semestral','anual'}:put(key,v);d[key+'_periodo']=p
 # More explicitly introduced descriptions.
 for k,p in [('espacios_vivienda',r'\b(?:tiene|cuenta con)\s+(sala,?\s+comedor,?\s+cocina\s+y\s+[^.;\n]+)'),('zona',r'\b(?:la zona es|caracteristicas de la zona son)\s+([^.;\n]+)'),('comunidad',r'\b(?:cerca del domicilio hay|servicios de la comunidad son)\s+([^.;\n]+)'),('referencias',r'\b(?:como referencia del domicilio,?\s*|referencias del domicilio(?: son)?\s*:?\s*)([^.;\n]+)'),('servicio_medico',r'\b(?:cuenta con|tiene) servicio medico (?:del?\s+)?([^.;\n]+)'),('tiempo_libre',r'\b(?:durante su tiempo libre,?\s*|en su tiempo libre,?\s*)([^.;\n]+)'),('observaciones',r'\bcomo observaciones,?\s+([^.;\n]+)'),('contexto_sociofamiliar',r'\b(?:el contexto sociofamiliar (?:es|incluye))\s+([^\n]+?)(?=\n|$)')]:grab(k,p)
 if re.search(r'\bno se reportan enfermedades cronicas\b',f):put('enfermedades_cronicas','No se reportan enfermedades crónicas')
 m=cap(r'\b(?:automovil|auto|coche) propio,?\s+modelo\s+([^,.;\n]{2,50}?)\s+(?:del?\s+)?ano\s+(\d{4})\b')
 if m:put('transporte_modelo',source[m.start(1):m.end(1)]);put('transporte_anio',m[2])
 grab('transporte',r'\b(?:por las mananas\s+)([^.;\n]+\b(?:metro|transporte colectivo)[^.;\n]*)')
 # Enrich only an identified income row, from its explicit person clause.
 for row in r['income_rows']:
  name=fold(row['integrante']); matches=list(re.finditer(re.escape(name)+r'\b[^.;\n]{0,230}',f))
  for m in matches:
   a=m[0]; x=re.search(r'\btrabaja como\s+(.+?)\s+en\s+(.+?)\s+desde hace\s+(\d+|'+WORDS+r')\s+anos\b',a)
   if x:
    for key,i in [('puesto',1),('lugar_trabajo',2)]:row[key]=source[m.start()+x.start(i):m.start()+x.end(i)]
    row['antiguedad']=x[3]+' años';break
 for row in r['family_members']:
  row['ocupacion']=re.sub(r'\s+y no\b.*$','',row.get('ocupacion',''),flags=re.I)
  inc=next((x for x in r['income_rows'] if x['integrante']==row['nombre']),None)
  if inc and inc.get('lugar_trabajo'):row['ocupacion']=inc['puesto']
 r['detected']=list(dict.fromkeys(r['detected']))
 return r

# PS68: separar identidades, salud y referencias de domicilio.
NAME_BOUNDARY = NAME_BOUNDARY.replace("ella|el|", "presenta|padece|sufre|requiere|refiere|reside|debe|ella|el|", 1)
_ps68_name = person_name

def person_name(original, normalized):
 if re.match(r'\s*(?:presenta|padece|sufre|requiere|necesita|tiene|recibe|cuenta|no|reside|vive|esta|es|fue|ha|se encuentra|se atiende|se dedica)\b', normalized):
  return ''
 return _ps68_name(original, normalized)

_ps68_interpret = interpret_dictation

def interpret_dictation(text):
 source=unicodedata.normalize('NFC',str(text or '')).strip()
 r=_ps68_interpret(source); d=r['data']; f=fold(source)
 def put(key,val):
  if val is None or not str(val).strip():return
  d[key]=val
  label=key.replace('_',' ')+':'
  r['detected']=[x for x in r['detected'] if not x.startswith(label)]
  r['detected'].append(label+' '+str(val))
 def grab(key,pattern):
  m=re.search(pattern,f)
  if m:put(key,source[m.start(1):m.end(1)].strip(' ,;\n'))
 # Explicitly stated condition, never an identity or an invented diagnosis.
 conditions=[]
 for m in re.finditer(r'\b(?:el|la|su)\s+(?:abuela|abuelo|madre|padre|hermano|hermana|alumno|alumna)\s+(?:presenta|padece|sufre)\s+[^.;\n]+',f):
  sentence=source[m.start():m.end()].strip()
  if sentence and sentence not in conditions:conditions.append(sentence)
 if conditions:
  old=d.get('enfermedades_cronicas','')
  if old and old not in conditions:conditions.insert(0,str(old))
  put('enfermedades_cronicas','; '.join(conditions))
 # Estado de México and other explicitly written address components.
 m=re.search(r'\b(?:vive en|domicilio(?: del alumno)?(?: es)?|direccion(?: de referencia)?)\s+(?:la\s+)?(?:calle\s+(?:de\s+)?)?([^,;\n.]{2,80}),\s*(?:numero\s+)?([0-9]+(?:\s*[-/]\s*[a-z0-9]+)?),\s*(?:colonia\s+)([^,;\n.]{2,65}),\s*(?:municipio|alcaldia)\s+(?:de\s+)?([^,;\n.]{2,65}),\s*(estado de mexico|ciudad de mexico|cdmx)\b',f)
 if m:
  for k,i in [('calle',1),('numero',2),('colonia',3),('alcaldia_municipio',4),('estado',5)]:put(k,source[m.start(i):m.end(i)].strip())
  put('maps_query',source[m.start(1):m.end(5)].strip())
  if d.get('solicitante_nombre') and re.search(r'\bsu domicilio es el mismo que el (?:de la alumna|del alumno|de el alumno)\b',f):put('solicitante_domicilio',d['maps_query'])
 grab('espacios_vivienda',r'\b(?:tiene|cuenta con)\s+((?:una?\s+)?sala[^.;\n]{0,100}\b(?:bano|banos)\b[^.;\n]*)')
 grab('transporte',r'\bel transporte que utiliza es\s+([^.;\n]+)')
 grab('contexto_sociofamiliar',r'\bel contexto sociofamiliar (?:corresponde a|es|incluye)\s+([^\n]+)')
 # Work details only from the identified applicant's matching income row.
 applicant=fold(str(d.get('solicitante_nombre','')))
 matches=[x for x in r['income_rows'] if applicant and fold(x.get('integrante',''))==applicant]
 if len(matches)==1 and matches[0].get('lugar_trabajo') and not d.get('solicitante_trabajo'):
  put('solicitante_trabajo',matches[0]['lugar_trabajo'])
 # Complete explicit pension amounts without changing the contribution.
 for row in r['income_rows']:
  if row.get('ingreso_mensual') not in ('',None):continue
  n=fold(row.get('integrante',''))
  if not n:continue
  for m in re.finditer(re.escape(n)+r'\b[^.;\n]{0,180}',f):
   a=re.search(r'\brecibe (?:una )?pension de\s+('+AMOUNT+r')\s+pesos\s+mensuales\b',m[0])
   if a:
    v=number(a[1])
    if v is not None:row['ingreso_mensual']=v
    break
 if 'vacaciones_anual' not in d and re.search(r'\bvacaciones (?:representan|son de|cuestan) cero pesos anuales\b',f):
  put('vacaciones_anual',0);d['vacaciones_anual_periodo']='anual'
 grab('razon_apoyo',r'\bla razon por la cual solicita ayuda financiera es que\s+([^.;\n]+)')
 if 'solicitante_escolaridad' in d:put('solicitante_escolaridad',re.split(r'\s+y trabaja\b',d['solicitante_escolaridad'],maxsplit=1,flags=re.I)[0])
 if len(matches)==1 and matches[0].get('puesto') and not d.get('solicitante_ocupacion'):put('solicitante_ocupacion',re.split(r'\s+desde hace\b',matches[0]['puesto'],maxsplit=1,flags=re.I)[0])
 return r

# PS72B: recognize PALA only when it is explicitly requested.
_ps72b_previous_interpret = interpret_dictation


def interpret_dictation(text):
    result = _ps72b_previous_interpret(text)
    source = fold(str(text or ""))
    pattern = (r"\b(?:solicita\s+(?:ingresar\s+)?(?:a\s+|al\s+)?"
               r"|grado(?:\s+o\s+taller)?\s+que\s+solicita\s*(?:es\s+|:\s*)?"
               r"|taller\s+que\s+solicita\s*(?:es\s+|:\s*)?)"
               r"(?:el\s+)?(?:programa\s+|taller\s+(?:de\s+)?(?:apoyo\s+)?|"
               r"talleres\s+de\s+apoyo\s+)?pala\b")
    if re.search(pattern, source):
        result["data"]["grado"] = "PALA"
        result["detected"] = [item for item in result.get("detected", [])
                              if not str(item).lower().startswith(("grado:", "grado o taller:"))]
        result["detected"].append("Grado o taller: PALA")
    return result


# PS73: preserve the explicitly requested PALA workshop name, if provided.
_ps73_previous_interpret = interpret_dictation


def interpret_dictation(text):
    result = _ps73_previous_interpret(text)
    if result.get("data", {}).get("grado") != "PALA":
        return result
    source = unicodedata.normalize("NFC", str(text or ""))
    # Require the same explicit request context as PS72B. Never take a
    # relative's workshop or invent a workshop name from an isolated mention.
    match = re.search(
        r"\b(?:solicita\s+(?:ingresar\s+)?(?:a\s+|al\s+)?"
        r"|grado(?:\s+o\s+taller)?\s+que\s+solicita\s*(?:es\s+|:\s*)?"
        r"|taller\s+que\s+solicita\s*(?:es\s+|:\s*)?)"
        r"(?:el\s+)?(?:programa\s+|taller\s+(?:de\s+)?(?:apoyo\s+)?|"
        r"talleres\s+de\s+apoyo\s+)?pala\b([^.;,\n]*)",
        source, re.IGNORECASE,
    )
    if not match:
        return result
    name = match.group(1).strip(" :–—-")
    name = re.split(r"\b(?:en\s+el\s+turno|en\s+turno|del\s+turno|turno|"
                    r"por\s+las\s+tardes|por\s+las\s+mañanas|actualmente|"
                    r"y\s+(?:vive|tiene|asiste|solicita))\b", name,
                    maxsplit=1, flags=re.IGNORECASE)[0].strip(" :–—-")
    name = re.sub(r"^(?:taller\s+de\s+|de\s+)", "", name, flags=re.IGNORECASE).strip()
    if not name or len(name) > 100 or not re.search(r"[^\W\d_]", name) or re.match(r"^(?:en|para|porque|con|y|sin)\b", name, re.IGNORECASE):
        return result
    value = "PALA — " + name
    result["data"]["grado"] = value
    result["detected"] = [item for item in result.get("detected", [])
                          if not str(item).lower().startswith(("grado:", "grado o taller:"))]
    result["detected"].append("Grado o taller: " + value)
    return result

# PS85A: consolidate only adjacent financial sentences explicitly linked to
# a named family member. Keep the original transcription in dictado_original.
def _ps85a_income_clauses(text):
    parts=re.split(r'(\n[ \t]*\n)',text)
    for i,paragraph in enumerate(parts):
        f=fold(paragraph)
        m=re.match(r'\s*(?:el|la)\s+(?:'+alt(REL)+r')\s+([^,.;\n]{2,90}?)\s+tiene\s+(?:\d{1,3}|'+WORDS+r')\s+anos\b',f)
        if not m or not clean_name(paragraph[m.start(1):m.end(1)]):
            continue
        # The initial sentence establishes the subject. Join only immediate
        # financial continuations, never across paragraphs or another subject.
        sentences=re.split(r'(?<=[.!?])\s+',paragraph.strip())
        head=sentences[0]
        j=1
        while j<len(sentences) and re.match(r'^(?:percibe|gana|recibe|aporta|contribuye con)\s+',fold(sentences[j])):
            head=head.rstrip('.')+', '+sentences[j]
            j+=1
        head=re.sub(r'\brecibe\s+(?:una\s+)?pensi[oó]n\s+de\s+(?=\$?\s*\d)', 'recibe ', head, flags=re.I)
        # Preserve all non-financial sentences unchanged.
        parts[i]=' '.join([head,*sentences[j:]])
    return ''.join(parts)

