import unittest,dataclasses,tempfile,pathlib,json,hashlib
import numpy as np
from scipy import signal
from espectro.signal_io import synthetic,validate,read_numeric_csv
from espectro.spectral_analysis import analyze,native_reference_available
from espectro.compare import compare
from espectro.report import export_csv,export_json
class Tests(unittest.TestCase):
    def test_seno(self):
        a=analyze(synthetic(),window='boxcar');self.assertEqual(a['peak_hz'],440);self.assertAlmostEqual(a['integrated_psd'],.5,places=10);self.assertEqual(a['df_grid_hz'],10)
    def test_hann(self):
        a=analyze(synthetic(),window='hann');self.assertAlmostEqual(a['enbw_hz'],15,places=8);self.assertAlmostEqual(a['integrated_psd'],.5,places=8)
    def test_odd(self):
        a=analyze(synthetic(n=799),method='fft');self.assertLess(a['parseval_abs_error'],1e-10)
    def test_fft_vs_periodogram(self):
        s=synthetic(freq=437,noise=.2,n=803);a=analyze(s,'fft','hann',nfft=1024);b=analyze(s,'periodogram','hann',nfft=1024);np.testing.assert_allclose(a['psd'],b['psd'],rtol=1e-11,atol=1e-15);np.testing.assert_allclose(a['spectrum'],b['spectrum'],rtol=1e-11,atol=1e-15)
    def test_direct_dft(self):
        s=synthetic(rate=100,n=20,freq=10,dc=1,unit='unidades')
        r=analyze(s,'fft','boxcar',False)
        x=np.asarray(s.values);k=np.arange(11);F=np.array([np.sum(x*np.exp(-2j*np.pi*i*np.arange(20)/20)) for i in k]);d=abs(F)**2/(100*20);d[1:-1]*=2
        np.testing.assert_allclose(r['psd'],d,atol=1e-12)
    def test_nyquist_refusal(self):
        for f in (4000,4100):
            with self.assertRaises(ValueError):synthetic(freq=f)
    def test_sampling_mismatch(self):
        s=dataclasses.replace(synthetic(),rate=4000)
        with self.assertRaisesRegex(ValueError,'taxa'):validate(s)
    def test_irregular(self):
        s=synthetic();t=list(s.timestamps);t[2]+=.00001
        with self.assertRaisesRegex(ValueError,'irregular'):validate(dataclasses.replace(s,timestamps=tuple(t)))
    def test_duplicate_time(self):
        s=synthetic();t=list(s.timestamps);t[2]=t[1]
        with self.assertRaises(ValueError):validate(dataclasses.replace(s,timestamps=tuple(t)))
    def test_mask(self):
        s=synthetic();q=list(s.quality);q[0]=False
        with self.assertRaisesRegex(ValueError,'máscara'):validate(dataclasses.replace(s,quality=tuple(q)))
    def test_nan(self):
        s=synthetic();x=list(s.values);x[1]=float('nan')
        with self.assertRaises(ValueError):validate(dataclasses.replace(s,values=tuple(x)))
    def test_bool(self):
        s=synthetic();x=list(s.values);x[1]=True
        with self.assertRaises(ValueError):validate(dataclasses.replace(s,values=tuple(x)))
    def test_units(self):
        with self.assertRaises(ValueError):synthetic(unit='desconhecido')
    def test_psd_vs_power(self):
        a=analyze(synthetic(unit='V'));self.assertEqual(a['psd_unit'],'V²/Hz');self.assertEqual(a['spectrum_unit'],'V²');np.testing.assert_allclose(np.array(a['spectrum']),np.array(a['psd'])*a['enbw_hz'],atol=1e-12)
    def test_zero_padding(self):
        a=analyze(synthetic(),nfft=1600);self.assertEqual(a['native_resolution_hz'],10);self.assertEqual(a['df_grid_hz'],5);self.assertEqual(a['peak_hz'],440)
    def test_no_dc(self):
        a=analyze(synthetic(amplitude=0,dc=2),remove_mean=True);self.assertIsNone(a['peak_hz']);self.assertAlmostEqual(a['integrated_psd'],0)
    def test_dc_retained(self):
        a=analyze(synthetic(amplitude=0,dc=2),method='fft',window='boxcar',remove_mean=False);self.assertIsNone(a['peak_hz']);self.assertAlmostEqual(a['integrated_psd'],4)
    def test_welch(self):
        a=analyze(synthetic(n=8000),method='welch',nperseg=800,overlap=400);self.assertEqual(a['peak_hz'],440);self.assertEqual(a['segments'],19);self.assertLess(a['parseval_abs_error'],1e-10)
    def test_welch_params(self):
        for n,o in ((1000,10),(100,100),(0,0)):
            with self.assertRaises(ValueError):analyze(synthetic(),method='welch',nperseg=n,overlap=o)
    def test_window_invalid(self):
        with self.assertRaises(ValueError):analyze(synthetic(),window='custom')
    def test_padding_invalid(self):
        with self.assertRaises(ValueError):analyze(synthetic(),nfft=100)
    def test_comparison(self):
        r=compare(analyze(synthetic(freq=440)),analyze(synthetic(freq=460)));self.assertEqual(r['peak_difference_hz'],20);self.assertEqual(r['common_range_hz'],[0,4000])
    def test_unit_comparison(self):
        with self.assertRaises(ValueError):compare(analyze(synthetic(unit='V')),analyze(synthetic(unit='mV')))
    def test_resolution_comparison(self):
        with self.assertRaisesRegex(ValueError,'Resolução'):compare(analyze(synthetic(n=800)),analyze(synthetic(n=1600)))
    def test_common_band(self):
        a=analyze(synthetic(rate=8000,n=800));b=analyze(synthetic(rate=4000,n=400));r=compare(a,b);self.assertEqual(r['common_range_hz'],[0,2000]);self.assertEqual(r['bins'],201)
    def test_reference_native(self):
        a=analyze(synthetic())
        if native_reference_available():
            self.assertAlmostEqual(a['orfeu_reference']['peak_hz'],440);self.assertEqual(a['orfeu_reference']['resolution_hz'],10)
        else:
            self.assertIsNone(a['orfeu_reference']);self.assertEqual(a['orfeu_reference_status'],'not_distributed_in_public_build')
            self.assertEqual(a['statistics_provider'],'numpy_mean_and_sample_sd')
    def test_no_reference_for_non_normalized(self):self.assertIsNone(analyze(synthetic(unit='V'))['orfeu_reference'])
    def test_seed(self):self.assertEqual(synthetic(noise=.2).sha(),synthetic(noise=.2).sha());self.assertNotEqual(synthetic(noise=.2).sha(),synthetic(noise=.2,seed=8).sha())
    def test_immutable(self):
        s=synthetic();sha=s.sha();analyze(s);self.assertEqual(s.sha(),sha)
    def test_csv_auth_and_export(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);src=p/'source.csv';s=synthetic(rate=100,n=100,freq=10);src.write_text('time_s,value,quality\n'+''.join(f'{t},{x},1\n' for t,x in zip(s.timestamps,s.values)),encoding='utf8')
            sha=hashlib.sha256(src.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):read_numeric_csv(src,100,'unidades')
            z=read_numeric_csv(src,100,'unidades',True);self.assertEqual(z.source_sha256,sha);r=analyze(z);self.assertEqual(r['aliasing_status'],'cannot_exclude_from_samples')
            export_json(r,p/'r.json');export_csv(r,p/'r.csv');self.assertEqual(json.loads((p/'r.json').read_text(encoding='utf8'))['peak_hz'],10);self.assertIn('psd_unit',(p/'r.csv').read_text(encoding='utf-8-sig'));self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(),sha)
