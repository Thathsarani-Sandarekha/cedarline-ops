'use client';
import {useState} from 'react';
import {useRouter} from 'next/navigation';
import type {TaskPriority} from '@/lib/priorities';
const api=process.env.NEXT_PUBLIC_API_BASE_URL||'http://localhost:8000';
export function TaskPrioritySelect({taskId,priority}:{taskId:string;priority:TaskPriority}){
 const [value,setValue]=useState<TaskPriority>(priority),[saving,setSaving]=useState(false),[error,setError]=useState('');
 const router=useRouter();
 async function change(next:TaskPriority){const previous=value;setValue(next);setSaving(true);setError('');try{
  const r=await fetch(`${api}/api/v1/tasks/${encodeURIComponent(taskId)}/priority`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({priority:next})});
  if(!r.ok)throw new Error(`Could not save priority (${r.status})`);router.refresh();
 }catch(e){setValue(previous);setError(e instanceof Error?e.message:'Could not save priority');}finally{setSaving(false);}}
 return <div className="task-priority-control"><label className="sr-only" htmlFor={`priority-${taskId}`}>Follow-up priority</label>
  <select id={`priority-${taskId}`} className={`priority-select ${value}`} value={value} disabled={saving} onChange={e=>change(e.target.value as TaskPriority)}><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select>
  {error&&<small className="priority-error" role="alert">{error}. Run backend schema upgrade.</small>}
 </div>;
}
