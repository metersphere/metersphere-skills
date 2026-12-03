#!/usr/bin/env python3
import copy
import json
import os
import sys
import urllib.request
import subprocess
import uuid
import time
from pathlib import Path

BASE_URL = os.environ.get('METERSPHERE_BASE_URL', '').rstrip('/')
AK = os.environ.get('METERSPHERE_ACCESS_KEY') or os.environ.get('METERSPHERE_ACCESS_KEY', '')
SK = os.environ.get('METERSPHERE_SECRET_KEY') or os.environ.get('METERSPHERE_SECRET_KEY', '')


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def signature():
    plain = f"{AK}|{uuid.uuid4()}|{int(time.time()*1000)}"
    p = subprocess.run([
        'openssl', 'enc', '-aes-128-cbc', '-K', SK.encode().hex(), '-iv', AK.encode().hex(), '-base64', '-A', '-nosalt'
    ], input=plain.encode(), capture_output=True, check=True)
    return p.stdout.decode().strip()


def headers():
    if not BASE_URL or not AK or not SK:
        die('缺少 METERSPHERE_BASE_URL / METERSPHERE_ACCESS_KEY / METERSPHERE_SECRET_KEY')
    return {'Content-Type': 'application/json', 'accessKey': AK, 'signature': signature()}


def request_json(method, path, body=None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(BASE_URL + path, data=data, headers=headers(), method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8', errors='replace'))

def prepare_functional_case(item, index):
    if not isinstance(item, dict):
        die(f'第 {index} 条用例需要 JSON 对象')
    for field, env in (('projectId', 'METERSPHERE_PROJECT_ID'),
                       ('templateId', 'METERSPHERE_DEFAULT_TEMPLATE_ID'),
                       ('versionId', 'METERSPHERE_DEFAULT_VERSION_ID')):
        if not item.get(field) and os.environ.get(env):
            item[field] = os.environ[env]
    for field in ('projectId', 'moduleId', 'templateId', 'name', 'caseEditType'):
        value = item.get(field)
        if not isinstance(value, (str, int)) or isinstance(value, bool) or not str(value).strip():
            die(f'第 {index} 条用例的 {field} 不能为空')
    if item['caseEditType'] not in ('STEP', 'TEXT'):
        die(f'第 {index} 条用例的 caseEditType 需为 STEP 或 TEXT')
    # Earlier drafts used "remark" for the v3 description field.
    if 'remark' in item and 'description' not in item:
        item['description'] = item.pop('remark')
    for field in ('tags', 'customFields'):
        if isinstance(item.get(field), str):
            try:
                item[field] = json.loads(item[field])
            except ValueError:
                die(f'第 {index} 条用例的 {field} 需要 JSON 数组')
        if item.get(field) is not None and not isinstance(item[field], list):
            die(f'第 {index} 条用例的 {field} 需要 JSON 数组')


def post_functional_case(item, extra_headers):
    path = os.environ.get('METERSPHERE_FUNCTIONAL_CASE_CREATE_PATH') or '/functional/case/add'
    args = ['curl', '-sS', '--max-time', '30', '--write-out', '\n%{http_code}']
    for key, value in {**headers(), **extra_headers}.items():
        if key.lower() != 'content-type':
            args.extend(['-H', f'{key}: {value}'])
    # curl generates the multipart boundary and reads the JSON part from stdin.
    args.extend(['-F', 'request=@-;type=application/json', BASE_URL + path])
    proc = subprocess.run(args, input=json.dumps(item, ensure_ascii=False),
                          capture_output=True, text=True)
    if proc.returncode:
        return {'error': proc.stderr.strip() or f'curl 退出码 {proc.returncode}', 'data': None}, False
    body, _, status = proc.stdout.rpartition('\n')
    try:
        result = json.loads(body)
    except ValueError:
        return {'error': f'HTTP {status}，响应不是 JSON', 'data': None}, False
    ok = status.startswith('2') and isinstance(result, dict) and result.get('code') == 100200
    return result, ok


def write_functional_cases(payload, single=False):
    rows = [payload] if single else payload
    if not isinstance(rows, list):
        die('批量创建需要 JSON 数组')
    for index, item in enumerate(rows, 1):
        prepare_functional_case(item, index)
    try:
        extra_headers = json.loads(os.environ.get('METERSPHERE_HEADERS_JSON') or '{}')
    except ValueError:
        die('METERSPHERE_HEADERS_JSON 需要 JSON 对象')
    if not isinstance(extra_headers, dict):
        die('METERSPHERE_HEADERS_JSON 需要 JSON 对象')

    results = []
    failed = False
    for index, item in enumerate(rows, 1):
        result, ok = post_functional_case(item, extra_headers)
        results.append(result)
        if not ok:
            print(f'第 {index} 条用例创建失败，详见返回结果', file=sys.stderr)
            failed = True
    print(json.dumps(results[0] if single else results, ensure_ascii=False, indent=2))
    return int(failed)


def create_api_definitions_and_cases(bundle):
    results = []
    for definition, case_list in zip(bundle.get('definitions', []), bundle.get('cases', [])):
        r = request_json('POST', '/api/definition/add', definition)
        created = r.get('data') or {}
        api_id = created.get('id') if isinstance(created, dict) else None
        case_results = []
        if api_id:
            for case_tpl in case_list:
                case_body = copy.deepcopy(case_tpl)
                case_body['projectId'] = definition['projectId']
                case_body['apiDefinitionId'] = api_id
                case_body['request']['moduleId'] = definition['moduleId']
                case_results.append(request_json('POST', '/api/case/add', case_body))
        results.append({'definition': r, 'cases': case_results})
    return results


def main():
    if len(sys.argv) != 3:
        die('用法: ms_batch.py functional-case|functional-cases|api-import <JSON 文件或 ->')
    mode, file_path = sys.argv[1], sys.argv[2]
    
    # 支持从标准输入读取（当文件路径为"-"时）
    if file_path == '-':
        payload = json.loads(sys.stdin.read())
    else:
        payload = json.loads(Path(file_path).read_text(encoding='utf-8'))
    
    if mode in ('functional-case', 'functional-cases'):
        sys.exit(write_functional_cases(payload, single=mode == 'functional-case'))
    elif mode == 'api-import':
        print(json.dumps(create_api_definitions_and_cases(payload), ensure_ascii=False, indent=2))
    else:
        die('未知模式')

if __name__ == '__main__':
    main()
