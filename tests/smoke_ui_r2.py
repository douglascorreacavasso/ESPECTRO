"""Hidden desktop smoke; no hardware, network, source data or visible UI."""
from pathlib import Path
import sys,tkinter as tk,json,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from espectro.ui import App
from espectro.compare import verify_comparison
from espectro.spectral_analysis import verify_analysis
def main():
    root=tk.Tk();root.withdraw()
    checks={}
    try:
        app=App(root);root.update_idletasks()
        checks['startup_and_native_analysis']=app.result['peak_hz']==440 and verify_analysis(app.result_signal,app.result)
        checks['tabs_present']=len(app.tabs.tabs())==3
        app.ref_button.invoke();checks['reference_pinned']=app.reference['peak_hz']==440
        app.fields['freq'].set('460');app.gen_button.invoke();app.an_button.invoke()
        app.band_lo.set('430');app.band_hi.set('470');app.cmp_button.invoke()
        r=app.comparison
        checks['native_band_metrics']=r['frequency_hz']==[430.,440.,450.,460.,470.] and r['peak_difference_hz']==20
        checks['native_band_replay']=verify_comparison(app.reference,app.result,r)
        checks['provenance_in_native_text']='requested_band_hz' in app.receipt.get('1.0','end')
        app.band_hi.set('');app.cmp_button.invoke()
        checks['invalid_field_preserves_result']=app.comparison==r and 'limites' in app.status.get()
        app.band_hi.set('470')
        # UI export action, path injected for own ephemeral output only.
        with tempfile.TemporaryDirectory() as d:
            import espectro.ui as ui
            before=ui.filedialog.asksaveasfilename
            target=Path(d)/'comparison.json';ui.filedialog.asksaveasfilename=lambda **_:str(target)
            try:app.export('comparison')
            finally:ui.filedialog.asksaveasfilename=before
            checks['native_export_verified']=json.loads(target.read_text(encoding='utf8'))==r
        app.fields['freq'].set('480');app.gen_button.invoke();app.an_button.invoke();app.rollback()
        checks['native_rollback_restores_band']=app.comparison==r and float(app.band_lo.get())==430 and float(app.band_hi.get())==470
        checks['window_remains_hidden']=root.state()=='withdrawn'
        assert all(checks.values()),checks
        print(json.dumps(checks,ensure_ascii=False))
    finally:root.destroy()
if __name__=='__main__':main()
