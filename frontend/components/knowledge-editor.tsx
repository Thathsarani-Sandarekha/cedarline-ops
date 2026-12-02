'use client';
import {useRouter} from 'next/navigation';
import {useState} from 'react';
import type {KnowledgeEntry} from '@/lib/api';
import {Pencil,Save,X} from 'lucide-react';
const API=process.env.NEXT_PUBLIC_API_BASE_URL||'http://localhost:8000';
export function KnowledgeEditor({items}:{items:KnowledgeEntry[]}){
 const router=useRouter();const[editing,setEditing]=useState('');const[text,setText]=useState('');const[busy,setBusy]=useState(false);const[feedback,setFeedback]=useState('');const[failed,setFailed]=useState(false);
 async function save(slug:string){setBusy(true);setFeedback('');setFailed(false);try{const response=await fetch(`${API}/api/v1/knowledge/${slug}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({content:text})});const json=await response.json().catch(()=>({}));if(!response.ok)throw new Error(json.detail||'Unable to save changes');setEditing('');setFeedback('Guideline updated. New content will reflect your changes.');router.refresh()}catch(e){setFeedback(e instanceof Error?e.message:'Unable to save');setFailed(true)}finally{setBusy(false)}}
 return <><p className="muted">Review and update the reference material that guides your listing descriptions and campaigns.</p>{feedback&&<p className={`notice ${failed?'error':'success'}`} role="status">{feedback}</p>}
 <div className="guideline-list">{items.map(k=><section className="guideline-item" key={k.slug}><div className="section-header"><div><h2>{k.title}</h2><p>{k.category.replaceAll('_',' ')} · Version {k.version}</p></div>{editing!==k.slug&&<button className="secondary-btn" onClick={()=>{setEditing(k.slug);setText(k.content)}}><Pencil size={15}/> Edit</button>}</div>{editing===k.slug?<><textarea rows={7} className="reply-textarea" aria-label={`Edit ${k.title}`} value={text} onChange={e=>setText(e.target.value)}/><div className="workflow-action-buttons space-top"><button disabled={busy||text.length<20} className="primary-btn" onClick={()=>save(k.slug)}><Save size={16}/> Save guideline</button><button className="secondary-btn" disabled={busy} onClick={()=>setEditing('')}><X size={16}/> Cancel</button></div></>:<p className="guideline-content">{k.content}</p>}</section>)}</div>{!items.length&&<p className="empty-text">No guidelines are available yet.</p>}</>;
}
