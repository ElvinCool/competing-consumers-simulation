"""24-hour piecewise Poisson workload, Python 3.9+, standard library only."""
import csv, heapq, itertools, math, random, time
from collections import deque
from pathlib import Path
HORIZON=86400
PROFILE=[(0,6,.25),(6,9,.75),(9,12,1.5),(12,15,2),(15,18,1.25),(18,21,2.5),(21,24,.75)]
MULT=[m for a,b,m in PROFILE for _ in range(a,b)]
END=[b*3600 for a,b,m in PROFILE for _ in range(a,b)]
MU=math.log(.2)-math.log(1.36)/2; SIGMA=math.sqrt(math.log(1.36))
def quantile(v):
    if not v: return None
    v.sort(); return v[math.ceil(.95*len(v))-1]
def run_daily(n=6,tv=1,crash=.005,dup=.03,idem=True,ttl=86400,horizon=HORIZON,seed=1,rate=20,scale=False,policy='reactive'):
    if horizon!=HORIZON: raise ValueError('Суточный профиль: горизонт 86400 с.')
    if policy not in ('reactive','scheduled'): raise ValueError('Неизвестная политика.')
    ra,rd,rs,rc=(random.Random(seed*1009+i) for i in range(4))
    rates=[rate*m for m in MULT]; targets=[min(20,max(2,math.ceil(x*.23/.75))) for x in rates]
    events=[]; seq=itertools.count(); q=deque(); busy=0; capacity=targets[0] if scale and policy=='scheduled' else n
    seen={}; effects=set(); delays=[[] for _ in range(24)]; arrivals=[0]*24; doubles=[0]*24; dlqs=[0]*24
    repeats=supp=double=dlq=arr=0; last=0.; peak=0; mid=0
    ha=[0.]*24; hc=[0.]*24; hq=[0.]*24; hp=[0]*24
    def push(t,k,x=None):
        if t<horizon: heapq.heappush(events,(t,next(seq),k,x))
    def next_arrival(t):
        # Exact NHPP: independent exponential clock on each constant-rate segment.
        while t<horizon:
            h=int(t//3600); end=END[h]; candidate=t+ra.expovariate(rates[h])
            if candidate<end: return candidate
            t=end
        return horizon
    push(next_arrival(0),'new')
    if scale: push(10,'scale')
    for h in range(1,24): push(h*3600,'hour')
    hour=0
    while events:
        t,_,k,x=heapq.heappop(events); dt=t-last; last=t
        ha[hour]+=busy*dt; hc[hour]+=capacity*dt; hq[hour]+=len(q)*dt
        if k=='hour': hour+=1
        elif k=='new':
            mid+=1; arr+=1; arrivals[hour]+=1; q.append([mid,t,0,0,False]); push(next_arrival(t),'new')
            if rd.random()<dup: push(t+rd.uniform(.5,2),'copy',(mid,t))
        elif k=='copy': q.append([x[0],x[1],0,0,False])
        elif k=='timeout':
            m,v=x
            if not m[4] and m[3]==v:
                if m[2]>=5: dlq+=1; dlqs[hour]+=1; m[4]=True
                else: q.append(m)
        elif k=='done':
            m,v=x; i=m[0]
            if idem and seen.get(i,-1)>t: supp+=1
            else:
                if i in effects: double+=1; doubles[hour]+=1
                else: effects.add(i); delays[int(m[1]//3600)].append(t-m[1])
                if idem: seen[i]=t+ttl
            if rc.random()<crash: push(t+5,'recover')
            else:
                busy-=1
                if m[3]==v: m[4]=True
        elif k=='recover': busy-=1
        elif k=='scale':
            if policy=='reactive':
                if len(q)>100: capacity=min(20,capacity+1)
                elif len(q)<10: capacity=max(2,busy,capacity-1)
            else: capacity=max(busy,targets[hour])
            push(t+10,'scale')
        while q and busy<capacity:
            m=q.popleft()
            if m[4]: continue
            m[2]+=1; m[3]+=1; busy+=1
            if m[2]>1 or m[0] in effects: repeats+=1
            duration=.003 if idem and seen.get(m[0],-1)>t else rs.lognormvariate(MU,SIGMA)+(.003 if idem else 0)
            push(t+duration,'done',(m,m[3])); push(t+tv,'timeout',(m,m[3]))
        hp[hour]=max(hp[hour],len(q))
    dt=horizon-last; ha[hour]+=busy*dt; hc[hour]+=capacity*dt; hq[hour]+=len(q)*dt
    hourly=[]
    for h,ds in enumerate(delays):
        hourly.append(dict(hour=h,rate=rates[h],arr=arrivals[h],completed=len(ds),unfinished=arrivals[h]-len(ds),p95=quantile(ds),mean=sum(ds)/len(ds) if ds else None,util=ha[h]/hc[h],capacity=hc[h]/3600,queue=hq[h]/3600,peak=hp[h],double=doubles[h],dlq=dlqs[h]))
    all_delays=list(itertools.chain.from_iterable(delays)); completed=len(all_delays)
    metrics=dict(mean=sum(all_delays)/completed if completed else 0,p95=quantile(all_delays) or 0,util=sum(ha)/sum(hc),repeat=repeats,supp=supp,double=double,dlq=dlq,arr=arr,completed=completed,cost=sum(hc)/3600,queue=sum(hq)/horizon,peak=max(hp))
    return metrics,hourly
SCENARIOS=[('fixed6',dict(n=6)),('fixed16',dict(n=16)),('reactive',dict(n=6,scale=True)),('scheduled',dict(n=6,scale=True,policy='scheduled'))]
def write_csv(path,rows):
    with open(path,'w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
def batch():
    from concurrent.futures import ProcessPoolExecutor
    tasks=[(name,params,seed) for name,params in SCENARIOS for seed in range(1,4)]
    with ProcessPoolExecutor(max_workers=3) as pool: results=list(pool.map(worker,tasks))
    root=Path(__file__).resolve().parent
    write_csv(root/'daily_results.csv',[r for r,h in results]); write_csv(root/'daily_hourly.csv',[x for r,h in results for x in h])
def worker(task):
    name,params,seed=task; start=time.monotonic(); m,h=run_daily(seed=seed,**params)
    print(name,seed,round(time.monotonic()-start,1),m,flush=True)
    return dict(scenario=name,seed=seed,**m),[dict(scenario=name,seed=seed,**x) for x in h]
if __name__=='__main__': batch()
