'use client';
import {useRouter} from 'next/navigation';import{useState}from'react';
import type{AgentHandoff,AgentJob,Property}from'@/lib/api';
const API=process.env.NEXT_PUBLIC_API_BASE_URL||'http://localhost:8000';
export function AgentControl({handoffs,jobs,listings,permissions}:{handoffs:AgentHandoff[];jobs:AgentJob[];listings:Property[];permissions:Record<string,string[]>}){
 const router=useRouter();const[ref,setRef]=useState(listings[0]?.listing_ref||'');const[busy,setBusy]=useState('');const[feedback,setFeedback]=useState('');
 async function post(path:string,body?:object){setBusy(path);setFeedback('');try{const r=await fetch(`${API}${path}`,{method:'POST',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});
 const data=await r.json();if(!r.ok)throw new Error(data.detail||`HTTP ${r.status}`);setFeedback(path.includes('run-due')?'Due jobs processed. Check results and handoffs below.':'Job queued. Execute due jobs or run the foreground worker.');router.refresh();
 }catch(e){setFeedback(e instanceof Error?e.message:'Request failed');}finally{setBusy('')}}
 return <><section className="card form-card"><div className="section-title"><h2>Research → Marketing delegated workflow</h2></div>
  <p className="muted">Creates a seller market summary, passes referenced listing facts to Marketing, and saves a draft awaiting human approval.</p>
  <div className="form-grid"><label className="control-label">Verified listing<select value={ref} onChange={e=>setRef(e.target.value)}>{listings.map(l=><option value={l.listing_ref} key={l.id}>{l.listing_ref} · {l.city}</option>)}</select></label></div>
  <div className="workflow-action-buttons"><button className="primary-btn" disabled={!!busy||!ref} onClick={()=>post('/api/v1/agents/jobs',{kind:'seller_campaign',payload:{listing_ref:ref},idempotency_key:`seller-campaign-${crypto.randomUUID()}`})}>Queue seller campaign</button>
    <button className="secondary-btn" disabled={!!busy} onClick={()=>post('/api/v1/agents/jobs/run-due')}>Execute due jobs now</button></div>
  {feedback&&<p className="notice" role="status">{feedback}</p>}</section>
 <section className="card space-top"><div className="section-title"><h2>Persistent job queue</h2><span className="pill">{jobs.length}</span></div>
 {jobs.length? <div className="table-overflow"><table><thead><tr><th>JOB</th><th>STATUS</th><th>ATTEMPTS</th><th>RESULT / ERROR</th></tr></thead><tbody>{jobs.map(j=><tr key={j.id}>
 <td>{j.kind}<small className="muted"> · {j.id.slice(0,8)}</small></td><td><span className="status-tag">{j.status}</span></td><td>{j.attempts}/{j.max_attempts}</td>
 <td>{j.last_error|| (j.result?'Saved in database':'Waiting for local worker')}</td></tr>)}</tbody></table></div>:<p className="empty">No queued work yet.</p>}</section>
 <section className="card space-top"><div className="section-title"><h2>Agent handoffs</h2><span className="pill">{handoffs.length} recorded</span></div>
 {handoffs.length?handoffs.map(h=><div className="lead-line" key={h.id}><div><strong>{h.source_agent} → {h.target_agent}</strong>
  <small>{h.purpose} · {h.workflow_id?'Workflow '+h.workflow_id.slice(0,8):'Queued operation '+h.job_id?.slice(0,8)}</small></div></div>):<p className="empty">Execute an enquiry or delegated seller campaign to record handoffs.</p>}</section>
 <section className="card space-top"><div className="section-title"><h2>Tool permission scopes</h2></div>
 <p className="muted">These allowlists enforce internal agent tool access; they are not user login or production access controls.</p>
 {Object.entries(permissions).map(([agent,tools])=><div className="lead-line" key={agent}><div><strong>{agent}</strong><small>{tools.join(' · ')}</small></div></div>)}</section></>;
}
