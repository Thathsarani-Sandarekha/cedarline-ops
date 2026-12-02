'use client';
import {useState} from 'react';

type Task = 'auto' | 'buyer' | 'seller_campaign' | 'business_ops';
type Trace = {agent:string;action:string;details?:Record<string,unknown>};
type ReactToolEvent = {agent:string;tool:string;turn:number;outcome:string;terminal:boolean};
type SpecialistStep = {agent?:string;result?:{decision_mode?:string;tool_trace?:ReactToolEvent[]}};
type SupervisorResult = {
 thread_id:string;status:string;route:string|null;routing_mode:string|null;
 model_calls:number;trace:Trace[];result:Record<string,unknown>;
 approval:Record<string,unknown>|null;checkpointed:boolean;external_delivery:boolean;
};
const API=process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000';
const examples:Record<Task,string>={
 auto:'I need a three-bedroom house in Dallas under $500,000. Can I view it this weekend?',
 buyer:'I need a three-bedroom house in Dallas under $500,000. Can I view it this weekend?',
 seller_campaign:'Create a marketing campaign for this verified Dallas listing.',
 business_ops:'Prepare my daily operations briefing with follow-ups and upcoming viewings.'
};

export function SupervisorWorkbench(){
 const [task,setTask]=useState<Task>('buyer');
 const [prompt,setPrompt]=useState(examples.buyer);
 const [name,setName]=useState('Synthetic Example Buyer');
 const [email,setEmail]=useState('synthetic-supervisor@example.test');
 const [listing,setListing]=useState('SYN-DFW-001');
 const [data,setData]=useState<SupervisorResult|null>(null);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState('');
 const [history,setHistory]=useState<string[]>([]);
 const [currentThread,setCurrentThread]=useState('');
 const [lookupThread,setLookupThread]=useState('');
 async function call(url:string, body:object){
  setBusy(true);setError('');
  try{
   const r=await fetch(API+url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
   const parsed=await r.json();
   if(!r.ok)throw new Error(typeof parsed.detail==='string'?parsed.detail:JSON.stringify(parsed.detail));
   setData(parsed);
   if(parsed.thread_id)setHistory(prev=>prev.includes(parsed.thread_id)?prev:[parsed.thread_id,...prev]);
  }catch(e){setError(e instanceof Error?e.message:'The supervisor request failed');}
  finally{setBusy(false)}
 }
 function run(){setData(null);const thread=crypto.randomUUID();setCurrentThread(thread);void call('/api/v1/supervisor/run',{
  thread_id:thread,
  prompt,requested_task:task,full_name:name,email,listing_ref:listing,
  audience:'seller',channel:'campaign'
 });}
 function review(decision:'approve'|'reject'){
  if(!data)return;
  void call(`/api/v1/supervisor/threads/${data.thread_id}/review`,{decision});
 }
 async function reopen(thread:string){
  setBusy(true);setError('');try{
   const r=await fetch(`${API}/api/v1/supervisor/threads/${thread}`);
   const parsed=await r.json();if(!r.ok)throw new Error(parsed.detail||`HTTP ${r.status}`);
   setData(parsed);
  }catch(e){setError(e instanceof Error?e.message:'Could not reopen thread');}
  finally{setBusy(false)}
 }
 const reactEvents:ReactToolEvent[]=(Array.isArray(data?.result?.specialist_steps)
  ? data.result.specialist_steps as SpecialistStep[] : [])
  .flatMap(step=>step.result?.tool_trace||[]);
 return <>
  <section className="card form-card">
   <div className="section-title"><h2>Supervisor workbench</h2></div>
   <p className="muted">Choose a demo or let Groq route your request. Specialists use verified local data; final actions require explicit human approval.</p>
   <div className="form-grid">
    <label className="control-label">Routing mode
     <select value={task} onChange={e=>{const next=e.target.value as Task;setTask(next);setPrompt(examples[next]);}}>
      <option value="auto">Automatic supervisor routing</option>
      <option value="buyer">Buyer operations</option>
      <option value="seller_campaign">Seller research and marketing</option>
      <option value="business_ops">Executive briefing</option>
     </select>
    </label>
    <label className="control-label">Verified listing (seller route)
     <input value={listing} onChange={e=>setListing(e.target.value)} placeholder="SYN-DFW-001"/>
    </label>
    <label className="control-label">Synthetic buyer name
     <input value={name} onChange={e=>setName(e.target.value)}/>
    </label>
    <label className="control-label">Synthetic email (no delivery)
     <input value={email} onChange={e=>setEmail(e.target.value)}/>
    </label>
   </div>
   <label className="control-label">Business request
    <textarea rows={3} value={prompt} onChange={e=>setPrompt(e.target.value)} />
   </label>
   <div className="workflow-action-buttons"><button className="primary-btn" disabled={busy||prompt.trim().length<8} onClick={run}>{busy?'Working…':'Run hierarchical supervisor'}</button></div>
   {error&&<p className="notice error" role="alert">{error}{currentThread&&<span> · Run ID: {currentThread}</span>}</p>}
   {error&&currentThread&&<button className="secondary-btn" disabled={busy} onClick={()=>void call(`/api/v1/supervisor/threads/${currentThread}/retry`,{})}>Retry from saved checkpoint</button>}
  </section>
  {data&&<>
   <section className="card space-top">
    <div className="section-title"><h2>Execution and human review</h2><span className="pill">{data.status}</span></div>
    <p><strong>Selected route:</strong> {data.route||'Not decided'} · <strong>Router:</strong> {data.routing_mode||'N/A'} · <strong>LLM calls reported:</strong> {data.model_calls}</p>
    <p className="muted">Thread {data.thread_id} · Persistent local checkpoint: {data.checkpointed?'yes':'no'} · External messages sent: no</p>
    {data.status==='awaiting_human_approval'&&<>
     <div className="notice">The LangGraph workflow is paused at a durable human approval checkpoint. Review the proposal and only approve synthetic actions.</div>
     <pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(data.approval,null,2)}</pre>
     <div className="workflow-action-buttons">
      <button className="primary-btn" disabled={busy} onClick={()=>review('approve')}>Approve in sandbox</button>
      <button className="secondary-btn" disabled={busy} onClick={()=>review('reject')}>Reject</button>
     </div>
    </>}
   </section>
   <section className="card space-top"><div className="section-title"><h2>Supervisor and agent handoffs</h2></div>
    {(data.trace||[]).map((t,i)=><div key={i} className="lead-line"><div><strong>{i+1}. {t.agent} — {t.action}</strong><small>{JSON.stringify(t.details||{})}</small></div></div>)}
   </section>
   {reactEvents.length>0&&<section className="card space-top">
    <div className="section-title"><h2>ReAct specialist tool calls</h2><span className="pill">{reactEvents.length} validated actions</span></div>
    <p className="muted">Groq selected read-only tools and received their verified observations. Final booking and publishing still require broker approval.</p>
    {reactEvents.map((event,i)=><div key={i} className="lead-line"><div>
      <strong>{i+1}. {event.agent}: {event.tool}</strong>
      <small>Model/tool turn {event.turn} · {event.outcome}{event.terminal?' · Finalized proposal':''}</small>
    </div></div>)}
   </section>}
   <section className="card space-top"><div className="section-title"><h2>Verified outcome</h2></div>
    <pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere',fontSize:12}}>{JSON.stringify(data.result,null,2)}</pre>
   </section>
  </>}
  <section className="card space-top"><div className="section-title"><h2>Reopen a saved checkpoint</h2></div>
   <label className="control-label">Thread UUID <input value={lookupThread} onChange={e=>setLookupThread(e.target.value)} placeholder="Paste a saved thread UUID"/></label>
   <button className="secondary-btn" disabled={busy||lookupThread.trim().length!==36} onClick={()=>void reopen(lookupThread.trim())}>Load saved thread</button>
   {history.map(id=><div className="lead-line" key={id}><button className="secondary-btn" disabled={busy} onClick={()=>void reopen(id)}>Open {id.slice(0,8)}</button></div>)}
  </section>
 </>;
}
