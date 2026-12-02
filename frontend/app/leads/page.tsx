import Link from 'next/link';
import {PageHeading} from '@/components/page-heading';
import {IntakeForm} from '@/components/intake-form';
import {getAPI,Lead,Workflow,Task} from '@/lib/api';
import {Status} from '@/components/status';
import {ArrowRight,Plus,UsersRound} from 'lucide-react';
export const dynamic='force-dynamic';
export default async function Leads({searchParams}:{searchParams:Promise<{search?:string}>}){
 const {search=''}=await searchParams;let leads:Lead[]=[];let workflows:Workflow[]=[];let tasks:Task[]=[];let error='';
 try{[leads,workflows]=await Promise.all([getAPI<Lead[]>('/api/v1/leads?limit=200'),getAPI<Workflow[]>('/api/v1/workflows?limit=200')]);}catch{error='Leads are temporarily unavailable.'}
 tasks=await getAPI<Task[]>('/api/v1/tasks?limit=200').catch(()=>[]);
 const openTasksByLead=new Map<string,number>();for(const t of tasks){if(t.status==='pending')openTasksByLead.set(t.lead_id,(openTasksByLead.get(t.lead_id)||0)+1)}
 const filter=search.trim().toLowerCase();const list=leads.filter(l=>!filter||`${l.full_name} ${l.email} ${l.stage}`.toLowerCase().includes(filter));
 const workflowsByLead=new Map<string,Workflow>();for(const w of workflows){if(!workflowsByLead.has(w.lead_id))workflowsByLead.set(w.lead_id,w)}
 return <><PageHeading eyebrow="RELATIONSHIPS & OPPORTUNITIES" title="Leads & Enquiries" description="Your client relationships, enquiries, and upcoming opportunities." action={<a href="#new-enquiry" className="primary-btn"><Plus size={17}/> New enquiry</a>}/>
 {error?<p className="notice error">{error}</p>:<><div className="leads-stat-row"><div className="mini-stat"><strong>{leads.length}</strong><span>Total contacts</span></div><div className="mini-stat"><strong>{leads.filter(l=>l.stage==='new').length}</strong><span>New enquiries</span></div><div className="mini-stat"><strong>{workflows.filter(w=>w.status==='awaiting_approval').length}</strong><span>Awaiting review</span></div></div>
 <section className="card"><div className="section-header"><div><h2><UsersRound size={20}/> Client directory</h2><p>Enquiries and their current progress.</p></div><span className="subtle-counter">{list.length} contacts</span></div>
 {list.length?<div className="table-overflow"><table className="client-table"><thead><tr><th>CONTACT</th><th>STAGE</th><th>SOURCE</th><th>CREATED</th><th>NEXT STEP</th></tr></thead><tbody>{list.map(l=><tr key={l.id}><td><div className="table-person"><span className="initials">{l.full_name.split(' ').map(x=>x[0]).slice(0,2).join('')}</span><span><Link href={`/leads/${l.id}`} className="reference-lead-open"><strong>{l.full_name}</strong></Link><small>{l.email}</small>{openTasksByLead.get(l.id)?<small className="reference-related-task-count">{openTasksByLead.get(l.id)} open follow-up{openTasksByLead.get(l.id)===1?'':'s'}</small>:null}</span></div></td><td><Status value={l.stage}/></td><td>{l.source.replaceAll('_',' ')}</td><td>{new Intl.DateTimeFormat('en-US',{dateStyle:'medium'}).format(new Date(l.created_at))}</td><td><Link href={`/leads/${l.id}`} className="panel-link">View buyer details <ArrowRight size={14}/></Link></td></tr>)}</tbody></table></div>:<p className="empty-text">No leads found for this search.</p>}</section></>}
 <section id="new-enquiry" className="space-top"><details className="entry-details"><summary><span><Plus size={17}/> Capture a new enquiry</span><span className="summary-hint">Open form</span></summary><IntakeForm/></details></section></>;
}
