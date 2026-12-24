import sys, time
import numpy as np, pandas as pd, polars as pl
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import ind_block as ib

PANEL = sys.argv[1] if len(sys.argv)>1 else '/tmp/panel.csv'
df=pd.read_csv(PANEL); df['date']=pd.to_datetime(df['date'])
t0=time.perf_counter()
W={k: df.pivot(index='date',columns='ticker',values=k).sort_index() for k in ('open','high','low','close','volume')}
o,h,l,c,v=W['open'],W['high'],W['low'],W['close'],W['volume']
t1=time.perf_counter(); P=ib.pandas_block(o,h,l,c,v); t2=time.perf_counter()
print('pandas: pivot %.0f ms · block %.0f ms'%((t1-t0)*1000,(t2-t1)*1000))

plf=pl.from_pandas(df[['ticker','date','open','high','low','close','volume']])
t3=time.perf_counter(); R=ib.polars_block(plf); t4=time.perf_counter()
print('polars: block %.0f ms'%((t4-t3)*1000))
long=R.with_columns(pl.col('date').cast(pl.Datetime('us'))).to_pandas()

tot=0; diff=0; report=[]
for k,pv in P.items():
    if k not in long.columns: report.append((k,'MISSING',0,0)); continue
    a=pv.stack(dropna=False).rename('a').reset_index()
    a.columns=['date','ticker','a']
    b=long[['date','ticker',k]].rename(columns={k:'b'})
    m=a.merge(b,on=['date','ticker'],how='outer',indicator=True)
    only_left=int((m._merge=='left_only').sum()); only_right=int((m._merge=='right_only').sum())
    m=m[m._merge=='both']
    av=m['a'].to_numpy(dtype='float64'); bv=m['b'].to_numpy(dtype='float64')
    if a['a'].dtype==bool or str(a['a'].dtype)=='bool':
        av=m['a'].astype(bool).to_numpy(); bv=m['b'].fillna(False).astype(bool).to_numpy()
        d=(av!=bv); mx=0.0
    else:
        both_nan=np.isnan(av)&np.isnan(bv)
        d=~both_nan & (np.abs(np.nan_to_num(av,nan=0)-np.nan_to_num(bv,nan=0))>0)
        mx=float(np.max(np.abs(np.nan_to_num(av,nan=0)-np.nan_to_num(bv,nan=0)))) if len(av) else 0.0
    n=len(m); nb=int(d.sum()); tot+=n; diff+=nb+only_left+only_right
    report.append((k,n,nb,only_left+only_right,mx))

print('%-12s %9s %8s %8s %10s'%('series','cells','diff','missing','max|d|'))
for r in report:
    if r[1]=='MISSING': print('%-12s %9s'%(r[0],'MISSING')); continue
    print('%-12s %9d %8d %8d %10.3g'%(r[0],r[1],r[2],r[3],r[4]))
print('TOTAL cells %d · differing %d'%(tot,diff))
