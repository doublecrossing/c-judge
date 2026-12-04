# -*- coding: utf-8 -*-
"""judge/diagnosis.py — 输出比对、静态代码检查、编译信息解读。

这里的目标不只是判对错，而是告诉用户"错在哪、为什么错、怎么改"。
"""
import re

FULLWIDTH = '，；：（）｛｝【】“”‘’、'


def normalize(s):
    return s.replace('\r\n', '\n').replace('\r', '\n')


def relaxed(s):
    """宽松形式：去掉每行行末空白，去掉末尾空行。"""
    lines = [ln.rstrip() for ln in normalize(s).split('\n')]
    while lines and lines[-1] == '':
        lines.pop()
    return '\n'.join(lines)


def compare(expected, actual):
    """返回 {status: AC|PE|WA, reason, detail:{}}"""
    exp = normalize(expected)
    act = normalize(actual)
    if exp == act:
        return {'status': 'AC', 'reason': '', 'detail': {}}

    # 文件末尾多/少一个换行，几乎所有 OJ 都接受
    if exp.rstrip('\n') == act.rstrip('\n'):
        return {'status': 'AC', 'reason': '', 'detail': {}}

    e_lines = exp.rstrip('\n').split('\n')
    a_lines = act.rstrip('\n').split('\n')

    if relaxed(exp) == relaxed(act):
        return {'status': 'PE', 'reason': '内容完全正确，但空白字符与标准答案不一致',
                'detail': _whitespace_detail(exp, act)}

    if act.strip() == '':
        return {'status': 'WA', 'reason': '程序没有任何输出',
                'detail': {'hint': '检查是否所有输出都被注释掉了、是否用了 printf 之外的函数、是否提前 return'}}

    if re.search(r'(请|输入|提示|按任意键|欢迎)', act) and not re.search(r'(请|输入|提示)', exp):
        return {'status': 'WA', 'reason': '输出了提示语，评测系统按字符逐字比对，提示语会导致答案错误',
                'detail': {'hint': '删掉 printf("请输入…") 这类语句，只输出题目要求的内容'}}

    if len(e_lines) != len(a_lines):
        return {'status': 'WA',
                'reason': '输出行数不符：期望 %d 行，实际 %d 行' % (len(e_lines), len(a_lines)),
                'detail': {'expected_lines': len(e_lines), 'actual_lines': len(a_lines),
                           'hint': '常见原因：循环边界多/少一次、末尾多了换行、或者把调试输出一起打出来了'}}

    for i, (e, a) in enumerate(zip(e_lines, a_lines), 1):
        if e == a:
            continue
        col = next((k for k in range(min(len(e), len(a))) if e[k] != a[k]),
                   min(len(e), len(a)))
        d = {'line': i, 'col': col + 1, 'expected': e, 'actual': a,
             'expected_piece': e[max(0, col - 12):col + 24],
             'actual_piece': a[max(0, col - 12):col + 24]}
        if e.strip() == a.strip():
            d['hint'] = '这一行内容相同，只是前后的空格不一样'
        elif e.lower() == a.lower():
            d['hint'] = '只有大小写不同'
        elif _num_equal(e, a):
            d['hint'] = '数值正确，但格式不同（小数位数、前导零或整数/浮点的写法不一致）'
        elif e.strip().startswith(a.strip()) or a.strip().startswith(e.strip()):
            d['hint'] = '这一行少输出了或多输出了内容'
        else:
            d['hint'] = '从第 %d 个字符开始不一致' % (col + 1)
        return {'status': 'WA',
                'reason': '第 %d 行第 %d 列开始不一致' % (i, col + 1),
                'detail': d}

    return {'status': 'WA', 'reason': '输出与标准答案不一致', 'detail': {}}


def _num_equal(e, a):
    toks_e = re.findall(r'-?\d+(?:\.\d+)?', e)
    toks_a = re.findall(r'-?\d+(?:\.\d+)?', a)
    if not toks_e or len(toks_e) != len(toks_a):
        return False
    for x, y in zip(toks_e, toks_a):
        try:
            if abs(float(x) - float(y)) > 1e-6:
                return False
        except ValueError:
            return False
    return True


def _whitespace_detail(exp, act):
    e_lines, a_lines = exp.split('\n'), act.split('\n')
    trailing = [i + 1 for i, (e, a) in enumerate(zip(e_lines, a_lines)) if e.rstrip() == a.rstrip() and e != a]
    d = {}
    if trailing:
        d['trailing_space_lines'] = trailing[:8]
    if exp.rstrip('\n') == act and exp != act:
        d['missing_final_newline'] = True
    if exp.rstrip() == act.rstrip() and exp.endswith('\n') and not act.endswith('\n'):
        d['missing_final_newline'] = True
    return d


# ---------------------------------------------------------------- 编译信息解读
COMPILE_HINTS = {
    'C2065': ('标识符未声明', '变量/函数没有声明就使用了：检查拼写、是否忘了写类型（如 int）、是否忘了 #include 对应头文件。'),
    'C3861': ('找不到标识符', '多半是调用了标准库函数却没包含头文件：strcmp/strlen/strcpy 需要 <string.h>，sqrt/pow 需要 <math.h>。'),
    'C2143': ('语法错误：缺少符号', '通常是上一行（或本行前面）漏了分号 ; 或括号不配对。看提示行号的上一行。'),
    'C2059': ('语法错误', '括号、花括号或分号不配对；也可能把中文全角符号当成了英文符号。'),
    'C2001': ('常量中有换行符', '字符串常量缺少右引号，或字符串里直接敲了回车。'),
    'C2109': ('下标要求数组或指针', '把普通变量当数组用了（例如 int n; n[0]）。'),
    'C2082': ('形参重复定义', '函数参数名重复，或参数与局部变量同名。'),
    'C4700': ('使用了未初始化的变量', '局部变量没有赋初值就参与运算：累加器要写 sum = 0，计数器要写 cnt = 0。'),
    'C4477': ('printf/scanf 的格式与参数类型不匹配', '例如 %d 配了 double，%f 配了 int，%s 配了 int。'),
    'C4244': ('隐式类型转换丢精度', '把 double 赋给 int 会截断小数；需要整数结果时确认这是不是本意。'),
    'C4013': ('函数隐式声明', '调用了没有声明的函数，通常是少 include 头文件。'),
    'C1083': ('找不到头文件', '头文件名拼错，或用了本机没有的库。'),
    'C2133': ('数组大小未知', '数组长度必须是编译期常量；需要变长数组时用 malloc 或开足够大的定长数组。'),
    'C2118': ('下标为负', '数组下标算出了负数，检查循环初值。'),
    'C4996': ('使用了不安全的函数', '如 scanf/strcpy，本评测已关闭该警告，但建议了解 scanf_s。'),
    'C1001': ('编译器内部错误', '多半是语法过于混乱，从第一个报错处开始改。'),
    'LNK2019': ('链接错误：找不到函数实现', '函数只写了声明没有写函数体，或函数名/参数与声明不一致。'),
    'LNK2005': ('重复定义', '同名函数/全局变量定义了两次（例如把函数写在了头文件里）。'),
    'LNK1120': ('存在未解析的外部符号', '看上面的 LNK2019 提示，通常是函数没实现。'),
}


def explain_compile(messages):
    out = []
    for m in messages:
        code = (m.get('code') or '').upper()
        title, detail = COMPILE_HINTS.get(code, ('编译问题', '根据提示信息修改对应行。'))
        if m['severity'] == 'warning':
            title = '警告：' + title
        out.append({
            'kind': 'compile',
            'severity': 'error' if m['severity'] in ('error', 'fatal error') else 'warning',
            'line': m.get('line'),
            'title': '%s %s' % (code, title) if code else title,
            'detail': m.get('message', '') + '\n' + detail,
            'code': code,
        })
    return out


# ---------------------------------------------------------------- 静态检查
def static_checks(code, problem=None):
    lines = code.split('\n')
    issues = []

    def add(idx, sev, title, detail, fix=''):
        issues.append({'kind': 'static', 'severity': sev, 'line': idx + 1,
                       'title': title, 'detail': detail, 'fix': fix})

    joined = '\n'.join(lines)
    has = lambda pat: re.search(pat, joined) is not None  # noqa: E731

    for i, ln in enumerate(lines):
        stripped = ln.strip()
        if stripped.startswith('//') or stripped.startswith('/*'):
            continue
        # 全角标点
        if any(ch in ln for ch in FULLWIDTH) and not re.search(r'"[^"]*[，。；：、][^"]*"', ln):
            add(i, 'error', '出现了中文全角标点',
                '这一行有全角字符（，；：（）：），C 编译器只认英文半角符号。',
                '把 ，；：（）： 换成 , ; : ( ) :')
        if re.search(r'\bgets\s*\(', ln):
            add(i, 'error', '使用了 gets()',
                'gets 在 C11 中已被删除，而且无法限制长度、必然存在缓冲区溢出风险。',
                '改用 fgets(buf, sizeof buf, stdin)，再去掉行尾换行。')
        m = re.search(r'scanf\s*\(\s*"([^"]*)"\s*,\s*([A-Za-z_]\w*)\s*[,)]', ln)
        if m and '%' in m.group(1):
            arg = m.group(2)
            if not re.search(re.escape(arg) + r'\s*\[', ln):
                add(i, 'error', 'scanf 可能漏了取地址符 &',
                    'scanf 要把值写回变量，普通变量必须传地址：scanf("%d", &n)。',
                    '在变量名前加 &；字符串数组名本身是地址，不用加。')
        if re.search(r'scanf\s*\(\s*"[^"]*%s', ln):
            add(i, 'warning', 'scanf("%s") 读不了空格且可能越界',
                '遇到空格/换行就停止，且没有长度限制会写爆缓冲区。',
                '改成 scanf("%19s", buf) 或 fgets；本题姓名/学号不含空格时 %19s 足够。')
        if re.search(r'printf\s*\([^;]*"[^"]*(请|输入|提示|按任意键|欢迎)', ln):
            add(i, 'error', 'printf 里带有提示语',
                '评测系统按字符逐字比对输出，任何提示语都会让答案错误。',
                '删掉这条提示，只保留题目要求输出的内容。')
        if re.search(r'\b(system|_getch|getch)\s*\(', ln):
            add(i, 'warning', '调用了依赖终端/系统的函数',
                'system("pause")、getch() 在评测环境里无法交互，还可能被安全策略拦截。',
                '删掉这些调用，程序结束自然会退出。')
        if re.search(r'\bvoid\s+main\s*\(', ln):
            add(i, 'warning', 'main 的返回类型建议用 int',
                '标准要求 int main(void)；void main 属于非标准写法。',
                '改成 int main(void)，结尾 return 0;')
        if re.search(r'\bif\s*\([^=!<>]*[^=!<>]=[^=]', ln):
            add(i, 'warning', 'if 里把赋值 = 当成了比较 ==',
                'if (a = 1) 会把 1 赋给 a 再判断真假，结果为真，逻辑就错了。',
                '比较相等要用 ==。')

    if has(r'\b(strcmp|strlen|strcpy|strcat|strstr|strcspn|strchr|memset|memcpy)\s*\(') \
            and not has(r'#include\s*[<"]string\.h[>"]'):
        add(0, 'error', '可能缺少 #include <string.h>',
            '用到 strcmp/strlen/strcpy 等字符串函数时，必须包含 <string.h>，否则编译器报“找不到标识符”。',
            '在文件开头加 #include <string.h>')
    if has(r'\b(sqrt|pow|fabs|sin|cos|tan|fmod|ceil|floor)\s*\(') \
            and not has(r'#include\s*[<"]math\.h[>"]'):
        add(0, 'error', '可能缺少 #include <math.h>',
            '数学函数需要 <math.h>，否则会报“找不到标识符”。',
            '在文件开头加 #include <math.h>')
    if has(r'\b(qsort|malloc|calloc|realloc|free|abs|atoi|strtol)\s*\(') \
            and not has(r'#include\s*[<"]stdlib\.h[>"]'):
        add(0, 'warning', '可能缺少 #include <stdlib.h>',
            'qsort、malloc/free 等函数声明在 <stdlib.h> 中。',
            '在文件开头加 #include <stdlib.h>')
    if not has(r'\breturn\s+0\s*;'):
        add(0, 'tip', 'main 结尾没有 return 0;',
            '虽然 C99 起 main 不写 return 也会返回 0，但显式写出更规范。')

    # 题面相关检查
    if problem:
        for key, val in (problem.get('checks') or {}).items():
            if key == 'buffer_min':
                inputs = set(re.findall(r'(?:fgets|scanf)\s*\([^;]*?\b([A-Za-z_]\w*)\b', joined))
                for i, ln in enumerate(lines):
                    for m in re.finditer(r'([A-Za-z_]\w*)\s*\[\s*(\d+)\s*\]', ln):
                        if m.group(1) in inputs:
                            continue
                        if int(m.group(2)) < val:
                            add(i, 'warning', '字符数组 %s 可能开小了' % m.group(1),
                                '这个数组只有 %s 字节，小于建议的 %d；压缩后的结果最长约为原串的 2 倍。'
                                % (m.group(2), val),
                                '至少开到 512，例如 char out[512]。')
            if key == 'int_division':
                for i, ln in enumerate(lines):
                    if re.search(r'\btotal\s*/\s*3\b(?!\.)', ln):
                        add(i, 'warning', '整数除法会截断小数',
                            'total / 3 当 total 是 int 时结果也是 int，85.67 会变成 85。',
                            '改成 total / 3.0 或 (double)total / 3。')
            if key == 'strict_saddle' and not re.search(r'(<=|>=)', joined):
                add(0, 'tip', '鞍点题容易漏判“唯一性”',
                    '本题要求严格最大/严格最小：同一行有并列最大值、同一列有并列最小值时都不算鞍点。',
                    '判断时除了比较大小，还要检查有没有相等元素。')
    return issues


# ---------------------------------------------------------------- gcc 报错解读
GCC_LINE = re.compile(r'^(?:main\.c:)?(?P<line>\d+):(?P<col>\d+):\s*'
                      r'(?P<sev>error|warning|note):\s*(?P<msg>.*)$')

HEADER_OF = {
    'strlen': '<string.h>', 'strcmp': '<string.h>', 'strcpy': '<string.h>',
    'strcat': '<string.h>', 'strstr': '<string.h>', 'strchr': '<string.h>',
    'strcspn': '<string.h>', 'memset': '<string.h>', 'memcpy': '<string.h>',
    'sprintf': '<stdio.h>', 'printf': '<stdio.h>', 'scanf': '<stdio.h>',
    'sqrt': '<math.h>', 'pow': '<math.h>', 'fabs': '<math.h>', 'sin': '<math.h>',
    'malloc': '<stdlib.h>', 'calloc': '<stdlib.h>', 'free': '<stdlib.h>',
    'qsort': '<stdlib.h>', 'abs': '<stdlib.h>', 'atoi': '<stdlib.h>',
}

GCC_RULES = [
    (r'expected .*(before|at end of input)', '语法不完整：少分号或括号不配对',
     '编译器在这一行之前就没看懂语句。八成是上一条语句漏了分号 ;，或某处括号没闭合。'),
    (r'stray', '出现了非法字符（多半是中文全角符号）',
     '中文的 ，；：（）：、 不能出现在代码里，换成英文半角 , ; : ( ) 即可。'),
    (r'implicit declaration of function [‘\'"](\w+)', '函数没声明：缺少对应头文件',
     '这是 C 语言最常见的坑：用了库函数却没 #include。'),
    (r'undeclared|unknown type name|was not declared', '变量或类型未声明',
     '检查拼写（大小写敏感），确认变量在使用前已经定义。'),
    (r'too few arguments to function', '函数调用参数太少', '对照函数原型补上缺少的参数。'),
    (r'too many arguments to function', '函数调用参数太多', '多传了参数，检查是否把多余的值写进了括号。'),
    (r'conflicting types for', '函数定义与声明不一致', '参数类型/个数或返回值类型与前面的声明不同。'),
    (r'lvalue required', '赋值号左边不是变量', '等号左边必须是变量，不能是表达式或常量。'),
    (r'control reaches end of non-void function', '函数缺少 return',
     '返回类型不是 void 的函数，每条执行路径都要有 return。'),
    (r'undefined reference', '函数只有声明没有实现', '检查函数名拼写，或把函数体补上。'),
    (r'unused variable', '变量定义了却没使用', '不影响运行，但通常说明思路和代码不一致。'),
    (r'format .*expects argument of type', 'printf/scanf 的格式与参数类型不匹配',
     '%d 要 int、%f 要 double/float、%s 要 char*、%c 要 char，对不上会输出乱码。'),
    (r'variable-sized object may not be initialized', '变长数组不能初始化',
     '用运行时变量当数组长度时不能写 = {0}，改用定长数组或 memset。'),
    (r'assignment to expression with array type', '数组不能整体赋值',
     '用 strcpy 或逐元素赋值。'),
    (r'invalid operands to binary', '运算符两边类型不匹配', '例如对字符串用了 +，对指针用了 *。'),
    (r'expected declaration or statement', '语句写在了函数外面', '检查花括号是否提前闭合。'),
]


def parse_gcc(compile_output):
    msgs = []
    for line in (compile_output or '').split('\n'):
        m = GCC_LINE.match(line.strip())
        if m:
            msgs.append({'line': int(m.group('line')), 'col': int(m.group('col')),
                         'severity': m.group('sev'), 'message': m.group('msg').strip()})
    return msgs


def explain_gcc(msgs):
    out = []
    for m in msgs:
        if m['severity'] == 'note':
            continue
        msg = m['message']
        title, detail = '编译错误', '按提示修改这一行。'
        for pat, t, d in GCC_RULES:
            hit = re.search(pat, msg)
            if not hit:
                continue
            title, detail = t, d
            if 'implicit declaration' in pat:
                fn = hit.group(1)
                hdr = HEADER_OF.get(fn)
                detail = ('函数 %s 没有声明。%s' % (fn, ('在文件开头加 #include %s。' % hdr)
                                                   if hdr else '先 #include 声明它的头文件。'))
            break
        out.append({
            'kind': 'compile',
            'severity': 'error' if m['severity'] == 'error' else 'warning',
            'line': m['line'],
            'title': title,
            'detail': '%s\n编译器原话：%s' % (detail, msg),
            'fix': '',
        })
    return out


RUN_STATUS = {
    5: ('TLE', '运行超时', '代码在 2 秒内没有结束。常见原因：循环变量忘了自增、while 条件永远成立、算法复杂度过高。'),
    7: ('RE', '段错误（SIGSEGV）', '访问了不该访问的内存：数组越界、野指针、使用了未初始化的指针。'),
    8: ('RE', '浮点异常（SIGFPE）', '通常是对整数做了除以 0。'),
    9: ('RE', '程序中止（SIGABRT）', '可能是 assert 失败，或数组越界被运行库发现。'),
    10: ('RE', '输出超出限制（SIGXFSZ）', '程序打印了过多内容，多半是死循环里在 printf。'),
    11: ('RE', '运行时错误（NZEC）', '程序被异常终止，最常见的是数组越界写坏了栈。'),
    12: ('RE', '运行时错误', '程序异常退出。'),
    13: ('RE', '评测服务内部错误', '请稍后重试。'),
    14: ('RE', '可执行文件格式错误', '通常是编译环境异常，重试即可。'),
}


def explain_run(status_id, status, stderr='', message=''):
    info = RUN_STATUS.get(status_id)
    if not info:
        return None
    code, title, detail = info
    extra = []
    low = ((stderr or '') + ' ' + (message or '')).lower()
    if 'floating point' in low:
        detail = '整数除以 0（浮点除零只会得到 inf，不会崩溃）。检查除数是不是 0。'
    elif 'bus error' in low:
        detail = '访问了未对齐或非法的地址，通常是数组下标越界。'
    elif 'segmentation' in low:
        detail = '访问了非法内存：数组越界、野指针、递归过深都可能。'
    if message and 'exited with error status' in message.lower():
        extra.append('退出码：%s' % message.strip())
    return {'kind': 'runtime', 'severity': 'error', 'line': None, 'title': title,
            'detail': detail + (('\n' + '；'.join(extra)) if extra else ''), 'fix': ''}
