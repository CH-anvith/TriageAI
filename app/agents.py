"""Specialized, bounded workflow. Optional LangGraph execution with local fallback."""
from typing import TypedDict
from .retrieval import search
from .generation import generate
from .security import injection,redact
class State(TypedDict,total=False):
    query:str; role:str; intent:str; answer:str; citations:list; ticket:dict|None; trace:list

def supervisor(s):
    q=s['query'].lower()
    if injection(q): intent='blocked'
    elif any(x in q for x in ('phishing','suspicious','unexpected mfa','unsolicited mfa','stolen','unauthorized','mfa prompts','lost device')): intent='security'
    elif any(x in q for x in ('error','not working','failure','offline','cannot','can\'t','troubleshoot','connect','locked')): intent='troubleshooting'
    else: intent='knowledge'
    return {'intent':intent,'trace':['supervisor:'+intent]}
def blocked(s): return {'answer':'Request cannot be processed because it resembles an instruction override. Please describe your IT issue.','citations':[],'ticket':None,'trace':s['trace']+['guardrail']}
def knowledge(s):
    hits=search(s['query'],s['role'])
    generated=generate(s['query'],[{k:x[k] for k in ('id','title','text')} for x in hits[:1]])
    return {'answer':(generated or hits[0]['text']) if hits else 'No sufficiently relevant authorized documentation found. Contact the service desk.','citations':[{'id':x['id'],'title':x['title']} for x in hits[:1]],'ticket':None,'trace':s['trace']+['authorized_retrieval', 'remote_generation' if generated else 'extractive_response']}
def troubleshoot(s):
    result=knowledge(s); result['trace']+=['troubleshooting_agent']; return result
def security(s):
    result=knowledge(s); result['answer']+=' Escalate to the security team for review; no containment action has been executed.'; result['trace']+=['security_agent']; return result
def ticket(s):
    if s['intent'] not in ('security','troubleshooting'): return {'ticket':None}
    return {'ticket':{'summary':redact(s['query'])[:250],'category':s['intent'],'priority':'high' if s['intent']=='security' else 'medium'},'trace':s['trace']+['ticket_proposal']}
try:
    from langgraph.graph import StateGraph, START, END
    g=StateGraph(State)
    for name,fn in [('supervisor',supervisor),('blocked',blocked),('knowledge',knowledge),('troubleshooting',troubleshoot),('security',security),('ticket',ticket)]: g.add_node(name,fn)
    g.add_edge(START,'supervisor'); g.add_conditional_edges('supervisor',lambda s:s['intent'],{x:x for x in ('blocked','knowledge','troubleshooting','security')})
    for x in ('knowledge','troubleshooting','security'): g.add_edge(x,'ticket')
    g.add_edge('blocked',END); g.add_edge('ticket',END); graph=g.compile()
except ImportError: graph=None

def run(query,role):
    s={'query':redact(query),'role':role}
    if graph is not None: return graph.invoke(s)
    s.update(supervisor(s)); s.update({'blocked':blocked,'knowledge':knowledge,'troubleshooting':troubleshoot,'security':security}[s['intent']](s))
    if s['intent']!='blocked': s.update(ticket(s))
    return s
