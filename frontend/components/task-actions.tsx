'use client';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Check } from 'lucide-react';
export function TaskActions({taskId}:{taskId:string}) {
  const router=useRouter();const [busy,setBusy]=useState(false);const [error,setError]=useState('');
  async function complete(){setBusy(true);setError('');try{
    const res=await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000'}/api/v1/tasks/${taskId}/complete`,{method:'POST'});
    if(!res.ok){const data=await res.json().catch(()=>({}));throw new Error(data.detail || `Failed: ${res.status}`);}
    router.refresh();
  }catch(e){setError(e instanceof Error?e.message:'Update failed');}finally{setBusy(false);}}
  return <div><button className="secondary-btn" disabled={busy} onClick={complete}><Check size={13}/> {busy?'Saving…':'Mark done'}</button>{error && <p className="notice error">{error}</p>}</div>;
}
