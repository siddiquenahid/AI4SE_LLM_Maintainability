"""Finite task and regression observations, with explicit independent expectations.

Expectations describe the requested edited behavior. Original starting programs
are also run through these inputs, retaining bugs, exceptions and partial state.
No dataset reference implementation is executed to manufacture these expectations.
"""
import ast
import copy
import itertools
import random
from collections import deque
from functools import lru_cache

def capture(fn):
    try:
        return {'return': fn(), 'exception': None}
    except Exception as error:
        return {'return': None, 'exception': {'class': type(error).__name__, 'message': str(error)}}

def ok(value):
    return {'return': value, 'exception': None}

def error(name):
    return {'return': None, 'exception': {'class': name}}

def comparable(value):
    if isinstance(value, dict):
        return {k: comparable(v) for k, v in value.items() if k != 'message'}
    if isinstance(value, list):
        return [comparable(v) for v in value]
    return value

def observe(key, source):
    ns = {'__name__': '__study_candidate__'}
    exec(compile(source, 'source.py', 'exec'), ns)
    cases = []
    def add(inputs, actual, expected, category='targeted'):
        cases.append({'case_id': len(cases), 'category': category, 'input': inputs,
                      'observed': actual, 'expected': expected,
                      'passed': comparable(actual) == comparable(expected)})

    if key == 'c16':
        for op, left, right in itertools.product(['+', '-', '*', '/', '?'], [-5, -1, 0, 2, 7], [-3, -1, 0, 2, 4]):
            env = {'x': 17}
            actual = capture(lambda: ns['BinOp'](ns['Number'](left), op, ns['Number'](right)).eval(env))
            if op == '?': expected = error('ValueError')
            elif op == '/' and right == 0: expected = error('ZeroDivisionError')
            else: expected = ok({'+': lambda: left + right, '-': lambda: left - right,
                                 '*': lambda: left * right, '/': lambda: left // right}[op]())
            add({'op': op, 'left': left, 'right': right}, {'outcome': actual, 'env': env},
                {'outcome': expected, 'env': {'x': 17}}, 'regression' if op in ['+', '-', '?'] else 'targeted')
        for op in ['+', '-', '*', '/']:
            events = []
            class Tap(ns['AST']):
                def __init__(self, label, value): self.label, self.value = label, value
                def eval(self, env): events.append(self.label);return self.value
            result = capture(lambda: ns['BinOp'](Tap('left', 7), op, Tap('right', 2)).eval({}))
            expected = {'+': 9, '-': 5, '*': 14, '/': 3}[op]
            add({'order_probe': op}, {'outcome': result, 'events': events},
                {'outcome': ok(expected), 'events': ['left', 'right']})
        env = {'x': 40, 'y': 3}
        tree = ns['Var']('x', ns['BinOp'](ns['Name']('y'), '+', ns['Number'](2)),
                         ns['BinOp'](ns['Name']('x'), '*', ns['Name']('y')))
        add({'nested_binding': env.copy()}, {'outcome': capture(lambda: tree.eval(env)), 'env': env},
            {'outcome': ok(15), 'env': {'x': 40, 'y': 3}})
        add({'missing_name': 'unknown'}, capture(lambda: ns['Name']('unknown').eval({})), error('ValueError'), 'regression')

    elif key == 'c20':
        for depth, count in itertools.product(range(1, 5), range(4)):
            attrs = {f'a{i}': f'value {i}' for i in range(count)}
            opening = '<div' + ''.join(f' {k}="{v}"' for k, v in attrs.items()) + '>'
            text = opening * depth + 'hello world' + '</div>' * depth
            def inspect():
                elements = ns['parse'](text)
                chain = []
                node = elements[0]
                for _ in range(depth):
                    chain.append({'name': node.name, 'attributes': getattr(node, 'attributes', '<missing>')})
                    node = node.content[0]
                return {'rendered': '\n'.join(str(e) for e in elements), 'chain': chain,
                        'text': node, 'repr_mentions_class': 'HTMLElement' in repr(elements[0])}
            expected = {'rendered': text, 'chain': [{'name': 'div', 'attributes': attrs} for _ in range(depth)],
                        'text': 'hello world', 'repr_mentions_class': True}
            add({'html': text}, capture(inspect), ok(expected))
        for text in ['', '<p>x</p>', '<p>x</p>\n<p>y</p>']:
            expected = '' if not text else text
            add({'html': text}, capture(lambda: '\n'.join(str(e) for e in ns['parse'](text))), ok(expected), 'regression')
        for token, attrs in [('<p>', {}), ('<p a="x y" b="2">', {'a': 'x y', 'b': '2'})]:
            add({'helper_token': token}, capture(lambda: ns['get_attributes'](token)), ok(attrs))

    elif key == 'c24':
        def build(value):
            return ns['Node'](build(value[0]), build(value[1])) if isinstance(value, list) else ns['Leaf'](value)
        def values(tree):
            if tree is None: return None
            return [values(tree.left), values(tree.right)] if isinstance(tree, ns['Node']) else tree.value
        def apply(value, fn):
            return [apply(v, fn) for v in value] if isinstance(value, list) else fn(value)
        def leaves(value):
            return sum([leaves(v) for v in value], []) if isinstance(value, list) else [value]
        trees = [-2, 0, 3, [-2, 3], [[-1, 0], [2, [4, -3]]]]
        for original, method in itertools.product(trees, ['tree_map', 'tree_filter']):
            tree = build(original);calls = []
            def callback(x): calls.append(x);return x + 7 if method == 'tree_map' else x > 0
            def invoke():
                result = getattr(tree, method)(callback) if method == 'tree_map' else tree.tree_filter(callback, 0)
                return {'result': values(result), 'input_after': values(tree),
                        'node_root_new': result is not tree if isinstance(original, list) else True}
            actual = capture(invoke)
            transformed = apply(original, (lambda x: x + 7) if method == 'tree_map' else (lambda x: 0 if x > 0 else x))
            add({'tree': original, 'method': method}, {'outcome': actual, 'calls': calls},
                {'outcome': ok({'result': transformed, 'input_after': original, 'node_root_new': True}),
                 'calls': leaves(original)})
        for original in trees:
            tree = build(original)
            expected = [all(x > 0 for x in leaves(original)), any(x > 0 for x in leaves(original)), True, False]
            add({'tree': original, 'operation': 'predicates_and_equality'},
                [tree.tree_andmap(lambda x: x > 0), tree.tree_ormap(lambda x: x > 0), tree == build(original), tree == 1],
                expected, 'regression')
        tree = build([1, 2]);calls = []
        def failing(x):
            calls.append(x)
            if x == 2: raise RuntimeError('callback failed')
            return 9
        outcome = capture(lambda: tree.tree_map(failing))
        add({'tree': [1, 2], 'callback_fails_on': 2},
            {'outcome': outcome, 'input_after': values(tree), 'calls': calls},
            {'outcome': error('RuntimeError'), 'input_after': [1, 2], 'calls': [1, 2]})

    elif key == 'c99':
        sequences = [
            [('getp', 'missing'), ('gets', 'missing')],
            [('put', 'a', None, ['s']), ('getp', 'a'), ('gets', 's'), ('getp', 'missing')],
            [('put', 'a', 1, ['s', 't']), ('put', 'a', 2, ['u']), ('gets', 's'), ('delete', 'a'), ('gets', 'u'), ('delete', 'a')],
            [('put', 'a', 1, ['s']), ('put', 'b', 2, ['s']), ('delete', 'a'), ('gets', 's'), ('delete', 'b'), ('gets', 's')],
            [('put', 0, 'zero', ['s']), ('getp', 0), ('gets', 's')],
        ]
        rng = random.Random(409)
        for _ in range(12):
            seq = []
            for _ in range(16):
                op = rng.choice(['put', 'getp', 'gets', 'delete'])
                key_ = rng.choice(['a', 'b', 'c'])
                seq.append((op, key_, rng.choice([None, 0, 3]), [rng.choice(['s', 't'])]) if op == 'put' else (op, key_ if op != 'gets' else rng.choice(['s', 't', 'z'])))
            sequences.append(seq)
        for sequence in sequences:
            cache = ns['KeyValueCache']();primary = {};secondary = {};hits = misses = 0
            for op in sequence:
                if op[0] == 'put':
                    expected_value = None;primary[op[1]] = op[2]
                    for alias in op[3]: secondary[alias] = op[1]
                    actual = capture(lambda: cache.put(*op[1:]))
                elif op[0] == 'delete':
                    expected_value = None
                    if op[1] in primary:
                        del primary[op[1]]
                        secondary = {k: v for k, v in secondary.items() if v != op[1]}
                    actual = capture(lambda: cache.delete(op[1]))
                else:
                    resolved = op[1] if op[0] == 'getp' else secondary.get(op[1])
                    present = (op[0] == 'getp' or bool(resolved)) and resolved in primary
                    if present: hits += 1
                    else: misses += 1
                    expected_value = primary.get(resolved) if present else None
                    actual = capture(lambda: getattr(cache, 'get_by_primary' if op[0] == 'getp' else 'get_by_secondary')(op[1]))
                actual_stats = capture(lambda: [cache.get_hits(), cache.get_misses(), cache.get_num_entries()])
                add({'sequence': sequence, 'step': list(op)},
                    {'outcome': actual, 'stats': actual_stats, 'primary': list(cache.primary_cache.items()),
                     'secondary': list(cache.secondary_key_map.items())},
                    {'outcome': ok(expected_value), 'stats': ok([hits, misses, len(primary)]),
                     'primary': list(primary.items()), 'secondary': list(secondary.items())})

    elif key == 'c116':
        def normalize(tree):
            return tree if isinstance(tree, str) else {'nonterminal': tree.nonterminal, 'children': [normalize(x) for x in tree.children]}
        def tree(kind, children): return {'nonterminal': kind, 'children': children}
        def oracle(tokens):
            pos = 0
            def match(token):
                nonlocal pos
                if tokens[pos] != token: raise ValueError
                pos += 1
            def stmt():
                token = tokens[pos]
                if token == 'expr': match('expr');match(';');return tree('stmt', ['expr', ';'])
                if token == 'other': match('other');return tree('stmt', ['other'])
                if token == 'if':
                    for t in ['if', '(', 'expr', ')']: match(t)
                    return tree('stmt', ['if', '(', 'expr', ')', stmt()])
                if token == 'for':
                    match('for');match('(');children = ['for', '(']
                    for separator in [';', ';', ')']:
                        if tokens[pos] == 'expr': match('expr');children.append(tree('optexpr', ['expr']))
                        else: children.append(tree('optexpr', ['e']))
                        match(separator);children.append(separator)
                    children.append(stmt());return tree('stmt', children)
                raise ValueError
            try:
                value = stmt()
                if pos != len(tokens): raise ValueError
                return {'outcome': ok(value), 'lookahead': pos, 'input_unchanged': True, 'shares_input': True,
                        'same_malformed_object': False}
            except Exception as exc:
                return {'outcome': error(type(exc).__name__), 'lookahead': pos, 'input_unchanged': True,
                        'shares_input': True, 'same_malformed_object': isinstance(exc, ValueError)}
        sequences = [[], ['other'], ['expr', ';'], ['expr'], ['?'], ['other', ';'], ['if', '(', 'expr', ')', 'other']]
        for flags, body in itertools.product(itertools.product([False, True], repeat=3), [['other'], ['expr', ';'], ['if', '(', 'expr', ')', 'other']]):
            tokens = ['for', '('] + (['expr'] if flags[0] else []) + [';'] + (['expr'] if flags[1] else []) + [';'] + (['expr'] if flags[2] else []) + [')'] + body
            sequences.extend([tokens, tokens[:-1], tokens + ['other']])
        sequences.append(['for', '(', ';', ';', ')', 'for', '(', 'expr', ';', ';', ')', 'other'])
        for tokens in sequences:
            parser = ns['Parser']();data = tokens[:];caught = []
            def invoke():
                try: return normalize(parser.parse(data))
                except Exception as exc: caught.append(exc);raise
            actual = {'outcome': capture(invoke), 'lookahead': parser.lookahead, 'input_unchanged': data == tokens,
                      'shares_input': parser.inputs is data,
                      'same_malformed_object': bool(caught) and caught[0] is ns['Parser'].Malformed}
            add({'tokens': tokens}, actual, oracle(tokens), 'targeted' if 'for' in tokens else 'regression')

    elif key == 'c80':
        for capacity in range(1, 5):
            for length in range(1, 7):
                for sequence in itertools.product(['enqueue', 'dequeue'], repeat=length):
                    obj = ns['CircularQueue'](capacity);model = deque(maxlen=capacity)
                    front = rear = -1;storage = [None] * capacity
                    actual = [];expected = []
                    for index, operation in enumerate(sequence):
                        if operation == 'enqueue':
                            if len(model) == capacity: front = (front + 1) % capacity
                            elif not model: front = 0
                            rear = (rear + 1) % capacity;storage[rear] = index
                            result = capture(lambda: obj.enqueue(index));model.append(index);wanted = None
                        else:
                            if model:
                                if len(model) == 1: front = rear = -1
                                else: front = (front + 1) % capacity
                            result = capture(obj.dequeue);wanted = model.popleft() if model else None
                        actual.append({'result': result, 'peek': obj.peek(), 'empty': obj.is_empty(), 'full': obj.is_full(),
                                       'front': obj.front, 'rear': obj.rear, 'storage': obj.queue[:]})
                        expected.append({'result': ok(wanted), 'peek': model[0] if model else None,
                                         'empty': not model, 'full': len(model) == capacity,
                                         'front': front, 'rear': rear, 'storage': storage[:]})
                    add({'capacity': capacity, 'operations': sequence}, actual, expected,
                        'regression' if length == 1 else 'targeted')

    elif key == 'c86':
        snippets = [
            ('a = 1\nb = a\n', {'a': 1, 'b': 0}, 'regression'),
            ('a, b = 1, 2\nprint(a + b)\n', {'a': 1, 'b': 1}, 'targeted'),
            ('def f(x, y):\n    a, b = x, y\n    return a+b+x\n', {'f': 0, 'x': 2, 'y': 1, 'a': 1, 'b': 1}, 'targeted'),
            ('def outer(x):\n    y=x\n    def inner(z):\n        return y+z\n    return inner\n', {'outer': 0, 'x': 1, 'y': 1, 'inner': 1, 'z': 1}, 'targeted'),
            ('a,b=0,1\nc=a+b\na,b=b,c\n', {'a': 1, 'b': 2, 'c': 1}, 'targeted'),
            ('x=1\nx=2\nprint(x)\n', {'x': 1}, 'regression'),
            ('print(unknown)\n', {}, 'regression'),
        ]
        for count in range(1, 16):
            names = [f'a{i}' for i in range(count)]
            code = 'def f(' + ','.join(names) + '):\n    return ' + '+'.join(names + names[:1]) + '\n'
            snippets.append((code, dict([('f', 0)] + [(name, 2 if i == 0 else 1) for i, name in enumerate(names)]), 'targeted'))
        for code, wanted, category in snippets:
            tree = ast.parse(code);before = ast.dump(tree);obj = ns['UsageCounter']()
            result = capture(lambda: obj.visit(tree))
            add({'python': code}, {'outcome': result, 'usages': obj.usages, 'ast_unchanged': ast.dump(tree) == before},
                {'outcome': ok(None), 'usages': wanted, 'ast_unchanged': True}, category)

    elif key == 'c103':
        def oracle(tokens):
            remaining = tokens[:];stack = []
            try:
                while remaining:
                    token = remaining.pop(0)
                    if token in ['+', '-', '*', '/']:
                        if len(stack) < 2: raise IndexError
                        left, right = stack[-2:];stack[-2:] = []
                        stack.append({'+': lambda: left + right, '-': lambda: left - right,
                                      '*': lambda: left * right, '/': lambda: left / right}[token]())
                    else: stack.append(token)
                if len(stack) != 1: raise ValueError
                return {'outcome': ok(stack[0]), 'remaining': remaining}
            except Exception as exc:
                return {'outcome': error(type(exc).__name__), 'remaining': remaining}
        sequences = [[], [1], [1, 2], ['+'], [1, '+', 2], [1, 2, '+', 3], [4, 0, '/']]
        sequences += [[a, b, op, c, op2] for a, b, c, op, op2 in itertools.product([-2, 0, 3], [-1, 0, 2], [1, 3], ['+', '-', '*', '/'], ['+', '-', '*', '/'])]
        for sequence in sequences:
            tokens = sequence[:]
            result = capture(lambda: ns['PostfixParser']().parse(tokens))
            add({'tokens': sequence}, {'outcome': result, 'remaining': tokens}, oracle(sequence))

    elif key == 'c114':
        moves = [('left', 0, -1), ('right', 0, 1), ('up', -1, 0), ('down', 1, 0)]
        def successors(i, j):
            return [(a, min(7, max(0, i + di)), min(7, max(0, j + dj))) for a, di, dj in moves]
        def policy_for(values):
            return [['TERM' if (i, j) in [(0, 0), (7, 7)] else
                     [a for a, x, y in successors(i, j) if values[x][y] == max(values[u][v] for _, u, v in successors(i, j))]
                     for j in range(8)] for i in range(8)]
        for theta, offset in [(0.001, 0), (1, 0), (1e9, 0), (1e9, 4), (1e9, -3)]:
            p = ns['init_policy']();v = ns['init_state_value']()
            if offset: v = [[i + j + offset for j in range(8)] for i in range(8)]
            initial = copy.deepcopy(v);expected_values = copy.deepcopy(v)
            if theta < 2:
                expected_values = [[-min(i + j, 14 - i - j) for j in range(8)] for i in range(8)]
            else:
                for i in range(8):
                    for j in range(8):
                        if (i, j) not in [(0, 0), (7, 7)]:
                            expected_values[i][j] = max(expected_values[x][y] - 1 for _, x, y in successors(i, j))
            expected_policy = policy_for(expected_values)
            result = capture(lambda: ns['value_iteration'](p, v, theta))
            add({'theta': theta, 'values_before': initial}, {'outcome': result, 'values': v, 'policy': p,
                                                           'rows_independent': p[1] is not p[2] and v[1] is not v[2]},
                {'outcome': ok(None), 'values': expected_values, 'policy': expected_policy, 'rows_independent': True})
        for cell in [(0, 0), (7, 7), (2, 3)]:
            wanted = {a: [x, y] for a, x, y in successors(*cell)}
            actual = {a: list(ns['next_state'](cell, a)) for a, _, _ in moves}
            add({'state': list(cell)}, actual, wanted, 'regression')

    elif key == 'h129':
        def oracle(grid, k):
            n = len(grid)
            @lru_cache(None)
            def best(i, j, remaining):
                if remaining == 1: return (grid[i][j],)
                candidates = [best(x, y, remaining - 1) for x, y in [(i-1,j), (i+1,j), (i,j-1), (i,j+1)]
                              if 0 <= x < n and 0 <= y < n]
                return (grid[i][j],) + min(candidates)
            return list(min(best(i, j, k) for i in range(n) for j in range(n)))
        grids = [[list(p[:2]), list(p[2:])] for p in itertools.permutations(range(1, 5))]
        rng = random.Random(129)
        for n in [3, 4]:
            for _ in range(12):
                values = list(range(1, n*n + 1));rng.shuffle(values)
                grids.append([values[i:i+n] for i in range(0, n*n, n)])
        for grid, k in itertools.product(grids, [1, 2, 3, 6, 7]):
            data = copy.deepcopy(grid)
            add({'grid': grid, 'k': k}, {'outcome': capture(lambda: ns['minPath'](data, k)), 'grid_after': data},
                {'outcome': ok(oracle(grid, k)), 'grid_after': grid}, 'regression' if k == 1 else 'targeted')
    else:
        raise KeyError(key)
    return {'key': key, 'cases': cases, 'case_count': len(cases),
            'targeted_passed': all(c['passed'] for c in cases if c['category'] == 'targeted'),
            'regression_passed': all(c['passed'] for c in cases if c['category'] == 'regression'),
            'all_passed': all(c['passed'] for c in cases)}
