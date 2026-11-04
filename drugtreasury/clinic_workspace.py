"""Persistent, membership-scoped financial workspaces for a controlled local pilot."""
import hashlib
import hmac
import json
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from .algorithm import evaluate, backtest


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Workspace:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=15)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS clinic_users(user_id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,salt TEXT NOT NULL,password_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS clinic_sessions(session_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES clinic_users,csrf TEXT NOT NULL,expires TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS clinic_profiles(clinic_id TEXT PRIMARY KEY,name TEXT NOT NULL,specialty TEXT NOT NULL,currency TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS clinic_members(clinic_id TEXT REFERENCES clinic_profiles,user_id TEXT REFERENCES clinic_users,PRIMARY KEY(clinic_id,user_id));
        CREATE TABLE IF NOT EXISTS clinic_imports(import_id TEXT PRIMARY KEY,clinic_id TEXT NOT NULL REFERENCES clinic_profiles,kind TEXT NOT NULL,filename TEXT NOT NULL,created_at TEXT NOT NULL,status TEXT NOT NULL,source_sha256 TEXT NOT NULL,content TEXT NOT NULL,preview TEXT NOT NULL,UNIQUE(clinic_id,kind,source_sha256));
        CREATE TABLE IF NOT EXISTS clinic_records(clinic_id TEXT NOT NULL REFERENCES clinic_profiles,kind TEXT NOT NULL,record_key TEXT NOT NULL,payload TEXT NOT NULL,import_id TEXT NOT NULL REFERENCES clinic_imports,PRIMARY KEY(clinic_id,kind,record_key));
        CREATE TABLE IF NOT EXISTS clinic_reviews(review_id TEXT PRIMARY KEY,clinic_id TEXT NOT NULL REFERENCES clinic_profiles,created_at TEXT NOT NULL,result TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS clinic_events(event_id TEXT PRIMARY KEY,clinic_id TEXT,user_id TEXT NOT NULL,action TEXT NOT NULL,record_id TEXT NOT NULL,created_at TEXT NOT NULL);
        ''')

    def close(self):
        self.db.close()

    def add_user(self, email, password):
        email = self.email(email)
        if not isinstance(password, str) or not 14 <= len(password) <= 256:
            raise ValueError('Use a password between 14 and 256 characters')
        salt = secrets.token_hex(16)
        hashed = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
        with self.db:
            self.db.execute('INSERT INTO clinic_users VALUES(?,?,?,?)', (secrets.token_hex(16), email, salt, hashed))
        return {'email': email}

    @staticmethod
    def email(value):
        if not isinstance(value, str) or len(value)>254 or '@' not in value or any(c.isspace() for c in value):
            raise ValueError('A valid email is required')
        return value.strip().lower()

    def login(self, email, password):
        email = self.email(email)
        if not isinstance(password, str) or len(password)>256:
            raise PermissionError('Invalid credentials')
        row = self.db.execute('SELECT * FROM clinic_users WHERE email=?', (email,)).fetchone()
        salt = bytes.fromhex(row['salt']) if row else bytes(16)
        candidate = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1).hex()
        if not row or not hmac.compare_digest(candidate, row['password_hash']):
            raise PermissionError('Invalid credentials')
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        expires = (datetime.now(timezone.utc)+timedelta(hours=8)).isoformat()
        with self.db:
            self.db.execute('DELETE FROM clinic_sessions WHERE expires<=?', (now(),))
            self.db.execute('INSERT INTO clinic_sessions VALUES(?,?,?,?)', (digest(token),row['user_id'],csrf,expires))
        return token

    def session(self, token):
        if not isinstance(token,str) or len(token)>200:
            raise PermissionError('Sign in required')
        row = self.db.execute('SELECT s.*,u.email FROM clinic_sessions s JOIN clinic_users u USING(user_id) WHERE session_hash=? AND expires>?', (digest(token),now())).fetchone()
        if not row:
            raise PermissionError('Sign in required')
        return dict(row)

    def logout(self, token):
        with self.db:
            self.db.execute('DELETE FROM clinic_sessions WHERE session_hash=?', (digest(token),))

    def clinics(self, user):
        return [dict(r) for r in self.db.execute('SELECT p.* FROM clinic_profiles p JOIN clinic_members m USING(clinic_id) WHERE m.user_id=? ORDER BY p.created_at', (user,))]

    def require(self, user, clinic):
        row = self.db.execute('SELECT p.* FROM clinic_profiles p JOIN clinic_members m USING(clinic_id) WHERE p.clinic_id=? AND m.user_id=?', (clinic,user)).fetchone()
        if not row:
            raise LookupError('Clinic not found')
        return dict(row)

    def event(self,user,clinic,action,record):
        self.db.execute('INSERT INTO clinic_events VALUES(?,?,?,?,?,?)', (secrets.token_hex(16),clinic,user,action,record,now()))

    def create(self,user,payload):
        if not isinstance(payload,dict) or set(payload)!={'name','specialty','currency'}:
            raise ValueError('Provide name, specialty and currency')
        for key in ('name','specialty'):
            if not isinstance(payload[key],str) or not payload[key].strip() or len(payload[key])>160:
                raise ValueError('Clinic name and specialty must be 1–160 characters')
        if payload['currency']!='USD':
            raise ValueError('Only USD financial models are currently supported')
        clinic = {'clinic_id':secrets.token_hex(16),'name':payload['name'].strip(),'specialty':payload['specialty'].strip(),'currency':'USD','created_at':now()}
        with self.db:
            self.db.execute('INSERT INTO clinic_profiles VALUES(?,?,?,?,?)', tuple(clinic.values()))
            self.db.execute('INSERT INTO clinic_members VALUES(?,?)', (clinic['clinic_id'],user))
            self.event(user,clinic['clinic_id'],'clinic_created',clinic['clinic_id'])
        return clinic

    def invite_local_user(self, owner, clinic, email):
        self.require(owner,clinic)
        row=self.db.execute('SELECT user_id FROM clinic_users WHERE email=?',(self.email(email),)).fetchone()
        if not row: raise ValueError('Create the local user first')
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO clinic_members VALUES(?,?)',(clinic,row['user_id']))
            self.event(owner,clinic,'member_added',row['user_id'])

    def overview(self,user,clinic):
        profile=self.require(user,clinic)
        imports=[self.import_view(r) for r in self.db.execute('SELECT * FROM clinic_imports WHERE clinic_id=? ORDER BY created_at DESC',(clinic,))]
        reviews=[{'review_id':r['review_id'],'created_at':r['created_at'],'result':json.loads(r['result'])} for r in self.db.execute('SELECT * FROM clinic_reviews WHERE clinic_id=? ORDER BY created_at DESC',(clinic,))]
        return {'clinic':profile,'imports':imports,'reviews':reviews,'record_counts':{r['kind']:r['count'] for r in self.db.execute('SELECT kind,count(*) AS count FROM clinic_records WHERE clinic_id=? GROUP BY kind',(clinic,))}}

    def readiness(self,user,clinic):
        from .clinic_readiness import assess_readiness
        overview=self.overview(user,clinic)
        records={}
        for row in self.db.execute('SELECT kind,payload FROM clinic_records WHERE clinic_id=?',(clinic,)):
            records.setdefault(row['kind'],[]).append(json.loads(row['payload']))
        return assess_readiness(overview,records)

    @staticmethod
    def import_view(row, full=False):
        preview=json.loads(row['preview'])
        result={key:row[key] for key in ('import_id','kind','filename','created_at','status','source_sha256')}
        result.update({key:preview[key] for key in ('row_count','diagnostics')})
        if full:
            result['rows']=preview['rows']
            if 'result' in preview: result['result']=preview['result']
        return result

    def get_import(self,user,clinic,identity):
        self.require(user,clinic)
        row=self.db.execute('SELECT * FROM clinic_imports WHERE clinic_id=? AND import_id=?',(clinic,identity)).fetchone()
        if not row:raise LookupError('Import not found')
        return self.import_view(row,True)

    def preview(self,user,clinic,payload):
        from .clinic_imports import validate_import
        self.require(user,clinic)
        if not isinstance(payload,dict) or set(payload)!={'kind','filename','content'}:raise ValueError('Provide kind, filename and content')
        name=payload['filename']
        if not isinstance(name,str) or not 1<=len(name)<=160 or '/' in name or '\\' in name or any(ord(c)<32 for c in name):raise ValueError('Use a plain filename')
        if not isinstance(payload['content'],str):raise ValueError('Upload content must be UTF-8 text')
        result=validate_import(payload['kind'],payload['content'])
        existing=self.db.execute('SELECT * FROM clinic_imports WHERE clinic_id=? AND kind=? AND source_sha256=?',(clinic,payload['kind'],result['source_sha256'])).fetchone()
        if existing:return self.import_view(existing,True)
        identity=secrets.token_hex(16)
        with self.db:
            self.db.execute('INSERT INTO clinic_imports VALUES(?,?,?,?,?,?,?,?,?)',(identity,clinic,payload['kind'],name,now(),result['status'],result['source_sha256'],payload['content'],json.dumps(result,allow_nan=False)))
            self.event(user,clinic,'import_previewed',identity)
        return self.get_import(user,clinic,identity)

    def commit(self,user,clinic,identity):
        self.require(user,clinic)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row=self.db.execute('SELECT * FROM clinic_imports WHERE clinic_id=? AND import_id=?',(clinic,identity)).fetchone()
            if not row:raise LookupError('Import not found')
            if row['status']=='committed':return self.import_view(row,True)
            if row['status']!='validated':raise ValueError('Correct blocked rows and upload a new batch')
            data=json.loads(row['preview'])
            keyfield={'cases':'case_id','quotes':'quote_id','outcomes':'case_id'}.get(row['kind'])
            for item in data['rows']:
                key=json.dumps([item['case_id'],item['quote_id']]) if row['kind']=='quotes' else item[keyfield] if keyfield else digest(json.dumps(item,sort_keys=True,separators=(',',':')))
                if row['kind'] in ('quotes','outcomes'):
                    case=self.db.execute("SELECT payload FROM clinic_records WHERE clinic_id=? AND kind='cases' AND record_key=?",(clinic,item['case_id'])).fetchone()
                    if not case:raise ValueError('Import the referenced case before committing quotes or outcomes')
                    if row['kind']=='quotes' and json.loads(case['payload'])['ndc']!=item['ndc']:raise ValueError('Quote NDC must match its clinic case')
                    if row['kind']=='outcomes':
                        if item['outcome_date']<json.loads(case['payload'])['service_date']:raise ValueError('Outcome date must not precede service date')
                        quote_key=json.dumps([item['case_id'],item['observed_quote_id']])
                        if not self.db.execute("SELECT 1 FROM clinic_records WHERE clinic_id=? AND kind='quotes' AND record_key=?",(clinic,quote_key)).fetchone():raise ValueError('Import the observed quote for this case before committing outcomes')
                        if item['collections_complete']:
                            case_value=json.loads(case['payload'])
                            case_value['quotes']=[json.loads(q['payload']) for q in self.db.execute("SELECT payload FROM clinic_records WHERE clinic_id=? AND kind='quotes'",(clinic,)) if json.loads(q['payload'])['case_id']==item['case_id']]
                            backtest([{'case':case_value,**{k:v for k,v in item.items() if k!='case_id'}}])
                self.db.execute('INSERT INTO clinic_records VALUES(?,?,?,?,?)',(clinic,row['kind'],key,json.dumps(item,allow_nan=False),identity))
            self.db.execute("UPDATE clinic_imports SET status='committed' WHERE import_id=?",(identity,))
            self.event(user,clinic,'import_committed',identity)
        return self.get_import(user,clinic,identity)

    def review(self,user,clinic):
        self.require(user,clinic)
        rows=self.db.execute('SELECT kind,payload,import_id FROM clinic_records WHERE clinic_id=? ORDER BY kind,record_key',(clinic,)).fetchall()
        cases={};quotes=[];outcomes=[];audits=[]
        for row in rows:
            item=json.loads(row['payload'])
            if row['kind']=='cases':cases[item['case_id']]={**item,'quotes':[]}
            elif row['kind']=='quotes':quotes.append(item)
            elif row['kind']=='outcomes':outcomes.append(item)
            else:
                saved=self.db.execute('SELECT preview FROM clinic_imports WHERE import_id=?',(row['import_id'],)).fetchone()
                audits.append({'kind':row['kind'],'import_id':row['import_id'],'result':json.loads(saved['preview']).get('result')})
        for quote in quotes:
            cases[quote['case_id']]['quotes'].append({k:v for k,v in quote.items() if k!='case_id'})
        scored=[];pending=[];decisions=[]
        for outcome in outcomes:
            values={k:v for k,v in outcome.items() if k!='case_id'}
            if isinstance(values['collections_complete'],str):values['collections_complete']=values['collections_complete'].lower()=='true'
            if not values['collections_complete']:
                pending.append({'case_id':outcome['case_id'],'reason':'collections_incomplete'})
            else:scored.append({'case':cases[outcome['case_id']],**values})
        for case in cases.values():
            if not case['quotes']:pending.append({'case_id':case['case_id'],'reason':'quotes_required'})
            else:decisions.append(evaluate(case))
        result={'decisions':decisions,'pending':pending,'outcome_validation':backtest(scored) if scored else None,'audits':audits,'source_imports':sorted({r['import_id'] for r in rows}),'verified_market_value':False}
        identity=secrets.token_hex(16)
        with self.db:
            self.db.execute('INSERT INTO clinic_reviews VALUES(?,?,?,?)',(identity,clinic,now(),json.dumps(result,allow_nan=False)))
            self.event(user,clinic,'review_created',identity)
        return {'review_id':identity,**result}
