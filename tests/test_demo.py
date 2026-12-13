import hashlib

import pytest

from scripts import demo
from scripts.agent import run_agent_detailed
from scripts.common import DATA, read_json
from scripts.helpdesk_tools import _load_data


@pytest.fixture(autouse=True)
def isolated_tool_cache():
    _load_data.cache_clear()
    yield
    _load_data.cache_clear()


@pytest.mark.parametrize('identifier', ['1', '2', '3'])
def test_three_demo_cases_use_real_business_data_and_only_mock_model(identifier):
    case = next(case for case in demo.demo_cases() if case['id'] == identifier)
    client, sent = demo.scripted_client(case)
    result = run_agent_detailed(case['question'], client=client)
    assert demo.verify_demo(case, result)
    assert result['llm_requests'] == len(sent) == case['expected_mock_llm_requests']
    assert result['tool_executions'] == len(case['plan'])
    assert result['usage']['total_tokens'] is None and result['usage']['reported_requests'] == 0
    for request in sent:
        assert request['messages'][1]['content'] == case['question']
    audit = demo.character_audit(sent)
    assert audit['requests'][0]['output_token_limit'] == 128
    assert all(item['output_token_limit'] == 512 for item in audit['requests'][1:])
    if identifier == '3':
        assert [m['tool_call_id'] for m in sent[-1]['messages'] if m['role'] == 'tool'] == ['demo_1', 'demo_2']


def test_default_cli_is_mock_and_never_writes_reserved_live_output(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(demo, 'ROOT', tmp_path)
    monkeypatch.delenv('FITAI_API_KEY', raising=False)
    paths = list(DATA.glob('*.json'))
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    assert demo.main([]) == 0
    report = read_json(tmp_path / '.cache/demo_mock.json')
    assert report['mode'] == 'MOCK' and len(report['cases']) == 3
    assert report['budgets'] == {'max_llm_requests': 6, 'max_tool_executions': 6}
    assert 'executed_at' not in report  # Identical offline inputs have stable output.
    assert all(item['verified'] for item in report['cases'])
    assert not (tmp_path / 'runs/buoi1.txt').exists()
    assert 'MOCK' in capsys.readouterr().out
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths} == before


def test_cli_selection_and_budget_failure_do_not_fall_back(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(demo, 'ROOT', tmp_path)
    assert demo.main(['--case', '1', '--max-steps', '1']) == 1
    report = read_json(tmp_path / '.cache/demo_mock.json')
    assert len(report['cases']) == 1
    assert report['cases'][0]['execution']['termination_reason'] == 'step_budget_exceeded'
    assert not report['cases'][0]['verified']
    assert not (tmp_path / 'runs/buoi1.txt').exists()
    capsys.readouterr()


def test_live_preflight_without_credentials_never_invokes_agent_or_mock(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(demo, 'ROOT', tmp_path)
    monkeypatch.delenv('FITAI_API_KEY', raising=False)
    def forbidden(*args, **kwargs):
        raise AssertionError('No live or mock execution permitted in this preflight test')
    monkeypatch.setattr(demo.agent, 'run_agent_detailed', forbidden)
    monkeypatch.setattr(demo, 'scripted_client', forbidden)
    with pytest.raises(SystemExit) as error:
        demo.main(['--live'])
    assert error.value.code == 2
    assert not (tmp_path / 'runs/buoi1.txt').exists()
    assert not (tmp_path / '.cache/demo_mock.json').exists()
    assert 'no mock fallback' in capsys.readouterr().err


def test_mock_script_exhaustion_raises_instead_of_live_fallback():
    case = demo.demo_cases()[1]
    client, _ = demo.scripted_client(case)
    for _ in range(3):
        client.chat.completions.create(messages=[])
    with pytest.raises(RuntimeError, match='never fall back to live'):
        client.chat.completions.create(messages=[])


def test_demo_verification_rejects_fabricated_business_values():
    case = demo.demo_cases()[1]
    client, _ = demo.scripted_client(case)
    result = run_agent_detailed(case['question'], client=client)
    assert demo.verify_demo(case, result)
    result['answer'] = result['answer'].replace('700.000', '1')
    assert not demo.verify_demo(case, result)
