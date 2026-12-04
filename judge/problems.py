# -*- coding: utf-8 -*-
"""judge/problems.py — 题库：题面 + 测试数据（标准答案由参考实现现算，避免手写出错）。"""

# ---------------------------------------------------------------- 参考实现
def ref_saddle(text):
    rows = [ln.split() for ln in text.strip().split('\n') if ln.strip()]
    n = int(rows[0][0])
    a = [[int(x) for x in rows[i + 1]] for i in range(n)]
    for i in range(n):
        j = max(range(n), key=lambda k: a[i][k])
        if a[i].count(a[i][j]) != 1:
            continue
        col = [a[k][j] for k in range(n)]
        if col.count(a[i][j]) != 1 or a[i][j] != min(col):
            continue
        return '%d %d %d' % (i + 1, j + 1, a[i][j])
    return 'No saddle point'


def ref_rle(s):
    s = s.rstrip('\n')
    out, i = [], 0
    while i < len(s):
        k = 1
        while i + k < len(s) and s[i + k] == s[i]:
            k += 1
        out.append(s[i] + (str(k) if k > 1 else ''))
        i += k
    return ''.join(out)


def ref_scores(text):
    lines = [ln.strip() for ln in text.strip().split('\n') if ln.strip()]
    n = int(lines[0])
    stu = []
    for ln in lines[1:n + 1]:
        p = ln.split()
        name, sid = p[0], p[1]
        sc = [int(x) for x in p[2:5]]
        stu.append([name, sid, sum(sc), all(x >= 60 for x in sc)])
    stu.sort(key=lambda t: (-t[2], t[1]))
    out = ['%s %s %d %.2f' % (nm, sid, tot, tot / 3.0) for nm, sid, tot, _ in stu]
    out.append('平均总分: %.2f' % (sum(t[2] for t in stu) / len(stu)))
    out.append('及格人数: %d' % sum(1 for t in stu if t[3]))
    return '\n'.join(out)


# ---------------------------------------------------------------- 测试数据
def _mat(n, rows):
    return str(n) + '\n' + '\n'.join(' '.join(map(str, r)) for r in rows)


TESTS = {
    'saddle': [
        ('样例 1', _mat(3, [[1, 2, 3], [4, 5, 6], [7, 8, 9]]), False),
        ('样例 2', _mat(2, [[1, 2], [2, 1]]), False),
        ('鞍点在左上角', _mat(3, [[5, 1, 1], [9, 9, 9], [9, 9, 9]]), True),
        ('全部元素相同', _mat(4, [[7] * 4 for _ in range(4)]), True),
        ('全负数', _mat(3, [[-1, -9, -9], [-9, -9, -9], [-9, -9, -9]]), True),
        ('6×6 有鞍点', _mat(6, [[40, 1, 2, 3, 4, 5]] + [[50 + i, 20, 21, 22, 23, 24]
                                                    for i in range(5)]), True),
        ('5×5 无鞍点', _mat(5, [[90, 5, 8, 2, 1], [7, 88, 3, 4, 6], [9, 2, 87, 1, 5],
                                [3, 4, 5, 86, 2], [1, 2, 3, 4, 85]]), True),
    ],
    'rle': [
        ('样例 1', 'aaabbbcccd', False),
        ('单个字符', 'z', False),
        ('200 个 a', 'a' * 200, True),
        ('交替出现（不变化）', 'ab' * 40, True),
        ('混合 + 两位数次数', 'a' * 12 + 'b' + 'c' * 3, True),
        ('200 字符混合', ('xyzz' * 50), True),
    ],
    'scores': [
        ('样例 1', '5\nalice PB01 90 85 80\nbob PB02 60 60 60\ncarol PB03 100 100 100\n'
                   'dave PB04 50 90 90\neve PB05 70 70 70', False),
        ('总分并列按学号', '2\namy PB10 70 70 70\nben PB02 70 70 70', True),
        ('只有 1 人', '1\nsolo PB99 0 0 0', True),
        ('全部不及格', '3\na PB01 59 90 90\nb PB02 90 59 90\nc PB03 90 90 59', True),
        ('19 字符长名字', '2\n' + 'a' * 19 + ' PB00000000000000001 80 80 80\n'
                          + 'b' * 19 + ' PB00000000000000002 80 80 80', True),
        ('100 人压力测试', '100\n' + '\n'.join(
            'stu%02d PB%03d %d %d %d' % (i, 100 - i, (i * 7) % 101, (i * 13) % 101, (i * 29) % 101)
            for i in range(100)), True),
    ],
}

REFS = {'saddle': ref_saddle, 'rle': ref_rle, 'scores': ref_scores}


def build_tests(pid):
    out = []
    for name, inp, hidden in TESTS[pid]:
        expected = REFS[pid](inp)
        out.append({'name': name, 'input': inp, 'expected': expected, 'hidden': hidden})
    return out


# ---------------------------------------------------------------- 题面
STATEMENT_SADDLE = """
<p>给定一个 <b>n×n</b> 的整数方阵。若某个元素同时满足：</p>
<ol>
<li>它是所在行中<b>唯一的严格最大值</b>（严格大于同行其他所有元素）；</li>
<li>它是所在列中<b>唯一的严格最小值</b>（严格小于同列其他所有元素）；</li>
</ol>
<p>则称它为方阵的一个<b>鞍点</b>。请判断方阵是否存在鞍点，存在则输出它的行号、列号和值，否则输出 <code>No saddle point</code>。</p>
<p>可以证明：按上述严格定义，一个方阵至多有一个鞍点，因此答案唯一。</p>
<h4>输入格式</h4>
<p>第一行一个整数 n（2 ≤ n ≤ 10）。接下来 n 行，每行 n 个整数，绝对值不超过 1000，用空格分隔。</p>
<h4>输出格式</h4>
<p>存在鞍点时输出一行三个整数：<b>行号 列号 值</b>（行列从 1 开始）；不存在时输出一行 <code>No saddle point</code>。</p>
<h4>样例</h4>
<pre class="io">输入：
3
1 2 3
4 5 6
7 8 9

输出：
1 3 3</pre>
<p class="muted">样例解释：第 1 行最大值是 3 且唯一；第 3 列是 3、6、9，3 是该列唯一最小值，所以 (1,3) 是鞍点。</p>
<h4>提示</h4>
<p>三步走：先找本行最大值 → 判断它在行内是否唯一 → 再沿该列判断是否唯一最小。注意行号列号都要 +1。</p>
"""

STATEMENT_RLE = """
<p><b>行程长度编码</b>（Run-Length Encoding）把字符串里每一段连续相同的字符，替换成"字符 + 该段长度"。</p>
<p>规则：设某一段由字符 <code>c</code> 连续出现 k 次构成 ——</p>
<ul>
<li>k = 1 时，只输出 <code>c</code>；</li>
<li>k ≥ 2 时，输出 <code>c</code> 后紧跟 k 的十进制写法（不补前导零）。</li>
</ul>
<p>例如 <code>aaabbbcccd</code> → <code>a3b3c3d</code>；<code>abc</code> → <code>abc</code>；12 个 <code>w</code> → <code>w12</code>。</p>
<h4>输入格式</h4>
<p>一行，仅由小写字母 a～z 组成，长度 1～200，行末有换行符。</p>
<h4>输出格式</h4>
<p>一行，压缩后的字符串。</p>
<h4>样例</h4>
<pre class="io">输入：
aaabbbcccd

输出：
a3b3c3d</pre>
<h4>提示</h4>
<p>用两个指针切段：<code>p</code> 一直走到与 <code>*s</code> 不同的字符，<code>p - s</code> 就是段长；次数可能超过 9，用 <code>sprintf</code> 把数字追加到输出串最省事。记得去掉 <code>fgets</code> 读进来的 <code>\\n</code>。</p>
"""

STATEMENT_SCORES = """
<p>读入全班同学的信息，计算每人总分，按规则排序后输出成绩单，并统计平均总分与及格人数。</p>
<ul>
<li><b>排序规则</b>：总分从高到低；总分相同按学号字典序（strcmp）从小到大。</li>
<li><b>及格标准</b>：三门成绩<b>都不低于 60</b> 才算及格。</li>
</ul>
<h4>输入格式</h4>
<p>第一行 n（1 ≤ n ≤ 100）。接下来 n 行：姓名 学号 成绩1 成绩2 成绩3。姓名、学号不含空格，长度不超过 19；成绩为 0～100 的整数。</p>
<h4>输出格式</h4>
<p>先输出 n 行，每行：<code>姓名 学号 总分 平均分</code>（平均分保留两位小数）。最后两行：</p>
<pre class="io">平均总分: 班级平均总分（两位小数）
及格人数: 人数</pre>
<h4>样例</h4>
<pre class="io">输入：
5
alice PB01 90 85 80
bob PB02 60 60 60
carol PB03 100 100 100
dave PB04 50 90 90
eve PB05 70 70 70

输出：
carol PB03 300 100.00
alice PB01 255 85.00
dave PB04 230 76.67
eve PB05 210 70.00
bob PB02 180 60.00
平均总分: 235.00
及格人数: 4</pre>
<h4>提示</h4>
<p>用结构体存"姓名/学号/三科/总分/及格标志"，读入时就把总分和及格算好；<code>qsort</code> 的比较函数先比总分（降序），再 <code>strcmp</code> 比学号。平均分记得写 <code>total / 3.0</code>。</p>
"""

PROBLEMS = [
    {
        'id': 'saddle',
        'title': '方阵的鞍点',
        'filename': 'exam1.c',
        'score': 30,
        'tags': ['二维数组', '循环', '边界判断'],
        'statement': STATEMENT_SADDLE,
        'checks': {'strict_saddle': True},
        'time_limit': 3.0,
        'hints': [
            {'title': '每行都要检查，别在第一行就返回', 'why': '鞍点可能出现在任意一行。',
             'ask': '你的 for 循环里是不是在第一次找到行最大值后就 return 了？',
             'hints': ['把 printf 和 return 放到"确认是鞍点"之后，而不是循环体里。']},
            {'title': '“唯一”怎么判断？', 'why': '题面要求严格最大/严格最小，同一行有两个相同的最大值时不算鞍点。',
             'ask': '如果一行里最大值出现了两次，你的程序会怎么处理？',
             'hints': ['统计相等元素的个数，或者逐个比较确认其他元素都严格更小。']},
            {'title': '行号列号要从 1 开始', 'why': '输入下标从 0 开始，输出要求从 1 开始。',
             'ask': 'printf 里的 i 和 j 加 1 了吗？',
             'hints': ['输出写成 i + 1、j + 1。']},
        ],
    },
    {
        'id': 'rle',
        'title': '行程长度压缩',
        'filename': 'exam2.c',
        'score': 30,
        'tags': ['字符串', '指针', '函数'],
        'statement': STATEMENT_RLE,
        'checks': {'buffer_min': 401},
        'time_limit': 3.0,
        'hints': [
            {'title': 'fgets 会把换行符也读进来', 'why': '行末的 \\n 会被当成一个字符，压缩后多出一段。',
             'ask': '输入 "aaab" 时，你的 s 里真的只有 4 个字符吗？',
             'hints': ['用 s[strcspn(s, "\\n")] = 0; 或先求长度再把末尾换行去掉。']},
            {'title': '次数可能是两位数', 'why': '连续 12 个相同字符要输出 c12，不是 c1 和 c2。',
             'ask': '如果一段长度是 200，你的代码会输出什么？',
             'hints': ['用 sprintf 把整数 k 追加到输出串，别只输出个位。']},
            {'title': '输出缓冲区要够大', 'why': '最坏情况每个字符都要跟一个数字，200 字符约需 400 字节。',
             'ask': '你给 out 开了多大？', 'hints': ['开 char out[512]。'],
             'skip_if': ['缓冲区', '开小']},
        ],
    },
    {
        'id': 'scores',
        'title': '班级成绩单',
        'filename': 'exam3.c',
        'score': 40,
        'tags': ['结构体', '排序', '格式化输出'],
        'statement': STATEMENT_SCORES,
        'checks': {'int_division': True},
        'time_limit': 3.0,
        'hints': [
            {'title': '总分并列时怎么排？', 'why': '题目要求总分相同按学号字典序升序。',
             'ask': '两个学生总分都是 210 时，谁排前面？你的比较函数管这件事了吗？',
             'hints': ['比较函数里先比总分，相等再 return strcmp(x->id, y->id)。']},
            {'title': '平均分用浮点除法', 'why': '总分是 int，/3 会截断小数。',
             'ask': '76.67 在你的程序里是不是变成了 76.00？',
             'hints': ['写 total / 3.0，输出用 %.2f。'],
             'skip_if': ['整数除法', '截断']},
            {'title': '及格是三门都过线', 'why': '一门低于 60 就不算及格，和总分无关。',
             'ask': '50 + 90 + 90 = 230 的学生，你算他及格了吗？',
             'hints': ['读入时记一个 pass 标志，三门都 >= 60 才置 1。']},
        ],
    },
]
