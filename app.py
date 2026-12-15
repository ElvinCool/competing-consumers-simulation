"""Local web interface. Python 3.9+, no external dependencies."""
import argparse, csv, json, math, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from model import run
from daily import run_daily, SCENARIOS
ROOT = Path(__file__).resolve().parent
LIMITS = {'n': (1,20,True), 'rate': (5,100,False), 'tv': (.5,60,False), 'crash': (0,.02,False), 'dup': (0,.1,False), 'ttl': (.1,86400,False), 'horizon': (10,3600,True), 'seed': (1,1000000000,True)}
DEFAULTS = dict(n=6,rate=20,tv=1,crash=.005,dup=.03,ttl=86400,horizon=600,seed=1,idem=True,scale=False)
LOCK = threading.Lock()
def parameters(raw):
    if not isinstance(raw,dict): raise ValueError('Некорректные параметры.')
    p=DEFAULTS.copy()
    for k,(lo,hi,integer) in LIMITS.items():
        v=raw.get(k,p[k])
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi or (integer and v!=int(v)):
            raise ValueError(f'Параметр {k}: допустимо от {lo} до {hi}.')
        p[k]=int(v) if integer else float(v)
    for k in ('idem','scale'):
        v=raw.get(k,p[k])
        if not isinstance(v,bool): raise ValueError(f'Некорректный переключатель {k}.')
        p[k]=v
    if p['scale'] and p['n']<2: raise ValueError('Для автомасштабирования N должно быть не меньше 2.')
    return p
class Handler(BaseHTTPRequestHandler):
    def respond(self,code,body,kind='application/json; charset=utf-8'):
        if not isinstance(body,bytes): body=json.dumps(body,ensure_ascii=False,allow_nan=False).encode('utf-8')
        self.send_response(code); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path=='/': self.respond(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        elif self.path=='/api/daily':
            try:
                def read(name):
                    with (ROOT/name).open(encoding='utf-8',newline='') as f: return list(csv.DictReader(f))
                self.respond(200,{'rows':read('daily_results.csv'),'hourly':read('daily_hourly.csv')})
            except OSError: self.respond(404,{'error':'Суточный архив не найден. Запустите python3 daily.py.'})
        elif self.path=='/api/batch':
            try:
                with (ROOT/'results.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
                self.respond(200,{'rows':rows})
            except OSError: self.respond(404,{'error':'results.csv не найден. Запустите python3 model.py.'})
        else: self.respond(404,{'error':'Страница не найдена.'})
    def do_POST(self):
        if self.path not in ('/api/run','/api/daily'): return self.respond(404,{'error':'Страница не найдена.'})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=8192: raise ValueError('Некорректный размер запроса.')
            data=json.loads(self.rfile.read(size))
            if self.path=='/api/daily':
                name=data['scenario']; seed=data['seed']; configs=dict(SCENARIOS)
                if name not in configs or type(seed) is not int or not 1<=seed<=1000000000: raise ValueError('Некорректный сценарий или seed.')
                with LOCK: m,h=run_daily(seed=seed,**configs[name])
                return self.respond(200,{'row':dict(scenario=name,seed=seed,**m),'hourly':[dict(scenario=name,seed=seed,**x) for x in h]})
            p=parameters(data['params']); compare=data.get('compare',False)
            if not isinstance(compare,bool): raise ValueError('Некорректный режим сравнения.')
            variants=[dict(p,idem=False),dict(p,idem=True)] if compare else [p]
            with LOCK: results=[{'params':v,'metrics':run(**v)} for v in variants]
            self.respond(200,{'results':results})
        except (ValueError,KeyError,TypeError) as e: self.respond(400,{'error':str(e)})
        except Exception as e: self.respond(500,{'error':f'Ошибка модели: {e}'})
def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--port',type=int,default=8765); parser.add_argument('--no-browser',action='store_true'); args=parser.parse_args()
    try: server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    except OSError as e: parser.exit(1,f'Не удалось запустить сервер: {e}. Попробуйте --port 8766.\n')
    url=f'http://127.0.0.1:{server.server_port}/'; print(f'Интерфейс: {url}\nДля завершения нажмите Ctrl+C.',flush=True)
    if not args.no_browser: threading.Timer(.3,lambda:webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: print('\nСервер остановлен.')
    finally: server.server_close()
if __name__=='__main__': main()
