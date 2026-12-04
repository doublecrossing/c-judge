# -*- coding: utf-8 -*-
"""judge/coach.py — 把一次判题结果升级成"改进方案"。

对外两个入口：
- judge(pid, code, mode)：带缓存的一次判题；
- improve(pid, code)：生成改写版代码（并重新判题验证）+ 分步引导。
"""
import difflib
import hashlib

import improve as improve_mod
import runner
from problems import PROBLEMS

_CACHE = {}
_MAX = 24


def _key(pid, code, mode):
    return (pid, hashlib.md5(code.encode('utf-8')).hexdigest(), mode)


def judge(pid, code, mode):
    key = _key(pid, code, mode)
    hit = _CACHE.get(key)
    if hit:
        return hit
    result = runner.judge_submission(pid, code, mode)
    _CACHE[key] = result
    if len(_CACHE) > _MAX:
        _CACHE.pop(next(iter(_CACHE)))
    return result


def diff_ops(old_code, new_code):
    """逐行 diff，给前端渲染 +/- 用。"""
    a = old_code.replace('\r\n', '\n').split('\n')
    b = new_code.replace('\r\n', '\n').split('\n')
    sm = difflib.SequenceMatcher(None, a, b)
    ops, old_no, new_no = [], 1, 1
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            for k in range(i1, i2):
                ops.append({'t': '=', 'old': old_no, 'new': new_no, 'text': a[k]})
                old_no += 1
                new_no += 1
        else:
            for k in range(i1, i2):
                ops.append({'t': '-', 'old': old_no, 'new': None, 'text': a[k]})
                old_no += 1
            for k in range(j1, j2):
                ops.append({'t': '+', 'old': None, 'new': new_no, 'text': b[k]})
                new_no += 1
    return ops


def improve(pid, code):
    problem = next((p for p in PROBLEMS if p['id'] == pid), None)
    if problem is None:
        return {'error': 'unknown problem: %s' % pid}

    base = judge(pid, code, 'all')
    summary = base.get('summary') or {}
    diagnose = base.get('diagnoses') or []

    messages = []
    comp = base.get('compile') or {}
    if comp.get('messages'):
        messages = comp['messages']
    else:
        for d in diagnose:
            if d.get('kind') == 'compile' and d.get('line'):
                messages.append({'line': d['line'], 'message': d.get('detail', '')})

    patched, applied = improve_mod.collect_patches(code, pid, messages)
    guidance = improve_mod.build_guidance(
        code, pid, summary.get('verdict'), base.get('cases') or [], diagnose, problem)

    out = {
        'base': summary,
        'guidance': guidance,
        'applied': [{'line': e['line'], 'title': e['title'], 'why': e['why'],
                     'old': e['old'], 'new': e['new'], 'kind': e['kind']}
                    for e in applied],
        'patched_code': patched,
        'changed': patched != code,
        'diff': diff_ops(code, patched) if patched != code else [],
        'after': None,
        'after_diagnoses': [],
        'after_compile_ok': None,
    }

    if patched != code:
        # 用样例验证即可：既省请求，也足够说明"改写是否让它能跑起来"
        after = runner.judge_submission(pid, patched, 'samples')
        out['after'] = after.get('summary')
        out['after_mode'] = 'samples'
        out['after_diagnoses'] = (after.get('diagnoses') or [])[:4]
        out['after_compile_ok'] = bool((after.get('compile') or {}).get('ok'))

    return out
