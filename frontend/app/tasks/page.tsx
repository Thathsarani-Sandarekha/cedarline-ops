import Link from 'next/link';
import {PageHeading} from '@/components/page-heading';
import {TaskActions} from '@/components/task-actions';
import {TaskPrioritySelect} from '@/components/task-priority-select';
import {getAPI,Task,Lead,Briefing} from '@/lib/api';
import {priorityForTask,prioritySort,dueLabel,normalizeDate,type PriorityOverrides} from '@/lib/priorities';
import {Status} from '@/components/status';
import {ReferenceDate} from '@/components/reference-ui';
import {ListChecks,ArrowRight,CalendarDays,UserRound} from 'lucide-react';
export const dynamic='force-dynamic';
function chicagoDay(value:string){const d=normalizeDate(value);if(!d)return '';const p=new Intl.DateTimeFormat('en-US',{timeZone:'America/Chicago',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(d);const get=(key:string)=>p.find(x=>x.type===key)?.value||'';return `${get('year')}-${get('month')}-${get('day')}`;}
export default async function Tasks({searchParams}:{searchParams:Promise<{day?:string;client?:string}>}){
 const {day='',client=''}=await searchParams;const selectedClient=/^[0-9a-fA-F-]{36}$/.test(client)?client:null;const selectedDay=/^\d{4}-\d{2}-\d{2}$/.test(day)?day:null;
 let tasks:Task[]=[],leads:Lead[]=[],briefing:Briefing|null=null,overrides:PriorityOverrides={},error='';
 try{[tasks,leads]=await Promise.all([getAPI<Task[]>('/api/v1/tasks?limit=200'),getAPI<Lead[]>('/api/v1/leads?limit=200')]);}catch{error='Your follow-up list is currently unavailable.';}
 [briefing,overrides]=await Promise.all([getAPI<Briefing>('/api/v1/assistant/briefing').catch(()=>null),getAPI<PriorityOverrides>('/api/v1/task-priorities').catch(()=>({}))]);
 const leadMap=new Map(leads.map(l=>[l.id,l]));const priority=(t:Task)=>priorityForTask(t,overrides,briefing,leadMap.get(t.lead_id));
 const shown=tasks.filter(t=>(!selectedDay||(t.due_at&&chicagoDay(t.due_at)===selectedDay))&&(!selectedClient||t.lead_id===selectedClient));
 const statsTasks=selectedDay||selectedClient?shown:tasks;
 const sorted=[...shown].sort((a,b)=>(a.status==='pending'?0:1)-(b.status==='pending'?0:1)||prioritySort(priority(a),priority(b))||(a.due_at||'9999').localeCompare(b.due_at||'9999'));
 return <><PageHeading eyebrow="RELATIONSHIP MANAGEMENT" title="Follow-up Priorities" description="Your open actions, client commitments, and tasks that need attention." action={<ReferenceDate/>}/>
 {error?<p className="notice error">{error}</p>:<>
 {selectedClient&&<div className="selected-day-banner"><UserRound size={18}/> Follow-ups for {leadMap.get(selectedClient)?.full_name||'selected client'}<Link href="/tasks">Show all clients <ArrowRight size={15}/></Link></div>}
 {selectedDay&&<div className="selected-day-banner"><CalendarDays size={18}/> Follow-ups due {new Intl.DateTimeFormat('en-US',{dateStyle:'full',timeZone:'UTC'}).format(new Date(`${selectedDay}T12:00:00Z`))}<Link href="/tasks">Show all follow-ups <ArrowRight size={15}/></Link></div>}
 <div className="leads-stat-row"><div className="mini-stat"><strong>{statsTasks.filter(t=>t.status==='pending').length}</strong><span>Open actions</span></div><div className="mini-stat"><strong>{statsTasks.filter(t=>t.status==='pending'&&priority(t)==='high').length}</strong><span>High priority</span></div><div className="mini-stat"><strong>{statsTasks.filter(t=>t.status==='pending'&&normalizeDate(t.due_at)&&normalizeDate(t.due_at)!.getTime()<Date.now()).length}</strong><span>Past due</span></div></div>
 <section className="card"><div className="section-header"><div><h2><ListChecks size={21}/> All follow-ups</h2><p>Set high, medium, or low priority. Changes are saved in your local database.</p></div><span className="subtle-counter">{shown.length} actions</span></div>
 <div className="table-overflow"><table className="client-table"><thead><tr><th>ACTION</th><th>CLIENT</th><th>DUE</th><th>PRIORITY</th><th>STATUS</th><th/></tr></thead><tbody>{sorted.map(t=><tr key={t.id}><td><strong>{t.title}</strong></td><td><Link href={`/leads/${t.lead_id}`} className="followup-client-link" title="Open client details"><UserRound size={15}/><span>{leadMap.get(t.lead_id)?.full_name||'Open client record'}</span><ArrowRight size={14}/></Link></td><td><span className={dueLabel(t)==='Overdue'?'overdue-label':''}>{dueLabel(t)}</span></td><td><TaskPrioritySelect taskId={t.id} priority={priority(t)}/></td><td><Status value={t.status}/></td><td>{t.status==='pending'&&<TaskActions taskId={t.id}/>}</td></tr>)}</tbody></table>{!shown.length&&<p className="empty-text">No follow-ups for this day.</p>}</div></section>
 </>}</>;
}
