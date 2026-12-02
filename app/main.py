import os,sqlite3,json,uuid
from pathlib import Path
from contextlib import contextmanager
from fastapi import FastAPI,Depends,HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from .security import login,current_user,DEMO
from .agents import run,graph
app=FastAPI(title='TriageAI',version='0.1.0')
@contextmanager
def db():
    c=sqlite3.connect(os.getenv('DB_PATH','triageai.db')); c.row_factory=sqlite3.Row
    try:
        c.executescript('CREATE TABLE IF NOT EXISTS tickets(id TEXT PRIMARY KEY, owner TEXT, summary TEXT, category TEXT, priority TEXT, status TEXT); CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, actor TEXT, action TEXT, target TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);')
        yield c; c.commit()
    finally: c.close()
def audit(c,user,action,target): c.execute('INSERT INTO audit(actor,action,target) VALUES(?,?,?)',(user,action,target))
class Credentials(BaseModel): username:str; password:str
class Query(BaseModel): message:str=Field(min_length=2,max_length=2000)
class Decision(BaseModel): approve:bool
@app.post('/api/login')
def auth(body:Credentials): return {'access_token':login(body.username,body.password),'token_type':'bearer'}
@app.get('/api/health')
def health(): return {'status':'ok','demo_mode':DEMO,'engine':'langgraph' if graph is not None else 'local fallback'}
@app.post('/api/chat')
def chat(body:Query,user=Depends(current_user)):
    s=run(body.message,user['role']); proposal=s.get('ticket')
    with db() as c:
        if proposal:
            tid=str(uuid.uuid4()); c.execute('INSERT INTO tickets VALUES(?,?,?,?,?,?)',(tid,user['sub'],proposal['summary'],proposal['category'],proposal['priority'],'pending')); proposal.update(id=tid,status='pending')
            audit(c,user['sub'],'propose_ticket',tid)
        audit(c,user['sub'],'chat',s['intent'])
    return {k:s.get(k) for k in ('answer','intent','citations','ticket','trace')}
@app.get('/api/tickets')
def tickets(user=Depends(current_user)):
    with db() as c:
        if user['role']=='admin': rows=c.execute('SELECT * FROM tickets').fetchall()
        elif user['role']=='security': rows=c.execute("SELECT * FROM tickets WHERE category='security' OR owner=?",(user['sub'],)).fetchall()
        elif user['role']=='support': rows=c.execute("SELECT * FROM tickets WHERE category='troubleshooting' OR owner=?",(user['sub'],)).fetchall()
        else: rows=c.execute('SELECT * FROM tickets WHERE owner=?',(user['sub'],)).fetchall()
        return [dict(r) for r in rows]
@app.post('/api/tickets/{tid}/decision')
def decide(tid:str,body:Decision,user=Depends(current_user)):
    with db() as c:
        r=c.execute('SELECT * FROM tickets WHERE id=?',(tid,)).fetchone()
        if not r: raise HTTPException(404,'Ticket not found')
        allowed=user['role']=='admin' or (user['role']=='security' and r['category']=='security') or (user['role']=='support' and r['category']=='troubleshooting')
        if not allowed or r['owner']==user['sub']: raise HTTPException(403,'Independent authorized reviewer required')
        status='approved' if body.approve else 'rejected'
        if c.execute("UPDATE tickets SET status=? WHERE id=? AND status='pending'",(status,tid)).rowcount!=1: raise HTTPException(409,'Ticket already decided')
        audit(c,user['sub'],status,tid); return {'id':tid,'status':status}
@app.get('/api/audit')
def logs(user=Depends(current_user)):
    if user['role']!='admin': raise HTTPException(403,'Admin only')
    with db() as c: return [dict(r) for r in c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 100')]
static=Path(__file__).parent/'static'
app.mount('/static',StaticFiles(directory=static),name='static')
@app.get('/')
def index(): return FileResponse(static/'index.html')
