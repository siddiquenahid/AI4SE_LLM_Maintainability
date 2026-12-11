"""Four reviewed grading corrections; original source pairs remain unchanged."""
import ast
import copy
import importlib.util
from common import ROOT, OUT

spec = importlib.util.spec_from_file_location('delivered_stage4_profiles', OUT/'stage4_profiles.py')
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)

def observe(key, source):
    result = old.observe(key, source)
    ns = None
    if key in ['c20', 'c86', 'c99']:
        ns = {'__name__':'__study_candidate__'}
        exec(compile(source, 'source.py', 'exec'), ns)
    def add(inputs, actual, expected, category='targeted'):
        result['cases'].append({'case_id':len(result['cases']), 'category':category, 'input':inputs,
                                'observed':actual, 'expected':expected, 'passed':old.comparable(actual)==old.comparable(expected)})
    if key == 'c20':
        # The request proposes this helper as an option; it is not a required API.
        for case in result['cases']:
            if 'helper_token' in case['input']:
                case['category'] = 'optional_helper_diagnostic'
        def norm(element):
            return {'name':element.name, 'attributes':getattr(element,'attributes','<missing>'),
                    'content':[norm(c) if not isinstance(c,str) else c for c in element.content]}
        examples = [
            ('<p id="a b">x</p>', [{'name':'p','attributes':{'id':'a b'},'content':['x']}]),
            ('<div id="root"><span class="left">a</span><p title="two words">b</p></div>',
             [{'name':'div','attributes':{'id':'root'},'content':[{'name':'span','attributes':{'class':'left'},'content':['a']}, {'name':'p','attributes':{'title':'two words'},'content':['b']}]}]),
            ('<h1 title="A" id="B">text</h1>\n<p class="C">tail</p>',
             [{'name':'h1','attributes':{'title':'A','id':'B'},'content':['text']}, {'name':'p','attributes':{'class':'C'},'content':['tail']}]),
        ]
        for text, expected in examples:
            def invoke():
                elements=ns['parse'](text)
                return {'elements':[norm(e) for e in elements], 'rendered':'\n'.join(str(e) for e in elements)}
            add({'html':text,'review_check':'heterogeneous attributes/siblings'},old.capture(invoke),
                old.ok({'elements':expected,'rendered':text}))
    elif key == 'c103':
        # For invalid input the request allows any Exception. Preserve consumption
        # requirements, and retain the actual class/message as diagnostics.
        for case in result['cases']:
            expected=case['expected'];actual=case['observed']
            if expected['outcome']['exception'] is not None:
                case['passed'] = (actual['outcome']['exception'] is not None and actual['remaining']==expected['remaining'])
                case['exception_grading']='any Exception allowed by the request; input consumption still graded'
    elif key == 'c86':
        for code,wanted in [('def f(x, /):\n    return x\n',{'f':0,'x':1}),
                            ('def f(x, /, y):\n    return x+y\n',{'f':0,'x':1,'y':1})]:
            tree=ast.parse(code);before=ast.dump(tree);visitor=ns['UsageCounter']()
            actual=old.capture(lambda:visitor.visit(tree))
            add({'python':code,'review_check':'positional-only parameters'},
                {'outcome':actual,'usages':visitor.usages,'ast_unchanged':ast.dump(tree)==before},
                {'outcome':old.ok(None),'usages':wanted,'ast_unchanged':True})
    elif key == 'c99':
        previous=None;cache=None
        for case in result['cases']:
            sequence=case['input']['sequence']
            if sequence!=previous:
                cache=ns['KeyValueCache']();previous=sequence
            op=case['input']['step']
            if op[0]=='put': old.capture(lambda:cache.put(*op[1:]))
            elif op[0]=='delete': old.capture(lambda:cache.delete(op[1]))
            else: old.capture(lambda:getattr(cache,'get_by_primary' if op[0]=='getp' else 'get_by_secondary')(op[1]))
            stats=getattr(cache,'stats','<missing>')
            case['observed']['stats_field']=copy.deepcopy(stats)
            case['observed']['stats_is_dict']=isinstance(stats,dict)
            expected_stats=case['expected']['stats']['return']
            case['expected']['stats_field']=dict(zip(['hits','misses','entries'],expected_stats))
            case['expected']['stats_is_dict']=True
            case['passed']=old.comparable(case['observed'])==old.comparable(case['expected'])
    graded=[c for c in result['cases'] if c['category']!='optional_helper_diagnostic']
    result.update(case_count=len(result['cases']), graded_case_count=len(graded),
                  targeted_passed=all(c['passed'] for c in graded if c['category']=='targeted'),
                  regression_passed=all(c['passed'] for c in graded if c['category']=='regression'),
                  all_passed=all(c['passed'] for c in graded), grading_revision='review-2026-11-13')
    return result
