# -*- coding: utf-8 -*-
"""judge/runner.py — 一次完整评测：交付 gcc 编译运行 → 比对 → 汇总诊断。

流程：
1. 先用第一个测试点打一发"探路"提交：
   - 编译错误 → 立即返回，不必再发请求；
   - 网络不可用 → 退回本机 MSVC 只做编译检查（离线模式）；
2. 其余测试点并发执行（默认 6 并发），本地逐字符比对；
3. 汇总静态检查、运行时诊断、输出差异说明。
"""
import shutil
from concurrent.futures import ThreadPoolExecutor

import improve as improve_mod
import remote
from diagnosis import (compare, explain_gcc, explain_run, parse_gcc, static_checks)
from local import LocalCompiler
from problems import PROBLEMS, build_tests

LOCAL = LocalCompiler()
MAX_WORKERS = 8


def judge_submission(pid, code, mode='all'):
    problem = next((p for p in PROBLEMS if p['id'] == pid), None)
    if problem is None:
        return {'error': 'unknown problem: %s' % pid}

    tests = [t for t in build_tests(pid) if mode == 'all' or not t['hidden']]
    static = static_checks(code, problem)

    try:
        first = remote.submit(code, tests[0]['input'])
    except remote.RemoteError as e:
        return _offline(pid, code, problem, static, str(e))

    if first['status_id'] == 6:
        msgs = parse_gcc(first.get('compile_output', ''))
        diags = explain_gcc(msgs)
        diags += [d for d in static if d['severity'] == 'error']
        diags = _sort(diags)
        return {
            'compile': {'ok': False, 'output': first.get('compile_output', ''), 'messages': msgs},
            'cases': [],
            'diagnoses': diags,
            'guidance': improve_mod.build_guidance(code, pid, 'CE', [], diags, problem),
            'summary': {'verdict': 'CE', 'passed': 0, 'total': len(tests),
                        'score': 0, 'max_score': problem['score'],
                        'backend': first.get('backend', '')},
        }

    results = [(tests[0], first)]
    if first['status_id'] == 5:
        # 第一个点就超时，后面的点必然也超时，不再浪费时间
        for t in tests[1:]:
            results.append((t, {'status_id': 5, 'status': 'Time Limit Exceeded',
                                'stdout': '', 'stderr': '', 'compile_output': '',
                                'message': '', 'time': '2'}))
    elif len(tests) > 1:
        def safe(t):
            try:
                return (t, remote.submit(code, t['input']))
            except remote.RemoteError as e:
                return (t, {'status_id': -1, 'status': 'Backend', 'stdout': '',
                            'stderr': '', 'compile_output': '', 'message': str(e),
                            'time': None, 'backend': ''})
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
            results += list(ex.map(safe, tests[1:]))
        if any(r[1].get('status_id') == -1 for r in results):
            # 有测试点没跑成：整体标记为执行服务异常
            return {
                'compile': {'ok': True},
                'cases': [_case(t, r) for t, r in results],
                'diagnoses': _sort(static + [{
                    'kind': 'env', 'severity': 'error', 'line': None,
                    'title': '执行服务暂时不可用',
                    'detail': '公共评测服务（Judge0 / Wandbox）现在排队或限流，测试点没能提交成功。\n'
                              '通常等 1~5 分钟就会恢复；如果长期不可用，建议自建 Judge0'
                              '（一条 docker 命令，见 judge/README.md），并把 remote.py 里的 JUDGE0 改成自己的地址。',
                    'fix': ''}]),
                'guidance': [],
                'summary': {'verdict': 'ENV', 'passed': 0, 'total': len(tests),
                            'score': 0, 'max_score': problem['score'], 'backend': ''},
            }

    cases = []
    for t, r in results:
        cases.append(_case(t, r))

    passed = sum(1 for c in cases if c['status'] == 'AC')
    total = len(cases)
    score = round(problem['score'] * passed / total) if total else 0

    diags = list(static)
    for r in results:
        if r[1].get('compile_output'):
            diags += explain_gcc(parse_gcc(r[1]['compile_output']))
            break
    for t, r in results:
        if r['status_id'] != 3:
            d = explain_run(r['status_id'], r['status'], r.get('stderr', ''), r.get('message', ''))
            if d:
                diags.append(d)
    diags += _output_diags(cases)
    if mode != 'all':
        diags.append({'kind': 'hint', 'severity': 'tip', 'line': None,
                      'title': '这次只跑了公开样例',
                      'detail': '样例通过不代表满分，点击「提交评测」可跑完全部测试点（含隐藏数据）。',
                      'fix': ''})

    failed = [c for c in cases if c['status'] != 'AC']
    verdict = 'AC' if not failed else failed[0]['status']
    diags = _sort(diags)
    return {
        'compile': {'ok': True, 'warnings': [m for m in
                                             parse_gcc(results[0][1].get('compile_output', ''))
                                             if m['severity'] == 'warning']},
        'cases': cases,
        'diagnoses': diags,
        'guidance': improve_mod.build_guidance(code, pid, verdict, cases, diags, problem),
        'summary': {'verdict': verdict, 'passed': passed, 'total': total,
                    'score': score, 'max_score': problem['score'],
                    'backend': results[0][1].get('backend', '')},
    }


def _case(test, r):
    sid = r['status_id']
    out = r.get('stdout', '') or ''
    ms = None
    if r.get('time'):
        try:
            ms = round(float(r['time']) * 1000, 1)
        except (TypeError, ValueError):
            ms = r.get('wall_ms')
    if sid == -1:
        return {'name': test['name'], 'hidden': test['hidden'], 'status': 'ENV',
                'ms': None, 'reason': '提交失败：执行服务暂时不可用', 'detail': {}, 'output': None}
    if sid == 5:
        return {'name': test['name'], 'hidden': test['hidden'], 'status': 'TLE',
                'ms': 5000, 'reason': '运行超过 2 秒被终止', 'detail': {}, 'output': None}
    if sid != 3:
        d = explain_run(sid, r['status'], r.get('stderr', ''), r.get('message', ''))
        return {'name': test['name'], 'hidden': test['hidden'], 'status': 'RE',
                'ms': ms, 'reason': (d['title'] + '：' + d['detail'].split('\n')[0]) if d else r['status'],
                'detail': {'stderr': (r.get('stderr') or '')[:400]},
                'output': None if test['hidden'] else out}
    cmp_result = compare(test['expected'], out)
    return {
        'name': test['name'], 'hidden': test['hidden'], 'status': cmp_result['status'],
        'ms': ms, 'reason': cmp_result['reason'], 'detail': cmp_result.get('detail', {}),
        'input': None if test['hidden'] else test['input'],
        'expected': None if test['hidden'] else test['expected'],
        'output': None if test['hidden'] else out,
    }


def _output_diags(cases):
    bad = [c for c in cases if c['status'] in ('WA', 'PE')]
    if not bad:
        return []
    first = bad[0]
    d = first.get('detail') or {}
    diag = {'kind': 'output', 'severity': 'warning', 'line': None,
            'title': '输出与标准答案不一致：%s' % first['name'],
            'detail': first['reason'], 'fix': ''}
    if d.get('hint'):
        diag['detail'] += '\n' + d['hint']
    if d.get('line'):
        diag['detail'] += '\n期望第 %d 行：%r\n你的输出　　：%r' % (
            d['line'], d.get('expected', '')[:180], d.get('actual', '')[:180])
    if d.get('trailing_space_lines'):
        diag['detail'] += '\n这些行行末多了空格：第 %s 行' % '、'.join(
            str(x) for x in d['trailing_space_lines'])
        diag['fix'] = '删掉行末空格；printf 里不要在换行前多写空格。'
    if d.get('missing_final_newline'):
        diag['fix'] = '最后一行输出完要换行，例如 printf("%d\\n", ans)。'
    return [diag]


def _offline(pid, code, problem, static, err):
    """连不上远程执行服务：只做本机编译检查。"""
    import os
    import tempfile
    work = tempfile.mkdtemp(prefix='cjudge_')
    try:
        ok, messages, log = LOCAL.check(code, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    diags = []
    if not ok:
        diags = [{'kind': 'compile', 'severity': 'error', 'line': m.get('line'),
                  'title': '编译错误 %s' % m.get('code', ''),
                  'detail': m.get('message', ''), 'fix': ''} for m in messages]
        return {'compile': {'ok': False, 'output': log[-2000:]}, 'cases': [],
                'diagnoses': _sort(diags + static),
                'summary': {'verdict': 'CE', 'passed': 0, 'total': 0, 'score': 0,
                            'max_score': problem['score']}}
    diags = static + [{
        'kind': 'env', 'severity': 'error', 'line': None,
        'title': '无法连接在线执行服务',
        'detail': '本机编译检查通过，但代码需要真正的 gcc 运行才能判题。当前网络请求失败：%s\n'
                  '请检查网络后重试；校园网/代理可能会拦截 ce.judge0.com。' % err,
        'fix': '换一个网络环境；或按 judge/README.md 用一条 docker 命令自建 Judge0，再改 remote.py 里的 JUDGE0。',
    }]
    return {'compile': {'ok': True, 'output': ''}, 'cases': [], 'diagnoses': _sort(diags),
            'summary': {'verdict': 'OFFLINE', 'passed': 0, 'total': 0, 'score': 0,
                        'max_score': problem['score']}}


SEVERITY_ORDER = {'error': 0, 'warning': 1, 'tip': 2}


def _sort(diags):
    seen, out = set(), []
    for d in sorted(diags, key=lambda x: (SEVERITY_ORDER.get(x['severity'], 3),
                                          x.get('line') or 0)):
        key = (d['severity'], d['title'], d.get('line'))
        if key in seen:
            continue
        seen.add(key)
        out.append(d)
    return out


def run_custom(pid, code, input_text):
    """自定义输入：跑一遍，返回原始输出。"""
    try:
        r = remote.submit(code, input_text)
    except remote.RemoteError as e:
        return {'ok': False, 'offline': True, 'error': str(e)}
    if r['status_id'] == 6:
        return {'ok': False, 'messages': parse_gcc(r.get('compile_output', '')),
                'diagnoses': explain_gcc(parse_gcc(r.get('compile_output', '')))}
    bad = explain_run(r['status_id'], r['status'], r.get('stderr', ''), r.get('message', '')) \
        if r['status_id'] != 3 else None
    return {'ok': True, 'status': 'OK' if r['status_id'] == 3 else ('TLE' if r['status_id'] == 5 else 'RE'),
            'output': r.get('stdout', ''), 'ms': r.get('wall_ms'), 'rc': None,
            'reason': bad['title'] if bad else '', 'stderr': (r.get('stderr') or '')[:400]}
