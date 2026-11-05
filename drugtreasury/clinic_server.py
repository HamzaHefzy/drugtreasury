"""Same-origin local clinic workspace; deliberately separate from the public demo."""
import csv
import io
import hmac
import json
import sqlite3
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .clinic_workspace import Workspace


def create_clinic_server(db_path, port=8766):
    Workspace(db_path).close()
    assets=Path(__file__).resolve().parent.parent/'web'
    attempts={}
    lock=threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass

        def send(self,status,value,mime='application/json',cookie=None):
            raw=json.dumps(value,allow_nan=False).encode() if mime=='application/json' else value
            self.send_response(status)
            for key,val in [('Content-Type',mime),('Content-Length',str(len(raw))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")]:self.send_header(key,val)
            if cookie:self.send_header('Set-Cookie',cookie)
            self.end_headers();self.wfile.write(raw)

        def origin_ok(self):
            allowed={f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
            return self.headers.get('Host') in allowed and self.headers.get('Origin') in {None,*('http://'+h for h in allowed)}

        def token(self):
            jar=SimpleCookie()
            try:jar.load(self.headers.get('Cookie',''))
            except Exception:return ''
            return jar['dt_session'].value if 'dt_session' in jar else ''

        def body(self):
            if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('JSON is required')
            if self.headers.get('Transfer-Encoding'):raise ValueError('Chunked bodies are unsupported')
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=1200000:raise ValueError('Request must be between 1 byte and 1.2 MB')
            self.connection.settimeout(10)
            raw=self.rfile.read(size)
            if len(raw)!=size:raise ValueError('Incomplete request')
            def pairs(items):
                result={}
                for key,value in items:
                    if key in result:raise ValueError('Duplicate JSON key')
                    result[key]=value
                return result
            def reject(value):raise ValueError('Use decimal strings')
            result=json.loads(raw,object_pairs_hook=pairs,parse_float=reject,parse_constant=reject)
            if not isinstance(result,dict):raise ValueError('JSON object required')
            return result

        def do_GET(self):self.handle_request(False)
        def do_POST(self):self.handle_request(True)

        def handle_request(self,mutation):
            if not self.origin_ok():self.send(403,{'error':'Unrecognized host or origin'});return
            if not self.path.startswith('/clinic-api/'):
                routes={'/brand.css':('brand.css','text/css; charset=utf-8'),'/clinic-tasks.js':('clinic-tasks.js','text/javascript; charset=utf-8'),'/clinic-entry.js':('clinic-entry.js','text/javascript; charset=utf-8'),'/':('clinic.html','text/html; charset=utf-8'),'/clinic.js':('clinic.js','text/javascript; charset=utf-8'),'/clinic.css':('clinic.css','text/css; charset=utf-8'),'/logo.svg':('logo.svg','image/svg+xml'),'/fonts/newsreader-latin.woff2':('fonts/newsreader-latin.woff2','font/woff2'),'/fonts/ibm-plex-sans-latin.woff2':('fonts/ibm-plex-sans-latin.woff2','font/woff2')}
                if mutation or self.path not in routes:self.send(404,{'error':'Not found'});return
                file,mime=routes[self.path]
                self.send(200,(assets/file).read_bytes(),mime);return
            book=Workspace(db_path)
            try:
                payload=self.body() if mutation else None
                if self.path=='/clinic-api/login' and mutation:
                    if set(payload)!={'email','password'}:raise ValueError('Email and password required')
                    with lock:
                        stamp=time.monotonic();recent=[t for t in attempts.get(self.client_address[0],[]) if stamp-t<300]
                        if len(recent)>=10:self.send(429,{'error':'Too many sign-in attempts. Retry in five minutes.'});return
                        recent.append(stamp);attempts[self.client_address[0]]=recent
                    token=book.login(**payload)
                    self.send(200,{'signed_in':True},cookie=f'dt_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800');return
                session=book.session(self.token())
                if mutation and not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),session['csrf']):
                    self.send(403,{'error':'Reload the workspace before making changes'});return
                user=session['user_id']
                if self.path=='/clinic-api/session' and not mutation:
                    self.send(200,{'user':{'email':session['email']},'clinics':book.clinics(user),'csrf_token':session['csrf']});return
                if self.path=='/clinic-api/logout' and mutation:
                    if payload:raise ValueError('No fields expected')
                    book.logout(self.token());self.send(200,{'signed_out':True},cookie='dt_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0');return
                if self.path=='/clinic-api/clinics' and mutation:
                    self.send(201,book.create(user,payload));return
                parts=self.path.strip('/').split('/')
                if len(parts)>=3 and parts[:2]==['clinic-api','clinics']:
                    clinic=parts[2]
                    if len(parts)==3 and not mutation:self.send(200,book.overview(user,clinic));return
                    if len(parts)==4 and parts[3]=='readiness' and not mutation:self.send(200,book.readiness(user,clinic));return
                    if len(parts)==4 and parts[3] in ('map-preview','map-headers') and mutation:
                        book.require(user,clinic)
                        from .clinic_mapping import FIELDS, suggest_columns, preview_clinic_csv
                        from .clinic_imports import MAX_BYTES
                        if parts[3]=='map-preview':
                            self.send(200,preview_clinic_csv(payload));return
                        if set(payload)!={'kind','csv','delimiter'}:raise ValueError('Supply kind, csv and delimiter')
                        kind=payload['kind'];content=payload['csv'];delimiter=payload['delimiter']
                        if not isinstance(kind,str) or kind not in FIELDS:raise ValueError('Choose cases, quotes or outcomes')
                        if not isinstance(content,str) or len(content.encode('utf-8'))>MAX_BYTES:raise ValueError('Supply CSV text up to 1 MiB')
                        if delimiter not in (',','\t',';','|'):raise ValueError('Choose an explicit supported delimiter')
                        try:
                            headers=next(csv.reader(io.StringIO(content.removeprefix('\ufeff'),newline=''),delimiter=delimiter,strict=True),[])
                        except csv.Error:raise ValueError('Malformed CSV header') from None
                        if not headers or len(headers)>200 or any(not h.strip() or len(h)>500 or any(ord(c)<32 for c in h) for h in headers) or len(set(headers))!=len(headers):raise ValueError('Use unique nonempty source headers, up to 200 columns and 500 characters each')
                        self.send(200,{'fields':FIELDS[kind],'headers':headers,'suggestions':suggest_columns(kind,headers)});return
                    if len(parts)==4 and parts[3]=='tasks' and not mutation:self.send(200,book.tasks(user,clinic));return
                    if len(parts)==5 and parts[3]=='tasks':
                        self.send(200,book.update_task(user,clinic,parts[4],payload) if mutation else book.get_task(user,clinic,parts[4]));return
                    if len(parts)==6 and parts[3]=='reviews' and parts[5]=='tasks' and mutation:
                        if payload:raise ValueError('No fields expected')
                        self.send(200,book.derive_tasks(user,clinic,parts[4]));return

                    if len(parts)==4 and parts[3]=='reviews' and mutation:
                        if payload:raise ValueError('No fields expected')
                        self.send(201,book.review(user,clinic));return
                    if len(parts)==4 and parts[3]=='imports' and mutation:self.send(201,book.preview(user,clinic,payload));return
                    if len(parts)==5 and parts[3]=='imports' and not mutation:self.send(200,book.get_import(user,clinic,parts[4]));return
                    if len(parts)==6 and parts[3]=='imports' and parts[5]=='commit' and mutation:
                        if payload:raise ValueError('No fields expected')
                        self.send(200,book.commit(user,clinic,parts[4]));return
                self.send(404,{'error':'Not found'})
            except PermissionError:self.send(401,{'error':'Sign in required or credentials invalid'})
            except LookupError:self.send(404,{'error':'Record not found'})
            except sqlite3.IntegrityError:self.send(409,{'error':'This record already exists. No batch records were committed.'})
            except (ValueError,KeyError,TypeError,UnicodeError,OverflowError) as error:self.send(422,{'error':str(error)[:300]})
            except sqlite3.OperationalError:self.send(503,{'error':'Storage unavailable. Retry the same operation.'})
            except TimeoutError:self.send(408,{'error':'Request timed out'})
            except Exception:self.send(500,{'error':'Unable to process request'})
            finally:book.close()
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)
