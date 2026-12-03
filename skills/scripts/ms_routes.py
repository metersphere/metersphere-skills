#!/usr/bin/env python3
"""从随技能安装的 v3 源码索引查找接口。"""

import argparse
import csv
from collections import Counter
from pathlib import Path


INDEX = Path(__file__).resolve().parents[1] / 'references' / 'api-routes.tsv'
MODULE_NAMES = {
    'app': '应用入口',
    'api-test': '接口测试',
    'bug-management': '缺陷管理',
    'case-management': '用例管理与评审',
    'dashboard': '工作台',
    'project-management': '项目管理',
    'system-setting': '系统设置',
    'test-plan': '测试计划',
}


def main():
    parser = argparse.ArgumentParser(prog='ms routes', description=__doc__)
    parser.add_argument('terms', nargs='*', metavar='关键词', help='同时匹配，可用中文、路径、HTTP 方法或处理方法名')
    parser.add_argument('--module', metavar='模块', help='只查指定模块，不带参数运行 ms routes 可查看模块名')
    parser.add_argument('--limit', type=int, default=8, metavar='N', help='最多显示的条数，默认 8')
    parser.add_argument('--detail', action='store_true', help='附带 Controller 方法和 Java 参数声明')
    args = parser.parse_intermixed_args()
    if args.limit < 1:
        parser.error('--limit 必须是正整数')

    with INDEX.open(encoding='utf-8', newline='') as src:
        routes = list(csv.DictReader(src, delimiter='\t', quoting=csv.QUOTE_NONE))
    counts = Counter(row['module'] for row in routes)
    if not args.terms and not args.module:
        print(f'v3.x · {sum(counts.values())} 条路由')
        for module, count in sorted(counts.items()):
            print(f"{module}\t{MODULE_NAMES.get(module, '')}\t{count}")
        return
    if args.module and args.module not in counts:
        parser.error('未知模块，现有模块为 ' + '、'.join(sorted(counts)))

    terms = [term.casefold() for term in args.terms]
    methods = {row['method'].casefold() for row in routes}
    method_terms = set(terms) & methods
    keywords = [term for term in terms if term not in methods]
    matches = []
    for row in routes:
        if args.module and row['module'] != args.module:
            continue
        if method_terms and method_terms != {row['method'].casefold()}:
            continue
        haystack = ' '.join(row.values()).casefold()
        if all(term in haystack for term in keywords):
            matches.append(row)
    # 完整路径优先，例如 /bug/page 排在其子路径之前。
    matches.sort(key=lambda row: (row['path'].casefold() not in terms, len(row['path']), row['path'], row['method']))
    print(f'匹配 {len(matches)} 条，显示 {min(len(matches), args.limit)} 条')
    for row in matches[:args.limit]:
        print(f"{row['method']} {row['path']}\t{row['summary'] or row['handler']}\t[{row['module']}]")
        if args.detail:
            params = '' if row['input'] == '-' else row['input']
            print(f"  {row['handler']}({params})")


if __name__ == '__main__':
    main()
