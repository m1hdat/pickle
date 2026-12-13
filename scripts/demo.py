"""Three verified local demonstrations. Mock is the default; --live is explicit."""
import argparse
from copy import deepcopy
from collections import deque
import json
import os
import sys
from types import SimpleNamespace

from openai import APITimeoutError

from scripts import agent, intent_classifier
from scripts.common import DATA, ROOT, now, read_json, write_json
from scripts.tool_registry import FUNCTION_DEFINITIONS
from scripts.validate_business_data import catalog_price

ORDER_ID = 'PH1001'
REPURCHASE_SKU = 'SKU00390d35ebdb0cd8a4da'
AVAILABLE_SKU = 'SKUfa2443e21b1ed96be2af'
LIVE_REQUEST_CEILING = 15


def demo_cases():
    """Verify facts directly from JSON, independently of the lookup tool outputs."""
    products = {p['product_id']: p for p in read_json(DATA / 'products.json')}
    variants = {v['sku']: v for v in read_json(DATA / 'product_variants.json')}
    inventory = {i['sku']: i for i in read_json(DATA / 'inventory.json')}
    order = next(o for o in read_json(DATA / 'orders.json') if o['order_id'] == ORDER_ID)
    owner = next(c for c in read_json(DATA / 'customers.json') if c['customer_id'] == order['customer_id'])
    phone = owner['phone']
    if not isinstance(phone, str) or len(phone) != 10 or not phone.startswith('000'):
        raise ValueError('Demo only accepts the synthetic test-phone namespace')
    total = sum(item['quantity'] * item['unit_price'] for item in order['items'])
    if total != order['total_amount'] or REPURCHASE_SKU not in {item['sku'] for item in order['items']}:
        raise ValueError('Demo order facts are inconsistent')

    def stock(sku):
        variant = variants[sku]
        product = products[variant['product_id']]
        price = catalog_price(variant, product)
        return {'sku': sku, 'product_name': product['name'], 'color': variant['color'], 'size': variant['size'],
                'price': price[0] if price else None, 'quantity': inventory[sku]['quantity']}

    available, repurchase = stock(AVAILABLE_SKU), stock(REPURCHASE_SKU)
    if available['quantity'] <= 0 or repurchase['quantity'] != 0:
        raise ValueError('Selected demos no longer represent available/out-of-stock cases')
    order_facts = {'order_id': ORDER_ID, 'status': order['status'], 'total_amount': total,
                   'expected_delivery': order['expected_delivery'], 'delivered_at': order['delivered_at'],
                   'items': [{'sku': item['sku'], 'quantity': item['quantity'], 'unit_price': item['unit_price']} for item in order['items']]}
    order_args = {'order_id': ORDER_ID, 'phone': phone}
    order_classification = {'intent': 'order_tracking', **order_args}
    return [
        {'id': '1', 'question': f'Shop ơi, kiểm tra giúp mình đơn {ORDER_ID}, số điện thoại đặt hàng là {phone}.',
         'classification': order_classification, 'plan': [('lookup_order', order_args)],
         'expected': {'order': order_facts}, 'expected_mock_llm_requests': 3},
        {'id': '2', 'question': f'Shop còn {available["product_name"]} màu {available["color"]}, bản {available["size"]} (SKU {AVAILABLE_SKU}) không?',
         'classification': {'intent': 'inventory_check', 'order_id': None, 'phone': None},
         'plan': [('check_inventory', {'sku': AVAILABLE_SKU, 'color': available['color'], 'size': available['size']})],
         'expected': {'inventory': available}, 'expected_mock_llm_requests': 3},
        {'id': '3', 'question': f'Shop tra giúp đơn {ORDER_ID}, số đặt hàng {phone}. Mình muốn mua lại đôi giày màu {repurchase["color"]} size {repurchase["size"]} trong đơn, hiện còn không?',
         'classification': order_classification,
         'plan': [('lookup_order', order_args), ('check_inventory', {'sku': REPURCHASE_SKU})],
         'expected': {'order': order_facts, 'inventory': repurchase}, 'expected_mock_llm_requests': 4},
    ]


def _completion(content=None, tool_calls=None):
    return SimpleNamespace(choices=[SimpleNamespace(finish_reason='tool_calls' if tool_calls else 'stop',
                           message=SimpleNamespace(content=content, tool_calls=tool_calls, refusal=None))], usage=None)


def scripted_client(case):
    """Script only model choices. The real classifier, registry and tools still run."""
    replies = deque([_completion(json.dumps(case['classification']))])
    for index, (name, arguments) in enumerate(case['plan'], 1):
        call = SimpleNamespace(id=f'demo_{index}', type='function', function=SimpleNamespace(name=name, arguments=json.dumps(arguments, ensure_ascii=False)))
        replies.append(_completion(tool_calls=[call]))
    replies.append(_completion('Kết thúc tra cứu.'))
    sent = []

    def create(**kwargs):
        sent.append(deepcopy(kwargs))
        if not replies:
            raise RuntimeError('Mock script exhausted; never fall back to live')
        return replies.popleft()

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    client.with_options = lambda **kwargs: client
    return client, sent


def _chars(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(',', ':')))


def character_audit(sent):
    """Count Unicode characters in compact JSON; not Qwen tokens or HTTP bytes."""
    return {
        'unit': 'Unicode characters in compact JSON; NOT measured Qwen tokens',
        'classifier_prompt_chars': len(intent_classifier.SYSTEM_PROMPT),
        'agent_prompt_chars': len(agent.SYSTEM_PROMPT),
        'all_function_definitions_chars': _chars(FUNCTION_DEFINITIONS),
        'requests': [{'phase': 'classification' if 'response_format' in item else 'selection',
                      'messages_chars': _chars(item['messages']),
                      'tool_definitions_chars': _chars(item['tools']) if item.get('tools') else 0,
                      'tool_result_chars': sum(len(m['content']) for m in item['messages'] if m['role'] == 'tool'),
                      'output_token_limit': item['max_tokens']} for item in sent],
    }


def verify_demo(case, outcome):
    if outcome['termination_reason'] != 'completed':
        return False
    tools = [event['tool_name'] for event in outcome['trace'] if event['event'] == 'tool' and event['status'] != 'blocked']
    if tools != [name for name, _ in case['plan']]:
        return False
    answer = outcome['answer']
    phone = case['classification']['phone']
    if phone and phone in answer:
        return False
    expected = case['expected']
    if 'order' in expected:
        order = expected['order']
        total = f"{order['total_amount']:,}".replace(',', '.') + ' VND'
        statuses = {'pending': 'chờ xử lý', 'confirmed': 'đã xác nhận', 'shipping': 'đang giao', 'delivered': 'đã giao', 'cancelled': 'đã hủy'}
        if order['order_id'] not in answer or total not in answer or statuses[order['status']] not in answer:
            return False
        for item in order['items']:
            price = f"{item['unit_price']:,}".replace(',', '.') + ' VND'
            if item['sku'] not in answer or f"{item['quantity']} × {price}" not in answer:
                return False
    if 'inventory' in expected:
        stock = expected['inventory']
        stock_label = 'hết hàng' if stock['quantity'] == 0 else f"còn {stock['quantity']}"
        price_label = f"{stock['price']:,}".replace(',', '.') + ' VND' if stock['price'] is not None else 'chưa có thông tin'
        labels = [str(stock[key]) for key in ('color', 'size') if stock[key] is not None]
        if not any(stock['sku'] in line and stock_label in line and price_label in line and all(label in line for label in labels)
                   for line in answer.splitlines()):
            return False
    return True


def live_case(case, max_steps, max_tools):
    """One attempt, no retries. Keep only structured, validated business evidence."""
    evidence = {'classification': None, 'tool_results': [], 'failure_code': None, 'http_status': None}
    model_requests = 0
    outcome = None

    def observe(kind, value):
        if kind == 'classification':
            evidence['classification'] = deepcopy(value)
        elif kind == 'tool_result':
            evidence['tool_results'].append(deepcopy(value))

    try:
        with intent_classifier.create_client() as session:
            # Preserve SDK options without capturing headers, bodies or reasoning.
            def wrap(client):
                def create(**kwargs):
                    nonlocal model_requests
                    if model_requests >= max_steps:
                        raise RuntimeError('Live request ceiling reached')
                    model_requests += 1
                    try:
                        return client.chat.completions.create(**kwargs)
                    except Exception as error:
                        status = getattr(error, 'status_code', None)
                        evidence['http_status'] = status if type(status) is int and 100 <= status <= 599 else None
                        evidence['failure_code'] = {401: 'authentication_failed', 403: 'access_denied',
                                                    429: 'quota_or_rate_limit', 502: 'bad_gateway',
                                                    503: 'service_unavailable', 504: 'gateway_timeout'}.get(evidence['http_status'], 'api_error')
                        if isinstance(error, (APITimeoutError, TimeoutError)):
                            evidence['failure_code'] = 'timeout'
                        raise
                return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
                                       with_options=lambda **options: wrap(client.with_options(**options)))
            outcome = agent.run_agent_detailed(case['question'], client=wrap(session),
                                               max_steps=max_steps, max_tools=max_tools, observer=observe)
    except Exception:
        # Preserve counters even if closing the SDK client fails after inference.
        if outcome is None:
            outcome = {'llm_requests': model_requests, 'tool_executions': len(evidence['tool_results']),
                       'usage': {'prompt_tokens': None, 'completion_tokens': None, 'total_tokens': None, 'reported_requests': 0},
                       'trace': []}
        outcome.update({'answer': agent.SAFE_REPLY, 'termination_reason': 'model_error'})
        outcome['trace'].append({'step': len(outcome['trace']) + 1, 'event': 'termination', 'status': 'stopped',
                                 'llm_requests': outcome['llm_requests'], 'tool_executions': outcome['tool_executions'],
                                 'termination_reason': 'model_error'})
        evidence['failure_code'] = 'client_error'
    return outcome, evidence


def verify_evidence(case, evidence):
    request = evidence['classification']
    if request is None:
        return False
    intents = {'order_tracking', 'inventory_check'} if case['id'] == '3' else {case['classification']['intent']}
    if request['intent'] not in intents or any(request[key] != case['classification'][key] for key in ('order_id', 'phone')):
        return False
    if [row['tool_name'] for row in evidence['tool_results']] != [name for name, _ in case['plan']]:
        return False
    for row in evidence['tool_results']:
        response = row['result']
        if not response['ok']:
            return False
        data = response['data']
        expected = case['expected']['order' if row['tool_name'] == 'lookup_order' else 'inventory']
        if any(data.get(key) != value for key, value in expected.items() if key != 'items'):
            return False
        if 'items' in expected and [{key: item[key] for key in ('sku', 'quantity', 'unit_price')} for item in data['items']] != expected['items']:
            return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Explicitly use FIT-AI; consumes API budget. No mock fallback.')
    parser.add_argument('--save-mock', action='store_true', help='Save labelled mock output to runs/buoi1_mock.txt; never live output.')
    parser.add_argument('--case', choices=['all', '1', '2', '3'], default='all')
    parser.add_argument('--max-steps', type=int, default=agent.MAX_STEPS)
    parser.add_argument('--max-tools', type=int, default=agent.MAX_TOOLS)
    args = parser.parse_args(argv)
    if args.live and args.save_mock:
        parser.error('--save-mock cannot be combined with --live')
    if args.max_steps < 0 or args.max_tools < 0:
        parser.error('Budgets must be non-negative')
    if args.live and not (os.getenv('FITAI_API_KEY') or '').strip():
        parser.error('Live mode requires FITAI_API_KEY; no request made and no mock fallback')
    try:
        cases = [case for case in demo_cases() if args.case == 'all' or case['id'] == args.case]
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        parser.error('Cannot verify the selected local demo records; no model request made')
    mode = 'LIVE' if args.live else 'MOCK'
    records = []
    for case in cases:
        if args.live:
            remaining = LIVE_REQUEST_CEILING - sum(record['execution']['llm_requests'] for record in records)
            if remaining <= 0:
                break
            started_at = now()
            outcome, evidence = live_case(case, min(args.max_steps, agent.MAX_STEPS, remaining), min(args.max_tools, agent.MAX_TOOLS))
            verified = verify_demo(case, outcome) and verify_evidence(case, evidence)
        else:
            client, sent = scripted_client(case)
            outcome = agent.run_agent_detailed(case['question'], client=client, max_steps=args.max_steps, max_tools=args.max_tools)
            verified = verify_demo(case, outcome)
        records.append({'case': case['id'], 'mode': mode, 'question': case['question'],
                        'expected_local_facts': case['expected'], 'verified': verified,
                        'execution': outcome, 'character_audit': None if args.live else character_audit(sent)})
        if args.live:
            records[-1].update({'started_at': started_at, 'finished_at': now(), **evidence})
            # The first required case is the compatibility check; never re-run or fall back.
            if not verified:
                break
    report = {'mode': mode, 'evaluation': 'live_model_execution' if args.live else 'deterministic_mock_integration',
              'configured_model': agent.MODEL,
              'budgets': {'max_llm_requests': min(args.max_steps, agent.MAX_STEPS) if args.live else args.max_steps,
                          'max_tool_executions': min(args.max_tools, agent.MAX_TOOLS) if args.live else args.max_tools},
              'usage_source': 'SDK reported when available' if args.live else 'not measured; model is mocked', 'cases': records}
    if args.live:
        report['executed_at'] = now()
        report['overall_request_ceiling'] = LIVE_REQUEST_CEILING
        report['requested_cases'] = [case['id'] for case in cases]
        report['not_executed_cases'] = [case['id'] for case in cases if case['id'] not in {record['case'] for record in records}]
        attempted = [record for record in records if record['execution']['llm_requests'] > 0]
        if attempted:
            # The reserved file receives only attempted live executions, including labelled failures.
            destination = ROOT / 'runs/buoi1.txt'
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('a', encoding='utf-8') as output:
                output.write(json.dumps({**report, 'cases': attempted}, ensure_ascii=False, indent=2) + '\n')
    else:
        write_json(ROOT / '.cache/demo_mock.json', report)
        if args.save_mock:
            write_json(ROOT / 'runs/buoi1_mock.txt', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if len(records) == len(cases) and all(record['verified'] for record in records) else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
