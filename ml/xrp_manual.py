import pandas as pd, numpy as np, json, sys
sys.path.insert(0,'.')
from ml.breakout import atr
from ml.xrp_method import simulate
h1=pd.read_csv('data/ml/coin/XRPUSDT_1h.csv.gz',index_col=0,parse_dates=True)
m15=pd.read_csv('data/ml/coin/XRPUSDT_15m.csv.gz',index_col=0,parse_dates=True)
h4=h1.resample('4h').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna(); a1=atr(h1)
T=lambda s: pd.Timestamp(s,tz='UTC')
R=json.load(open('data/ml/xrpusdt_method.json')); BT={r['n']:(T(r['breakout'][:16]),1 if r['dir']=='long' else -1) for r in R}
# n: (leg_start, leg_end, node_from, node_to)  times are 1h candle opens (inclusive)
D={1:('2024-02-26 11:00','2024-02-27 19:00','2024-02-27 03:00','2024-02-27 14:00'),
 5:('2024-09-28 02:00','2024-09-29 15:00','2024-09-28 08:00','2024-09-29 08:00'),
 6:('2024-09-29 15:00','2024-10-03 02:00','2024-10-01 18:00','2024-10-02 14:00'),
 7:('2024-11-13 10:00','2024-11-14 21:00','2024-11-13 18:00','2024-11-14 14:00'),
 9:('2024-11-28 10:00','2024-12-02 01:00','2024-11-30 06:00','2024-12-01 14:00'),
 10:('2025-01-13 12:00','2025-01-15 09:00','2025-01-14 00:00','2025-01-14 23:00'),
 11:('2025-06-20 08:00','2025-06-22 14:00','2025-06-21 23:00','2025-06-22 11:00'),
 15:('2026-01-24 03:00','2026-01-25 20:00','2026-01-24 08:00','2026-01-25 14:00'),
 16:('2026-01-28 16:00','2026-01-31 20:00','2026-01-30 00:00','2026-01-31 06:00'),
 18:('2026-05-26 10:00','2026-05-28 05:00','2026-05-26 20:00','2026-05-27 18:00'),
 19:('2026-05-31 23:00','2026-06-02 19:00','2026-06-01 13:00','2026-06-02 13:00'),
 20:('2026-06-22 14:00','2026-06-24 17:00','2026-06-23 08:00','2026-06-24 12:00'),
 21:('2026-08-19 14:00','2026-08-20 14:00','2026-08-19 22:00','2026-08-20 08:00'),
 22:('2026-10-06 15:00','2026-10-08 17:00','2026-10-07 11:00','2026-10-08 14:00')}
NO={2:'fast',3:'fast',8:'fast',4:'slow',12:'slow',14:'slow',13:'node not mid-leg',15:'node at top of leg (frac 0.2)',17:'choppy, no clean leg'}
rows=[]
for n in sorted(BT):
    bt,sign=BT[n]
    if n in NO: rows.append(dict(n=n,decision='NO - '+NO[n])); continue
    ls,le,nf,nt=map(T,D[n])
    legx=h1.loc[ls:le]; p_s=legx.low.min() if sign==1 else legx.high.max(); p_e=legx.high.max() if sign==1 else legx.low.min()
    nd=h1.loc[nf:nt]; lo,hi=nd.low.min(),nd.high.max()
    frac=((lo+hi)/2-p_s)/(p_e-p_s)
    E=hi if sign==1 else lo; S=(lo if sign==1 else hi)-sign*0.1*a1.asof(bt); Rr=abs(E-S)
    # obstacle: nearest 14-day extreme beyond the leg extreme, formed before leg start
    p=h4.loc[ls-pd.Timedelta(days=100):ls]; v=(p.high if sign==1 else p.low).values; K=84
    obs=[v[i] for i in range(len(p)-K) if ((v[i]==v[max(0,i-K):i+K+1].max() and v[i]>p_e) if sign==1 else (v[i]==v[max(0,i-K):i+K+1].min() and v[i]<p_e))]
    ob=(min(obs) if sign==1 else max(obs)) if obs else None
    room=abs(ob-E)/Rr if ob is not None else np.inf
    tgt=E+sign*2*Rr if room>=2 else (ob if ob is not None else E+sign*2*Rr)
    row=dict(n=n,dir='long' if sign==1 else 'short',leg=[round(p_s,4),round(p_e,4)],node=[round(lo,4),round(hi,4)],frac=round(frac,2),entry=round(E,4),stop=round(S,4),risk_pct=round(Rr/E*100,1),obstacle=None if ob is None else round(ob,4),room=round(room,2) if np.isfinite(room) else 'open')
    if room<1: row.update(decision='NO - room < 1R',r=0)
    else:
        row['decision']='TRADE'; row.update({k:(str(v) if isinstance(v,pd.Timestamp) else v) for k,v in simulate(m15,bt+pd.Timedelta(hours=8),sign,E,S,tgt).items()})
    rows.append(row)
for r in rows: print(r)
json.dump(rows,open('data/ml/xrpusdt_manual.json','w'),indent=1,default=str)
F=[r for r in rows if r.get('decision')=='TRADE' and r.get('result')!='not filled']
print('trades',sum(r.get('decision')=='TRADE' for r in rows),'filled',len(F),'total R',sum(r['r'] for r in F))

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle
from matplotlib.ticker import MaxNLocator
from ml.bo4h_pdf import draw
with PdfPages('data/ml/xrpusdt_manual.pdf') as pdf:
    for r in rows:
        n=r['n']; bt,sign=BT[n]; ce=bt+pd.Timedelta(hours=8)
        fig,ax=plt.subplots(figsize=(11.7,8.3))
        t0=bt-pd.Timedelta(hours=96); t1=(pd.Timestamp(r['exit'])+pd.Timedelta(hours=12)) if r.get('exit') else ce+pd.Timedelta(days=3)
        draw(ax,h1.loc[t0:t1],0.03); ax.axvline(ce,color='gray',ls=':')
        if 'leg' in r:
            ls,le,nf,nt=map(T,D[n])
            ax.plot([ls,le],r['leg'],color='royalblue',lw=2.5)
            ax.add_patch(Rectangle((nf,r['node'][0]),nt+pd.Timedelta('1h')-nf,r['node'][1]-r['node'][0],color='gold',alpha=.35))
            Rr=abs(r['entry']-r['stop'])
            for y,c,l in ((r['entry'],'black','entry'),(r['stop'],'red','stop'),(r['entry']+sign*Rr,'green','1R')):
                ax.hlines(y,ce,t1,color=c,ls='--',lw=1); ax.text(t1,y,f' {l} {y:.4f}',color=c,fontsize=8,va='center')
            if r.get('obstacle'): ax.axhline(r['obstacle'],color='purple',ls=':',lw=1); ax.text(t0,r['obstacle'],f" obstacle {r['obstacle']}",color='purple',fontsize=8)
            if r.get('fill'): ax.plot([pd.Timestamp(r['fill'])],[r['entry']],'k^' if sign==1 else 'kv',ms=9); ax.plot([pd.Timestamp(r['exit'])],[r['entry']],'x',color='k',ms=10,mew=2.5)
        title=f"XRP #{n} {'LONG' if sign==1 else 'SHORT'} breakout {bt:%Y-%m-%d %H:%M} | Claude (manual): {r['decision']}"
        if r.get('decision')=='TRADE': title+=f" | room {r['room']}R | {r.get('result')} {r.get('r'):+}R"
        ax.set_title(title,fontsize=9); ax.yaxis.set_major_locator(MaxNLocator(nbins=22)); ax.yaxis.tick_right(); ax.grid(alpha=.25)
        fig.autofmt_xdate(); pdf.savefig(fig); plt.close(fig)
print('pdf ok')
