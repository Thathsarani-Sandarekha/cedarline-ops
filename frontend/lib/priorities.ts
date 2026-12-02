import type {Briefing,Lead,Task} from '@/lib/api';
export type TaskPriority = 'high'|'medium'|'low';
export type PriorityOverrides=Record<string,TaskPriority>;
const rank:Record<TaskPriority,number>={high:0,medium:1,low:2};
export function normalizeDate(value:string|null|undefined):Date|null{
 if(!value)return null;
 const result=new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value)?value:value+'Z');
 return Number.isNaN(result.getTime())?null:result;
}
export function priorityForTask(task:Task, overrides:PriorityOverrides={},briefing:Briefing|null=null,lead?:Lead,now=new Date()):TaskPriority{
 if(overrides[task.id])return overrides[task.id];
 const fromBriefing=briefing?.priority_tasks?.find(p=>p.id===task.id)?.priority;
 if(fromBriefing==='high'||fromBriefing==='medium'||fromBriefing==='low')return fromBriefing;
 const due=normalizeDate(task.due_at);if(due&&due.getTime()<now.getTime())return 'high';
 if(due&&due.getTime()<=now.getTime()+2*86400000)return lead?.stage==='qualified'?'high':'medium';
 return 'low';
}
export const prioritySort=(a:TaskPriority,b:TaskPriority)=>rank[a]-rank[b];
export function dueLabel(task:Task,now=new Date()):string{
 const when=normalizeDate(task.due_at);if(!when)return 'No due date';
 const days=Math.floor((when.getTime()-now.getTime())/86400000);
 if(days<0)return 'Overdue';if(days===0)return 'Due today';if(days===1)return 'Due tomorrow';
 return new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',timeZone:'America/Chicago'}).format(when);
}
