import unittest,copy,math,statistics
import numpy as np
from espectro.signal_io import synthetic
from espectro.spectral_analysis import analyze,validate_result,verify_analysis,digest_result,native_reference_available
from espectro.compare import compare,verify_comparison
class R2(unittest.TestCase):
 def setUp(self):
    self.a=analyze(synthetic(freq=440,unit='V'),window='boxcar')
    self.b=analyze(synthetic(freq=460,unit='V'),window='boxcar')
 def test_standalone_stats(self):
    s=synthetic(noise=.25,unit='V'); r=analyze(s)
    self.assertAlmostEqual(r['mean'],statistics.mean(s.values),places=12)
    self.assertAlmostEqual(r['sample_sd'],statistics.stdev(s.values),places=12)
    self.assertTrue(verify_analysis(s,r))
    if not native_reference_available():self.assertIsNone(r['orfeu_reference']);self.assertEqual(r['orfeu_reference_status'],'not_distributed_in_public_build')
 def test_faulty_peak_resealed(self):
    r=copy.deepcopy(self.a); r['peak_hz']=450
    r['analysis_sha256']=digest_result({k:v for k,v in r.items() if k!='analysis_sha256'})
    with self.assertRaisesRegex(ValueError,'Pico'): validate_result(r)
 def test_faulty_peak_metadata(self):
    r=copy.deepcopy(self.a);r['peak_candidates_hz']=[450]
    r['analysis_sha256']=digest_result({k:v for k,v in r.items() if k!='analysis_sha256'})
    with self.assertRaisesRegex(ValueError,'Pico'):compare(r,self.b)
 def test_band_selected(self):
    r=compare(self.a,self.b,[430,470])
    self.assertEqual(r['frequency_hz'],[430.,440.,450.,460.,470.])
    self.assertEqual(r['metric_bins'],5)
    self.assertEqual(r['peak_difference_hz'],20)
    self.assertAlmostEqual(r['common_power_reference'],.5,places=12)
    self.assertAlmostEqual(r['common_power_candidate'],.5,places=12)
    self.assertTrue(verify_comparison(self.a,self.b,r))
 def test_band_excludes_peak(self):
    r=compare(self.a,self.b,[430,450])
    self.assertIsNone(r['peak_difference_hz']);self.assertAlmostEqual(r['common_power_candidate'],0,places=12)
 def test_offgrid_bands_discrete(self):
    r=compare(self.a,self.b,[431,469]);self.assertEqual(r['frequency_hz'],[440.,450.,460.]);self.assertEqual(r['requested_band_hz'],[431.,469.])
 def test_band_negative(self):
    for band in ([0,4001],[449,451],[450,440],[0,math.nan],[0,math.inf],[False,30],[0],['0',10],{},[-1,20]):
        with self.subTest(band=band),self.assertRaises(ValueError):compare(self.a,self.b,band)
 def test_full_unchanged(self):
    r=compare(self.a,self.b);self.assertNotIn('requested_band_hz',r);self.assertEqual(r['bins'],401);self.assertTrue(verify_comparison(self.a,self.b,r))
 def test_band_resealed_rejected(self):
    r=compare(self.a,self.b,[430,470]);r['requested_band_hz']=[0,20]
    r['comparison_sha256']=digest_result({k:v for k,v in r.items() if k!='comparison_sha256'})
    self.assertFalse(verify_comparison(self.a,self.b,r))
    self.assertFalse(verify_comparison(self.a,self.b,[]))
 def test_nyquist_excluded_by_metric_range(self):
    a=analyze(synthetic(rate=100,n=100,freq=10),window='boxcar');b=analyze(synthetic(rate=200,n=200,freq=10),window='boxcar')
    with self.assertRaises(ValueError):compare(a,b,[40,50])
    r=compare(a,b,[40,49]);self.assertEqual(r['metric_range_hz'],[40,49])
 def test_no_fake_native_reference(self):
    r=analyze(synthetic())
    if not native_reference_available():
       self.assertIsNone(r['orfeu_reference'])
       self.assertEqual(r['orfeu_reference_status'],'not_distributed_in_public_build')
if __name__=='__main__':unittest.main()
