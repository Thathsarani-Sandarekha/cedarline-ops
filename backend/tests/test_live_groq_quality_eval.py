"""Offline evaluator-contract tests; no Groq calls, secrets or web access."""
from pathlib import Path

from app.models import PropertyListing
from evals import run_live_groq_quality as live


def test_case_manifest_has_independent_categories():
    all_cases = list(live._cases(False))
    quick = list(live._cases(True))
    assert len(all_cases) == 37
    assert len(quick) == 13
    categories = {x[0] for x in all_cases}
    assert categories == {
        'supervisor_routing', 'buyer_requirement_extraction',
        'verified_listing_selection', 'verified_calendar_selection',
        'marketing_angle_schema', 'react_tool_sequence'}
    assert len({x[1] for x in all_cases}) == len(all_cases)


def test_synthetic_fixture_does_not_share_production_db():
    engine, db, listing = live._synthetic_db(True)
    try:
        assert isinstance(listing, PropertyListing)
        assert listing.listing_ref == 'EVAL-REACT-01'
        assert db.query(PropertyListing).count() == 1
    finally:
        db.close()
        engine.dispose()


def test_summary_counts_failures_and_tokens():
    observations = [
        {'category': 'supervisor_routing', 'passed': True, 'latency_ms': 100,
         'error': None, 'provider_usage': [{'total_tokens': 23, 'input_tokens': 20,
                                           'output_tokens': 3}]},
        {'category': 'supervisor_routing', 'passed': False, 'latency_ms': 300,
         'error': 'ReasoningError', 'provider_usage': []},
    ]
    summary = live._summarize(observations)
    assert summary['passed_cases'] == 1 and summary['scored_cases'] == 2
    assert summary['overall_pass_rate'] == 0.5
    assert summary['categories']['supervisor_routing']['rate'] == 0.5
    assert summary['provider_error_cases'] == 1
    assert summary['provider_tokens']['total_tokens'] == 23
    assert summary['median_case_latency_ms'] == 200


def test_readme_update_preserves_existing_screenshot_content(tmp_path: Path):
    readme = tmp_path / 'README.md'
    readme.write_text('# Demo\n\n![Buyer Board](docs/screenshots/04-buyer-lead-board.png)\n'
                      '\n## Multi-agent evaluation\n\n| Metric | Result |\n'
                      '| --- | --- |\n| Scripted task success | 9/9 |\n'
                      '\n## Repository structure\n', encoding='utf-8')
    dummy = {
        'model': 'test-model',
        'finished_at_utc': '2026-12-03T08:00:00+00:00',
        'scored_cases': 1, 'passed_cases': 1,
        'overall_pass_rate': 1.0, 'median_case_latency_ms': 1000,
        'categories': {'supervisor_routing': {'passed': 1, 'total': 1, 'rate': 1.0}},
    }
    live.update_readme(dummy, readme)
    first = readme.read_text(encoding='utf-8')
    assert 'Buyer Board' in first and '| Scripted task success | 9/9 |' in first
    assert first.count('Live Groq decisions') == 1
    live.update_readme(dummy, readme)
    second = readme.read_text(encoding='utf-8')
    assert second == first, 'repeated evaluation must update, not duplicate'
    assert '## Repository structure' in second


def test_react_research_benchmark_checks_verified_tool_order(monkeypatch):
    from app import react_specialists as react
    import json
    turns = iter([('search_matching_listings', {}),
                  ('finalize_research', {'listing_ref': 'EVAL-REACT-01',
                                         'reason_code': 'suitable_match'})])
    def fake_turn(messages, _schemas):
        name, args = next(turns)
        return {'role': 'assistant', 'content': None, 'tool_calls': [
            {'id': f'eval-{name}', 'type': 'function',
             'function': {'name': name, 'arguments': json.dumps(args)}}]}
    monkeypatch.setattr(react, '_groq_tool_turn', fake_turn)
    passed, details = live._research_react(True)
    assert passed
    assert details['tools'] == ['search_matching_listings', 'finalize_research']
    assert details['selected_ref'] == 'EVAL-REACT-01'


def test_react_calendar_benchmark_checks_no_booking_write(monkeypatch):
    from app import react_specialists as react
    import json
    turns = iter([('get_available_slots', {}),
                  ('finalize_viewing_proposal', {'slot_index': 0,
                                                 'reply_tone': 'friendly'})])
    def fake_turn(messages, _schemas):
        name, args = next(turns)
        return {'role': 'assistant', 'content': None, 'tool_calls': [
            {'id': f'eval-{name}', 'type': 'function',
             'function': {'name': name, 'arguments': json.dumps(args)}}]}
    monkeypatch.setattr(react, '_groq_tool_turn', fake_turn)
    passed, details = live._calendar_react()
    assert passed
    assert details['tools'] == ['get_available_slots', 'finalize_viewing_proposal']
    assert details['bookings_created'] == 0
