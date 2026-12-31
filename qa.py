import json,statistics
from pathlib import Path
import numpy as np
from espectro.signal_io import synthetic
from espectro.spectral_analysis import analyze
def main():
    cases=[]
    for w in ('boxcar','hann','hamming','blackman'):
        for method in ('fft','periodogram','welch'):
            for f in (100,440,1000):
                s=synthetic(n=3200,freq=f)
                r=analyze(s,method,w,nperseg=800,overlap=400)
                cases.append({'method':method,'window':w,'true_hz':f,'peak_hz':r['peak_hz'],'parseval_abs_error':r['parseval_abs_error'],'df':r['df_grid_hz'],'source_sha':r['signal_sha256']})
    samples=[]
    # White-noise periodogram vs Welch on identical samples, conservative absolute power target.
    for seed in range(50):
        s=synthetic(n=3200,amplitude=0,noise=1,seed=seed)
        p=analyze(s,'periodogram','hann');w=analyze(s,'welch','hann',nperseg=800,overlap=400)
        # Compare PSD around 1000Hz, both exact bin positions; report variance across independent seeds.
        v1=p['psd'][p['frequency_hz'].index(1000.)];v2=w['psd'][w['frequency_hz'].index(1000.)]
        samples.append({'seed':seed,'periodogram_psd':v1,'welch_psd':v2,'periodogram_power':p['integrated_psd'],'welch_power':w['integrated_psd'],'parseval_abs_error':max(p['parseval_abs_error'],w['parseval_abs_error'])})
    summary={'tone_cases':len(cases),'tone_max_peak_error_hz':max(abs(x['peak_hz']-x['true_hz']) for x in cases),'max_parseval_abs_error':max([x['parseval_abs_error'] for x in cases+samples]),'noise_seeds':len(samples),'noise_periodogram_psd_sd':statistics.stdev(x['periodogram_psd'] for x in samples),'noise_welch_psd_sd':statistics.stdev(x['welch_psd'] for x in samples),'noise_periodogram_mean_power':statistics.mean(x['periodogram_power'] for x in samples),'noise_welch_mean_power':statistics.mean(x['welch_power'] for x in samples)}
    folder=Path(__file__).resolve().parent/'evidencias';folder.mkdir(exist_ok=True);(folder/'QA-ESPECTRAL.json').write_text(json.dumps({'summary':summary,'tones':cases,'noise':samples},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
