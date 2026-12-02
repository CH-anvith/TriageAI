"""Small synthetic retrieval smoke benchmark; not a production evaluation."""
import json,time
from app.retrieval import search
CASES=[('VPN connection failure','KB-01'),('forgotten password reset','KB-02'),('unexpected MFA notifications','KB-03'),('phishing email','KB-04'),('printer offline','KB-05'),('software installation','KB-07'),('Wi-Fi connectivity','KB-09'),('lost corporate device','KB-10'),('account locked','KB-02'),('suspicious attachments','KB-04'),('print queue','KB-05'),('airplane mode','KB-09')]
def evaluate(hybrid):
    start=time.perf_counter(); ranks=[]
    for query,expected in CASES:
        ids=[d['id'] for d in search(query,'employee',3,hybrid)];ranks.append(ids.index(expected)+1 if expected in ids else 0)
    return {'cases':len(ranks),'recall_at_1':sum(r==1 for r in ranks)/len(ranks),'recall_at_3':sum(r>0 for r in ranks)/len(ranks),'mrr':sum(1/r if r else 0 for r in ranks)/len(ranks),'mean_ms':round((time.perf_counter()-start)*1000/len(ranks),2)}
if __name__=='__main__':print(json.dumps({'dataset':'synthetic smoke cases','character_vector_baseline':evaluate(False),'hybrid':evaluate(True)},indent=2))
