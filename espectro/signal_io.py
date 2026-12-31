"""Sinais matemáticos ou CSV não pessoal, autorizado explicitamente, sem dispositivo."""
from dataclasses import dataclass,asdict
from pathlib import Path
import json,hashlib,csv,math,io,os,stat,re
import numpy as np
from .units import validate_unit
MAX_N=200000
@dataclass(frozen=True)
class Signal:
    signal_id:str;timestamps:tuple;values:tuple;rate:float;unit:str;channel:str;quality:tuple
    domain:str='matematico';source:str='synthetic';source_sha256:str=''
    declared_max_frequency:float|None=None
    generation:tuple=()
    def sha(self):return hashlib.sha256(json.dumps(asdict(self),sort_keys=True,allow_nan=False).encode()).hexdigest()
def validate(s):
    if not isinstance(s,Signal) or s.source not in ('synthetic','authorized_numeric_csv','verified_synthetic_csv') or not s.channel or not s.signal_id:raise ValueError('Fonte/identificação inválida')
    validate_unit(s.unit,s.domain)
    if (s.source=='authorized_numeric_csv')!=(s.domain=='numerico_offline'):raise ValueError('Origem e dominio incompativeis')
    if not all(isinstance(v,str) and 1<=len(v)<=120 and not any(ord(c)<32 for c in v) for v in (s.signal_id,s.channel)):raise ValueError('Identidade numerica invalida')
    if not all(type(v) is tuple for v in (s.values,s.timestamps,s.quality,s.generation)):raise ValueError('Contrato imutavel exige tuplas')
    if type(s.rate) not in (int,float) or not math.isfinite(s.rate) or not 1<=s.rate<=192000:raise ValueError('Taxa de amostragem inválida')
    n=len(s.values)
    if not 16<=n<=MAX_N or len(s.timestamps)!=n or len(s.quality)!=n:raise ValueError('Comprimentos inválidos ou n fora de 16..200000')
    if any(type(z) not in (int,float) or not math.isfinite(z) or abs(z)>1e12 for z in s.values+s.timestamps):raise ValueError('Valor/tempo não finito ou fora do limite')
    if any(type(z)!=bool for z in s.quality):raise ValueError('Máscara de qualidade booleana obrigatória')
    if not all(s.quality):raise ValueError('Amostras inválidas na máscara; não preencher nem interpolar silenciadamente')
    x=np.asarray(s.values,dtype=float);t=np.asarray(s.timestamps,dtype=float)
    dt=np.diff(t)
    if np.any(dt<=0) or not np.allclose(dt,1/s.rate,rtol=1e-6,atol=1e-10):raise ValueError('Amostragem irregular ou taxa divergente dos timestamps')
    nominal=t[0]+np.arange(n)/s.rate
    if float(np.max(abs(t-nominal)))>max(1e-10,1e-6/s.rate):raise ValueError('Deriva acumulada da grade nominal; nao reamostrar')
    if s.declared_max_frequency is not None:
        f=s.declared_max_frequency
        if type(f) not in (int,float) or not math.isfinite(f) or not 0<=f<s.rate/2:raise ValueError('Frequência declarada atinge/excede Nyquist')
    if s.source in ('authorized_numeric_csv','verified_synthetic_csv') and (not isinstance(s.source_sha256,str) or len(s.source_sha256)!=64 or any(c not in '0123456789abcdef' for c in s.source_sha256)):raise ValueError('SHA fonte ausente')
    if s.source=='authorized_numeric_csv' and s.declared_max_frequency is not None:raise ValueError('CSV externo nao comprova frequencia declarada')
    if s.generation and not verify_recipe(s):raise ValueError('Receita sintetica nao corresponde aos valores ou metadados')
    if s.source=='verified_synthetic_csv' and not s.generation:raise ValueError('CSV sintetico requer receita verificada')
    return t,x
def synthetic(rate=8000,n=800,freq=440,amplitude=1,noise=0,seed=7,unit='normalizado',dc=0):
    if type(n)!=int or not 16<=n<=MAX_N or type(seed)!=int or not 0<=seed<=2**32-1:raise ValueError('n/seed inválidos')
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in (rate,freq,amplitude,noise,dc)) or not 1<=rate<=192000 or not 0<=freq<rate/2 or not 0<=noise<=100 or abs(amplitude)>100 or abs(dc)>100:raise ValueError('Parâmetro sintético ou Nyquist inválido')
    t=np.arange(n)/rate;rng=np.random.default_rng(seed);x=amplitude*np.sin(2*np.pi*freq*t)+dc+rng.normal(0,noise,n)
    s=Signal(f'sintetico-{seed}-{freq}',tuple(t.tolist()),tuple(x.tolist()),rate,unit,'canal_numerico',tuple([True]*n),declared_max_frequency=freq if noise==0 else None,generation=(('rate',rate),('n',n),('freq',freq),('amplitude',amplitude),('noise',noise),('seed',seed),('unit',unit),('dc',dc)))
    validate(s);return s
def verify_recipe(s):
    if not s.generation:return False
    try:
        if any(type(q) is not tuple or len(q)!=2 for q in s.generation):return False
        g=dict(s.generation)
        if len(s.generation)!=8 or set(g)!={'rate','n','freq','amplitude','noise','seed','unit','dc'}:return False
        rate,n,freq,amp,noise,seed,unit,dc=(g[k] for k in ('rate','n','freq','amplitude','noise','seed','unit','dc'))
        if type(n)!=int or not 16<=n<=MAX_N or type(seed)!=int or not 0<=seed<=2**32-1 or rate!=s.rate or n!=len(s.values) or unit!=s.unit or s.source not in ('synthetic','verified_synthetic_csv') or not all(type(v) in (int,float) and math.isfinite(v) for v in (rate,freq,amp,noise,dc)):return False
        if not 1<=rate<=192000 or not 0<=freq<rate/2 or not 0<=noise<=100 or abs(amp)>100 or abs(dc)>100:return False
        if s.declared_max_frequency!=(freq if noise==0 else None):return False
        t=np.arange(n)/rate;x=amp*np.sin(2*np.pi*freq*t)+dc+np.random.default_rng(seed).normal(0,noise,n)
        return np.array_equal(t,np.asarray(s.timestamps)) and np.array_equal(x,np.asarray(s.values)) and all(s.quality)
    except (TypeError,ValueError,OverflowError):return False
def _read_regular_csv(path):
    p=Path(path);limit=16*1024*1024
    if p.suffix.lower()!='.csv' or (p.drive and not p.is_absolute()) or '..' in p.parts or str(p).startswith(('\\','//')):raise ValueError('CSV local regular requerido')
    if any(':' in a or a.endswith(('.', ' ')) or (os.path.isreserved(a) if hasattr(os.path,'isreserved') else Path(a).is_reserved()) for a in p.parts if a!=p.anchor):raise ValueError('Nome reservado ou fluxo alternativo')
    p=p.absolute()
    def check(q):
        st=q.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400):raise ValueError('Link/reparse recusado')
        return st
    for q in reversed(p.parents):
        if not stat.S_ISDIR(check(q).st_mode):raise ValueError('Diretorio invalido')
    before=check(p)
    if not stat.S_ISREG(before.st_mode) or before.st_size>limit:raise ValueError('CSV regular ate 16 MiB requerido')
    ident=lambda st:(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
    fd=os.open(p,os.O_RDONLY|getattr(os,'O_BINARY',0)|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_NONBLOCK',0))
    try:
        opened=os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or ident(before)!=ident(opened):raise ValueError('Arquivo mudou antes da leitura')
        with os.fdopen(fd,'rb',closefd=False) as f:raw=f.read(limit+1)
        if len(raw)!=opened.st_size or len(raw)>limit or ident(opened)!=ident(os.fstat(fd)) or ident(opened)!=ident(check(p)):raise ValueError('Arquivo mudou durante leitura')
        for q in reversed(p.parents):check(q)
        return raw
    finally:os.close(fd)
def read_numeric_csv(path,rate,unit,authorized=False):
    if authorized is not True:raise ValueError('Confirme dados numéricos autorizados, não pessoais e offline')
    raw=_read_regular_csv(path);r=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if r.fieldnames!=['time_s','value','quality']:raise ValueError('CSV exige time_s,value,quality sem outros campos')
    ts=[];xs=[];q=[]
    for row in r:
        if None in row or any(row[k] is None for k in ('time_s','value','quality')) or row['quality'] not in ('0','1'):raise ValueError('Linha/máscara inválida')
        ts.append(float(row['time_s']));xs.append(float(row['value']));q.append(row['quality']=='1')
        if len(xs)>MAX_N:raise ValueError('Limite de amostras')
    d=hashlib.sha256(raw).hexdigest();s=Signal('csv-'+d[:12],tuple(ts),tuple(xs),rate,unit,'canal_numerico',tuple(q),'numerico_offline','authorized_numeric_csv',d)
    validate(s);return s

def read_fixture_csv(path,expected,authorized=False):
    if authorized is not True or not verify_recipe(expected):raise ValueError('Receita matematica e autorizacao explicita exigidas')
    z=read_numeric_csv(path,expected.rate,expected.unit,authorized=True)
    if z.timestamps!=expected.timestamps or z.values!=expected.values or z.quality!=expected.quality:raise ValueError('CSV nao reproduz a receita matematica declarada; nenhum espectro calculado')
    result=Signal(z.signal_id,z.timestamps,z.values,z.rate,z.unit,z.channel,z.quality,'matematico','verified_synthetic_csv',z.source_sha256,expected.declared_max_frequency,expected.generation)
    validate(result);return result
def export_fixture_csv(s,path):
    if not verify_recipe(s):raise ValueError('Somente fixture matematica verificavel')
    p=Path(path)
    if p.suffix.lower()!='.csv':raise ValueError('CSV obrigatorio')
    with p.open('x',encoding='utf8',newline='') as f:
        w=csv.writer(f);w.writerow(['time_s','value','quality'])
        for t,x,q in zip(s.timestamps,s.values,s.quality):w.writerow([t,x,int(q)])
