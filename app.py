"""Everyday Edit: local storefront and keyless catalogue assistant."""
import argparse
from collections import Counter
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import getpass
import hashlib
import hmac
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import secrets
import sqlite3
import time
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parent
STAGES = ('Confirmed', 'Packed', 'Shipped', 'Delivered')
PRODUCTS = [
 ('metro','Metro Backpack','Bags',189900,15,'A slim water-resistant backpack with a padded sleeve for 15-inch laptops.', 'bag','laptops commute travel water resistant pocket'),
 ('weekender','Weekender Tote','Bags',229900,10,'A canvas carryall with a zipped top and separate bottle pocket.', 'tote','bags travel zipper bottle canvas'),
 ('pulse','Pulse Earbuds','Audio',249900,18,'Wireless earbuds with a USB-C charging case. The total runtime with the case is 20 hours.', 'buds','bluetooth headphones battery music wireless earphones usb c'),
 ('loop','Loop Headphones','Audio',349900,9,'Foldable wired headphones with a 3.5 mm plug and a replaceable cable.', 'headphones','headset music fold wired jack gaming'),
 ('studio','Studio Desk Lamp','Desk',179900,20,'An adjustable desk lamp with a warm light setting and three brightness levels.', 'lamp','lighting study warm reading office bedside'),
 ('fold','Fold Laptop Stand','Desk',119900,12,'A foldable aluminium stand for laptops up to 16 inches, with six height settings.', 'stand','ergonomic portable desk riser laptop height angle'),
 ('field','Field Notebook Set','Desk',39900,35,'Three A5 dot-grid notebooks with 80 pages each.', 'notebook','paper journaling writing diary notes grid'),
 ('sip','Sip Steel Bottle','Carry',89900,30,'A 600 mL insulated stainless steel bottle with a leak-resistant screw cap.', 'bottle','water flask hydration drink hot cool insulated'),
]
POLICIES = (
 ('returns','Return policy','Unopened items can be returned within 14 days of delivery. Start by finding the order in Orders. This demo does not process refunds.', 'returns return refund refunds exchanges opened return window warranty'),
 ('delivery','Delivery policy','Standard delivery takes an estimated 3–5 business days in the demo. It costs ₹79 on orders below ₹1,999 and is free at ₹1,999 or above.', 'shipping delivery courier arrive dispatch days fee charges track tracking'),
 ('checkout','Test checkout policy','Checkout records a test order only. No payment is charged and the site never asks for card details.', 'payments payment charge card upi razorpay cash checkout demo transaction'),
)
S = """
CREATE TABLE IF NOT EXISTS products(id TEXT PRIMARY KEY,name TEXT NOT NULL,category TEXT NOT NULL,price INTEGER NOT NULL CHECK(price>=0),stock INTEGER NOT NULL CHECK(stock>=0),description TEXT NOT NULL,art TEXT NOT NULL,tags TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE NOT NULL,passhash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('customer','admin')));
CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY,user_id INTEGER REFERENCES users(id),csrf TEXT NOT NULL,expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS carts(owner TEXT NOT NULL,product TEXT NOT NULL REFERENCES products(id),qty INTEGER NOT NULL CHECK(qty BETWEEN 1 AND 10),PRIMARY KEY(owner,product));
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),idem TEXT NOT NULL,total INTEGER NOT NULL,shipping INTEGER NOT NULL,stage INTEGER NOT NULL CHECK(stage BETWEEN 0 AND 3),created TEXT NOT NULL,updated TEXT NOT NULL,UNIQUE(user_id,idem));
CREATE TABLE IF NOT EXISTS order_items(order_id INTEGER REFERENCES orders(id),product TEXT, name TEXT NOT NULL, price INTEGER NOT NULL,qty INTEGER NOT NULL,PRIMARY KEY(order_id,product));
CREATE TABLE IF NOT EXISTS order_events(order_id INTEGER REFERENCES orders(id),stage INTEGER NOT NULL,at TEXT NOT NULL,PRIMARY KEY(order_id,stage));
"""
STOP = set('a an the to is are has have i me you my your can could should would tell show want need find recommend for with it on of in from and or which what how when do does this that these those looking recommend available store product items price cost much buy sell selling know please buy any do get there their about check option options'.split())

class ApiError(Exception):
    def __init__(self,status,message):
        self.status, self.message = status, message

def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def cash(p): return f'₹{p // 100:,}' if p%100 == 0 else f'₹{p/100:,.2f}'
def token(): return secrets.token_urlsafe(32)

def connect(path):
    db=sqlite3.connect(path,timeout=5,isolation_level=None)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

@contextmanager
def write(db):
    db.execute('BEGIN IMMEDIATE')
    try:
        yield
        db.execute('COMMIT')
    except Exception:
        db.execute('ROLLBACK')
        raise

def setup(path):
    with closing(connect(path)) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript(S)
        with write(db):
            db.executemany('INSERT OR IGNORE INTO products VALUES (?,?,?,?,?,?,?,?)',PRODUCTS)

def encode_password(password, salt=None):
    salt=salt or secrets.token_bytes(16)
    raw=hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1)
    return salt.hex()+':'+raw.hex()

def validate_account(email,password):
    if not isinstance(email,str) or len(email)>120 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email.strip()):
        raise ApiError(400,'Enter a valid email address.')
    if not isinstance(password,str) or not 10<=len(password)<=128:
        raise ApiError(400,'Use a password between 10 and 128 characters.')
    return email.strip().lower()

def create_account(db,email,password,role='customer'):
    email=validate_account(email,password)
    try:
        return db.execute('INSERT INTO users(email,passhash,role) VALUES(?,?,?)',(email,encode_password(password),role)).lastrowid
    except sqlite3.IntegrityError:
        raise ApiError(409,'That account already exists. Sign in instead.') from None

def authenticate(db,email,password):
    email=validate_account(email,password)
    u=db.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
    salt=bytes.fromhex(u['passhash'].split(':')[0]) if u else bytes(16)
    attempt=encode_password(password,salt)
    if u is None or not hmac.compare_digest(u['passhash'],attempt):
        raise ApiError(401,'Email or password is incorrect.')
    return u['id']

def new_session(db,user_id=None):
    sid=token()
    db.execute('INSERT INTO sessions VALUES(?,?,?,?)',(sid,user_id,token(),int(time.time())+172800))
    return db.execute('SELECT * FROM sessions WHERE id=?',(sid,)).fetchone()

def owner(s):
    return f'u:{s["user_id"]}' if s['user_id'] else f's:{s["id"]}'

def replace_session(db,s,uid):
    with write(db):
        fresh=new_session(db,uid)
        if uid and not s['user_id']:
            db.execute("""INSERT INTO carts(owner, product, qty)
                        SELECT ?,product,qty FROM carts WHERE owner=?
                        ON CONFLICT(owner,product) DO UPDATE SET qty=min(10,qty+excluded.qty)""",(owner(fresh),owner(s)))
            db.execute('DELETE FROM carts WHERE owner=?',(owner(s),))
        db.execute('DELETE FROM sessions WHERE id=?',(s['id'],))
    return fresh

def cart(db,s):
    rows=[dict(x) for x in db.execute('SELECT p.id,p.name,p.price,p.stock,p.art,c.qty FROM carts c JOIN products p ON p.id=c.product WHERE c.owner=? ORDER BY p.name',(owner(s),))]
    sub=sum(x['price']*x['qty'] for x in rows)
    ship=7900 if 0<sub<199900 else 0
    return {'items':rows,'subtotal':sub,'shipping':ship,'total':sub+ship}

def adjust_cart(db,s,product,delta=None,qty=None):
    if not isinstance(product,str):
        raise ApiError(400,'Invalid item.')
    if (type(delta) is not int or delta!=1) and (type(qty) is not int or not 0<=qty<=10):
        raise ApiError(400,'Invalid quantity.')
    with write(db):
        item=db.execute('SELECT stock FROM products WHERE id=?',(product,)).fetchone()
        if item is None: raise ApiError(404,'Item not found.')
        prior=db.execute('SELECT qty FROM carts WHERE owner=? AND product=?',(owner(s),product)).fetchone()
        wanted=(prior['qty'] if prior else 0)+1 if delta==1 else qty
        old=prior['qty'] if prior else 0
        if wanted>10 or (wanted>old and wanted>item['stock']): raise ApiError(409,'Not enough stock for that quantity.')
        if wanted==0:
            db.execute('DELETE FROM carts WHERE owner=? AND product=?',(owner(s),product))
        else:
            db.execute('INSERT INTO carts VALUES(?,?,?) ON CONFLICT(owner,product) DO UPDATE SET qty=excluded.qty',(owner(s),product,wanted))
    return cart(db,s)

def order_view(db,o):
    value=dict(o)
    value.pop('idem',None)
    value.pop('user_id',None)
    value['status']=STAGES[o['stage']]
    value['items']=[dict(r) for r in db.execute('SELECT product,name,price,qty FROM order_items WHERE order_id=? ORDER BY name',(o['id'],))]
    value['history']=[{'status':STAGES[r['stage']],'at':r['at']} for r in db.execute('SELECT stage,at FROM order_events WHERE order_id=? ORDER BY stage',(o['id'],))]
    return value

def checkout(db,s,key):
    uid=s['user_id']
    if not uid: raise ApiError(401,'Sign in to place a test order.')
    if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{12,85}',key):
        raise ApiError(400,'Missing or invalid checkout key.')
    with write(db):
        existing=db.execute('SELECT * FROM orders WHERE user_id=? AND idem=?',(uid,key)).fetchone()
        if existing: return order_view(db,existing),True
        c=cart(db,s)
        if not c['items']: raise ApiError(409,'Your cart is empty.')
        for p in c['items']:
            if db.execute('UPDATE products SET stock=stock-? WHERE id=? AND stock>=?',(p['qty'],p['id'],p['qty'])).rowcount!=1:
                raise ApiError(409,f'{p["name"]} does not have enough stock. Update your cart.')
        stamp=now()
        oid=db.execute('INSERT INTO orders(user_id,idem,total,shipping,stage,created,updated) VALUES(?,?,?,?,0,?,?)',(uid,key,c['total'],c['shipping'],stamp,stamp)).lastrowid
        db.executemany('INSERT INTO order_items VALUES(?,?,?,?,?)',[(oid,p['id'],p['name'],p['price'],p['qty']) for p in c['items']])
        db.execute('INSERT INTO order_events VALUES(?,0,?)',(oid,stamp))
        db.execute('DELETE FROM carts WHERE owner=?',(owner(s),))
        return order_view(db,db.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone()),False

def advance(db,oid,expected):
    if type(oid) is not int or type(expected) is not int or not 0<=expected<3:
        raise ApiError(400,'Invalid order transition.')
    with write(db):
        stamp=now()
        if db.execute('UPDATE orders SET stage=stage+1,updated=? WHERE id=? AND stage=?',(stamp,oid,expected)).rowcount!=1:
            raise ApiError(409,'This order changed. Refresh and try again.')
        db.execute('INSERT INTO order_events VALUES(?,?,?)',(oid,expected+1,stamp))
        return order_view(db,db.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone())

def terms(s):
    raw=re.findall(r'[a-z]+[0-9]*(?:-[a-z0-9]+)?',s.lower())
    return [w for w in raw if w not in STOP]

def bm25(query,docs):
    bag=[Counter(terms(d['search'])) for d in docs]
    n=len(bag)
    avg=sum(sum(x.values()) for x in bag)/max(1,n)
    q=set(query)
    hits=[]
    for doc,t in zip(docs,bag):
        score=0
        for word in q & t.keys():
            df=sum(word in row for row in bag)
            tf=t[word]
            denom=tf+1.35*(.25+.75*sum(t.values())/max(.1,avg))
            score+=math.log(1+(n-df+.5)/(df+.5))*tf*2.35/denom
        if score>0: hits.append((score,doc))
    return sorted(hits,key=lambda x:(-x[0],x[1]['id']))

def assistant_answer(question,products):
    q=question.lower().strip()
    cap_match=re.search(r'(under|below|less than|at most|up to|within|not more than|budget(?: of)?)\s*(?:₹|rs\.?\s*|inr\s*)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)',q)
    cap=None
    exclusive=False
    if cap_match:
        raw=cap_match[2].replace(',','')
        if len(raw)>10: return {'answer':'Enter a smaller budget in rupees.','sources':[],'abstained':True}
        decimal=raw.split('.')
        cap=int(decimal[0])*100+(int(decimal[1].ljust(2,'0')) if len(decimal)>1 else 0)
        exclusive=cap_match[1] in ('under','below','less than')
        q=q[:cap_match.start()]+q[cap_match.end():]
    query=terms(q)
    qr=set(query)
    policy_targets=[]
    if qr & {'return','returns','refund','refunds','exchange','exchanges','warranty','returnable'}: policy_targets.append('returns')
    if qr & {'shipping','delivery','courier','arrive','dispatch','tracking','track'}: policy_targets.append('delivery')
    if qr & {'payments','payment','card','upi','razorpay','cash','checkout','charge'}: policy_targets.append('checkout')
    docs=[{'id':p['id'],'title':p['name'],'href':'#product-'+p['id'],'kind':'product','search':(p['name']+' ')*2+p['category']+' '+p['description']+' '+p['tags'],'fact':p['description'],'price':p['price'],'stock':p['stock']} for p in products]
    policies=[{'id':i,'title':n,'href':'#policy-'+i,'kind':'policy','search':n+' '+fact+' '+tags,'fact':fact} for i,n,fact,tags in POLICIES]
    if policy_targets:
        candidates=[x for x in policies if x['id'] in policy_targets]
        if 'warranty' in qr and not qr & {'returns','return','refund','refunds','exchange','exchanges','returnable'}:
            return {'answer':'The store sources do not specify a warranty. I can answer about returns, delivery, and test checkout.','sources':[],'abstained':True}
        raw_hits=[(0,x) for x in candidates] if len(candidates)>1 else bm25(query,candidates) or [(0,candidates[0])]
    else:
        low=[d for d in docs if cap is None or (d['price']<cap if exclusive else d['price']<=cap)]
        query=[x for x in query if x not in {'rs','inr','rupees','budget','cheapest','most','affordable','lowest','priced','cheap','best'}]
        generic=not query and (cap is not None or bool(qr&{'affordable','cheapest','cheapest','lowest','cheap'}))
        search_terms=[x for x in query if x not in {'stock','inventory','availability'}]
        dictionaries={d['id']:set(terms(d['search'])) for d in docs}
        df={x:sum(x in words for words in dictionaries.values()) for x in set(search_terms)}
        mentioned={x:n for x,n in df.items() if n}
        # Require a rarest known product term so an excluded lamp does not
        # get replaced by a cheap notebook merely on the word "desk".
        if mentioned:
            most_specific={x for x,n in mentioned.items() if n==min(mentioned.values())}
            low=[d for d in low if most_specific & dictionaries[d['id']]]
        raw_hits=[(0,d) for d in sorted(low,key=lambda d:d['price'])] if generic else bm25(search_terms,low)
    raw_hits=raw_hits[:2]
    if not raw_hits:
        detail=' within that budget' if cap is not None else ''
        return {'answer':f'I couldn’t confirm a match{detail} from the catalogue or store policies. Try a product name, a category, or “What is the return policy?”','sources':[],'abstained':True}
    sources=[]
    answers=[]
    for _,d in raw_hits:
        index=len(sources)+1
        line=d['fact']
        if d['kind']=='product':
            availability='In stock.' if d['stock'] else 'Out of stock.'
            line=f'{d["title"]} is {cash(d["price"])}. {d["fact"]} {availability}'
        answers.append(f'{line} [{index}]')
        sources.append({'id':index,'title':d['title'],'href':d['href'],'excerpt':d['fact']})
    return {'answer':'\n\n'.join(answers),'sources':sources,'abstained':False}

class StoreServer(ThreadingHTTPServer):
    daemon_threads=True

class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    server_version='EverydayEdit'
    sys_version=''
    cookie=None
    static={'/':('index.html','text/html; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/icon.svg':('icon.svg','image/svg+xml')}

    def log_message(self, _format,*args):
        # Never log query strings, auth payloads, tokens, or personal input.
        pass

    def send_blob(self,status,mime,content):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(content)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self'; style-src 'self'")
        if self.cookie:
            self.send_header('Set-Cookie',f'ee_session={self.cookie}; Max-Age=172800; Path=/; HttpOnly; SameSite=Strict')
        self.end_headers()
        self.wfile.write(content)

    def reply(self,status,value):
        self.send_blob(status,'application/json; charset=utf-8',json.dumps(value,ensure_ascii=False).encode())

    def data(self):
        try: length=int(self.headers.get('Content-Length','0'))
        except ValueError: raise ApiError(400,'Invalid request length.') from None
        if not 1<=length<=32768:
            self.close_connection=True
            raise ApiError(413,'Invalid request size.')
        if self.headers.get_content_type()!='application/json':
            self.close_connection=True
            raise ApiError(415,'Request must contain JSON.')
        try: body=json.loads(self.rfile.read(length))
        except (ValueError,UnicodeError): raise ApiError(400,'Invalid JSON.') from None
        if not isinstance(body,dict): raise ApiError(400,'Invalid JSON object.')
        return body

    def get_session(self,db,create=False):
        jar=SimpleCookie()
        try: jar.load(self.headers.get('Cookie',''))
        except Exception: jar=SimpleCookie()
        sid=jar.get('ee_session')
        session=db.execute('SELECT * FROM sessions WHERE id=? AND expires>?',(sid.value,int(time.time()))).fetchone() if sid else None
        if session is None and create:
            session=new_session(db)
            self.cookie=session['id']
        return session

    def rotate(self,db,s,uid):
        fresh=replace_session(db,s,uid)
        self.cookie=fresh['id']
        return self.status_view(db,fresh)

    def who(self,db,s):
        if not s or not s['user_id']: return None
        r=db.execute('SELECT id,email,role FROM users WHERE id=?',(s['user_id'],)).fetchone()
        return dict(r) if r else None

    def status_view(self,db,s):
        return {'csrf':s['csrf'],'user':self.who(db,s),'cart':cart(db,s)}

    def get(self,path,db):
        if path=='/api/catalogue':
            return {'products':[dict(r) for r in db.execute('SELECT id,name,category,price,stock,description,art FROM products ORDER BY rowid')],
                    'policies':[{'id':i,'name':n,'text':fact} for i,n,fact,_ in POLICIES]}
        if path=='/api/session': return self.status_view(db,self.get_session(db,True))
        s=self.get_session(db)
        u=self.who(db,s)
        if path=='/api/orders':
            if not u: raise ApiError(401,'Sign in to see your orders.')
            return {'orders':[order_view(db,r) for r in db.execute('SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 100',(u['id'],))]}
        if path=='/api/admin':
            if not u or u['role']!='admin': raise ApiError(403,'Store staff access only.')
            return {'orders':[order_view(db,r) for r in db.execute('SELECT o.*,u.email FROM orders o JOIN users u ON u.id=o.user_id ORDER BY o.id DESC LIMIT 100')],
                    'inventory':[dict(r) for r in db.execute('SELECT id,name,stock FROM products ORDER BY name')]}
        raise ApiError(404,'Page not found.')

    def post(self,path,db,d,s):
        if path=='/api/signup' or path=='/api/login':
            if self.server.is_throttled(self.client_address[0]):
                raise ApiError(429,'Too many sign-in attempts. Try again in a minute.')
            if s['user_id']: raise ApiError(409,'Sign out before switching accounts.')
            email=d.get('email')
            password=d.get('password')
            uid=(create_account if path.endswith('signup') else authenticate)(db,email,password)
            return self.rotate(db,s,uid)
        if path=='/api/logout': return self.rotate(db,s,None)
        if path=='/api/cart': return {'cart':adjust_cart(db,s,d.get('product'),d.get('delta'),d.get('qty'))}
        if path=='/api/checkout':
            result,replay=checkout(db,s,d.get('key'))
            return {'order':result,'replayed':replay,'cart':cart(db,s)}
        if path=='/api/admin/advance':
            u=self.who(db,s)
            if not u or u['role']!='admin': raise ApiError(403,'Store staff access only.')
            return {'order':advance(db,d.get('id'),d.get('stage'))}
        if path=='/api/chat':
            question=d.get('question')
            if not isinstance(question,str) or not 2<=len(question.strip())<=280:
                raise ApiError(400,'Ask a question between 2 and 280 characters.')
            products=[dict(r) for r in db.execute('SELECT * FROM products')]
            return assistant_answer(question,products)
        raise ApiError(404,'Page not found.')

    def dispatch(self,method):
        self.cookie=None
        port=self.server.server_port
        hosts={f'localhost:{port}',f'127.0.0.1:{port}'}
        host=(self.headers.get('Host') or '').lower()
        try:
            if host not in hosts:
                self.close_connection=True
                raise ApiError(403,'Open the localhost URL printed by the app.')
            path=urlsplit(self.path).path
            if method=='GET' and path in self.static:
                file,mime=self.static[path]
                self.send_blob(HTTPStatus.OK,mime,(ROOT/'static'/file).read_bytes())
                return
            with closing(connect(self.server.db_path)) as db:
                if method=='GET':
                    response=self.get(path,db)
                else:
                    s=self.get_session(db)
                    expected=s['csrf'] if s else ''
                    header=self.headers.get('X-CSRF-Token','')
                    origin=self.headers.get('Origin')
                    if not expected or not hmac.compare_digest(expected.encode(),header.encode()) or (origin is not None and origin!='http://'+host):
                        self.close_connection=True
                        raise ApiError(403,'Refresh the page and try again.')
                    response=self.post(path,db,self.data(),s)
                self.reply(200,response)
        except ApiError as e:
            self.reply(e.status,{'error':e.message})
        except (BrokenPipeError,ConnectionResetError):
            return
        except sqlite3.Error as e:
            print('Store database error:',type(e).__name__,flush=True)
            self.reply(503,{'error':'Store data is temporarily unavailable. Try again.'})

    def do_GET(self): self.dispatch('GET')
    def do_POST(self): self.dispatch('POST')

def make_server(path,port=8000):
    from collections import deque
    from threading import Lock
    setup(path)
    srv=StoreServer(('127.0.0.1',port),Handler)
    srv.db_path=path
    lock=Lock()
    times=deque()
    def check(_ip):
        with lock:
            curr=time.monotonic()
            while times and times[0]<curr-60: times.popleft()
            if len(times)>=12: return True
            times.append(curr)
            return False
    srv.is_throttled=check
    return srv

def main():
    p=argparse.ArgumentParser(description='Run the Everyday Edit local storefront.')
    p.add_argument('--port',type=int,default=8000)
    p.add_argument('--database',type=Path,default=ROOT/'everyday-edit.sqlite')
    p.add_argument('--admin',action='store_true',help='Create a staff account (email and password prompt).')
    p.add_argument('--no-browser',action='store_true',help='Do not open your browser automatically.')
    args=p.parse_args()
    if args.admin:
        setup(args.database)
        try:
            user=input('Staff email: ').strip()
            password=getpass.getpass('Staff password (10+ characters): ')
            if password!=getpass.getpass('Confirm password: '): p.exit(2,'Passwords did not match.\n')
            with closing(connect(args.database)) as db: create_account(db,user,password,'admin')
        except ApiError as e: p.exit(2,e.message+'\n')
        print('Staff account created. Sign in through the storefront on next launch.')
        return
    try: srv=make_server(args.database,args.port)
    except OSError as e: p.exit(2,f'Could not start the server: {e}. Try --port 8001.\n')
    url=f'http://127.0.0.1:{srv.server_port}'
    print(f'Everyday Edit: {url} — test orders only. Press Ctrl+C to stop.',flush=True)
    if not args.no_browser:
        try: webbrowser.open(url)
        except webbrowser.Error: pass
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally: srv.server_close()

if __name__=='__main__':
    main()
