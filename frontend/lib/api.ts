export const API_INTERNAL_URL = process.env.API_INTERNAL_URL || 'http://localhost:8000';

export type Lead = {
  id: string; full_name: string; email: string; phone: string | null;
  stage: string; source: string; consent_to_contact: boolean;
  created_at: string; updated_at: string;
};
export type BuyerProfile = Lead & {preferred_city: string | null; max_price_usd: number | null; min_bedrooms: number | null};
export type Property = {
  id: string; listing_ref: string; street_address: string; city: string;
  state_code: string; property_type: string; price_usd: number;
  bedrooms: number; bathrooms: number; status: string; notes: string | null;
};
export type Workflow = {id: string; lead_id: string; status: string; created_at: string};
export type RecommendedProperty = {id: string; listing_ref: string; street_address: string;
  city: string; price_usd: number; bedrooms: number; bathrooms: number};
export type WorkflowStep = {agent: string; action: string; result: unknown};
export type WorkflowState = {message: string; requirements: Record<string, unknown>;
  matches: RecommendedProperty[]; proposed_slot: string | null; proposed_listing_ref: string | null;
  draft_message: string | null; steps: WorkflowStep[]; executor: string; llm_calls?: number;
  selected_listing_ref?: string | null; parent_workflow_id?: string;
  prior_requirements?: Record<string, unknown>; reply_message?: string};
export type WorkflowDetail = {id: string; status: string; lead_id: string; lead_name: string;
  lead_email: string; parent_workflow_id?: string | null; state: WorkflowState | null; appointment_confirmed: boolean;
  sandbox_message_approved: boolean};
export type Appointment = {id: string; workflow_id: string; property_listing_id: string; start_at: string; status: string};
export type SandboxMessage = {id: string; workflow_id: string; recipient: string; body: string; status: string};
export type Summary = {
  leads: number; new_leads: number; available_listings: number;
  pending_follow_ups: number; awaiting_orchestration: number;
};

export async function getAPI<T>(path: string): Promise<T> {
  const response = await fetch(`${API_INTERNAL_URL}${path}`, { cache: 'no-store' });
  if (!response.ok) throw new Error(`API returned ${response.status}: ${path}`);
  return response.json() as Promise<T>;
}

export const money = (value: number) => new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', maximumFractionDigits: 0
}).format(value);

export const displayDate = (iso: string) => new Intl.DateTimeFormat('en-US', {
  month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'
}).format(new Date(iso));

export type MarketingDraft = {id: string; listing_ref: string; channel: string; angle: string;
  headline: string; body: string; status: string; decision_mode: string; model_calls: number;
  evidence: Record<string, unknown>; created_at: string};
export type Task = {id: string; lead_id: string; title: string; status: string; assigned_to: string; due_at: string | null};
export type AuditEntry = {id: string; actor: string; action: string; entity_id: string;
  details: Record<string, unknown>; created_at: string};

export type PriorityTask = {id:string;title:string;lead_name:string;due_at:string|null;priority:string;overdue:boolean;due_soon:boolean};
export type Briefing = {as_of_utc:string;pending_task_count:number;overdue_task_count:number;
  priority_tasks:PriorityTask[];upcoming_viewings:{id:string;start_at:string;workflow_id:string}[];
  pending_booking_approvals:{workflow_id:string}[];pending_marketing_approvals:number;
  recommended_actions:string[];source:string;external_alerts_sent:boolean};
export type Alert = {id:string;category:string;message:string;severity:string;status:string};
export type MarketReportRecord={id:string;audience:string;created_at:string;report:ReportPayload};
export type ReportPayload={listing_ref:string;city:string;audience:string;comparable_count:number;
  comparable_median_asking_usd:number|null;subject_vs_comp_median_pct:number|null;
  synthetic_series_change_pct:number|null;assessment:string;recommendation:string;
  comparables:{listing_ref:string;asking_price_usd:number;bedrooms:number}[];
  synthetic_monthly_market_series:{month:string;simulated_median_usd:number;simulated_transactions:number}[];
  limitations:string[]};
export type KnowledgeEntry={slug:string;title:string;category:string;content:string;version:number};
export type AgentHandoff={id:string;workflow_id:string|null;job_id:string|null;source_agent:string;
  target_agent:string;purpose:string;payload:Record<string,unknown>};
export type AgentJob={id:string;kind:string;status:string;attempts:number;max_attempts:number;
  result:Record<string,unknown>|null;last_error:string|null;idempotency_key:string;run_after:string};
