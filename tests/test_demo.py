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


def test_save_mock_writes_only_labelled_mock_outputs(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(demo, 'ROOT', tmp_path)
    monkeypatch.delenv('FITAI_API_KEY', raising=False)
    assert demo.main(['--save-mock']) == 0
    report = read_json(tmp_path / 'runs/buoi1_mock.txt')
    assert report == read_json(tmp_path / '.cache/demo_mock.json')
    assert report['mode'] == 'MOCK' and report['evaluation'] == 'deterministic_mock_integration'
    assert len(report['cases']) == 3
    assert all(row['mode'] == 'MOCK' and row['verified'] for row in report['cases'])
    assert all(row['execution']['usage']['total_tokens'] is None for row in report['cases'])
    assert not (tmp_path / 'runs/buoi1.txt').exists()
    capsys.readouterr()


def test_save_mock_rejects_live_mode_before_any_execution(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(demo, 'ROOT', tmp_path)
    def forbidden(*args, **kwargs):
        raise AssertionError('Conflicting output modes must not invoke the agent')
    monkeypatch.setattr(demo.agent, 'run_agent_detailed', forbidden)
    with pytest.raises(SystemExit) as error:
        demo.main(['--live', '--save-mock'])
    assert error.value.code == 2
    assert not (tmp_path / 'runs').exists()
    assert 'cannot be combined' in capsys.readouterr().err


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


@pytest.fixture
def fake_live_environment(tmp_path, monkeypatch):
    # Test-only directory and client. Never writes canonical runs/buoi1.txt.
    monkeypatch.setattr(demo, 'ROOT', tmp_path)
    monkeypatch.setenv('FITAI_API_KEY', 'offline-test-placeholder')
    return tmp_path


def test_live_runner_collects_validated_evidence_without_raw_model_prose(fake_live_environment, monkeypatch, capsys):
    from contextlib import contextmanager
    cases = iter(demo.demo_cases())

    @contextmanager
    def session():
        client, _ = demo.scripted_client(next(cases))
        yield client

    monkeypatch.setattr(demo.intent_classifier, 'create_client', session)
    assert demo.main(['--live']) == 0
    report = read_json(fake_live_environment / 'runs/buoi1.txt')
    assert report['overall_request_ceiling'] == 15
    assert report['not_executed_cases'] == []
    assert sum(row['execution']['llm_requests'] for row in report['cases']) == 10
    for row in report['cases']:
        assert row['classification'] and row['tool_results'] and row['verified']
        assert row['started_at'] and row['finished_at']
        assert 'reasoning' not in row and 'headers' not in row
    assert 'offline-test-placeholder' not in (fake_live_environment / 'runs/buoi1.txt').read_text(encoding='utf-8')
    capsys.readouterr()


@pytest.mark.parametrize('status', [401, 429, 502, 503, 504])
def test_live_runner_stops_after_first_api_failure_without_retry(fake_live_environment, monkeypatch, capsys, status):
    from contextlib import contextmanager
    from types import SimpleNamespace
    requests = []

    def create(**kwargs):
        from httpx2 import Request, Response
        from openai import APIStatusError
        requests.append(kwargs)
        raise APIStatusError('Sensitive upstream text must not be persisted',
                             response=Response(status, request=Request('POST', demo.intent_classifier.BASE_URL + '/chat/completions')),
                             body=None)

    @contextmanager
    def session():
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        client.with_options = lambda **options: client
        yield client

    monkeypatch.setattr(demo.intent_classifier, 'create_client', session)
    assert demo.main(['--live']) == 1
    report = read_json(fake_live_environment / 'runs/buoi1.txt')
    assert len(requests) == len(report['cases']) == 1
    assert report['not_executed_cases'] == ['2', '3']
    row = report['cases'][0]
    assert row['execution']['termination_reason'] == 'model_error' and not row['verified']
    assert row['failure_code'] == {401: 'authentication_failed', 429: 'quota_or_rate_limit',
                                   502: 'bad_gateway', 503: 'service_unavailable', 504: 'gateway_timeout'}[status]
    assert row['http_status'] == status
    assert 'Sensitive upstream' not in (fake_live_environment / 'runs/buoi1.txt').read_text(encoding='utf-8')
    capsys.readouterr()


@pytest.mark.parametrize('sdk_timeout', [True, False])
def test_live_runner_stops_on_timeout_without_retry(fake_live_environment, monkeypatch, capsys, sdk_timeout):
    from contextlib import contextmanager
    from types import SimpleNamespace
    from httpx2 import Request
    from openai import APITimeoutError
    requests = []
    options = []

    def create(**kwargs):
        requests.append(kwargs)
        if sdk_timeout:
            raise APITimeoutError(request=Request('POST', demo.intent_classifier.BASE_URL + '/chat/completions'))
        raise TimeoutError('Sensitive timeout details')

    @contextmanager
    def session():
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        def with_options(**kwargs):
            options.append(kwargs)
            return client
        client.with_options = with_options
        yield client

    monkeypatch.setattr(demo.intent_classifier, 'create_client', session)
    assert demo.main(['--live']) == 1
    report = read_json(fake_live_environment / 'runs/buoi1.txt')
    assert len(requests) == 1 and all(option['max_retries'] == 0 for option in options)
    assert report['not_executed_cases'] == ['2', '3']
    row = report['cases'][0]
    assert row['failure_code'] == 'timeout' and row['http_status'] is None
    assert row['execution']['llm_requests'] == 1 and row['execution']['tool_executions'] == 0
    assert row['execution']['termination_reason'] == 'model_error'
    assert not row['verified'] and row['classification'] is None
    assert 'Sensitive timeout' not in (fake_live_environment / 'runs/buoi1.txt').read_text(encoding='utf-8')
    capsys.readouterr()


def test_live_runner_enforces_remaining_overall_budget(fake_live_environment, monkeypatch, capsys):
    limits = []

    def execute(case, steps, tools):
        limits.append((steps, tools))
        return {'llm_requests': steps}, {}

    monkeypatch.setattr(demo, 'live_case', execute)
    monkeypatch.setattr(demo, 'verify_demo', lambda *args: True)
    monkeypatch.setattr(demo, 'verify_evidence', lambda *args: True)
    assert demo.main(['--live', '--max-steps', '999', '--max-tools', '999']) == 0
    report = read_json(fake_live_environment / 'runs/buoi1.txt')
    assert limits == [(6, 6), (6, 6), (3, 6)]
    assert sum(row['execution']['llm_requests'] for row in report['cases']) == 15
    capsys.readouterr()


def test_live_runner_does_not_retry_failed_compatibility_case(fake_live_environment, monkeypatch, capsys):
    from contextlib import contextmanager
    sessions = []

    @contextmanager
    def session():
        sessions.append(True)
        client, _ = demo.scripted_client(demo.demo_cases()[0])
        yield client

    monkeypatch.setattr(demo.intent_classifier, 'create_client', session)
    assert demo.main(['--live', '--max-steps', '1']) == 1
    report = read_json(fake_live_environment / 'runs/buoi1.txt')
    assert len(sessions) == 1 and report['not_executed_cases'] == ['2', '3']
    assert report['cases'][0]['execution']['termination_reason'] == 'step_budget_exceeded'
    capsys.readouterr()


@pytest.mark.parametrize('field', ['intent', 'quantity', 'delivered_at'])
def test_evidence_verification_rejects_incorrect_classification_or_business_facts(monkeypatch, field):
    from contextlib import contextmanager
    case = demo.demo_cases()[0]

    @contextmanager
    def session():
        client, _ = demo.scripted_client(case)
        yield client

    monkeypatch.setattr(demo.intent_classifier, 'create_client', session)
    outcome, evidence = demo.live_case(case, 6, 6)
    assert demo.verify_demo(case, outcome) and demo.verify_evidence(case, evidence)
    if field == 'intent':
        evidence['classification']['intent'] = 'unknown'
    elif field == 'quantity':
        evidence['tool_results'][0]['result']['data']['items'][0]['quantity'] += 1
    else:
        evidence['tool_results'][0]['result']['data']['delivered_at'] = '1900-01-01'
    assert not demo.verify_evidence(case, evidence)


def test_live_client_close_failure_preserves_request_counts(monkeypatch):
    from contextlib import contextmanager
    case = demo.demo_cases()[0]

    @contextmanager
    def session():
        client, _ = demo.scripted_client(case)
        yield client
        raise RuntimeError('Sensitive close failure')

    monkeypatch.setattr(demo.intent_classifier, 'create_client', session)
    outcome, evidence = demo.live_case(case, 6, 6)
    assert outcome['termination_reason'] == 'model_error'
    assert outcome['llm_requests'] == 3 and outcome['tool_executions'] == 1
    assert evidence['failure_code'] == 'client_error'
    assert 'Sensitive' not in str(outcome) + str(evidence)
