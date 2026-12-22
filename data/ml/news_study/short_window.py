import json,glob,pandas as pd,numpy as np
rng=np.random.default_rng(0); T=pd.Timestamp
o=json.load(open('/tmp/nd.json')); P='/home/claude/btc-agent-repo/data/'
btc=pd.DataFrame(o['btc'],columns=list('tohlc')); btc['t']=pd.to_datetime(btc.t,utc=True); btc=btc.set_index('t')
pr=[json.loads(l) for l in open(P+'predictions.jsonl')]
F=json.loads(o['b22_last_facts.json'])
if not any(p['window_start'].startswith('2026-12-22') for p in pr):
    pr.append(dict(made_at='2026-12-22T13:51+00:00',window_start=F['window']['start_utc'],window_end=F['window']['end_utc'],spot=F['indicators']['price'],base_low=44468.,base_high=46188.,range_68=F['range']['range_68'],range_95=F['range']['range_95'],bias='bearish',composite=F['composite_score'],signals={k:v['score'] for k,v in F['signals'].items()},trade=dict(action='short',entry_type='limit',entry=46188,stop=46800,targets=[44468,43746])))
rows=[]
for p in pr:
    a,b=T(p['window_start']),T(p['window_end']); w=btc[(btc.index>=a.floor('h'))&(btc.index<b)]
    full=btc.index[-1]>=b-pd.Timedelta('1h30min')
    c=w.c.iloc[-1]; r=(c/p['spot']-1)*100
    rows.append(dict(day=p['window_start'][5:10],made=T(p['made_at']),spot=p['spot'],comp=p['composite'],bias=p['bias'],news=p['signals'].get('news'),ret=r,hi=w.h.max(),lo=w.l.min(),full=full,base_in=w.l.min()>=p['base_low'] and w.h.max()<=p['base_high'],close_in=p['base_low']<=c<=p['base_high'],r68=w.l.min()>=p['range_68'][0] and w.h.max()<=p['range_68'][1],r95=w.l.min()>=p['range_95'][0] and w.h.max()<=p['range_95'][1],tr=(p.get('result') or {}).get('trade'),**{'s_'+k:v for k,v in p['signals'].items()}))
D=pd.DataFrame(rows); print(D[['day','spot','comp','bias','news','ret','base_in','close_in','r68','r95','full']].round(2).to_string()); 
f=D[D.full]; print('n',len(f),{k:round(f[k].mean(),2) for k in ('base_in','close_in','r68','r95')})
b=f[f.bias!='neutral']; print('bearish calls',len(b),'down',(b.ret<0).sum(),'<-0.3',(b.ret<-.3).sum(),'mean ret',b.ret.mean(),'| neutral calls',len(f)-len(b),'mean',f[f.bias=='neutral'].ret.mean(),'|ret|<.3',(f[f.bias=='neutral'].ret.abs()<.3).sum(),'| all down',(f.ret<0).sum())
from scipy.stats import spearmanr
for k in ('comp','news'): print(k,'sign hit',(np.sign(f[k])==np.sign(f.ret)).sum(),len(f),'spearman',spearmanr(f[k],f.ret))
print([ (d,t) for d,t in zip(D.day,D.tr) if t])
# ---- trades
t=pd.DataFrame(o['trades']); t['fill_t']=pd.to_datetime(t.fill_t,utc=True,format='mixed'); t['exit_t']=pd.to_datetime(t.exit_t,utc=True,format='mixed'); t['r']=t.r1.where(t.status!='open',t.r_open)
D=D.sort_values('made'); t=pd.merge_asof(t.sort_values('fill_t'),D[['made','day','comp','bias','news']+[c for c in D if c.startswith('s_')]],left_on='fill_t',right_on='made')
t['age']=(t.fill_t-t.made).dt.total_seconds()/3600; t['b']=t.bias.map({'bearish':-1,'neutral':0,'bullish':1})
live=set(pd.read_csv(P+'paper/trades.csv').key); t['acct']=t.key.isin(live)
print('trades',len(t),'briefs',t.day.nunique(),'acct',t.acct.sum(), 'max age',t.age.max())
def clus(d,v='r',B=5000):
    g=[x[v].values for _,x in d.groupby('day')]; 
    if len(g)<3: return (np.nan,np.nan)
    m=[]
    for _ in range(B):
        z=np.concatenate([g[i] for i in rng.integers(0,len(g),len(g))]); m.append(z.mean())
    return tuple(np.percentile(m,[2.5,97.5]).round(3))
def tab(d,name):
    print(f'== {name}'); 
    for l,q in (('all',d),('long',d[d.dir==1]),('short',d[d.dir==-1]),('comp agrees (sign)',d[np.sign(d.comp)==d.dir]),('comp against',d[np.sign(d.comp)==-d.dir]),('bias agrees',d[(d.b==d.dir)]),('bias against',d[(d.b==-d.dir)]),('bias neutral',d[d.b==0]),('news agrees >=.25',d[(d.news.abs()>=.25)&(np.sign(d.news)==d.dir)]),('news against >=.25',d[(d.news.abs()>=.25)&(np.sign(d.news)==-d.dir)]),('news weak',d[d.news.abs()<.25])):
        print(f'{l:22s} n {len(q):4d} win {(q.r>0).mean():.2f} avg {q.r.mean():+.3f} tot {q.r.sum():+7.1f} days {q.day.nunique()} CI {clus(q)}')
tab(t,'replay 30 Nov-22 Dec'); tab(t[t.acct],'account'); 
per=t.groupby('day').apply(lambda x:pd.Series(dict(comp=x.comp.iloc[0],news=x.news.iloc[0],nL=(x.dir==1).sum(),L=x.r[x.dir==1].mean(),nS=(x.dir==-1).sum(),S=x.r[x.dir==-1].mean(),all=x.r.mean(),sgn=(x.r*x.dir).sum()/len(x))),include_groups=False); print(per.round(2).to_string())
def perm(d,sig,B=5000):
    # corr of dir*score with r; permute scores across brief days
    days=d.day.unique(); s=d.groupby('day')[sig].first(); obs=np.corrcoef(d.dir*d.day.map(s),d.r)[0,1]; c=0
    sv=s[days].values
    for _ in range(B):
        m=dict(zip(days,rng.permutation(sv))); c+=abs(np.corrcoef(d.dir*d.day.map(m),d.r)[0,1])>=abs(obs)
    return round(obs,3),round(c/B,3)
for s in ['comp','news']+[c for c in t if c.startswith('s_') and c!='s_news' and t[c].notna().all() and t[c].nunique()>1]: print(s,perm(t,s), 'acct',perm(t[t.acct],s))
# rules
def rule(d):
    tot=d.r.sum()
    for l,k in (('none',d.r.notna()),('R1 no trade against bias',d.b!=-d.dir),('R2 only with comp sign',np.sign(d.comp)==d.dir),('R3 no trade against news>=.25',~((d.news.abs()>=.25)&(np.sign(d.news)==-d.dir))),('R4 fade: block trades WITH bias',d.b!=d.dir)):
        q=d[k]; print(f'{l:34s} n {len(q):4d} avg {q.r.mean():+.3f} tot {q.r.sum():+.1f}  removed {len(d)-len(q)} avg {d[~k].r.mean():+.3f}')
print('REPLAY');rule(t);print('ACCT');rule(t[t.acct]);print('ACCT live>=18Dec20:30');rule(t[t.acct&(t.fill_t>=T("2026-12-18T20:30Z"))])
t.to_pickle('/tmp/t.pkl');D.to_pickle('/tmp/D.pkl');per.to_pickle('/tmp/per.pkl')
print('--- age<=24h'); tab(t[t.age<=24],'replay <=24h')
rng2=np.random.default_rng(3)
def boot(d,k,B=5000):
    g=[(x.r.values,k[x.index].values) for _,x in d.groupby('day')]; out=[]
    for _ in range(B):
        ii=rng2.integers(0,len(g),len(g)); r=np.concatenate([g[i][0] for i in ii]); m=np.concatenate([g[i][1] for i in ii]); out.append(r[m].mean()-r.mean() if m.any() else np.nan)
    return np.nanpercentile(out,[2.5,97.5]).round(3)
print('change in avg R from rule, CI:','R1',boot(t,t.b!=-t.dir),'R2',boot(t,np.sign(t.comp)==t.dir),'R3',boot(t,~((t.news.abs()>=.25)&(np.sign(t.news)==-t.dir))))
