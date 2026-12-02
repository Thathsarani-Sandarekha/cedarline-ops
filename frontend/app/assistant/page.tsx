import {PageHeading} from '@/components/page-heading';
import {BrokerAssistant} from '@/components/broker-assistant';
import {getAPI,Briefing,Alert} from '@/lib/api';
import {AssistantControls} from '@/components/assistant-controls';
import {CalendarDays,Clock3,CheckCircle2} from 'lucide-react';
export const dynamic='force-dynamic';
export default async function Assistant(){let briefing:Briefing|null=null;let alerts:Alert[]=[];try{[briefing,alerts]=await Promise.all([getAPI<Briefing>('/api/v1/assistant/briefing'),getAPI<Alert[]>('/api/v1/assistant/alerts')])}catch{}
 return <><PageHeading eyebrow="YOUR OPERATIONS ASSISTANT" title="Cedarline Assistant" description="Coordinate enquiries, prepare listing campaigns, and stay ahead of your day."/>
 <BrokerAssistant/>
 {briefing&&<section className="space-top"><div className="section-header"><div><h2><Clock3 size={21}/> Your daily briefing</h2><p>A snapshot of what needs your attention.</p></div></div><div className="kpi-grid kpi-compact"><div className="kpi-card"><span className="kpi-icon"><CheckCircle2 size={21}/></span><p>Open follow-ups</p><strong>{briefing.pending_task_count}</strong></div><div className="kpi-card"><span className="kpi-icon"><Clock3 size={21}/></span><p>Overdue tasks</p><strong>{briefing.overdue_task_count}</strong></div><div className="kpi-card"><span className="kpi-icon"><CalendarDays size={21}/></span><p>Upcoming viewings</p><strong>{briefing.upcoming_viewings.length}</strong></div></div><section className="card"><div className="section-header"><div><h2>Suggested priorities</h2><p>Recommended next steps for your brokerage.</p></div></div>{briefing.recommended_actions.length?briefing.recommended_actions.map((x,i)=><div className="simple-action" key={i}><span className="action-index">{i+1}</span><span>{x}</span></div>):<p className="empty-text">No additional priorities right now.</p>}</section></section>}
 <AssistantControls alerts={alerts}/></>;
}
