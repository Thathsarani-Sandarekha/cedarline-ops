"""Regression checks for buyer extraction using fake API responses only.

These are not live model accuracy measurements. The real API is benchmarked
separately by `python -m evals.run_live_groq_quality`.
"""
import json

import pytest

from app.config import Settings
from app import reasoning


class FakeResponse:
    def __init__(self, payload, finish_reason='stop', status_code=200):
        self.payload = payload
        self.finish_reason = finish_reason
        self.status_code = status_code
        self.headers = {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError('Unexpected test response status')

    def json(self):
        return {
            'choices': [{
                'finish_reason': self.finish_reason,
                'message': {'content': json.dumps(self.payload) if isinstance(self.payload, dict)
                            else self.payload},
            }],
            'usage': {'prompt_tokens': 100, 'completion_tokens': 70, 'total_tokens': 170},
        }


def fake_settings(monkeypatch, model='openai/gpt-oss-20b'):
    monkeypatch.setattr(
        reasoning, 'get_settings',
        lambda: Settings(groq_model=model, groq_api_key='test-placeholder', reasoning_mode='groq'),
    )
    monkeypatch.setattr(reasoning.time, 'sleep', lambda _delay: None)


def test_strict_groq_schema_and_completion_budget(monkeypatch):
    fake_settings(monkeypatch)
    calls = []
    result = {'city': 'Frisco', 'max_price_usd': 650000,
              'min_bedrooms': 4, 'viewing_requested': False}

    def mock_post(_url, **kwargs):
        calls.append(kwargs['json'])
        return FakeResponse(result)

    monkeypatch.setattr(reasoning.httpx, 'post', mock_post)
    extracted = reasoning.groq_extract_requirements(
        'I want a four-bedroom house in Frisco for up to $650,000.'
    )
    assert extracted['city'] == 'Frisco'
    assert extracted['max_price_usd'] == 650000
    assert extracted['min_bedrooms'] == 4
    assert extracted['viewing_requested'] is False
    assert extracted['interpretation_mode'] == 'groq_structured'
    assert len(calls) == 1
    request = calls[0]
    assert request['max_completion_tokens'] >= 700
    assert request['reasoning_effort'] == 'low'
    assert request['response_format']['type'] == 'json_schema'
    strict = request['response_format']['json_schema']
    assert strict['strict'] is True
    schema = strict['schema']
    assert schema['additionalProperties'] is False
    assert set(schema['required']) == set(schema['properties'])


def test_truncated_json_retries_and_counts_all_provider_calls(monkeypatch):
    fake_settings(monkeypatch)
    responses = iter([
        FakeResponse('{"city": "Plano"', finish_reason='length'),
        FakeResponse({'city': 'Plano', 'max_price_usd': 450000,
                      'min_bedrooms': None, 'viewing_requested': False}),
    ])
    calls = []

    def mock_post(_url, **kwargs):
        calls.append(kwargs)
        return next(responses)

    monkeypatch.setattr(reasoning.httpx, 'post', mock_post)
    with reasoning.capture_groq_usage() as usage:
        extracted = reasoning.groq_extract_requirements('Find something in Plano below $450,000.')
    assert extracted['city'] == 'Plano'
    assert extracted['min_bedrooms'] is None
    assert extracted['max_price_usd'] == 450000
    assert len(calls) == len(usage) == 2


def test_invalid_json_and_schema_are_retried(monkeypatch):
    fake_settings(monkeypatch)
    responses = iter([
        FakeResponse('not-json'),
        FakeResponse({'city': 'Dallas', 'max_price_usd': 500000,
                      'min_bedrooms': 3, 'viewing_requested': True,
                      'approve_booking': True}),
        FakeResponse({'city': 'Dallas', 'max_price_usd': 500000,
                      'min_bedrooms': 3, 'viewing_requested': True}),
    ])
    monkeypatch.setattr(reasoning.httpx, 'post', lambda *_args, **_kw: next(responses))
    assert reasoning.groq_extract_requirements('Find me a Dallas home under $500,000, 3 bedrooms, and a viewing.')['min_bedrooms'] == 3


def test_invalid_outputs_fail_closed_after_bounded_attempts(monkeypatch):
    fake_settings(monkeypatch)
    calls = []

    def mock_post(*_args, **_kwargs):
        calls.append(1)
        return FakeResponse('{')

    monkeypatch.setattr(reasoning.httpx, 'post', mock_post)
    with pytest.raises(reasoning.ReasoningError, match='after 3 attempts'):
        reasoning.groq_extract_requirements('Find me a home in Dallas')
    assert len(calls) == 3


def test_non_gpt_oss_still_uses_json_object_mode(monkeypatch):
    fake_settings(monkeypatch, 'llama-3.3-70b-versatile')
    calls = []

    def mock_post(_url, **kwargs):
        calls.append(kwargs['json'])
        return FakeResponse({'city': None, 'max_price_usd': None,
                             'min_bedrooms': None, 'viewing_requested': False})

    monkeypatch.setattr(reasoning.httpx, 'post', mock_post)
    assert reasoning.groq_extract_requirements('What homes do you have?')['city'] is None
    assert calls[0]['response_format'] == {'type': 'json_object'}
    assert 'reasoning_effort' not in calls[0]


def test_unsupported_city_is_still_rejected(monkeypatch):
    fake_settings(monkeypatch)
    monkeypatch.setattr(reasoning.httpx, 'post',
                        lambda *_args, **_kwargs: FakeResponse({
                            'city': 'Miami', 'max_price_usd': 500000,
                            'min_bedrooms': 3, 'viewing_requested': True}))
    with pytest.raises(reasoning.ReasoningError, match='outside the supported'):
        reasoning.groq_extract_requirements('Find me a house in Miami')
