"""Agent tool capability checks. These scope internal tools, not end-user authentication.

Any endpoint calling these specialists uses a fixed server-side principal, never a
caller-provided agent name. Human review remains a separate explicit API action.
"""
from fastapi import HTTPException

TOOL_ALLOWLIST = {
    'Supervisor': frozenset({'handoff', 'queue_dispatch'}),
    'Sales': frozenset({'lead_read', 'lead_qualification', 'followup_request', 'handoff'}),
    'Property Research': frozenset({'listing_read', 'market_read', 'report_write', 'handoff'}),
    'Executive Assistant': frozenset({'task_read', 'calendar_read', 'briefing_read', 'followup_request', 'alert_write', 'handoff'}),
    'Marketing Agent': frozenset({'listing_read', 'brand_read', 'draft_write', 'handoff'}),
    'Single tool-using agent': frozenset({'lead_read', 'lead_qualification', 'listing_read', 'calendar_read', 'followup_request'}),
}


def require_tool(agent: str, tool: str) -> None:
    if tool not in TOOL_ALLOWLIST.get(agent, frozenset()):
        raise HTTPException(status_code=403, detail=f'{agent} is not permitted to use {tool}')
