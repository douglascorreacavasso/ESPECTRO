import unittest,dataclasses,tempfile,pathlib,hashlib,json,copy,math
import numpy as np
from espectro.signal_io import Signal,synthetic,validate,verify_recipe,read_fixture_csv,export_fixture_csv
from espectro.spectral_analysis import analyze,verify_analysis,validate_result,digest_result
from espectro.compare import compare,verify_comparison
from espectro.report import export_json,export_csv
def manual(values,rate=100,unit='unidades'):
    return Signal('fixture-arithmetic',tuple((np.arange(len(values))/rate).tolist()),tuple(float(x) for x in values),rate,unit,'numeric',tuple(True for _ in values))
class R1(unittest.TestCase):
 def test_recipe_exact_and_mutation(self):
    s=synthetic(freq=10,rate=100,n=100);self.assertTrue(verify_recipe(s));x=list(s.values);x[2]+=1
    self.assertFalse(verify_recipe(dataclasses.replace(s,values=tuple(x))))
    self.assertRaisesRegex(ValueError,'Receita',validate,dataclasses.replace(s,values=tuple(x)))
 def test_cumulative_drift(self):
    s=synthetic();t=tuple((np.arange(len(s.values))/s.rate*(1+5e-7)).tolist());self.assertRaisesRegex(ValueError,'Deriva',validate,dataclasses.replace(s,timestamps=t))
 def test_domain_mismatch(self):
    s=synthetic();self.assertRaises(ValueError,validate,dataclasses.replace(s,domain='numerico_offline'))
 def test_fixture_csv_exact_and_hash(self):
    s=synthetic(rate=100,n=100,freq=10)
    with tempfile.TemporaryDirectory() as d:
      p=pathlib.Path(d)/'own.csv';export_fixture_csv(s,p);sha=hashlib.sha256(p.read_bytes()).hexdigest()
      z=read_fixture_csv(p,s,True);self.assertEqual(z.source,'verified_synthetic_csv');self.assertEqual(z.source_sha256,sha);self.assertTrue(verify_recipe(z));self.assertTrue(analyze(z)['recipe_verified'])
      self.assertRaises(ValueError,read_fixture_csv,p,synthetic(rate=100,n=100,freq=11),True)
      self.assertRaises(ValueError,read_fixture_csv,p,s,False)
      self.assertRaises(FileExistsError,export_fixture_csv,s,p)
 def test_welch_zero_after_detrend(self):
    r=analyze(manual([1]*32+[2]*32),'welch','boxcar',True,32,0)
    self.assertEqual(r['integrated_psd'],0);self.assertIsNone(r['peak_hz']);self.assertEqual(r['peak_status'],'no_resolved_ac')
 def test_tied_bins_no_arbitrary_peak(self):
    t=np.arange(100)/100;s=manual(np.sin(2*np.pi*10*t)+np.sin(2*np.pi*20*t))
    r=analyze(s,'fft','boxcar');self.assertIsNone(r['peak_hz']);self.assertEqual(r['peak_status'],'ambiguous_tied_bins');self.assertEqual(r['peak_candidate_count'],2)
 def test_small_signal_relative_power(self):
    r=analyze(synthetic(rate=100,n=100,freq=10,amplitude=1e-12,unit='unidades'),'fft','boxcar')
    self.assertEqual(r['peak_hz'],10)
 def test_grid_not_physical_accuracy(self):
    r=analyze(synthetic(rate=100,n=100,freq=10),nfft=400);self.assertEqual(r['df_grid_hz'],.25);self.assertEqual(r['native_resolution_hz'],1);self.assertEqual(r['peak_grid_cell_hz'],[9.875,10.125]);self.assertIn('not_estimated',r['peak_uncertainty'])
 def test_alias_unidentifiability(self):
    t=np.arange(100)/100;a=manual(np.sin(2*np.pi*10*t));b=manual(np.sin(2*np.pi*110*t))
    ra=analyze(a,'fft','boxcar');rb=analyze(b,'fft','boxcar');self.assertEqual(ra['peak_hz'],rb['peak_hz']);self.assertEqual(ra['aliasing_status'],'cannot_exclude_from_samples');self.assertEqual(rb['aliasing_status'],'cannot_exclude_from_samples');np.testing.assert_allclose(ra['psd'],rb['psd'],atol=1e-12)
 def test_nyquist_boundary_weight(self):
    a=analyze(manual(np.cos(np.pi*np.arange(100))),method='fft',window='boxcar',remove_mean=False)
    t=np.arange(200)/200;b=analyze(manual(np.cos(2*np.pi*50*t),200),method='fft',window='boxcar',remove_mean=False)
    r=compare(a,b);self.assertEqual(r['common_range_hz'],[0,50]);self.assertEqual(r['excluded_edge_hz'],50);self.assertEqual(r['metric_range_hz'],[0,49]);self.assertEqual(r['metric_bins'],50);self.assertIsNone(r['peak_difference_hz']);self.assertTrue(verify_comparison(a,b,r))
 def test_odd_boundary_not_excluded(self):
    a=analyze(synthetic(rate=101,n=101,freq=10),window='boxcar');b=analyze(synthetic(rate=202,n=202,freq=10),window='boxcar')
    r=compare(a,b);self.assertIsNone(r['excluded_edge_hz']);self.assertEqual(r['metric_bins'],51)
 def test_work_budget(self):
    s=synthetic(n=10000)
    self.assertRaisesRegex(ValueError,'Orcamento',analyze,s,'welch','hann',True,5000,4999)
 def test_receipt_recalculation_and_tamper(self):
    s=synthetic();r=analyze(s);self.assertTrue(verify_analysis(s,r));a=copy.deepcopy(r)
    a['peak_hz']=10;a['analysis_sha256']=digest_result({k:v for k,v in a.items() if k!='analysis_sha256'});self.assertFalse(verify_analysis(s,a))
    b=copy.deepcopy(r);b['psd'][1]=-1;b['analysis_sha256']=digest_result({k:v for k,v in b.items() if k!='analysis_sha256'});self.assertRaises(ValueError,validate_result,b)
 def test_receipt_source_replay(self):
    s=synthetic(freq=440);r=analyze(s);self.assertFalse(verify_analysis(synthetic(freq=450),r))
 def test_export_no_clobber(self):
    s=synthetic();r=analyze(s)
    with tempfile.TemporaryDirectory() as d:
      p=pathlib.Path(d)/'r.json';export_json(r,p);self.assertRaises(FileExistsError,export_json,r,p)
      q=pathlib.Path(d)/'r.csv';export_csv(r,q);self.assertIn('analysis_sha256',q.read_text(encoding='utf-8-sig').splitlines()[0]);self.assertRaises(FileExistsError,export_csv,r,q)
if __name__=='__main__':unittest.main(verbosity=2)
