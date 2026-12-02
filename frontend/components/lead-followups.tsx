import Link from 'next/link';
import {ArrowRight, ListChecks} from 'lucide-react';
import {Task} from '@/lib/api';
import {dueLabel, normalizeDate} from '@/lib/priorities';
import {Status} from '@/components/status';

/** The same FollowUpTask rows appear here and on /tasks; never sample/mock per-client data. */
export function LeadFollowups({leadId,tasks}:{leadId:string;tasks:Task[]}) {
  const open=tasks.filter(task=>task.status==='pending').sort((a,b)=>(a.due_at||'9999').localeCompare(b.due_at||'9999'));
  const completed=tasks.filter(task=>task.status==='completed').length;
  return <section className="reference-card reference-client-followups" aria-label="Client follow-ups">
    <div className="reference-section-head">
      <div><h2><ListChecks size={22}/> Follow-ups</h2><p>{open.length} open {open.length===1?'action':'actions'} · {completed} completed</p></div>
      <Link href={`/tasks?client=${encodeURIComponent(leadId)}`} className="panel-link">View all <ArrowRight size={15}/></Link>
    </div>
    {open.length ? <div className="reference-related-tasks">
      {open.slice(0,5).map(task=><div className="reference-related-task" key={task.id}>
        <span className="reference-related-task-marker" aria-hidden="true"/>
        <div><strong>{task.title}</strong><small className={normalizeDate(task.due_at)&&normalizeDate(task.due_at)!.getTime()<Date.now()?'overdue-label':''}>{dueLabel(task)}</small></div>
        <Status value={task.status}/>
      </div>)}
    </div> : <p className="empty-text">No open follow-ups for this client.</p>}
    {open.length>5&&<Link className="panel-link" href={`/tasks?client=${encodeURIComponent(leadId)}`}>See all {open.length} actions <ArrowRight size={14}/></Link>}
  </section>;
}
