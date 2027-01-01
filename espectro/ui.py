import tkinter as tk
from tkinter import ttk,filedialog
from pathlib import Path
import json,math
import numpy as np
from .signal_io import synthetic,read_fixture_csv,export_fixture_csv
from .spectral_analysis import analyze,WINDOWS,verify_analysis
from .units import UNITS
from .compare import compare,verify_comparison
from .report import export_json,export_csv
BG='#0d192e';PANEL='#1b2841';TEXT='#ecf7ff';NEON='#79d8fb'
class App:
    def __init__(self,root):
        self.root=root;self.signal=self.result=self.reference=self.comparison=self.result_signal=self.reference_signal=self.previous=None;self.pending=False
        root.title('ESPECTRO • Análise espectral offline');root.geometry('1200x700');root.minsize(830,620);root.configure(bg=BG);root.overrideredirect(True)
        bar=tk.Frame(root,bg=PANEL);bar.pack(fill='x');self.icon=None
        icon_path=Path(__file__).resolve().parents[1]/'assets'/'P27-ICON.png'
        if icon_path.is_file():
            self.icon=tk.PhotoImage(file=str(icon_path));root.iconphoto(True,self.icon)
            tk.Label(bar,image=self.icon,bg=PANEL).pack(side='left',padx=10)
        else:
            tk.Label(bar,text='ES',bg=PANEL,fg=NEON,font=('Segoe UI',18,'bold')).pack(side='left',padx=10)
        title=tk.Label(bar,text='ESPECTRO • Sinal numérico offline',bg=PANEL,fg=NEON,font=('Segoe UI',20,'bold'));title.pack(side='left',pady=8)
        def start(e):self.drag=(e.x_root-root.winfo_x(),e.y_root-root.winfo_y())
        def move(e):
            if hasattr(self,'drag'):root.geometry(f'+{e.x_root-self.drag[0]}+{e.y_root-self.drag[1]}')
        title.bind('<ButtonPress-1>',start);title.bind('<B1-Motion>',move)
        tk.Button(bar,text='×',command=root.destroy,bg=PANEL,fg=TEXT,bd=0,font=('Segoe UI',16)).pack(side='right',padx=10)
        tk.Button(bar,text='□',command=self.toggle_size,bg=PANEL,fg=TEXT,bd=0,font=('Segoe UI',14)).pack(side='right');tk.Button(bar,text='−',command=self.minimise,bg=PANEL,fg=TEXT,bd=0,font=('Segoe UI',14)).pack(side='right');root.bind('<Map>',self.restore)
        s=ttk.Style(root);s.theme_use('clam');s.configure('TNotebook',background=BG,borderwidth=0);s.configure('TNotebook.Tab',background=PANEL,foreground=TEXT,padding=(16,10));s.map('TNotebook.Tab',background=[('selected',NEON)],foreground=[('selected',BG)])
        s.configure('TFrame',background=BG);s.configure('TLabel',background=BG,foreground=TEXT,font=('Segoe UI',10));s.configure('TButton',background=PANEL,foreground=TEXT,padding=7);s.map('TButton',background=[('active','#38546c')])
        self.tabs=ttk.Notebook(root);self.tabs.pack(fill='both',expand=True,padx=18,pady=12);self.design=ttk.Frame(self.tabs);self.comp=ttk.Frame(self.tabs);self.proof=ttk.Frame(self.tabs)
        for t,n in [(self.design,'01  Sinal e espectro'),(self.comp,'02  Comparação de espectros'),(self.proof,'03  Proveniência & exportação')]:self.tabs.add(t,text=n)
        self.status=tk.StringVar(value='Somente sinais matematicos ou CSV de fixture propria. Sem audio, sensores ou rede.');ttk.Label(root,textvariable=self.status).pack(anchor='w',padx=18,pady=(0,10))
        self.setup_design();self.setup_compare();self.setup_proof();self.generate();self.run_analysis()
    def toggle_size(self):
        if getattr(self,'maximized',False):self.root.geometry('1200x700');self.maximized=False
        else:self.root.geometry(f'{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0');self.maximized=True
    def minimise(self):self.root.overrideredirect(False);self.root.iconify()
    def restore(self,e):
        if e.widget==self.root and self.root.state()=='normal':self.root.overrideredirect(True)
    def setup_design(self):
        left=ttk.Frame(self.design,padding=12);left.pack(side='left',fill='y')
        self.fields={}
        for i,(k,label,value) in enumerate([('rate','Taxa Hz','8000'),('n','Amostras','800'),('freq','Frequência sintética Hz','440'),('amp','Amplitude','1'),('noise','Ruído','0'),('seed','Seed','7'),('dc','Componente DC','0'),('length','Segmento Welch','256'),('overlap','Sobreposição Welch','128'),('nfft','NFFT (vazio=segmento)','')]):
            ttk.Label(left,text=label).grid(row=i,column=0,sticky='w',pady=3);v=tk.StringVar(value=value);self.fields[k]=v;ttk.Entry(left,textvariable=v,width=13).grid(row=i,column=1,padx=8)
        self.unit=tk.StringVar(value='normalizado');ttk.Label(left,text='Unidade').grid(row=10,column=0,sticky='w');ttk.Combobox(left,textvariable=self.unit,values=UNITS,state='readonly',width=12).grid(row=10,column=1)
        self.method=tk.StringVar(value='periodogram');ttk.Label(left,text='Método').grid(row=11,column=0,sticky='w');ttk.Combobox(left,textvariable=self.method,values=('fft','periodogram','welch'),state='readonly',width=12).grid(row=11,column=1)
        self.window=tk.StringVar(value='hann');ttk.Label(left,text='Janela').grid(row=12,column=0,sticky='w');ttk.Combobox(left,textvariable=self.window,values=WINDOWS,state='readonly',width=12).grid(row=12,column=1)
        self.detrend=tk.BooleanVar(value=True);tk.Checkbutton(left,text='Retirar média',variable=self.detrend,bg=BG,fg=TEXT,selectcolor=PANEL).grid(row=13,column=0,columnspan=2,sticky='w')
        self.auth=tk.BooleanVar();tk.Checkbutton(left,text='CSV de fixture matemática própria',variable=self.auth,bg=BG,fg=TEXT,selectcolor=PANEL).grid(row=14,column=0,columnspan=2,sticky='w')
        self.gen_button=ttk.Button(left,text='Gerar sinal matemático',command=self.generate);self.gen_button.grid(row=15,column=0,columnspan=2,sticky='ew')
        ttk.Button(left,text='Importar CSV de fixture',command=self.load_csv).grid(row=16,column=0,columnspan=2,sticky='ew',pady=4)
        self.an_button=ttk.Button(left,text='Analisar',command=self.run_analysis);self.an_button.grid(row=17,column=0,columnspan=2,sticky='ew')
        ttk.Button(left,text='Voltar analise anterior',command=self.rollback).grid(row=18,column=0,columnspan=2,sticky='ew',pady=4)
        right=ttk.Frame(self.design,padding=12);right.pack(fill='both',expand=True)
        self.wave=tk.Canvas(right,bg=PANEL,height=200,highlightthickness=0);self.wave.pack(fill='both',expand=True)
        self.spec=tk.Canvas(right,bg=PANEL,height=220,highlightthickness=0);self.spec.pack(fill='both',expand=True,pady=8)
        self.info=ttk.Label(right,text='—',wraplength=700);self.info.pack(anchor='w')
        self.zoom=tk.DoubleVar(value=1)
        ttk.Scale(right,from_=1,to=8,variable=self.zoom,command=lambda _ : self.redraw()).pack(fill='x')
        ttk.Label(right,text='Zoom apenas visual • não altera resolução').pack(anchor='w')
    def setup_compare(self):
        row=ttk.Frame(self.comp,padding=14);row.pack(fill='x')
        self.ref_button=ttk.Button(row,text='Fixar resultado atual como referência',command=self.set_reference);self.ref_button.pack(side='left')
        self.cmp_button=ttk.Button(row,text='Comparar candidato atual',command=self.run_compare);self.cmp_button.pack(side='left',padx=10)
        band=ttk.Frame(self.comp,padding=(14,0,14,10));band.pack(fill='x')
        self.band_lo=tk.StringVar();self.band_hi=tk.StringVar()
        ttk.Label(band,text='Faixa opcional Hz:').pack(side='left')
        ttk.Entry(band,textvariable=self.band_lo,width=10).pack(side='left',padx=6)
        ttk.Label(band,text='até').pack(side='left')
        ttk.Entry(band,textvariable=self.band_hi,width=10).pack(side='left',padx=6)
        ttk.Label(band,text='vazios = todos os bins comparáveis').pack(side='left',padx=8)
        self.cmp_text=ttk.Label(self.comp,text='Fixe referência e analise outro sinal.',wraplength=900);self.cmp_text.pack(anchor='w',padx=18)
        self.difference=tk.Canvas(self.comp,bg=PANEL,highlightthickness=0);self.difference.pack(fill='both',expand=True,padx=18,pady=12)
    def setup_proof(self):
        self.receipt=tk.Text(self.proof,bg=PANEL,fg=TEXT,font=('Consolas',10),wrap='word');self.receipt.pack(fill='both',expand=True,padx=18,pady=12);self.receipt.configure(state='disabled')
        row=ttk.Frame(self.proof);row.pack(fill='x')
        ttk.Button(row,text='Exportar análise JSON',command=lambda:self.export('json')).pack(side='left')
        ttk.Button(row,text='Exportar espectro CSV',command=lambda:self.export('csv')).pack(side='left',padx=10)
        ttk.Button(row,text='Exportar comparação JSON',command=lambda:self.export('comparison')).pack(side='left')
        ttk.Button(row,text='Salvar fixture CSV',command=self.save_fixture).pack(side='left',padx=10)
    def vals(self):return {k:v.get() for k,v in self.fields.items()}
    def mathematical(self):
        v=self.vals();return synthetic(float(v["rate"]),int(v["n"]),float(v["freq"]),float(v["amp"]),float(v["noise"]),int(v["seed"]),self.unit.get(),float(v["dc"]))
    def invalidate_comparison(self):
        self.comparison=None;self.difference.delete("all");self.cmp_text.configure(text="Comparacao anterior invalidada. Fixe referencia e compare analise aceita.")
    def accept_signal(self,q):
        if self.result is not None and not self.pending:
            self.previous={k:getattr(self,k) for k in ("signal","result","result_signal","reference","reference_signal","comparison")}
        self.signal=q;self.pending=True;self.invalidate_comparison()
        if self.result:self.render_proof()
    def generate(self):
        try:q=self.mathematical();self.accept_signal(q);self.status.set("Novo sinal matematico; analise anterior arquivada ate recalcular.");return True
        except (ValueError,OverflowError) as e:self.status.set(str(e));return False
    def load_csv(self):
        if not self.auth.get():self.status.set("Confirme origem matematica propria, nao pessoal e sem audio antes de abrir");return
        p=filedialog.askopenfilename(filetypes=[("CSV fixture","*.csv")])
        if p:
            try:
                q=read_fixture_csv(p,self.mathematical(),True);self.accept_signal(q);self.status.set("CSV matematico reproduzido exatamente; execute analise.")
            except (ValueError,OSError,UnicodeError,OverflowError) as e:self.status.set(str(e))
    def save_fixture(self):
        if self.signal is None:self.status.set("Gere fixture primeiro");return
        p=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV matematico","*.csv")])
        if p:
            try:export_fixture_csv(self.signal,p);self.status.set("Fixture matematica salva; para importar use a mesma receita.")
            except (ValueError,OSError) as e:self.status.set(str(e))
    def rollback(self):
        if not self.previous:self.status.set("Nenhuma analise anterior nesta sessao");return
        for k,v in self.previous.items():setattr(self,k,v)
        self.previous=None;self.pending=False
        g=dict(self.signal.generation)
        for field,key in (("rate","rate"),("n","n"),("freq","freq"),("amp","amplitude"),("noise","noise"),("seed","seed"),("dc","dc")):
            if key in g:self.fields[field].set(str(g[key]))
        self.unit.set(self.signal.unit);r=self.result;self.method.set(r["method"]);self.window.set(r["window"]);self.detrend.set(r["remove_mean"]);self.fields["length"].set(str(r["segment_length"]));self.fields["overlap"].set(str(r["noverlap"]));self.fields["nfft"].set(str(r["nfft"]))
        restored_band=(self.comparison or {}).get('requested_band_hz')
        self.band_lo.set(str(restored_band[0]) if restored_band else '');self.band_hi.set(str(restored_band[1]) if restored_band else '')
        if self.comparison:
            c=self.comparison;self.draw(self.difference,c["frequency_hz"],c["psd_difference"],"Diferenca PSD (bins de metrica)");self.cmp_text.configure(text=f"Faixa metrica {c['metric_range_hz']} Hz | diferenca pico {c['peak_difference_hz']} Hz | MAE PSD {c['psd_mae']:.5g}")
        else:self.invalidate_comparison()
        self.redraw();self.render_proof();self.show_result_info();self.status.set("Analise anterior restaurada, SHA preservado.")
    def run_analysis(self):
        if self.signal is None:self.status.set('Gere ou importe antes');return
        try:
            v=self.vals();r=analyze(self.signal,self.method.get(),self.window.get(),self.detrend.get(),int(v['length']),int(v['overlap']),int(v['nfft']) if v['nfft'] else None)
            if self.result is not None and not self.pending and r!=self.result:self.previous={k:getattr(self,k) for k in ("signal","result","result_signal","reference","reference_signal","comparison")}
            self.result=r;self.result_signal=self.signal;self.pending=False;self.invalidate_comparison();self.redraw();self.render_proof()
            self.show_result_info()
            self.status.set('Análise aceita. Amostragem não prova ausência de aliasing.'+(' ORFEU não distribuído nesta edição.' if r.get('orfeu_reference_status') else ''))
        except (ValueError,OverflowError) as e:self.status.set(str(e)+' | análise anterior preservada.')
    def show_result_info(self):
        r=self.result;self.info.configure(text=f"Pico: {r['peak_hz']} Hz ({r['peak_status']}) | grade {r['df_grid_hz']:.4g} Hz | resolucao segmento {r['native_resolution_hz']:.4g} Hz | ENBW {r['enbw_hz']:.4g} Hz\nPSD {r['psd_unit']} | Parseval erro {r['parseval_abs_error']:.3g} | {r['aliasing_status']} | incerteza nao estimada")
    def draw(self,c,x,y,title):
        c.delete('all');w=max(c.winfo_width(),640);h=max(c.winfo_height(),180);c.create_text(12,12,anchor='nw',text=title,fill=NEON)
        c.create_line(44,h-26,w-12,h-26,fill='#8eaabc');c.create_line(44,30,44,h-26,fill='#8eaabc')
        yy=np.asarray(y,float);xx=np.asarray(x,float);idx=np.linspace(0,len(xx)-1,min(len(xx),1000),dtype=int);xx=xx[idx];yy=yy[idx]
        xmin,xmax=float(xx[0]),float(xx[-1]);lo,hi=float(yy.min()),float(yy.max());ys=max(hi-lo,1e-15);xs=max(xmax-xmin,1e-15)
        points=[]
        for a,b in zip(xx,yy):points.extend([44+(w-60)*(a-xmin)/xs,30+(h-58)*(hi-b)/ys])
        if len(points)>=4:c.create_line(*points,fill=NEON,width=1.5)
        c.create_text(50,h-13,anchor='w',text=f'{xmin:.3g} … {xmax:.3g}',fill=TEXT);c.create_text(48,29,anchor='nw',text=f'{hi:.3g}',fill=TEXT)
    def redraw(self):
        if not self.result:return
        r=self.result;s=self.result_signal;z=max(1,self.zoom.get());n=max(16,int(len(s.values)/z));m=max(2,int(len(r['psd'])/z))
        self.draw(self.wave,s.timestamps[:n],s.values[:n],f'Tempo (s) • {s.unit}')
        self.draw(self.spec,r['frequency_hz'][:m],r['psd'][:m],f'Frequência (Hz) • PSD {r["psd_unit"]}')
    def set_reference(self):
        if self.result is None or self.pending or not verify_analysis(self.result_signal,self.result):self.status.set('Nenhuma analise atual verificada');return
        self.reference=self.result;self.reference_signal=self.result_signal;self.invalidate_comparison();self.render_proof();self.status.set('Referencia congelada por SHA de analise. Gere e analise candidato.')
    def run_compare(self):
        if not self.reference or not self.result or self.pending:self.status.set('Fixe referencia e analise candidato atual');return
        try:
            if not verify_analysis(self.reference_signal,self.reference) or not verify_analysis(self.result_signal,self.result):raise ValueError("Recibo nao corresponde ao sinal original")
            lo,hi=self.band_lo.get().strip(),self.band_hi.get().strip()
            if bool(lo)!=bool(hi):raise ValueError('Preencha os dois limites da faixa ou deixe ambos vazios')
            band=[float(lo),float(hi)] if lo else None
            self.comparison=compare(self.reference,self.result,band);c=self.comparison;self.draw(self.difference,c['frequency_hz'],c['psd_difference'],'Diferença PSD na grade comum')
            self.cmp_text.configure(text=f"Faixa metrica {c['metric_range_hz']} Hz | diferença pico {c['peak_difference_hz']} Hz | MAE PSD {c['psd_mae']:.5g}")
            self.tabs.select(self.comp);self.render_proof();self.status.set('Comparação aceita sem reamostragem implícita.')
        except ValueError as e:self.status.set(str(e)+' | comparação anterior preservada.')
    def render_proof(self):
        r={k:v for k,v in self.result.items() if k not in ('frequency_hz','psd','spectrum')};r['bins']=len(self.result['psd']);r['analysis_pending_new_signal']=self.pending
        if self.comparison:r['comparison']={k:v for k,v in self.comparison.items() if k not in ('psd_difference','frequency_hz')}
        self.receipt.configure(state='normal');self.receipt.delete('1.0','end');self.receipt.insert('1.0',json.dumps(r,ensure_ascii=False,indent=2));self.receipt.configure(state='disabled')
    def export(self,kind):
        r=self.comparison if kind=='comparison' else self.result
        if r is None or self.pending:self.status.set('Nada atual a exportar; calcule ou restaure analise');return
        if not verify_analysis(self.result_signal,self.result) or (kind=='comparison' and (not verify_analysis(self.reference_signal,self.reference) or not verify_comparison(self.reference,self.result,r))):self.status.set('Recibo divergente; exportacao recusada');return
        ext='.csv' if kind=='csv' else '.json';p=filedialog.asksaveasfilename(defaultextension=ext,filetypes=[(ext,ext)])
        if p:
            try:(export_csv if kind=='csv' else export_json)(r,p);self.status.set('Exportado. Fonte preservada.')
            except (ValueError,OSError) as e:self.status.set(str(e))
def main():
    r=tk.Tk();App(r);r.mainloop()
