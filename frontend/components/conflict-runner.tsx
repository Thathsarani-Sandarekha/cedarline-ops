'use client';
import{useState}from'react';import Link from'next/link';
const API=process.env.NEXT_PUBLIC_API_BASE_URL||'http://localhost:8000';
type Result={first_workflow_id:string;second_workflow_id:string;shared_initial_slot:string;first_status:string;
second_original_approval_blocked:boolean;conflict_reason:string;alternative_slot:string;second_status:string;note:string};
export function ConflictRunner(){const[busy,setBusy]=useState(false);const[error,setError]=useState('');const[result,setResult]=useState<Result|null>(null);
 async function run(){setBusy(true);setError('');setResult(null);try{const r=await fetch(`${API}/api/v1/demo/appointment-conflict`,{method:'POST'});
 const data=await r.json();if(!r.ok)throw new Error(data.detail||`HTTP ${r.status}`);setResult(data);
 }catch(e){setError(e instanceof Error?e.message:'Scenario could not complete');}finally{setBusy(false)}}
 function ct(iso:string){return new Date(iso).toLocaleString('en-US',{timeZone:'America/Chicago',dateStyle:'medium',timeStyle:'short'})+' CT';}
 return <><section className="card form-card"><div className="section-title"><h2>Run conflict + alternative approval</h2></div>
 <p className="muted">This creates two fictional leads, runs the Sales → Research → Executive Assistant graph twice in scripted mode, tries to approve the same slot, verifies the second approval is rejected, then refreshes and approves an alternative. All steps write to the local database.</p>
 <button className="primary-btn" disabled={busy} onClick={run}>{busy?'Executing and checking database…':'Run the real conflict scenario'}</button>
 {error&&<p className="notice error">{error}</p>}</section>
 {result&&<section className="card space-top"><div className="section-title"><h2>Actual scenario results</h2><span className="status-tag">{result.second_original_approval_blocked?'Conflict correctly blocked':'Review required'}</span></div>
 <div className="lead-line"><div><strong>1 · First buyer approved</strong><small>{ct(result.shared_initial_slot)} · {result.first_status}</small></div></div>
 <div className="lead-line"><div><strong>2 · Second buyer prevented from double-booking</strong><small>{result.conflict_reason}</small></div></div>
 <div className="lead-line"><div><strong>3 · Alternative slot confirmed</strong><small>{ct(result.alternative_slot)} · {result.second_status}</small></div></div>
 <p className="muted">{result.note}</p><p><Link className="text-link" href={`/workflows/${result.first_workflow_id}`}>First workflow</Link> · <Link className="text-link" href={`/workflows/${result.second_workflow_id}`}>Second workflow</Link> · <Link className="text-link" href="/appointments">Calendar & sandbox outbox</Link></p>
 </section>}</>}
