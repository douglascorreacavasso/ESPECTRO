"""FFT/periodograma e Welch, uma única dimensão real, sem fase, áudio ou controle."""
import hashlib,json,math
import numpy as np
from scipy import signal
from .signal_io import validate,verify_recipe
from .units import psd_unit,spectrum_unit
from importlib.util import find_spec
# Public distribution intentionally omits vendor components pending permission.
# No substitute is labeled as a native ORFEU result.
if find_spec(__package__+'.vendor') is not None:
    from .vendor import metron_num,orfeu_hybrid
else:
    metron_num=orfeu_hybrid=None

def statistics_for_signal(x):
    if metron_num is not None:
        return metron_num.media(x),metron_num.desvio_padrao(x)
    return float(np.mean(x)),float(np.std(x,ddof=1))

def native_reference_available():
    return orfeu_hybrid is not None
WINDOWS=('boxcar','hann','hamming','blackman')
MAX_WINDOW_ELEMENTS=4000000
def digest_result(r):return hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def analyze(s,method='periodogram',window='hann',remove_mean=True,nperseg=256,overlap=128,nfft=None):
    t,x=validate(s);n=len(x)
    if method not in ('fft','periodogram','welch') or window not in WINDOWS or type(remove_mean)!=bool:raise ValueError('Método/janela inválidos')
    length=n if method!='welch' else nperseg
    if type(length)!=int or not 16<=length<=n:raise ValueError('Tamanho de segmento inválido')
    ov=0 if method!='welch' else overlap
    if type(ov)!=int or not 0<=ov<length:raise ValueError('Sobreposição inválida')
    nf=length if nfft is None else nfft
    if type(nf)!=int or not length<=nf<=min(4*length,400000):raise ValueError('NFFT inválido/padding excessivo')
    segments=(n-length)//(length-ov)+1
    if segments>10000 or segments*nf>MAX_WINDOW_ELEMENTS:raise ValueError('Orcamento de segmentos/NFFT excedido; reduza sobreposicao ou padding')
    win=signal.get_window(window,length,fftbins=True);df=s.rate/nf
    detrend='constant' if remove_mean else False
    if method=='welch':
        f,d=signal.welch(x,s.rate,window=win,nperseg=length,noverlap=ov,nfft=nf,detrend=detrend,scaling='density')
        _,power=signal.welch(x,s.rate,window=win,nperseg=length,noverlap=ov,nfft=nf,detrend=detrend,scaling='spectrum')
    elif method=='periodogram':
        f,d=signal.periodogram(x,s.rate,window=win,nfft=nf,detrend=detrend,scaling='density')
        _,power=signal.periodogram(x,s.rate,window=win,nfft=nf,detrend=detrend,scaling='spectrum')
    else:
        z=(x-x.mean() if remove_mean else x)*win;F=np.fft.rfft(z,n=nf);f=np.fft.rfftfreq(nf,1/s.rate)
        d=np.abs(F)**2/(s.rate*np.sum(win*win));power=np.abs(F)**2/(np.sum(win)**2)
        sl=slice(1,-1) if nf%2==0 else slice(1,None);d[sl]*=2;power[sl]*=2
    enbw=s.rate*np.sum(win*win)/np.sum(win)**2
    # Independent time-domain window-weighted power target, including the exact Welch segments.
    starts=range(0,n-length+1,length-ov)
    targets=[float(np.sum(((x[i:i+length]-(x[i:i+length].mean() if remove_mean else 0))*win)**2)/np.sum(win*win)) for i in starts]
    target=float(np.mean(targets));integrated=float(np.sum(d)*df)
    if not np.isfinite(d).all() or not np.isfinite(power).all() or abs(integrated-target)>1e-8*max(1.,target):raise ValueError('Falha numérica/Parseval')
    # Relative numerical energy guard: no arbitrary non-DC peak when detrended segments have zero PSD.
    ac=x-x.mean();peak=None;peak_psd=None;peak_candidates=[];candidate_count=0;peak_status='no_resolved_ac'
    ac_power=float(np.mean(ac*ac));raw_power=float(np.mean(x*x));non_dc_power=float(np.sum(d[1:])*df)
    eps=np.finfo(float).eps
    if len(f)>1 and ac_power>eps*max(raw_power,np.finfo(float).tiny) and non_dc_power>eps*max(integrated,np.finfo(float).tiny):
        maximum=float(np.max(d[1:]));ids=np.flatnonzero(np.isclose(d[1:],maximum,rtol=1e-12,atol=0.))+1
        candidate_count=len(ids);peak_candidates=[float(f[i]) for i in ids[:16]]
        if candidate_count==1:
            k=int(ids[0]);peak=float(f[k]);peak_psd=float(d[k]);peak_status='observed_unique_bin'
            if nf%2==0 and k==len(f)-1:peak_status='observed_nyquist_edge'
        else:peak_status='ambiguous_tied_bins'
    grid_interval=[max(0.,peak-df/2),min(s.rate/2,peak+df/2)] if peak is not None else None
    recipe_verified=verify_recipe(s)
    native=None
    # Use existing native aggregate analysis only for normalized synthetic compatible data.
    if native_reference_available() and recipe_verified and s.source in ('synthetic','verified_synthetic_csv') and s.unit=='normalizado' and float(s.rate).is_integer() and s.rate>=8000 and n<=s.rate*120 and np.max(abs(x))<=8:
        o=orfeu_hybrid.analyze(x,int(s.rate),points=64);native={'schema':o['schema'],'peak_hz':o['channel_metrics'][0]['dominant_aggregate_hz'],'resolution_hz':o['frequency_resolution_hz'],'scope':'ORFEU default Hann Welch aggregate, synthetic only; independent window settings may differ.'}
    avg,sd=statistics_for_signal(x)
    res={'schema':'espectro.analysis.v2','signal_sha256':s.sha(),'source':s.source,'source_sha256':s.source_sha256,'signal_id':s.signal_id,'domain':s.domain,'unit':s.unit,'channel':s.channel,'rate_hz':s.rate,'samples':n,'method':method,'window':window,'remove_mean':remove_mean,'segment_length':length,'noverlap':ov,'nfft':nf,'segments':len(targets),'df_grid_hz':df,'native_resolution_hz':s.rate/length,'enbw_hz':float(enbw),'nyquist_hz':s.rate/2,'psd_unit':psd_unit(s.unit),'spectrum_unit':spectrum_unit(s.unit),'frequency_hz':f.tolist(),'psd':d.tolist(),'spectrum':power.tolist(),'peak_hz':peak,'peak_psd':peak_psd,'peak_status':peak_status,'peak_candidates_hz':peak_candidates,'peak_candidate_count':candidate_count,'peak_grid_cell_hz':grid_interval,'peak_uncertainty':'not_estimated; grid cell is descriptive, not a confidence interval','non_dc_integrated_psd':non_dc_power,'integrated_psd':integrated,'window_weighted_time_power':target,'parseval_abs_error':abs(integrated-target),'mean':avg,'sample_sd':sd,'orfeu_reference':native,'aliasing_status':'declared_below_nyquist_only' if recipe_verified and s.declared_max_frequency is not None else 'cannot_exclude_from_samples','generation_recipe':dict(s.generation) if recipe_verified else None,'recipe_verified':recipe_verified,'time_basis':'declared_uniform_sample_seconds_not_camera_fps','duration_first_last_s':float(t[-1]-t[0]),'max_step_error_s':float(np.max(abs(np.diff(t)-1/s.rate))),'max_grid_residual_s':float(np.max(abs(t-(t[0]+np.arange(n)/s.rate)))),'nyquist_bin_present':nf%2==0,'estimator_uncertainty':'not_estimated; no statistical confidence or physical calibration','limits':['Offline numeric analysis only. No transmission, monitoring, identification, or hardware control.','Bin spacing is not physical resolution; padding interpolates the grid. ENBW documents window bandwidth.','Peak is an observed bin, not proof of physical origin. PSD has squared units per Hz; spectrum has squared units.','Aliasing cannot be excluded from acquired samples alone; declared synthetic frequencies above Nyquist are rejected.']}
    if not native_reference_available():
        res['orfeu_reference_status']='not_distributed_in_public_build'
        res['statistics_provider']='numpy_mean_and_sample_sd'
    res["analysis_sha256"]=digest_result(res)
    return res

def validate_result(r):
    if not isinstance(r,dict) or r.get('schema')!='espectro.analysis.v2':raise ValueError('Analise R1 verificavel requerida')
    try:
        if r.get('analysis_sha256')!=digest_result({k:v for k,v in r.items() if k!='analysis_sha256'}):raise ValueError('Recibo de analise divergente')
        nf=r['nfft'];rate=r['rate_hz'];n=r['samples'];length=r['segment_length'];ov=r['noverlap'];df=r['df_grid_hz']
        if any(type(v)!=int for v in (nf,n,length,ov)) or not 16<=length<=n<=200000 or not length<=nf<=min(4*length,400000) or not 0<=ov<length or not 1<=rate<=192000 or df!=rate/nf or r['native_resolution_hz']!=rate/length or r['nyquist_hz']!=rate/2 or r['nyquist_bin_present']!=(nf%2==0):raise ValueError('Grade/segmentos invalidos')
        f=np.asarray(r['frequency_hz'],float);d=np.asarray(r['psd'],float);sp=np.asarray(r['spectrum'],float)
        if f.ndim!=1 or d.shape!=f.shape or sp.shape!=f.shape or len(f)!=nf//2+1 or not all(np.isfinite(a).all() for a in (f,d,sp)) or np.any(d<0) or np.any(sp<0) or not np.allclose(f,np.arange(len(f))*df,rtol=1e-12,atol=1e-12):raise ValueError('Dados espectrais/grade invalidos')
        if r['psd_unit']!=psd_unit(r['unit']) or r['spectrum_unit']!=spectrum_unit(r['unit']) or not np.allclose(sp,d*r['enbw_hz'],rtol=1e-10,atol=1e-15):raise ValueError('Unidade/normalizacao incoerente')
        if not math.isclose(float(np.sum(d)*df),r['integrated_psd'],rel_tol=1e-10,abs_tol=1e-15):raise ValueError('Potencia/PSD divergente')
        if r['peak_hz'] is not None:
            matches=np.flatnonzero(f[1:]==r['peak_hz'])+1
            if len(matches)!=1:raise ValueError('Pico fora da grade')
            k=int(matches[0]);maximum=float(np.max(d[1:]));ids=np.flatnonzero(np.isclose(d[1:],maximum,rtol=1e-12,atol=0.))+1
            expected_status='observed_nyquist_edge' if nf%2==0 and k==len(f)-1 else 'observed_unique_bin'
            if len(ids)!=1 or int(ids[0])!=k or not math.isclose(float(d[k]),r['peak_psd'],rel_tol=1e-12,abs_tol=0) or r['peak_status']!=expected_status or r['peak_candidate_count']!=1 or r['peak_candidates_hz']!=[float(f[k])] or r['peak_grid_cell_hz']!=[max(0.,float(f[k])-df/2),min(rate/2,float(f[k])+df/2)]:raise ValueError('Pico divergente')
        elif r['peak_psd'] is not None or r['peak_grid_cell_hz'] is not None:raise ValueError('Pico ausente com metadados indevidos')
        elif r['peak_status']=='ambiguous_tied_bins':
            ids=np.flatnonzero(np.isclose(d[1:],np.max(d[1:]),rtol=1e-12,atol=0.))+1
            if len(ids)<2 or r['peak_candidate_count']!=len(ids) or r['peak_candidates_hz']!=[float(f[i]) for i in ids[:16]]:raise ValueError('Candidatos de pico divergentes')
        elif r['peak_status']!='no_resolved_ac' or r['peak_candidate_count']!=0 or r['peak_candidates_hz']!=[]:raise ValueError('Estado do pico invalido')
        return True
    except (KeyError,TypeError,OverflowError) as e:raise ValueError('Analise incompleta/invalida') from e
def verify_analysis(s,r):
    try:
        validate_result(r)
        if r['signal_sha256']!=s.sha():return False
        candidate=analyze(s,r['method'],r['window'],r['remove_mean'],r['segment_length'],r['noverlap'],r['nfft'])
        return candidate==r
    except (ValueError,TypeError,KeyError,OverflowError):return False
