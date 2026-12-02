'use client';
import {useRouter} from 'next/navigation';
import {useState} from 'react';
import {CheckCircle2,Play,RefreshCw} from 'lucide-react';
type Action='run'|'approve'|'refresh-slot';
export function WorkflowActions({workflowId,status}:{workflowId:string;status:string}){
 const router=useRouter();const [busy,setBusy]=useState<Action|null>(null);const [error,setError]=useState('');const [success,setSuccess]=useState('');
 async function submit(action:Action){if(busy)return;setBusy(action);setError('');setSuccess('');try{const response=await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL||'http://localhost:8000'}/api/v1/workflows/${workflowId}/${action}`,{method:'POST'});const json=await response.json().catch(()=>({}));if(!response.ok)throw new Error(typeof json.detail==='string'?json.detail:'Unable to complete request');setSuccess(action==='run'?'Your property recommendations are ready.':action==='approve'?'Appointment confirmed and message draft saved. No message has been delivered.':'A new available time was requested.');router.refresh()}catch(e){setError(e instanceof Error?e.message:'Request failed')}finally{setBusy(null)}}
 return <div className="workflow-action-panel"><div className="workflow-action-buttons">{status==='awaiting_orchestration'&&<button className="primary-btn" disabled={!!busy} onClick={()=>submit('run')}><Play size={17}/>{busy==='run'?'Preparing…':'Find matching homes'}</button>}{status==='awaiting_approval'&&<><button className="primary-btn" disabled={!!busy} onClick={()=>submit('approve')}><CheckCircle2 size={17}/>{busy==='approve'?'Confirming…':'Confirm viewing'}</button><button className="outline-dark-btn" disabled={!!busy} onClick={()=>submit('refresh-slot')}><RefreshCw size={16}/> Find another time</button></>}</div>{error&&<p role="alert" className="notice error">{error}</p>}{success&&<p role="status" className="notice success">{success}</p>}</div>;
}
