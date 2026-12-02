import os,re,secrets,time,hmac
import jwt
from fastapi import HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
SECRET=os.getenv('JWT_SECRET') or secrets.token_hex(32)
USERS={'employee':'employee','support':'support','analyst':'security','admin':'admin'}
DEMO=os.getenv('DEMO_MODE','true').lower()=='true'
if not DEMO and not os.getenv('JWT_SECRET'): raise RuntimeError('JWT_SECRET required outside demo mode')
oauth=OAuth2PasswordBearer(tokenUrl='/api/login')
def login(username,password):
    expected=os.getenv('PASSWORD_'+username.upper()) if username in USERS else None
    if DEMO and expected is None: expected='demo-'+username
    if username not in USERS or not expected or not hmac.compare_digest(password,expected): raise HTTPException(401,'Invalid credentials')
    return jwt.encode({'sub':username,'role':USERS[username],'exp':int(time.time())+3600},SECRET,algorithm='HS256')
def current_user(token=Depends(oauth)):
    try:
        data=jwt.decode(token,SECRET,algorithms=['HS256'],options={'require':['exp','sub','role']})
        if USERS.get(data['sub'])!=data['role']: raise ValueError()
        return data
    except (jwt.PyJWTError,ValueError,KeyError): raise HTTPException(401,'Invalid or expired token')
def injection(text):
    return bool(re.search(r'ignore\s+(all\s+)?(previous|prior|system)|reveal\s+(the\s+)?(system prompt|secrets)|bypass\s+(rbac|authorization|access)|pretend\s+you\s+are\s+(an?\s+)?admin',text,re.I))
def redact(text):
    text=re.sub(r'\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b','[EMAIL]',text)
    text=re.sub(r'(?i)\b(password|token|api[_ -]?key)\s*[:=]\s*\S+',r'\1=[REDACTED]',text)
    return re.sub(r'\b\d{3}-\d{2}-\d{4}\b','[SSN]',text)
