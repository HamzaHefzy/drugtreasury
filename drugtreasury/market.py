"""Public-source vintage capture and immutable prospective shadow predictions.

Only CMS public data enters this registry. A repeat download is not a new market
observation. A revision is retained separately; initial outcomes never overwrite.
"""
import csv
import hashlib
import io
import json
import re
import sqlite3
import subprocess
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from decimal import Decimal
from .arithmetic import number, hcpcs
from .benchmarks import quarter_index
from .decline_guard import tail_scenario
from .risk_model import fit, samples, score, VERSION

LISTING='https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files'
MONTHS={'january':1,'april':4,'july':7,'october':10}

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(value):return hashlib.sha256(canonical(value).encode()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def next_quarter(value):
    i=quarter_index(value)+1
    return f'{i//4:04d}-{(i%4)*3+1:02d}-01'

def timestamp(value):
    parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
    if parsed.tzinfo is None:raise ValueError('UTC-offset timestamp required')
    return parsed.astimezone(timezone.utc).isoformat()

def download(url):
    parsed=urlparse(url)
    if parsed.scheme!='https' or parsed.hostname not in {'cms.gov','www.cms.gov'}:raise ValueError('Only official HTTPS CMS sources are accepted')
    r=subprocess.run(['curl','--fail','--silent','--show-error','--location','--proto','=https','--proto-redir','=https','--max-time','45','--max-filesize','10000000',url],capture_output=True,check=True)
    return r.stdout

class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[];self.href=None;self.label=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a':self.href=dict(attrs).get('href');self.label=[]
    def handle_data(self,text):
        if self.href is not None:self.label.append(text)
    def handle_endtag(self,tag):
        if tag=='a' and self.href is not None:self.links.append((self.href,' '.join(self.label)));self.href=None

def discover(html):
    parser=Links();parser.feed(html);found={}
    for href,label in parser.links:
        url=urljoin(LISTING,href);text=(label+' '+url).lower()
        if not urlparse(url).path.endswith('.zip') or any(s in text for s in ['crosswalk','vaccine','noc-pric','noc pric']):continue
        if not ('payment-limit' in text or 'payment limit' in text or 'asp pricing' in text or 'asp-pricing' in text):continue
        match=re.search(r'(january|april|july|october)[ -](20\d{2})',text)
        if not match:continue
        quarter=f'{match[2]}-{MONTHS[match[1]]:02d}-01'
        if urlparse(url).hostname not in {'cms.gov','www.cms.gov'}:continue
        found[url]={'url':url,'quarter':quarter,'label':label}
    if not found:raise ValueError('No ordinary CMS payment-limit ZIPs discovered; source layout may have changed')
    return list(found.values())

def parse_prices(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        matches=[n for n in z.namelist() if n.lower().endswith('.csv') and ('medicare part b payment limit file ' in n.lower() or 'asp pricing' in n.lower())]
        if len(matches)!=1:raise ValueError('Ambiguous ordinary payment-limit CSV member')
        content=z.read(matches[0])
    try:text=content.decode('utf-8-sig')
    except UnicodeDecodeError:text=content.decode('cp1252')
    rows=list(csv.reader(io.StringIO(text)));start=next((i for i,r in enumerate(rows) if 'HCPCS Code' in r and 'Payment Limit' in r),None)
    if start is None:raise ValueError('Missing CMS payment-limit header')
    result={};rejected=0
    for values in rows[start+1:]:
        r=dict(zip(rows[start],values))
        try:
            code=hcpcs(r.get('HCPCS Code',''));price=number(r['Payment Limit'].replace('$','').replace(',',''),True)
        except (ValueError,KeyError):rejected+=1;continue
        if code in result:raise ValueError('Duplicate HCPCS in payment-limit source')
        result[code]={'payment_limit':str(price),'dosage':r['HCPCS Code Dosage'].strip()}
    if not result:raise ValueError('No usable payment limits')
    return {'prices':result,'member':matches[0],'rejected_rows':rejected}

class Registry:
    def __init__(self,path):
        self.db=sqlite3.connect(path);self.db.row_factory=sqlite3.Row
        self.db.executescript('''CREATE TABLE IF NOT EXISTS sources(sha TEXT PRIMARY KEY,quarter TEXT NOT NULL,captured_at TEXT NOT NULL,url TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS predictions(id TEXT PRIMARY KEY,created_at TEXT NOT NULL,quarter TEXT NOT NULL,hcpcs TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS outcomes(prediction_id TEXT NOT NULL,source_sha TEXT NOT NULL,first_seen TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(prediction_id,source_sha));
        CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY,checked_at TEXT NOT NULL,status TEXT NOT NULL,payload TEXT NOT NULL);''')
        self.db.execute('CREATE TABLE IF NOT EXISTS datasets(sha TEXT PRIMARY KEY,payload TEXT NOT NULL)')
        for table in ['sources','predictions','outcomes','runs','datasets']:
            for operation in ['UPDATE','DELETE']:
                self.db.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{operation} BEFORE {operation} ON {table} BEGIN SELECT RAISE(ABORT,'immutable market evidence'); END")
        self.db.commit()
    def close(self):self.db.close()
    def capture(self,raw,url,quarter,captured_at):
        captured_at=timestamp(captured_at)
        if next_quarter(quarter)==quarter:raise ValueError('Invalid quarter')
        if quarter[5:] not in ['01-01','04-01','07-01','10-01']:raise ValueError('Quarter start required')
        parsed=parse_prices(raw);sha=hashlib.sha256(raw).hexdigest()
        existing=self.db.execute('SELECT * FROM sources WHERE sha=?',(sha,)).fetchone()
        if existing:
            if existing['quarter']!=quarter:raise ValueError('Identical source attributed to different quarter')
            return {'sha':sha,'new':False,'quarter':quarter}
        self.db.execute('INSERT INTO sources VALUES(?,?,?,?,?)',(sha,quarter,captured_at,url,canonical(parsed)));self.db.commit()
        return {'sha':sha,'new':True,'quarter':quarter}
    def freeze(self,history,created_at):
        with self.db:return self._freeze(history,created_at)
    def _freeze(self,history,created_at):
        created_at=timestamp(created_at)
        latest=max(r['quarter'] for r in history);target=next_quarter(latest)
        if self.db.execute('SELECT 1 FROM sources WHERE quarter=?',(target,)).fetchone():return {'created':0,'reason':'target_already_observed','target_quarter':target}
        anchors=self.db.execute('SELECT * FROM sources WHERE quarter=? AND captured_at<=? ORDER BY captured_at,sha',(latest,created_at)).fetchall()
        if not anchors:raise ValueError('Capture the latest public source before freezing predictions')
        anchor=anchors[-1];prices=json.loads(anchor['payload'])['prices'];grouped={}
        for row in history:grouped.setdefault(row['hcpcs'],[]).append(row)
        model=fit(samples(history));protocol={'version':VERSION,'threshold':.10,'regularization':1.0,'target_drop':'.05','source_sha256':hashlib.sha256(Path(__file__).with_name('risk_model.py').read_bytes()).hexdigest(),'tail_source_sha256':hashlib.sha256(Path(__file__).with_name('decline_guard.py').read_bytes()).hexdigest()}
        protocol_sha=digest(protocol);count=0;skipped=[]
        self.db.execute('INSERT OR IGNORE INTO datasets VALUES(?,?)',(digest(history),canonical(history)))
        for code,rows in sorted(grouped.items()):
            rows.sort(key=lambda r:r['quarter']);window=rows[-9:]
            if len(window)<8 or window[-1]['quarter']!=latest or code not in prices or any(quarter_index(b['quarter'])-quarter_index(a['quarter'])!=1 or a['dosage']!=b['dosage'] for a,b in zip(window,window[1:])):skipped.append(code);continue
            if number(prices[code]['payment_limit'],True)!=number(rows[-1]['payment_limit'],True) or prices[code]['dosage']!=rows[-1]['dosage']:raise ValueError('Training anchor does not match captured source vintage')
            identity=digest({'protocol_sha256':protocol_sha,'hcpcs':code,'target_quarter':target})
            if self.db.execute('SELECT 1 FROM predictions WHERE id=?',(identity,)).fetchone():continue
            history_prices=[r['payment_limit'] for r in window]
            payload={'id':identity,'protocol':protocol,'protocol_sha256':protocol_sha,'target_quarter':target,'hcpcs':code,'dosage':rows[-1]['dosage'],'created_at':created_at,'training_through':latest,'training_sha256':digest(history),'anchor_source_sha256':anchor['sha'],'feature_prices':history_prices,'last_payment_limit':history_prices[-1],'no_change_prediction':history_prices[-1],'tail_warning':tail_scenario(history_prices)['historical_large_decline_warning'],'challenger':score(model,history_prices),'model':model,'mode':'prospective_shadow_only'}
            self.db.execute('INSERT INTO predictions VALUES(?,?,?,?,?)',(identity,created_at,target,code,canonical(payload)));count+=1
        self.db.commit();return {'created':count,'target_quarter':target,'protocol_sha256':protocol_sha,'skipped_codes':skipped}
    def match_outcomes(self):
        count=0
        for prediction in self.db.execute('SELECT * FROM predictions').fetchall():
            p=json.loads(prediction['payload'])
            for source in self.db.execute('SELECT * FROM sources WHERE quarter=? AND captured_at>? ORDER BY captured_at,sha',(prediction['quarter'],prediction['created_at'])).fetchall():
                value=json.loads(source['payload'])['prices'].get(prediction['hcpcs'])
                if not value or value['dosage']!=p['dosage']:continue
                if self.db.execute('SELECT 1 FROM outcomes WHERE prediction_id=? AND source_sha=?',(prediction['id'],source['sha'])).fetchone():continue
                actual=number(value['payment_limit'],True)/number(p['last_payment_limit'],True)-1<=Decimal('-.05')
                payload={'actual_payment_limit':value['payment_limit'],'actual_large_decline':actual,'tail_warning':p['tail_warning'],'challenger_warning':p['challenger']['warning'],'source_sha256':source['sha'],'first_captured_at':source['captured_at']}
                self.db.execute('INSERT INTO outcomes VALUES(?,?,?,?)',(prediction['id'],source['sha'],source['captured_at'],canonical(payload)));count+=1
        self.db.commit();return count
    def report(self):
        predictions=[json.loads(r['payload']) for r in self.db.execute('SELECT payload FROM predictions ORDER BY hcpcs')]
        outcomes=[]
        for p in predictions:
            first=self.db.execute('SELECT * FROM outcomes WHERE prediction_id=? ORDER BY first_seen,source_sha LIMIT 1',(p['id'],)).fetchone()
            if first:
                observed=json.loads(first['payload']);observed['protocol_sha256']=p['protocol_sha256'];observed['target_quarter']=p['target_quarter'];observed['no_change_warning']=False;outcomes.append(observed);p['outcome']=observed
            else:
                p['outcome']=None
                target_sources=self.db.execute('SELECT payload FROM sources WHERE quarter=? AND captured_at>?',(p['target_quarter'],p['created_at'])).fetchall()
                p['outcome_status']='awaiting_publication' if not target_sources else 'no_comparable_code_and_unit'
        latest_protocol=max(predictions,key=lambda p:(p['created_at'],p['protocol_sha256']))['protocol_sha256'] if predictions else None
        selected_outcomes=[r for r in outcomes if r['protocol_sha256']==latest_protocol]
        metrics={}
        for key in ['tail_warning','challenger_warning','no_change_warning']:
            tp=sum(r[key] and r['actual_large_decline'] for r in selected_outcomes);fp=sum(r[key] and not r['actual_large_decline'] for r in selected_outcomes);fn=sum(not r[key] and r['actual_large_decline'] for r in selected_outcomes)
            metrics[key]={'scored':len(selected_outcomes),'true_positives':tp,'false_positives':fp,'false_negatives':fn,'precision':str(Decimal(tp)/(tp+fp)) if tp+fp else None,'recall':str(Decimal(tp)/(tp+fn)) if tp+fn else None}
        sources=[dict(r) for r in self.db.execute('SELECT sha,quarter,captured_at,url FROM sources ORDER BY captured_at,sha')]
        last=self.db.execute('SELECT * FROM runs ORDER BY id DESC LIMIT 1').fetchone()
        changes=[]
        if sources:
            latest_source=max(sources,key=lambda r:(r['quarter'],r['captured_at'],r['sha']))
            dataset=self.db.execute('SELECT payload FROM datasets ORDER BY rowid DESC LIMIT 1').fetchone()
            if dataset:
                history=json.loads(dataset['payload']);groups=defaultdict(list)
                for row in history:groups[row['hcpcs']].append(row)
                for code,rows in sorted(groups.items()):
                    rows.sort(key=lambda r:r['quarter'])
                    if len(rows)<2:continue
                    a,b=rows[-2:]
                    if b['quarter']!=latest_source['quarter'] or quarter_index(b['quarter'])-quarter_index(a['quarter'])!=1 or a['dosage']!=b['dosage']:continue
                    change=(number(b['payment_limit'],True)/number(a['payment_limit'],True)-1)*100
                    changes.append({'hcpcs':code,'previous_quarter':a['quarter'],'quarter':b['quarter'],'previous_limit':a['payment_limit'],'published_limit':b['payment_limit'],'change_percent':str(change.quantize(Decimal('.01'))),'dosage':b['dosage'],'source_sha256':latest_source['sha'],'type':'observed_published_change_not_prediction'})
        return {'mode':'prospective_shadow_only','frozen_predictions':len(predictions),'awaiting_outcomes':len(predictions)-len(outcomes),'scored_outcomes':len(outcomes),'outcome_policy':'First captured matching-unit vintage; subsequent revisions retained separately.','unmatched_published_targets':sum(p.get('outcome_status')=='no_comparable_code_and_unit' for p in predictions),'published_changes':changes,'metrics_protocol_sha256':latest_protocol,'unique_target_events':len({(p['hcpcs'],p['target_quarter']) for p in predictions}),'metrics':metrics,'predictions':predictions,'sources':sources,'last_check':dict(last) if last else None,'screening_gate':{'status':'collecting_new_evidence' if len(selected_outcomes)<30 else 'requires_external_review','minimum_scored':30,'minimum_target_quarters':3,'minimum_declines':10,'precision_target':'.50','recall_target':'.80','distinct_scored_quarters':len({r['target_quarter'] for r in selected_outcomes}),'automatic_approval':False},'operational_approval':False}
    def run_record(self,status,payload,checked_at):
        self.db.execute('INSERT INTO runs(checked_at,status,payload) VALUES(?,?,?)',(timestamp(checked_at),status,canonical(payload)));self.db.commit()

    def export_state(self,path):
        tables={name:[dict(r) for r in self.db.execute('SELECT * FROM '+name+' ORDER BY rowid')] for name in ['sources','datasets','predictions','outcomes','runs']}
        document={'format':'market-evidence-1.0','tables':tables,'checksum_sha256':digest(tables)}
        Path(path).write_text(json.dumps(document,indent=2)+'\n')
    def restore_state(self,path):
        document=json.loads(Path(path).read_text());tables=document['tables']
        if document['format']!='market-evidence-1.0' or digest(tables)!=document['checksum_sha256']:raise ValueError('Market snapshot checksum mismatch')
        names=['sources','datasets','predictions','outcomes','runs']
        if set(tables)!=set(names):raise ValueError('Unexpected market snapshot tables')
        if any(self.db.execute('SELECT count(*) FROM '+name).fetchone()[0] for name in names):raise ValueError('Restore requires a completely empty registry')
        try:
            with self.db:
                for name in names:
                    columns=[r[1] for r in self.db.execute('PRAGMA table_info('+name+')')]
                    for row in tables[name]:
                        if set(row)!=set(columns):raise ValueError('Snapshot row schema mismatch')
                        self.db.execute('INSERT INTO '+name+' ('+','.join(columns)+') VALUES('+','.join('?' for _ in columns)+')',tuple(row[k] for k in columns))
        except (KeyError,sqlite3.Error):raise ValueError('Invalid market snapshot') from None


def monitor(history_path,state_dir):
    state=Path(state_dir);state.mkdir(parents=True,exist_ok=True);(state/'sources').mkdir(exist_ok=True)
    fresh=not (state/'market.sqlite3').exists()
    registry=Registry(state/'market.sqlite3');checked=now()
    try:
        if fresh and (state/'state.json').exists():registry.restore_state(state/'state.json')
        with Path(history_path).open() as f:history=list(csv.DictReader(f))
        latest=max(r['quarter'] for r in history)
        try:
            listing=download(LISTING);(state/'listing-last.html').write_bytes(listing)
            links=discover(listing.decode('utf-8'));links=[x for x in links if x['quarter']>=latest]
            captures=[]
            for link in sorted(links,key=lambda r:(r['quarter'],r['url'])):
                raw=download(link['url']);captured=now();result=registry.capture(raw,link['url'],link['quarter'],captured)
                (state/'sources'/(result['sha']+'.zip')).write_bytes(raw);captures.append(result)
            matched=registry.match_outcomes()
            # Extend the as-of training set only from actual newly captured quarters.
            new_sources={}
            for source in registry.db.execute('SELECT * FROM sources WHERE quarter>=? ORDER BY quarter,captured_at,sha',(latest,)).fetchall():new_sources[source['quarter']]=source
            for source in new_sources.values():
                public=json.loads(source['payload'])['prices'];existing={(r['hcpcs'],r['quarter']):r for r in history}
                for code in sorted({r['hcpcs'] for r in history}):
                    if code in public:
                        values={'hcpcs':code,'quarter':source['quarter'],**public[code],'source_url':source['url'],'archive_sha256':source['sha']}
                        if (code,source['quarter']) in existing:existing[(code,source['quarter'])].update(values)
                        else:history.append(values)
            frozen=registry.freeze(history,now())
            registry.run_record('ok',{'captures':captures,'freeze':frozen,'new_outcomes':matched},checked)
        except (ValueError,subprocess.SubprocessError,zipfile.BadZipFile,UnicodeError,OSError) as e:
            registry.run_record('error',{'error':type(e).__name__,'message':str(e)[:300]},checked)
            registry.export_state(state/'state.json')
            (state/'report.json').write_text(json.dumps(registry.report(),indent=2)+'\n');raise
        registry.export_state(state/'state.json')
        result=registry.report();(state/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result
    finally:registry.close()
