import json,csv
from pathlib import Path
from .spectral_analysis import validate_result,digest_result
def export_json(result,path):
    p=Path(path)
    if p.suffix.lower()!='.json':raise ValueError('JSON obrigatório')
    if result.get('schema')=='espectro.analysis.v2':validate_result(result)
    elif result.get('schema')!='espectro.compare.v2' or result.get('comparison_sha256')!=digest_result({k:v for k,v in result.items() if k!='comparison_sha256'}):raise ValueError('Recibo de comparacao invalido')
    with p.open('x',encoding='utf8') as f:f.write(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def export_csv(result,path):
    p=Path(path)
    if p.suffix.lower()!='.csv':raise ValueError('CSV obrigatório')
    validate_result(result)
    with p.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['frequency_hz','psd','spectrum','psd_unit','spectrum_unit','signal_sha256','source_sha256','rate_hz','method','window','segment_length','noverlap','nfft','remove_mean','analysis_sha256','peak_status','native_resolution_hz','enbw_hz','aliasing_status','source','domain','recipe_verified'])
        for hz,d,sp in zip(result['frequency_hz'],result['psd'],result['spectrum']):w.writerow([hz,d,sp,result['psd_unit'],result['spectrum_unit'],result['signal_sha256'],result['source_sha256'],result['rate_hz'],result['method'],result['window'],result['segment_length'],result['noverlap'],result['nfft'],result['remove_mean'],result['analysis_sha256'],result['peak_status'],result['native_resolution_hz'],result['enbw_hz'],result['aliasing_status'],result['source'],result['domain'],result['recipe_verified']])
