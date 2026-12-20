from contextlib import closing
from http.cookiejar import CookieJar
from pathlib import Path
import concurrent.futures
import json
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPCookieProcessor
import app

class Client:
    def __init__(self,port):
        self.url=f'http://127.0.0.1:{port}'
        self.http=build_opener(HTTPCookieProcessor(CookieJar()))
        self.csrf=''
    def req(self,route,data=None,csrf=None):
        h={}
        body=None
        if data is not None:
            h={'Content-Type':'application/json','X-CSRF-Token':self.csrf if csrf is None else csrf}
            body=json.dumps(data).encode()
        try:
            r=self.http.open(Request(self.url+route,data=body,headers=h),timeout=5)
        except HTTPError as e:
            r=e
        with closing(r):
            p=r.read()
            return r.code,json.loads(p) if r.headers.get_content_type()=='application/json' else p
    def initial(self):
        status,j=self.req('/api/session');assert status==200,j
        self.csrf=j['csrf']
        return j
    def sign(self,email,mode='signup'):
        status,j=self.req('/api/'+mode,{'email':email,'password':'test-only-demo-pass'})
        assert status==200,j
        self.csrf=j['csrf']
        return j

class StoreTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'test.sqlite'
        self.srv=app.make_server(self.path,0)
        self.thread=threading.Thread(target=self.srv.serve_forever,daemon=True)
        self.thread.start()
    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()
    def client(self):
        c=Client(self.srv.server_port)
        c.initial()
        return c
    def test_static_catalogue_and_auth_guards(self):
        c=self.client()
        self.assertIn(b'Everyday Edit',c.req('/')[1])
        for p in ('/style.css','/app.js','/icon.svg'):
            self.assertEqual(200,c.req(p)[0])
        status,j=c.req('/api/catalogue')
        self.assertEqual((200,8,3),(status,len(j['products']),len(j['policies'])))
        self.assertEqual(403,c.req('/api/cart',{'product':'metro','delta':1},csrf='invalid')[0])
        self.assertEqual(401,c.req('/api/orders')[0])
        self.assertEqual(403,c.req('/api/admin')[0])
        self.assertEqual(403,c.req('/api/admin/advance',{'id':1,'stage':0})[0])
    def test_guest_merge_order_history_and_stale_staff_transition(self):
        c=self.client()
        self.assertEqual(200,c.req('/api/cart',{'product':'metro','delta':1})[0])
        self.assertEqual(1,len(c.initial()['cart']['items']))
        self.assertEqual(1,len(c.sign('customer@example.test')['cart']['items']))
        status,j=c.req('/api/checkout',{'key':'test-checkout-111'})
        self.assertEqual(200,status)
        oid=j['order']['id']
        self.assertEqual((197800,0,'Confirmed'),(j['order']['total'],len(j['cart']['items']),j['order']['status']))
        status,again=c.req('/api/checkout',{'key':'test-checkout-111'})
        self.assertEqual((200,oid,True),(status,again['order']['id'],again['replayed']))
        other=self.client()
        other.sign('other@example.test')
        self.assertEqual([],other.req('/api/orders')[1]['orders'])
        with closing(app.connect(self.path)) as db:
            app.create_account(db,'staff@example.test','test-only-demo-pass','admin')
        admin=self.client()
        admin.sign('staff@example.test','login')
        self.assertEqual(oid,admin.req('/api/admin')[1]['orders'][0]['id'])
        for n in range(3): self.assertEqual(200,admin.req('/api/admin/advance',{'id':oid,'stage':n})[0])
        self.assertEqual(409,admin.req('/api/admin/advance',{'id':oid,'stage':1})[0])
        reader=self.client()
        reader.sign('customer@example.test','login')
        order=reader.req('/api/orders')[1]['orders'][0]
        self.assertEqual('Delivered',order['status'])
        self.assertEqual(list(app.STAGES),[x['status'] for x in order['history']])
    def test_two_checkouts_last_item_one_winner(self):
        with closing(app.connect(self.path)) as db:
            db.execute("UPDATE products SET stock=1 WHERE id='sip'")
        a,b=self.client(),self.client()
        for i,c in enumerate((a,b)):
            c.sign(f'buyer{i}@example.test')
            self.assertEqual(200,c.req('/api/cart',{'product':'sip','qty':1})[0])
        def checkout(entry):
            i,c=entry
            return c.req('/api/checkout',{'key':'test-concurrent-'+str(i)})[0]
        with concurrent.futures.ThreadPoolExecutor() as pool:
            outcomes=sorted(pool.map(checkout,enumerate((a,b))))
        self.assertEqual([200,409],outcomes)
        with closing(app.connect(self.path)) as db:
            self.assertEqual(0,db.execute("SELECT stock FROM products WHERE id='sip'").fetchone()[0])
            self.assertEqual(1,db.execute('SELECT count(*) FROM orders').fetchone()[0])
    def test_authenticated_bag_persists_between_sessions(self):
        a=self.client()
        a.sign('persist@example.test')
        a.req('/api/cart',{'product':'pulse','qty':2})
        b=self.client()
        bag=b.sign('persist@example.test','login')['cart']
        self.assertEqual(2,bag['items'][0]['qty'])
        self.assertEqual(0,bag['shipping'])
    def test_retrieval_grounding_and_abstention(self):
        c=self.client()
        cases=[
            ('desk lamp under ₹2,000','#product-studio'),
            ('15-inch laptop backpack','#product-metro'),
            ('wireless earbuds with charging case','#product-pulse'),
            ('3.5 mm foldable wired headphones','#product-loop'),
            ('notebooks for journaling','#product-field'),
            ('insulated steel water bottle','#product-sip'),
            ('return policy','#policy-returns'),
            ('shipping fees and delivery time','#policy-delivery'),
            ('are debit cards charged at checkout','#policy-checkout'),
            ('Wi-Fi router',None),
            ('desk lamp under ₹1,000',None),
            ('warranty',None),
        ]
        count=0
        for q,expected in cases:
            with self.subTest(q=q):
                status,a=c.req('/api/chat',{'question':q})
                self.assertEqual(200,status)
                if expected:
                    self.assertFalse(a['abstained'])
                    self.assertEqual(expected,a['sources'][0]['href'])
                    for s in a['sources']:
                        self.assertIn(s['excerpt'],a['answer'])
                        self.assertIn(f'[{s["id"]}]',a['answer'])
                else:
                    self.assertTrue(a['abstained'])
                    self.assertEqual([],a['sources'])
                count+=1
        self.assertEqual(len(cases),count)
if __name__=='__main__':unittest.main()
