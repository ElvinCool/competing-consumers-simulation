import heapq, random, math, statistics, csv, itertools
from collections import deque

def run(n=6,tv=1,crash=.005,dup=.03,idem=True,ttl=86400,horizon=600,seed=1,rate=20,exponential=False,scale=False):
 r=random.Random(seed); events=[]; seq=itertools.count(); q=deque(); busy=0; capacity=n; seen={}; effects=set(); delays=[]; repeats=supp=double=dlq=arr=0; area=cost=qa=0; last=0; peak=0; mid=0
 def push(t,k,x=None): heapq.heappush(events,(t,next(seq),k,x))
 push(r.expovariate(rate),'new'); push(10,'scale') if scale else None
 while events:
  t,_,k,x=heapq.heappop(events)
  if t>horizon: break
  area+=busy*(t-last); cost+=capacity*(t-last); qa+=len(q)*(t-last); last=t
  if k=='new':
   mid+=1; arr+=1; q.append([mid,t,0,0,False]); push(t+r.expovariate(rate),'new')
   if r.random()<dup: push(t+r.uniform(.5,2),'copy',(mid,t))
  elif k=='copy': q.append([x[0],x[1],0,0,False])
  elif k=='timeout':
   m,v=x
   if not m[4] and m[3]==v:
    if m[2]>=5: dlq+=1; m[4]=True
    else: q.append(m)
  elif k=='done':
   m,v=x; i=m[0]
   if idem and seen.get(i,-1)>t: supp+=1
   else:
    if i in effects: double+=1
    else: effects.add(i); delays.append(t-m[1])
    if idem: seen[i]=t+ttl
   if r.random()<crash: push(t+5,'recover')
   else:
    busy-=1
    if m[3]==v: m[4]=True
  elif k=='recover': busy-=1
  elif k=='scale':
   if len(q)>100: capacity=min(20,capacity+1)
   elif len(q)<10: capacity=max(2,busy,capacity-1)
   push(t+10,'scale')
  while q and busy<capacity:
   m=q.popleft()
   if m[4]: continue
   m[2]+=1; m[3]+=1; busy+=1
   if m[2]>1 or m[0] in effects: repeats+=1
   duration=.003 if idem and seen.get(m[0],-1)>t else (r.expovariate(5) if exponential else r.lognormvariate(math.log(.2)-math.log(1.36)/2,math.sqrt(math.log(1.36))))+(.003 if idem else 0)
   push(t+duration,'done',(m,m[3])); push(t+tv,'timeout',(m,m[3]))
  peak=max(peak,len(q))
 area+=busy*(horizon-last); cost+=capacity*(horizon-last); qa+=len(q)*(horizon-last)
 delays.sort(); return dict(mean=statistics.mean(delays) if delays else 0,p95=delays[max(0,math.ceil(.95*len(delays))-1)] if delays else 0,util=area/cost,repeat=repeats,supp=supp,double=double,dlq=dlq,arr=arr,completed=len(effects),cost=cost/3600,queue=qa/horizon,peak=peak)

def batch():
 rows=[]
 scenarios=[('factor',dict(n=n,tv=tv,crash=c)) for n,tv,c in itertools.product([5,6,8,10],[.5,1,5,30],[0,.005,.02])]+[('compare',dict(n=n,idem=i)) for n,i in itertools.product([4,5,6,8],[False,True])]+[('ttl',dict(ttl=t)) for t in [.1,1,10,86400]]+[('scale',dict(n=6,scale=s,rate=30)) for s in [False,True]]+[('validation',dict(n=6,tv=1e9,crash=0,dup=0,idem=False,exponential=True))]
 for name,params in scenarios:
  for seed in range(1,6): rows.append(dict(group=name,n=params.get('n',6),tv=params.get('tv',1),crash=params.get('crash',.005),idem=params.get('idem',True),ttl=params.get('ttl',86400),scale=params.get('scale',False),rate=params.get('rate',20),seed=seed,**run(seed=seed,**params)))
 with open('results.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
if __name__=='__main__': batch()
