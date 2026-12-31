"""Append public economic observations. No account data or site keys needed."""
import datetime as dt, re, json, html, math, urllib.request as net, urllib.parse as url
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
from time import sleep
today=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
day=today.isoformat()
import subprocess
def get(u):
 return subprocess.check_output(['curl','-fsSL','--max-time','18','--retry','1','--max-filesize','15000000',u]).decode('utf8','replace')
def val(x):
 x=float(x)
 if not math.isfinite(x) or abs(x)>1000000:raise ValueError()
 return round(x,3)
def change(a,b):return val(100*(a/b-1))
def fred(k):
 s=get('https://fred.stlouisfed.org/graph/fredgraph.csv?id='+k)
 a=[(d,val(x)) for d,x in (l.split(',') for l in s.splitlines()[1:] if l.count(',')==1) if x not in ('','.') and d<=day]
 d,v=a[-1]
 out={k:v}
 if k=='DCOILBRENTEU':
  tail=[x for t,x in a if (today-dt.date.fromisoformat(t)).days<=32]
  if len(tail)>=16:out['oilmin']=min(tail)
 if k=='BAMLH0A0HYM2':out['widen']=val((v-a[-21][1])*100)
 if k in ['NASDAQCOM','SP500']:out[k]=change(v,a[-21][1])
 if k in ['DGS10','DFII10','DGS2']:out[k+'bp']=val((v-a[-21][1])*100)
 if k in ['PCOPPUSDM','PALUMUSDM','PCOALAUUSDM']:out[k]=change(v,a[-2][1])
 return [d,'https://fred.stlouisfed.org/series/'+k,out]
def cn(k):
 u='https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param='+k+',day,,,70,qfq'
 r=json.loads(get(u))['data'][k]
 a=r.get('qfqday') or r['day']
 if len(a)<40 or a[-1][0]>day:raise ValueError()
 p=[float(row[2]) for row in a]
 out={k:change(p[-1],p[-21])}
 if k=='sh510300':
  v=[float(row[5]) for row in a]
  out['activity']=val(mean(v[-5:])/mean(v[-25:-5]))
 if k=='sh000300':out['fast']=change(p[-1],p[-6])
 return [a[-1][0],u,out]
base='https://www.stats.gov.cn/sj/zxfb/'
patterns={'pmi':'中国采购经理指数运行情况','ret':'社会消费品零售总额','prod':'规模以上工业增加值','pr':'规模以上工业企业利润','fa':'全国固定资产投资','cap':'规模以上工业产能利用率'}
def links():
 found={}
 for i in range(9):
  s=get(base+('index_%d.html'%i if i else ''))
  for href,title in re.findall(r'href="(\./\d{6}/t\d{8}_\d+.html)"[^>]*title=[\x27"]([^\x27"]+)',s):
   for k,p in patterns.items():
    if p in title and k not in found:found[k]=(url.urljoin(base,href),title)
  if len(found)==len(patterns):break
 return found
def clean(s):return re.sub(r'\s+','',html.unescape(re.sub('<[^>]+>','',s)))
def stats(pair):
 u,title=pair
 s=get(u)
 t=clean(s)
 rows=[[clean(c) for c in re.findall('<td[^>]*>(.*?)</td>',r,re.S|re.I)] for r in re.findall('<tr[^>]*>(.*?)</tr>',s,re.S|re.I)]
 def cell(label,n,size):
  return val(next(row[n] for row in rows if len(row)==size and (row[0].endswith(label) and (label!='公共设施管理业' or row[0].replace('其中：','')==label)) and row[n] not in ['','…']))
 def num(pattern):return val(re.search(pattern,t)[1])
 k=next(k for k,p in patterns.items() if p in title)
 y=int(title[:4])
 m=re.search(r'(\d+)月',title)
 period='%04d-%02d'%(y,int(m[1]) if m else 12)
 if k=='pmi':
  a=re.search(r'大型企业PMI为([\d.]+)%.*?中、小型企业PMI分别为([\d.]+)%和([\d.]+)%',t)
  label=title.split('月')[0]+'月'
  out=dict(production=cell(label,2,7),orders=cell(label,3,7),big=val(a[1]),small=val(a[3]))
 elif k=='ret':
  out={key:cell(label,2,5) for key,label in [('home','家用电器和音像器材类'),('eat','餐饮收入'),('drug','中西药品类'),('wine','烟酒类'),('cloth','针纺织品类'),('drink','饮料类')]}
 elif k=='prod':
  out={key:cell(label,2,5) for key,label in [('robots','工业机器人（套）'),('ev','新能源汽车（万辆）'),('autos','汽车（万辆）'),('special','专用设备制造业'),('it','其他电子设备制造业'),('electric','电气机械和器材制造业')]}
 elif k=='pr':
  out={key:cell(label,6,7) for key,label in [('coal','煤炭开采和洗选业'),('metal','有色金属冶炼和压延加工业'),('power','电力、热力生产和供应业'),('autoProfit','汽车制造业'),('brew','酒、饮料和精制茶制造业'),('textile','纺织业'),('petro','石油和天然气开采业'),('equipment','专用设备制造业'),('pharma','医药制造业'),('transport','其他运输设备制造业'),('electProfit','电气机械和器材制造业')]}
  out['ar']=num(r'应收账款平均回收期为([\d.]+)天')
  a=re.search(r'实现利润总额[\d.]+亿元，同比(增长|下降)([\d.]+)%',t)
  if not a:raise ValueError('profit missing')
  out['profit']=val(a[2])*(1 if a[1]=='增长' else -1)
 elif k=='fa':
  out={key:cell(label,1,2) for key,label in [('public','公共设施管理业'),('water','水利管理业'),('tech','其他电子设备制造业'),('equipCap','专用设备制造业')]}
 else:
  out={'use':num(r'工业产能利用率为([\d.]+)%')}
  period='%04d-%02d'%(y,3*('一二三四'.index(re.search('([一二三四])季度',title)[1])+1))
 if k=='pmi' and not all(0<=v<=100 for v in out.values()):raise ValueError()
 return [period,u,out]
def main():
 path=Path('observations.json')
 db=json.loads(path.read_text()) if path.exists() else {'schema':1,'days':[]}
 jobs={k:(fred,k) for k in 'DCOILBRENTEU DGS10 DGS2 DFII10 BAMLH0A0HYM2 DFEDTARU NASDAQCOM SP500 PCOPPUSDM PALUMUSDM PCOALAUUSDM'.split()}
 jobs.update({k:(cn,k) for k in 'sh000300 sh000852 sh000922 sh510300 sh512800 sh515880 sh515030 sh518880 sh512170 sh512690 sh516160'.split()})
 with ThreadPoolExecutor(max_workers=5) as pool:
  tasks={k:pool.submit(f,x) for k,(f,x) in jobs.items()}
  try:tasks.update({k:pool.submit(stats,pair) for k,pair in links().items()})
  except Exception as e:print('listing:',str(e)[:120])
  changes={}
  prior={}
  for row in db['days']:prior.update(row[1])
  errors=[]
  for k in list(jobs)+list(patterns):
   try:
    rec=tasks[k].result()
    dt.date.fromisoformat(rec[0]+'-01' if len(rec[0])==7 else rec[0])
    if rec[0]<prior.get(k,[''])[0] or rec[0]>day:raise ValueError('invalid date')
    if rec!=prior.get(k):changes[k]=rec
   except Exception as e:
    errors.append(k)
    print(k,type(e).__name__,str(e)[:80])
 if len(errors)==len(jobs)+len(patterns):raise RuntimeError('All sources unavailable')
 if db['days'] and db['days'][-1][0]==day:
  db['days'][-1][1].update(changes)
  db['days'][-1][2]=errors
 else:db['days'].append([day,changes,errors])
 print(day,len(changes),'changed',errors,'failed')
 path.write_text(json.dumps(db,ensure_ascii=False,separators=(',',':')))
if __name__=='__main__':main()
