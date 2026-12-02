"""Sales, Research and Executive Assistant on a real LangGraph StateGraph.

Live Groq mode performs three *bounded* model decisions: extraction, verified
listing selection and calendar slot selection. All data access is performed by
explicit deterministic tools. No model can book or send a message.

The scripted fallback exists solely for local offline reproducibility; the UI
labels its executor honestly. Application state is durably stored in
WorkflowRun.state_json after execution; graph-level crash-resume checkpointers
are not implemented in this milestone.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import TypedDict
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Appointment, PropertyListing
from app.config import get_settings
from app.agent_permissions import require_tool
from app.reasoning import (groq_extract_requirements, groq_choose_listing,
                           groq_choose_viewing_slot)

try:
    from langgraph.graph import START, END, StateGraph
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False

CITIES = ('Dallas', 'Plano', 'Frisco', 'Irving', 'Garland', 'Fort Worth', 'Richardson')
WORDS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6}


class BuyerState(TypedDict, total=False):
    message: str
    requirements: dict
    matches: list[dict]
    selected_listing_ref: str | None
    proposed_slot: str | None
    proposed_listing_ref: str | None
    draft_message: str | None
    steps: list[dict]
    llm_calls: int
    executor: str


def extract_requirements(message: str) -> dict:
    """Scripted offline parser, not a model. Limited to sample requests."""
    lower = message.lower()
    city = next((c for c in CITIES if re.search(r'\b' + re.escape(c.lower()) + r'\b', lower)), None)
    budget = None
    money = re.search(r'(?:\$\s*)?(\d{3}(?:,\d{3})?|\d{6,7})(?:\s*)(k|000)?\b', lower)
    if money:
        raw = money.group(1).replace(',', '')
        value = int(raw)
        budget = value * 1000 if (money.group(2) == 'k' or value < 1000) else value
        if not 100000 <= budget <= 10000000:
            budget = None
    bedroom = re.search(r'\b(\d|one|two|three|four|five|six)[\s-]*(?:bedrooms?|beds?|br)\b', lower)
    beds = (int(bedroom.group(1)) if bedroom.group(1).isdigit()
            else WORDS[bedroom.group(1)]) if bedroom else None
    return {'city': city, 'max_price_usd': budget, 'min_bedrooms': beds,
            'viewing_requested': bool(re.search(r'\b(view|viewing|visit|tour|see|showing)\b', lower)),
            'interpretation_mode': 'scripted_rules'}


def next_weekend_slots(now: datetime | None = None) -> list[datetime]:
    tz = ZoneInfo('America/Chicago')
    local = (now or datetime.now(timezone.utc)).astimezone(tz)
    days_until_sat = (5 - local.weekday()) % 7
    saturday = local.date() + timedelta(days=days_until_sat)
    if local.weekday() == 5 and local.hour >= 12:
        saturday += timedelta(days=7)
    return [datetime(saturday.year, saturday.month, saturday.day, hour, tzinfo=tz).astimezone(timezone.utc)
            for hour in (10, 11, 12, 13, 14, 15)] + [
            datetime((saturday + timedelta(days=1)).year, (saturday + timedelta(days=1)).month,
                     (saturday + timedelta(days=1)).day, hour, tzinfo=tz).astimezone(timezone.utc)
            for hour in (10, 11, 12, 13, 14, 15)]


def available_slots(db: Session, listing_id, now: datetime | None = None) -> list[str]:
    """One brokerage calendar: only offer slots not booked for any property."""
    slots = []
    for slot in next_weekend_slots(now):
        taken = db.scalar(select(Appointment.id).where(
            Appointment.start_at == slot,
            Appointment.status == 'confirmed'))
        if taken is None:
            slots.append(slot.isoformat())
    return slots


def available_slot(db: Session, listing_id, now: datetime | None = None) -> str | None:
    return next(iter(available_slots(db, listing_id, now)), None)


def listing_search_tool(db: Session, requirements: dict) -> list[dict]:
    """Permission-scoped read-only listing tool. No model-generated SQL."""
    if not all(requirements.get(k) is not None for k in ('city', 'max_price_usd', 'min_bedrooms')):
        return []
    records = db.scalars(select(PropertyListing).where(
        PropertyListing.status == 'available',
        PropertyListing.city == requirements['city'],
        PropertyListing.price_usd <= requirements['max_price_usd'],
        PropertyListing.bedrooms >= requirements['min_bedrooms'],
    ).order_by(PropertyListing.price_usd, PropertyListing.listing_ref).limit(5)).all()
    return [{'id': str(p.id), 'listing_ref': p.listing_ref, 'city': p.city,
             'street_address': p.street_address, 'price_usd': p.price_usd,
             'bedrooms': p.bedrooms, 'bathrooms': p.bathrooms}
            for p in records]


def _grounded_draft(listing: dict, slot: str, tone: str = 'concise') -> str:
    local = datetime.fromisoformat(slot).astimezone(ZoneInfo('America/Chicago'))
    text_time = local.strftime('%A, %B %d at %I:%M %p') + ' Central Time'
    prefix = 'Thank you for reaching out! ' if tone == 'friendly' else ''
    return (f'{prefix}We found a possible match: {listing["listing_ref"]} in {listing["city"]} '
            f'(${listing["price_usd"]:,}, {listing["bedrooms"]} bedrooms). '
            f'Would you like to view it on {text_time}? This is a proposed appointment only.')


def merge_reply_requirements(previous: dict, update: dict) -> dict:
    """Treat a reply as a delta, not as a new lead with empty requirements."""
    merged = dict(previous)
    for field in ('city', 'max_price_usd', 'min_bedrooms'):
        if update.get(field) is not None:
            merged[field] = update[field]
    # Only set true explicitly. A reply that only changes budget does not cancel a viewing.
    merged['viewing_requested'] = bool(previous.get('viewing_requested') or update.get('viewing_requested'))
    merged['interpretation_mode'] = update.get('interpretation_mode', previous.get('interpretation_mode'))
    return merged


def execute_buyer_workflow(db: Session, message: str, prior_requirements: dict | None = None, mode_override: str | None = None) -> dict:
    """Compile/invoke graph per run; model calls only when explicitly enabled."""
    mode = mode_override or get_settings().reasoning_mode
    if mode not in ('groq', 'scripted'):
        raise ValueError('REASONING_MODE must be either groq or scripted')

    def sales(state: BuyerState) -> dict:
        require_tool('Sales', 'lead_qualification')
        extracted = groq_extract_requirements(state['message']) if mode == 'groq' else extract_requirements(state['message'])
        req = merge_reply_requirements(prior_requirements, extracted) if prior_requirements else extracted
        missing = [name for key, name in [('city', 'preferred city'), ('max_price_usd', 'maximum budget'),
                                          ('min_bedrooms', 'minimum bedrooms')] if req.get(key) is None]
        return {'requirements': req, 'llm_calls': state.get('llm_calls', 0) + int(mode == 'groq'),
                'steps': state.get('steps', []) + [
                    {'agent': 'Sales', 'action': 'qualify_enquiry_and_route',
                     'result': {'requirements': req, 'previous_requirements': prior_requirements, 'missing_fields': missing,
                                'handoff_to': 'Executive Assistant' if missing else 'Property Research',
                                'decision_mode': mode}}]}

    def route_sales(state: BuyerState) -> str:
        req = state['requirements']
        return 'followup' if any(req.get(k) is None for k in ('city', 'max_price_usd', 'min_bedrooms')) else 'research'

    def followup(state: BuyerState) -> dict:
        require_tool('Executive Assistant', 'followup_request')
        r = state['requirements']
        missing = [name for k, name in [('city', 'the preferred city'), ('max_price_usd', 'your maximum budget'),
                                        ('min_bedrooms', 'the minimum bedroom count')] if r.get(k) is None]
        draft = ('To find suitable properties, could you please share ' + ', '.join(missing) + '?')
        return {'matches': [], 'selected_listing_ref': None, 'proposed_slot': None,
                'proposed_listing_ref': None, 'draft_message': draft,
                'steps': state.get('steps', []) + [
                    {'agent': 'Executive Assistant', 'action': 'draft_missing_requirements_follow_up',
                     'result': {'missing_fields': missing, 'message_sent': False, 'decision_mode': 'deterministic'}}]}

    def research(state: BuyerState) -> dict:
        require_tool('Property Research', 'listing_read')
        react_enabled = mode == 'groq' and get_settings().react_specialists_enabled
        react_trace = []
        llm_calls = state.get('llm_calls', 0)
        if react_enabled:
            from app.react_specialists import research_with_tools
            observed = research_with_tools(db, state['requirements'], state['message'])
            matches = observed['matches']
            selected_ref = observed['final']['listing_ref']
            reason_code = observed['final']['reason_code']
            react_trace = observed['tool_trace']
            llm_calls += observed['model_calls']
        else:
            matches = listing_search_tool(db, state['requirements'])
            selected_ref = matches[0]['listing_ref'] if matches else None
            reason_code = 'lowest_price' if matches else None
        if mode == 'groq' and matches and not react_enabled:
            selection = groq_choose_listing(state['requirements'], matches)
            selected_ref = selection['listing_ref']
            reason_code = selection['reason_code']
            # Never show a model-selected rationale that contradicts the verified rows.
            chosen = next(x for x in matches if x['listing_ref'] == selected_ref)
            if reason_code == 'lowest_price' and chosen['price_usd'] != min(x['price_usd'] for x in matches):
                reason_code = 'suitable_match'
            if reason_code == 'more_bedrooms' and chosen['bedrooms'] != max(x['bedrooms'] for x in matches):
                reason_code = 'suitable_match'
            llm_calls += 1
        return {'matches': matches, 'selected_listing_ref': selected_ref, 'llm_calls': llm_calls,
                'steps': state.get('steps', []) + [
                    {'agent': 'Property Research', 'action': 'search_database_and_select_verified_listing',
                     'result': {'match_count': len(matches),
                                'listing_refs': [x['listing_ref'] for x in matches],
                                'selected_listing_ref': selected_ref, 'selection_reason_code': reason_code,
                                'tool': 'listing_search_tool', 'handoff_to': 'Executive Assistant',
                                'decision_mode': 'groq_react' if react_enabled else (mode if matches else 'deterministic_no_match'),
                                'tool_trace': react_trace}}]}

    def assistant(state: BuyerState) -> dict:
        require_tool('Executive Assistant', 'calendar_read')
        selected = state.get('selected_listing_ref')
        choices = state.get('matches', [])
        chosen = next((x for x in choices if x['listing_ref'] == selected), None)
        if not chosen:
            return {'proposed_slot': None, 'proposed_listing_ref': None,
                    'draft_message': 'No matching properties are currently available. A broker will follow up.',
                    'steps': state.get('steps', []) + [
                        {'agent': 'Executive Assistant', 'action': 'request_broker_follow_up',
                         'result': {'reason': 'no_eligible_listing', 'message_sent': False}}]}
        react_enabled = (mode == 'groq' and get_settings().react_specialists_enabled
                         and state['requirements']['viewing_requested'])
        react_trace = []
        llm_calls = state.get('llm_calls', 0)
        tone = 'concise'
        if react_enabled:
            from app.react_specialists import calendar_with_tools
            observed = calendar_with_tools(db, chosen)
            slots = observed['available_slots']
            slot = observed['final']['slot']
            tone = observed['final']['reply_tone']
            react_trace = observed['tool_trace']
            llm_calls += observed['model_calls']
        else:
            slots = available_slots(db, uuid.UUID(chosen['id'])) if state['requirements']['viewing_requested'] else []
            slot = slots[0] if slots else None
        if mode == 'groq' and slots and not react_enabled:
            choice = groq_choose_viewing_slot(chosen, slots)
            slot, tone = slots[choice['slot_index']], choice['reply_tone']
            llm_calls += 1
        if slot:
            draft = _grounded_draft(chosen, slot, tone)
        elif not state['requirements']['viewing_requested']:
            draft = 'We found matching properties. A broker can help arrange a viewing if you wish.'
        else:
            draft = 'No available demonstration viewing slot. Please choose another date.'
        return {'proposed_slot': slot, 'proposed_listing_ref': chosen['listing_ref'],
                'draft_message': draft, 'llm_calls': llm_calls,
                'steps': state.get('steps', []) + [
                    {'agent': 'Executive Assistant', 'action': 'check_calendar_and_propose_viewing',
                     'result': {'listing_ref': chosen['listing_ref'], 'slot': slot,
                                'available_slot_count': len(slots), 'message_sent': False,
                                'approval_required': bool(slot),
                                'decision_mode': 'groq_react' if react_enabled else (mode if slots else 'deterministic'),
                                'tool': 'react_tool_loop' if react_enabled else 'available_slots',
                                'tool_trace': react_trace}}]}

    initial: BuyerState = {'message': message, 'steps': [], 'llm_calls': 0}
    if LANGGRAPH_AVAILABLE:
        graph = StateGraph(BuyerState)
        graph.add_node('sales', sales)
        graph.add_node('research', research)
        graph.add_node('assistant', assistant)
        graph.add_node('followup', followup)
        graph.add_edge(START, 'sales')
        graph.add_conditional_edges('sales', route_sales, {'research': 'research', 'followup': 'followup'})
        graph.add_edge('research', 'assistant')
        graph.add_edge('assistant', END)
        graph.add_edge('followup', END)
        result = graph.compile().invoke(initial)
        executor = 'langgraph_' + mode
    else:
        result = dict(initial)
        result.update(sales(result))
        if route_sales(result) == 'followup':
            result.update(followup(result))
        else:
            result.update(research(result))
            result.update(assistant(result))
        executor = 'sequential_' + mode + '_fallback'
    result['executor'] = executor
    result['react_specialists_enabled'] = bool(mode == 'groq' and get_settings().react_specialists_enabled)
    return result


def execute_single_agent_baseline(db: Session, message: str, prior_requirements: dict | None = None) -> dict:
    """Fair baseline: one tool-using agent, same info, tools and model-decision budget.

    Same deterministic listing SQL, calendar availability, validator functions,
    approval API and persistence; only the orchestration pattern differs.
    Both offline modes are scripted. Live comparison is not automatically run.
    """
    mode = get_settings().reasoning_mode
    if mode not in ('scripted', 'groq'):
        raise ValueError('Unsupported reasoning mode')
    require_tool('Single tool-using agent', 'lead_qualification')
    require_tool('Single tool-using agent', 'listing_read')
    require_tool('Single tool-using agent', 'calendar_read')
    req = groq_extract_requirements(message) if mode == 'groq' else extract_requirements(message)
    if prior_requirements:
        req = merge_reply_requirements(prior_requirements, req)
    calls = int(mode == 'groq')
    steps = [{'agent': 'Single tool-using agent', 'action': 'qualify_enquiry',
              'result': {'requirements': req, 'tool': 'shared_sales_requirements', 'decision_mode': mode}}]
    if any(req.get(k) is None for k in ('city','max_price_usd','min_bedrooms')):
        missing = [label for key, label in [('city','preferred city'),
            ('max_price_usd','maximum budget'), ('min_bedrooms','minimum bedrooms')] if req.get(key) is None]
        draft = 'To find suitable properties, could you please share ' + ', '.join(missing) + '?'
        steps.append({'agent': 'Single tool-using agent', 'action': 'request_missing_requirements',
                      'result': {'missing_fields': missing, 'message_sent': False}})
        return {'message': message, 'requirements': req, 'matches': [], 'selected_listing_ref': None,
                'proposed_slot': None, 'proposed_listing_ref': None, 'draft_message': draft,
                'steps': steps, 'llm_calls': calls, 'executor': 'single_agent_' + mode}
    matches = listing_search_tool(db, req)
    ref = matches[0]['listing_ref'] if matches else None
    if mode == 'groq' and matches:
        selected = groq_choose_listing(req, matches)
        ref = selected['listing_ref']
        calls += 1
    steps.append({'agent': 'Single tool-using agent', 'action': 'verified_listing_search',
                  'result': {'listing_refs': [m['listing_ref'] for m in matches],
                             'selected_listing_ref': ref, 'tool': 'listing_search_tool'}})
    chosen = next((m for m in matches if m['listing_ref']==ref), None)
    if not chosen:
        slot = None
        draft = 'No matching properties are currently available. A broker will follow up.'
    else:
        slots = available_slots(db, uuid.UUID(chosen['id'])) if req['viewing_requested'] else []
        slot = slots[0] if slots else None
        tone = 'concise'
        if mode == 'groq' and slots:
            decision = groq_choose_viewing_slot(chosen, slots)
            slot = slots[decision['slot_index']]
            tone = decision['reply_tone']
            calls += 1
        draft = (_grounded_draft(chosen, slot, tone) if slot else
                 'We found matching properties. A broker can help arrange a viewing if you wish.')
    steps.append({'agent': 'Single tool-using agent', 'action': 'check_calendar_and_request_approval',
                  'result': {'slot': slot, 'approval_required': bool(slot),
                             'message_sent': False, 'tool': 'available_slots'}})
    return {'message': message, 'requirements': req, 'matches': matches,
            'selected_listing_ref': ref, 'proposed_slot': slot,
            'proposed_listing_ref': ref, 'draft_message': draft,
            'steps': steps, 'llm_calls': calls, 'executor': 'single_agent_' + mode}
