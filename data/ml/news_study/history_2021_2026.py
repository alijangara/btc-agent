import json,pandas as pd,numpy as np
rng=np.random.default_rng(1); T=pd.Timestamp; R='/home/claude/btc-agent-repo/'
o=json.load(open('/tmp/nd.json')); cl=lambda x,a=-2,b=2:np.clip(x,a,b)
h=pd.read_csv(R+'data/ml/coin/BTCUSDT_1h.csv.gz',index_col=0,parse_dates=True)[['open','high','low','close']]
b=pd.DataFrame(o['btc'],columns=['t','open','high','low','close']); b['t']=pd.to_datetime(b.t,utc=True); b=b.set_index('t'); h=pd.concat([h[h.index<b.index[0]],b])
def fr(k):
    d=pd.DataFrame(o[k]['data'],columns=o[k]['columns']); d['t']=pd.to_datetime(d.t,utc=True,format='mixed'); return d.set_index('t').sort_index()
mac,fng,fund=fr('macro'),fr('fng').iloc[:,0],fr('funding').iloc[:,0]
print(mac.index[0],mac.index[-1],fng.index[0],fund.index[0])
c=h.close; d1=c.resample('1D').last(); h4=c.resample('4h').last()
def macdh(x): m=x.ewm(span=12,adjust=False).mean()-x.ewm(span=26,adjust=False).mean(); return m-m.ewm(span=9,adjust=False).mean()
def rsi(x,n=14):
    q=x.diff(); u=q.clip(lower=0).ewm(alpha=1/n,adjust=False).mean(); w=(-q.clip(upper=0)).ewm(alpha=1/n,adjust=False).mean(); return 100-100/(1+u/w)
E={n:d1.ewm(span=n,adjust=False).mean() for n in (20,50,200)}; rs,mh=rsi(h4),macdh(h4)
bd=d1.pct_change(); W=dict(trend=1.5,momentum=1,funding=1,fear_greed=.5,dxy=.75,nasdaq=.75)
rows=[]
for day in pd.date_range('2020-12-28','2026-12-22',freq='B'):
    t=T(day.strftime('%Y-%m-%d')+' 08:30',tz='America/New_York').tz_convert('UTC'); k=t.floor('h')-pd.Timedelta('1h')
    if k not in c.index: continue
    p=c[k]; y=t.normalize()-pd.Timedelta('1D'); i4=h4.index.searchsorted(t-pd.Timedelta('4h'),side='right')-1
    s={}; n=sum(p>E[x].asof(y) for x in (20,50,200)); s['trend']=cl((n-1.5)*1.2)
    r=rs.iloc[i4]; m=-1. if r>75 else 1. if r<25 else (r-50)/20; s['momentum']=cl(m+(.5 if mh.iloc[i4]>0 else -.5))
    f=fund.asof(t) if t>fund.index[0] else np.nan
    if f==f: s['funding']=-1.5 if f>30 else -.75 if f>15 else 1. if f<-10 else .4 if f<0 else 0.
    g=fng.asof(t); s['fear_greed']=1. if g<20 else .5 if g<35 else -1. if g>80 else -.5 if g>65 else 0.
    m=mac[mac.index<t.normalize()]
    x=m['DXY'].dropna(); s['dxy']=cl(-(x.iloc[-1]/x.iloc[-2]-1)*100/.3)
    x=m['Nasdaq100_fut'].dropna(); q=x.pct_change().iloc[-30:]; co=q.corr(bd.reindex(q.index)); s['nasdaq']=cl(q.iloc[-1]*100*(1 if co>=0 else -1)*min(1,abs(co)*2))
    comp=sum(W[a]*v for a,v in s.items())/sum(W[a] for a in s)
    e=T(day.strftime('%Y-%m-%d')+' 09:30',tz='America/New_York').tz_convert('UTC')+pd.Timedelta('24h'); ke=e.floor('h')-pd.Timedelta('1h')
    rows.append(dict(made=t,comp=comp,ret=(c[ke]/p-1)*100 if ke in c.index else np.nan,**{'s_'+a:v for a,v in s.items()}))
S=pd.DataFrame(rows); S['b']=np.where(S.comp>.35,1,np.where(S.comp<-.35,-1,0)); S=S.dropna(subset=['ret'])
D=pd.read_pickle('/tmp/D.pkl'); z=pd.merge_asof(D.sort_values('made'),S[['made','comp']].rename(columns={'comp':'c2'}),on='made',tolerance=pd.Timedelta('6h'),direction='nearest'); print('recon vs actual corr',z[['comp','c2']].corr().iloc[0,1], z[['day','comp','c2']].round(2).T.to_string())
q=S[S.made<'2026-12-22']; from scipy.stats import spearmanr
print('days',len(q),'share',q.b.value_counts(normalize=True).round(2).to_dict(),'spearman',spearmanr(q.comp,q.ret))
for v in (1,-1,0): w=q[q.b==v]; print(v,len(w),'up',(w.ret>0).mean().round(3),'mean',w.ret.mean().round(3))
w=q[q.b!=0]; hit=(np.sign(w.ret)==w.b).mean(); print('bias hit',hit,len(w),'z',(hit-.5)*2*len(w)**.5); print(w.groupby(w.made.dt.year).apply(lambda x:(np.sign(x.ret)==x.b).mean(),include_groups=False).round(3).to_dict())
t=pd.read_csv(R+'data/ml/v3/out/report/trades_v3_primary.csv',usecols=['base_sym','dir','fill_t','exit_t','r1','r2','trend','status']); t['fill_t']=pd.to_datetime(t.fill_t,utc=True,format='mixed')
t=pd.merge_asof(t.sort_values('fill_t'),S.drop(columns='ret').assign(day=S.made.dt.strftime('%Y-%m-%d')),left_on='fill_t',right_on='made'); t=t.dropna(subset=['comp']); t['r']=t.r1
def clt(x,k='wk'):
    x=x.assign(wk=x.fill_t.dt.strftime('%G-%V')); g=x.groupby('wk').r.agg(['sum','size']); m=x.r.mean(); u=g['sum']-m*g['size']; se=np.sqrt((u**2).sum())/len(x); return m/se
def dif(a,bb):
    x=pd.concat([a.assign(g=1),bb.assign(g=0)]); x['wk']=x.fill_t.dt.strftime('%G-%V'); ma,mb=a.r.mean(),bb.r.mean()
    u=np.where(x.g==1,(x.r-ma)/len(a),-(x.r-mb)/len(bb)); se=np.sqrt((pd.Series(u).groupby(x.wk.values).sum()**2).sum()); return ma-mb,(ma-mb)/se
sg=np.sign(t.comp)*t.dir; G={'all':t,'bias agrees':t[t.b==t.dir],'bias against':t[t.b==-t.dir],'bias neutral':t[t.b==0],'sign agrees':t[sg>0],'sign against':t[sg<0]}
for k,x in G.items(): print(f'{k:14s} n {len(x)} win {(x.r>0).mean():.3f} avg {x.r.mean():+.4f} t {clt(x):+.2f} tot {x.r.sum():+.0f}')
print('agree-against',dif(G['bias agrees'],G['bias against']),dif(G['sign agrees'],G['sign against']))
for a,l in ((1,'long'),(-1,'short')):
    x=t[t.dir==a]; print(l,[(n,len(x[x.b==v]),round(x[x.b==v].r.mean(),3)) for v,n in ((1,'bull'),(0,'neu'),(-1,'bear'))])
print('by year agree/against',{y:(round(x[x.b==x.dir].r.mean(),3),round(x[x.b==-x.dir].r.mean(),3)) for y,x in t.groupby(t.fill_t.dt.year)})
for s in ['comp']+[k for k in t if k.startswith('s_')]:
    x=t.dropna(subset=[s]); v=x[s]*x.dir; xx=x.assign(v=(v-v.mean())/v.std()); be=(xx.v*xx.r).mean()-xx.r.mean()*xx.v.mean(); e=(xx.r-xx.r.mean()-be*xx.v)*xx.v; se=np.sqrt((e.groupby(xx.fill_t.dt.strftime('%G-%V')).sum()**2).sum())/len(xx); A=x[v>=.25];B=x[v<=-.25]; print(f'{s:14s} slope/sd {be:+.4f} t {be/se:+.2f} | agree {len(A)} {A.r.mean():+.3f} against {len(B)} {B.r.mean():+.3f}')
v=t.comp*t.dir; t['dec']=pd.qcut(v,5,labels=False); print(t.groupby('dec').r.agg(['size','mean']).round(3).to_string())
print('##### CHECK')
z=pd.merge_asof(D.sort_values('made'),S.rename(columns={c:c+'_r' for c in S if c!='made'}),on='made',tolerance=pd.Timedelta('6h'),direction='nearest')
for s in ('trend','momentum','funding','fear_greed','dxy','nasdaq'): print(s,'live',z['s_'+s].tolist(),'recon',z[f's_{s}_r'].round(2).tolist())
print(mac[['DXY','Nasdaq100_fut']].tail(8))
# robustness: only the components that can be rebuilt exactly
K=['trend','momentum','funding','fear_greed']; w4={k:W[k] for k in K}
def c4(d): 
    n=sum(d['s_'+k].fillna(0)*w4[k] for k in K); m=sum(d['s_'+k].notna()*w4[k] for k in K); return n/m
S['c4']=c4(S); t['c4']=c4(t); z4=pd.merge_asof(D.assign(l4=c4(D)).sort_values('made'),S[['made','c4']],on='made',tolerance=pd.Timedelta('6h'),direction='nearest'); print('c4 live vs recon',z4[['l4','c4']].round(2).T.to_string(),z4[['l4','c4']].corr().iloc[0,1])
q=S[S.made<'2026-12-22']; print('c4 spearman BTC',spearmanr(q.c4,q.ret),'sign hit',(np.sign(q.c4)==np.sign(q.ret)).mean())
v=t.c4*t.dir; a,bb=t[v>.35],t[v<-.35]; print('c4 agree',len(a),a.r.mean(),clt(a),'against',len(bb),bb.r.mean(),clt(bb),'dif',dif(a,bb)); a,bb=t[v>0],t[v<0]; print('sign',len(a),a.r.mean(),len(bb),bb.r.mean(),dif(a,bb))
S.to_pickle('/tmp/S.pkl'); t.to_pickle('/tmp/t8.pkl')
