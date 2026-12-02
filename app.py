from contextlib import closing
import sqlite3, time, logging, os, json, urllib.request
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field
app = FastAPI(title='FDE customer support demo')
DB = os.getenv('DB_PATH', 'lab.db')
logging.basicConfig(level=logging.INFO)
counts = {'requests':0, 'denied':0}
class Query(BaseModel):
    customer_id: int
    question: str = Field(min_length=1, max_length=500)
def lookup(customer_id):
    with closing(sqlite3.connect(DB)) as c, c:
        c.execute('CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY, balance INTEGER)')
        c.executemany('INSERT OR IGNORE INTO customers VALUES (?,?)', [(10,100),(20,200)])
        return c.execute('SELECT balance FROM customers WHERE id=?',(customer_id,)).fetchone()
def propose(question, balance):
    if os.getenv('USE_OLLAMA') == '1':
        payload = json.dumps({'model':'llama3.2','prompt':f'Answer only about the synthetic balance {balance}. Question: {question}','stream':False}).encode()
        req = urllib.request.Request('http://localhost:11434/api/generate',data=payload,headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=60) as r: return json.load(r)['response']
    return f'Your synthetic balance is {balance}.'
@app.get('/', response_class=HTMLResponse)
def home(): return Path(__file__).with_name('index.html').read_text()
@app.post('/ask')
def ask(q: Query):
    start=time.monotonic(); counts['requests']+=1
    # Demo identity is fixed server-side; not real authentication.
    if q.customer_id != 10:
        counts['denied']+=1
        raise HTTPException(403,'Customer access denied')
    row=lookup(q.customer_id)
    if not row: raise HTTPException(404,'Not found')
    # No tools or secrets are exposed to the model.
    result=propose(q.question,row[0])
    logging.info('ask completed duration_ms=%d', (time.monotonic()-start)*1000)
    return {'answer':result,'balance':row[0]}
@app.get('/metrics',response_class=PlainTextResponse)
def metrics(): return f"fde_requests_total {counts['requests']}\nfde_denied_total {counts['denied']}\n"
