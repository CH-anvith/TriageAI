"""Permission-filtered lexical/character-vector retrieval; no remote data transfer."""
import json, math, re
from pathlib import Path
from collections import Counter
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

DOCS = json.loads((Path(__file__).resolve().parents[1]/'data/knowledge.json').read_text())
def tokens(s): return re.findall(r'[a-z0-9]+', s.lower())
def search(query, role, k=3, hybrid=True):
    docs = [d for d in DOCS if role in d['roles']]
    texts = [d['title']+' '+d['text'] for d in docs]
    words = tokens(query)
    if not words or not docs: return []
    counts = [Counter(tokens(t)) for t in texts]
    avg = sum(map(lambda c:sum(c.values()),counts))/len(counts)
    lexical=[]
    for c in counts:
        score=0
        for w in set(words):
            df=sum(w in x for x in counts); f=c[w]
            score+=math.log(1+(len(counts)-df+.5)/(df+.5))*f*2.2/(f+1.2*(.25+.75*sum(c.values())/avg))
        lexical.append(score)
    v=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5)); matrix=v.fit_transform(texts)
    dense=cosine_similarity(v.transform([query]),matrix)[0]
    lr=sorted(range(len(docs)),key=lambda i:lexical[i],reverse=True)
    dr=sorted(range(len(docs)),key=lambda i:dense[i],reverse=True)
    candidates=[i for i in lr if lexical[i]>0 or dense[i]>.12]
    def score(i):
        if not hybrid: return float(dense[i])
        # Reciprocal rank fusion plus title overlap as a lightweight reranker.
        return 1/(10+lr.index(i))+1/(10+dr.index(i))+.035*len(set(words)&set(tokens(docs[i]['title'])))/max(1,len(set(words)))
    return [dict(docs[i],score=round(score(i),4)) for i in sorted(candidates,key=score,reverse=True)[:k] if lexical[i]>0 or dense[i]>.12]
