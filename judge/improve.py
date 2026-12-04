# -*- coding: utf-8 -*-
"""judge/improve.py — 对提交的代码做"可验证的自动改进" + 分步引导。

两类输出：
1. patches：按规则改写用户自己的代码（保留原有结构），改完会重新判题验证；
2. guidance：不直接给答案，用"定位 → 追问 → 递进提示"的方式引导用户自己发现。

原则：所有改写都作用在用户代码的副本上，逐条可解释、可撤销。
"""
import re

# ---------------------------------------------------------------- 工具
def _lines(code):
    return code.replace('\r\n', '\n').split('\n')


def _has(text, pat):
    return re.search(pat, text) is not None


def _indent(line):
    return line[:len(line) - len(line.lstrip())]


def _last_include_idx(lines):
    idx = -1
    for i, ln in enumerate(lines):
        if re.match(r'^\s*#\s*include\b', ln):
            idx = i
    return idx


def _find_decl_size(lines, name):
    """找 char name[N] / int name[N] 的 N。"""
    for ln in lines:
        m = re.search(r'\b(?:char|int|double|float|long|short)\s+' + re.escape(name) + r'\s*\[\s*(\d+)\s*\]', ln)
        if m:
            return int(m.group(1))
    return None


# ---------------------------------------------------------------- 改写规则
def _rule_include(lines, ctx):
    edits = []
    need = []
    joined = '\n'.join(lines)
    for funcs, header in (
        (r'\b(strcmp|strlen|strcpy|strcat|strstr|strchr|strcspn|memset|memcpy|strncpy|sprintf)\s*\(',
         '#include <string.h>'),
        (r'\b(sqrt|pow|fabs|sin|cos|tan|fmod|ceil|floor)\s*\(', '#include <math.h>'),
        (r'\b(qsort|malloc|calloc|realloc|free|abs|atoi|atol|strtol)\s*\(', '#include <stdlib.h>'),
    ):
        if _has(joined, funcs) and header not in joined:
            need.append(header)
    if not need:
        return edits
    at = _last_include_idx(lines)
    if at < 0:
        return edits
    edits.append({
        'line': at + 1, 'kind': 'insert', 'old': lines[at],
        'new': lines[at] + '\n' + '\n'.join(need),
        'title': '补上 ' + '、'.join(need),
        'why': '用到了这些头文件里的函数却没 include，编译器会报"找不到标识符"。',
    })
    return edits


def _rule_scanf_amp(lines, ctx):
    edits = []
    for i, ln in enumerate(lines):
        if ln.strip().startswith('//'):
            continue
        m = re.search(r'scanf\s*\(\s*"([^"]*)"\s*,\s*([A-Za-z_]\w*)\s*\)', ln)
        if not m:
            continue
        ident = m.group(2)
        if '[' in ln[m.end(2):m.end(2) + 2] or _find_decl_size(lines, ident):
            continue  # 数组名本身是地址
        if '&' + ident in ln:
            continue
        new = ln[:m.start(2)] + '&' + ident + ln[m.end(2):]
        edits.append({'line': i + 1, 'old': ln, 'new': new, 'kind': 'replace',
                      'title': 'scanf 的 %s 前漏了 &' % ident,
                      'why': 'scanf 需要地址才能把输入写回变量，普通变量必须加 &。'})
    return edits


def _rule_scanf_width(lines, ctx):
    edits = []
    for i, ln in enumerate(lines):
        m = re.search(r'scanf\s*\(\s*"([^"]*%s[^"]*)"', ln)
        if not m or re.search(r'%\d+s', m.group(1)):
            continue
        arg = re.search(r'"\s*,\s*([A-Za-z_]\w*)', ln)
        if not arg:
            continue
        size = _find_decl_size(lines, arg.group(1))
        if not size:
            continue
        fmt = m.group(1).replace('%s', '%%%ds' % (size - 1))
        new = ln[:m.start(1)] + fmt + ln[m.end(1):]
        edits.append({'line': i + 1, 'old': ln, 'new': new, 'kind': 'replace',
                      'title': 'scanf("%s") 加上宽度限制',
                      'why': '不加宽度会写爆缓冲区，输入超过 %d 个字符就会出问题。' % (size - 1)})
    return edits


def _rule_gets(lines, ctx):
    edits = []
    for i, ln in enumerate(lines):
        m = re.search(r'\bgets\s*\(\s*([A-Za-z_]\w*)\s*\)', ln)
        if not m:
            continue
        buf = m.group(1)
        new = ln[:m.start()] + 'fgets(%s, sizeof %s, stdin)' % (buf, buf) + ln[m.end():]
        edits.append({'line': i + 1, 'old': ln, 'new': new, 'kind': 'replace',
                      'title': 'gets 改成 fgets',
                      'why': 'gets 无法限制长度，C11 已删除；fgets 更安全（注意它会保留行尾换行）。'})
    return edits


def _rule_prompt(lines, ctx):
    edits = []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not s.startswith('printf'):
            continue
        if not re.search(r'请|输入|提示|按任意键|回车', s):
            continue
        if not s.endswith(';'):
            continue
        edits.append({'line': i + 1, 'old': ln, 'new': '// ' + ln, 'kind': 'replace',
                      'title': '注释掉提示语',
                      'why': '评测逐字符比对输出，提示语会让答案对不上。'})
    return edits


def _rule_fullwidth(lines, ctx):
    table = {'，': ',', '；': ';', '：': ':', '（': '(', '）': ')', '｛': '{', '｝': '}',
             '“': '"', '”': '"', '‘': "'", '’': "'", '、': ','}
    edits = []
    for i, ln in enumerate(lines):
        if ln.strip().startswith('//'):
            continue
        bad = [ch for ch in ln if ch in table]
        if not bad:
            continue
        new = ''.join(table.get(ch, ch) for ch in ln)
        edits.append({'line': i + 1, 'old': ln, 'new': new, 'kind': 'replace',
                      'title': '把中文全角符号换成半角',
                      'why': '编译器会把全角符号当成非法字符（stray）。'})
    return edits


def _rule_void_main(lines, ctx):
    edits = []
    for i, ln in enumerate(lines):
        if re.search(r'\bvoid\s+main\s*\(', ln):
            new = re.sub(r'\bvoid(\s+)main', r'int\1main', ln)
            edits.append({'line': i + 1, 'old': ln, 'new': new, 'kind': 'replace',
                          'title': 'void main 改成 int main',
                          'why': '标准要求 int main(void)，返回 0 表示正常结束。'})
    return edits


def _rule_return0(lines, ctx):
    joined = '\n'.join(lines)
    if not re.search(r'\bint\s+main\s*\(', joined) or 'return 0' in joined:
        return []
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].strip() == '}':
            indent = _indent(lines[i])
            edits = [{'line': i + 1, 'kind': 'insert', 'old': lines[i],
                      'new': indent + '    return 0;\n' + lines[i],
                      'title': '补上 return 0;',
                      'why': 'main 的返回值表示程序是否正常结束，写上更规范。'}]
            return edits
    return []


def _rule_int_division(lines, ctx):
    if ctx.get('problem') != 'scores':
        return []
    edits = []
    for i, ln in enumerate(lines):
        if not re.search(r'\btotal\s*/\s*3\b(?!\.)', ln):
            continue
        new = re.sub(r'\btotal\s*/\s*3\b(?!\.)', 'total / 3.0', ln)
        edits.append({'line': i + 1, 'old': ln, 'new': new, 'kind': 'replace',
                      'title': '平均分改成浮点除法',
                      'why': 'total 是 int 时 total / 3 会截断小数，76.67 变成 76.00。'})
    return edits


def _rule_buffer(lines, ctx):
    if ctx.get('problem') != 'rle':
        return []
    joined = '\n'.join(lines)
    # 被 fgets/scanf 当作输入缓冲区的数组不要动，只放大输出缓冲区
    inputs = set(re.findall(r'(?:fgets|scanf)\s*\([^;]*?\b([A-Za-z_]\w*)\b', joined))
    edits = []
    for i, ln in enumerate(lines):
        if 'char' not in ln:
            continue
        # 一行可能声明多个数组：char s[201], out[100];
        for m in re.finditer(r'([A-Za-z_]\w*)\s*\[\s*(\d+)\s*\]', ln):
            name, size = m.group(1), int(m.group(2))
            if name in inputs or size >= 401:
                continue
            new = ln[:m.start(2)] + '512' + ln[m.end(2):]
            edits.append({'line': i + 1, 'old': ln, 'new': new, 'kind': 'replace',
                          'title': '把 %s 开到 512' % name,
                          'why': '压缩结果最长约为原串的 2 倍，200 字符的输入需要 400+ 字节。'})
            break  # 一行只改一次，避免行号/替换错位
    return edits


def _rule_semicolon(lines, ctx):
    """根据 gcc 的 expected ';' 报错，在上一行末尾补分号。"""
    edits = []
    for msg in ctx.get('compile_messages') or []:
        if 'expected' not in msg.get('message', '') or ';' not in msg.get('message', ''):
            continue
        ln_no = msg.get('line')
        if not ln_no or ln_no < 2 or ln_no > len(lines):
            continue
        prev = ln_no - 2
        while prev >= 0 and not lines[prev].strip():
            prev -= 1
        if prev < 0:
            continue
        s = lines[prev].rstrip()
        if s.endswith((';', '{', '}', ')', ',', 'else')):
            continue
        edits.append({'line': prev + 1, 'old': lines[prev], 'new': lines[prev].rstrip() + ';',
                      'kind': 'replace',
                      'title': '在第 %d 行末尾补分号' % (prev + 1),
                      'why': '编译器在第 %d 行才发现缺分号，问题通常出在上一行。' % ln_no})
    return edits


RULES = [
    _rule_include,
    _rule_fullwidth,
    _rule_semicolon,
    _rule_scanf_amp,
    _rule_scanf_width,
    _rule_gets,
    _rule_prompt,
    _rule_void_main,
    _rule_int_division,
    _rule_buffer,
    _rule_return0,
]


def _apply_edits(code, edits):
    """edits 按行号从大到小应用，避免行号漂移。"""
    lines = _lines(code)
    for e in sorted(edits, key=lambda x: (-x['line'], x['kind'])):
        idx = e['line'] - 1
        if idx < 0 or idx >= len(lines):
            continue
        if e['kind'] == 'insert':
            lines[idx] = e['new']
        elif lines[idx] == e['old']:
            lines[idx] = e['new']
    return '\n'.join(lines)


def collect_patches(code, problem, compile_messages=None):
    """跑所有规则，返回 (patched_code, applied patches)。同一行只改一次。"""
    ctx = {'problem': problem, 'compile_messages': compile_messages or []}
    lines = _lines(code)
    applied, seen = [], set()
    for rule in RULES:
        for e in rule(lines, ctx):
            if e['line'] in seen:
                continue
            if e['kind'] == 'replace' and e['old'] != lines[e['line'] - 1]:
                continue
            seen.add(e['line'])
            applied.append(e)
    if not applied:
        return code, []
    patched = _apply_edits(code, applied)
    return patched, applied


# ---------------------------------------------------------------- 引导
def build_guidance(code, problem, verdict, cases, diagnoses, problem_meta=None):
    """生成"定位 → 追问 → 提示"的分步引导。"""
    steps = []
    lines = _lines(code)

    def add(title, line, why, ask, hints, snippet=None):
        steps.append({'title': title, 'line': line, 'why': why, 'ask': ask,
                      'hints': [h for h in hints if h], 'snippet': snippet})

    # 1) 编译错误优先
    for d in diagnoses:
        if d['severity'] == 'error' and d.get('kind') == 'compile':
            title = d['title']
            if '分号' in title or '语法' in title:
                ask = '编译器说这一行有问题，但它常常是"上一行没写完"。上一行的结尾是 ; 还是 { ？'
                hints = ['看第 %s 行和第 %s 行，把语句、括号一一对齐。' % (
                    max(1, (d.get('line') or 1) - 1), d.get('line') or 1),
                    '实在看不出来，就把这一段先注释掉，逐个恢复，看是哪一句开始报错。']
            elif '未声明' in title or '标识符' in title:
                ask = '这个名字在哪里声明的？大小写、拼写一致吗？它需要的头文件 include 了吗？'
                hints = ['C 语言区分大小写：Count 和 count 是两个变量。',
                         '用到 strlen/strcmp 要 #include <string.h>，sqrt/pow 要 <math.h>。']
            elif '非法字符' in title or '全角' in title:
                ask = '这一行里的逗号、分号、括号是中文输入法打的吗？'
                hints = ['中文 ，；：（）： 编译器会报 stray，换成英文半角。']
            elif '头文件' in title:
                ask = '这个函数属于哪个头文件？文件开头有对应的 #include 吗？'
                hints = ['字符串函数在 <string.h>，数学函数在 <math.h>，qsort/malloc 在 <stdlib.h>。']
            else:
                ask = '先把这一处改到能编译，再说逻辑；编译器报的位置往往不是真正的位置。'
                hints = ['改完只跑「运行样例」，就能快速确认是否编译通过。']
            add(title, d.get('line'), d.get('detail', '').split('\n')[0], ask, hints)
            if len(steps) >= 2:
                break

    # 2) 静态检查里的错误/警告
    for d in diagnoses:
        if d.get('kind') != 'static' or d['severity'] not in ('error', 'warning'):
            continue
        title = d['title']
        if '取地址' in title:
            ask = 'scanf 的第二个参数要的是"地址"：这个变量是普通变量还是数组？'
        elif '提示语' in title:
            ask = '这条输出是给谁看的？评测系统会把它当作答案的一部分吗？'
        elif '头文件' in title:
            ask = '这个函数声明在哪个头文件里？文件开头 include 了吗？'
        elif '数组' in title or '缓冲' in title:
            ask = '输入最大规模是多少？按最坏情况算，这个数组装得下吗？'
        elif '全角' in title:
            ask = '这个符号是中文输入法打出来的吗？'
        elif '除法' in title:
            ask = '两个 int 相除，结果还会保留小数吗？'
        elif 'gets' in title:
            ask = 'gets 怎么知道字符串有多长？超过数组容量会怎样？'
        else:
            ask = '这一行你能解释每个符号的作用吗？'
        add(title, d.get('line'), d.get('detail', ''), ask, [d.get('fix', '')])

    # 3) 运行时问题
    for d in diagnoses:
        if d.get('kind') == 'runtime':
            add(d['title'], None, d.get('detail', ''),
                '如果是数组越界：最大的下标是多少？循环条件用 < 还是 <=？'
                '如果是死循环：循环变量在哪里变化？',
                ['把规模缩到最小（n=2、长度为 1 的串），在纸上走一遍循环。'])

    # 4) 输出不一致
    for c in cases:
        if c['status'] not in ('WA', 'PE'):
            continue
        d = c.get('detail') or {}
        ask = '这一行应该输出什么？你的程序是怎么算出来的？'
        hints = []
        if d.get('hint'):
            hints.append(d['hint'])
        if d.get('expected') is not None:
            hints.append('期望：%s\n你的输出：%s' % (d.get('expected', '')[:80], d.get('actual', '')[:80]))
        if d.get('line'):
            ask = '第 %d 行开始就不同了，先把这一行的计算过程写出来。' % d['line']
        add('测试点「%s」答案不对' % c['name'], None,
            c.get('reason', ''), ask, hints)
        if d.get('line'):
            # 找到最可能的 printf 行
            cand = [i + 1 for i, ln in enumerate(lines) if 'printf' in ln]
            if cand:
                steps[-1]['line'] = cand[min(len(cand) - 1, max(0, (d['line'] or 1) - 1))]
        break

    # 5) 题目专属追问（来自 problems.py 的 hints），已覆盖的不重复
    meta = problem_meta or {}
    blob = ' '.join((st['title'] + ' ' + (st.get('why') or '')) for st in steps)
    for h in (meta.get('hints') or [])[:3]:
        if any(k in blob for k in h.get('skip_if', [])):
            continue
        add(h['title'], h.get('line_hint'), h.get('why', ''), h.get('ask', ''), h.get('hints', []))

    if verdict == 'AC' and steps:
        steps = []
    return steps[:6]
