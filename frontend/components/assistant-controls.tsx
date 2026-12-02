'use client';
import {useRouter} from 'next/navigation';
import {useState} from 'react';
import type {Alert} from '@/lib/api';
import {BellRing,Check,RefreshCw} from 'lucide-react';
const API=process.env.NEXT_PUBLIC_API_BASE_URL||'http://localhost:8000';
export function AssistantControls({alerts}:{alerts:Alert[]}){
 const router=useRouter();const [busy,setBusy]=useState('');const [feedback,setFeedback]=useState('');
 async function action(path:string,key:string){setBusy(key);setFeedback('');try{const response=await fetch(API+path,{method:'POST'});const json=await response.json().catch(()=>({}));if(!response.ok)throw new Error(json.detail||'Unable to update');setFeedback(key==='scan'?'Your priorities were refreshed.':'Alert acknowledged.');router.refresh();}catch(e){setFeedback(e instanceof Error?e.message:'Request failed')}finally{setBusy('')}}
 return <section className="card space-top"><div className="section-header"><div><h2><BellRing size={20}/> Alerts & deadlines</h2><p>Important follow-ups and time-sensitive updates.</p></div><button className="secondary-btn" disabled={!!busy} onClick={()=>action('/api/v1/assistant/tick','scan')}><RefreshCw size={15}/>{busy==='scan'?'Refreshing…':'Refresh priorities'}</button></div>{alerts.filter(a=>a.status==='open').length?alerts.filter(a=>a.status==='open').map(a=><div className="review-item" key={a.id}><span className="review-icon"><BellRing size={19}/></span><span><strong>{a.message}</strong><small>{a.category.replaceAll('_',' ')}</small></span><button className="secondary-btn" disabled={!!busy} onClick={()=>action(`/api/v1/assistant/alerts/${a.id}/ack`,a.id)}><Check size={15}/> Acknowledge</button></div>):<p className="empty-text">No alerts need your attention.</p>}{feedback&&<p role="status" className="notice success">{feedback}</p>}</section>;
}
