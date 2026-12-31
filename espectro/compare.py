import numpy as np
from .spectral_analysis import validate_result,digest_result
def compare(a,b):
    validate_result(a);validate_result(b)
    for k in ('unit','domain','method','window','remove_mean'):
        if a[k]!=b[k]:raise ValueError('Unidade, dominio ou metodo incompatível: '+k)
    for name in ('df_grid_hz','native_resolution_hz','enbw_hz'):
        if not np.isclose(a[name],b[name],rtol=1e-9,atol=1e-12):raise ValueError('Resolução incompatível; recalcular sem interpolação oculta')
    n=min(len(a['psd']),len(b['psd']));fa=np.asarray(a['frequency_hz'][:n]);fb=np.asarray(b['frequency_hz'][:n])
    if not np.allclose(fa,fb,rtol=1e-9,atol=1e-12):raise ValueError('Grades divergentes')
    # One-sided true Nyquist is not doubled; an interior bin of the other transform is doubled.
    an=a['nyquist_bin_present'] and n==len(a['psd']);bn=b['nyquist_bin_present'] and n==len(b['psd'])
    exclude=bool(an!=bn);m=n-int(exclude)
    if m<1:raise ValueError('Sem bins metricamente comparaveis')
    f=fa[:m];x=np.asarray(a['psd'][:m]);y=np.asarray(b['psd'][:m])
    peak=None if a['peak_hz'] is None or b['peak_hz'] is None or max(a['peak_hz'],b['peak_hz'])>f[-1] else b['peak_hz']-a['peak_hz']
    r={'schema':'espectro.compare.v2','reference_sha256':a['signal_sha256'],'candidate_sha256':b['signal_sha256'],'reference_analysis_sha256':a['analysis_sha256'],'candidate_analysis_sha256':b['analysis_sha256'],'unit':a['psd_unit'],'common_range_hz':[float(fa[0]),float(fa[-1])],'bins':n,'metric_range_hz':[float(f[0]),float(f[-1])],'metric_bins':m,'excluded_edge_hz':float(fa[-1]) if exclude else None,'excluded_edge_reason':'Nyquist not doubled vs interior doubled' if exclude else None,'peak_difference_hz':peak,'common_power_reference':float(x.sum()*a['df_grid_hz']),'common_power_candidate':float(y.sum()*b['df_grid_hz']),'psd_mae':float(np.mean(abs(x-y))),'frequency_hz':f.tolist(),'psd_difference':(y-x).tolist(),'segment_counts':[a['segments'],b['segments']],'overlap_fractions':[a['noverlap']/a['segment_length'],b['noverlap']/b['segment_length']],'uncertainty':'not_estimated; descriptive PSD difference only','limits':'Aligned bins only; metrics exclude unequal Nyquist weighting. No statistical equivalence, physical equivalence or resampling.'}
    r['comparison_sha256']=digest_result(r);return r
def verify_comparison(a,b,r):
    try:return compare(a,b)==r
    except (ValueError,KeyError,TypeError,OverflowError):return False
