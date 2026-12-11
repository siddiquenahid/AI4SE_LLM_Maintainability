"""Independent finite oracles and mutation observations for thirty maintenance tasks."""
import copy
import itertools
import math
import random
import re
import sys
from collections import Counter
from fractions import Fraction

LIMITED={'h10':5000,'h123':5000,'h156':5000}
class ExecutionBudgetExceeded(Exception):pass

def invoke(fn,*args,budget=None,**kwargs):
    events=0;previous=sys.gettrace()
    def trace(frame,event,arg):
        nonlocal events
        if event=='line' and frame.f_code.co_filename=='candidate.py':
            events+=1
            if events>budget:raise ExecutionBudgetExceeded()
        return trace
    try:
        if budget:sys.settrace(trace)
        return {'return':fn(*args,**kwargs),'exception':None,'harness_interruption':None}
    except ExecutionBudgetExceeded:
        return {'return':None,'exception':None,'harness_interruption':{'kind':'line_event_budget','limit':budget}}
    except Exception as e:
        return {'return':None,'exception':{'class':type(e).__name__,'message':str(e)},'harness_interruption':None}
    finally:
        if budget:sys.settrace(previous)

def ok(value):return {'return':value,'exception':None,'harness_interruption':None}
def error(name):return {'return':None,'exception':{'class':name},'harness_interruption':None}
def pack(value):
    if isinstance(value,tuple):return {'python_type':'tuple','items':[pack(x) for x in value]}
    if isinstance(value,list):return [pack(x) for x in value]
    if isinstance(value,dict):return {'python_type':'dict','items':[[pack(k),pack(v)] for k,v in value.items()]}
    if isinstance(value,float) and not math.isfinite(value):return {'python_type':'float','value':str(value)}
    if value is None or isinstance(value,(bool,int,float,str)):return value
    if hasattr(value,'__dict__'):return {'python_type':type(value).__name__,'attributes':pack(vars(value))}
    return {'python_type':type(value).__name__,'repr':re.sub('0x[0-9a-fA-F]+','<object-address>',repr(value))}

def equal(a,b):
    if isinstance(a,(int,float)) and not isinstance(a,bool) and isinstance(b,(int,float)) and not isinstance(b,bool):
        return a==b if isinstance(a,int) and isinstance(b,int) else math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-9)
    if type(a)!=type(b):return False
    if isinstance(a,dict):return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    if isinstance(a,(tuple,list)):return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    return a==b

def outcome_equal(actual,expected):
    if actual.get('harness_interruption'):return False
    if expected['exception'] is not None:return actual.get('exception',{}).get('class')==expected['exception']['class'] if actual.get('exception') else False
    return actual.get('exception') is None and equal(actual['return'],expected['return'])

def prime(n):return n>=2 and all(n%d for d in range(2,math.isqrt(n)+1))
def factors(n):
    result=[];d=2
    while d*d<=n:
        while n%d==0:result.append(d);n//=d
        d+=1
    if n>1:result.append(n)
    return result
def balanced(s):
    depth=0
    for c in s:
        depth+=1 if c=='(' else -1
        if depth<0:return False
    return depth==0

def he_cases(key):
    rng=random.Random(6302)
    if key=='h6':
        groups=['','()','()()','(())','(()())','((()))','((())())','(()(()))()']
        for a,b in itertools.product(groups,repeat=2):
            text=' '+a+'  '+b+' '
            def depth(s):
                total=highest=0
                for c in s:total+=1 if c=='(' else -1;highest=max(highest,total)
                return highest
            yield [text],[depth(x) for x in [a,b] if x]
    elif key=='h10':
        strings=[''.join(xs) for n in range(6) for xs in itertools.product('ab',repeat=n)]+['cat','cata','jerry','é🙂x']
        for s in strings:
            possible=[s+s[:k][::-1] for k in range(len(s)+1) if (s+s[:k][::-1])==(s+s[:k][::-1])[::-1]]
            yield [s],min(possible,key=len)
    elif key=='h20':
        arrays=[[0,0],[1,2,3],[9,-2,1],[-5,-4,10],[1.1,2.2,3.1]]
        arrays += [[rng.randrange(-10,11) for _ in range(rng.randrange(2,9))] for _ in range(50)]
        for xs in arrays:yield [xs],min(abs(a-b) for a,b in itertools.combinations(xs,2))
    elif key=='h25':
        for n in list(range(2,102))+[2**10,3**5,3*19*3*19*3*19]:yield [n],factors(n)
    elif key=='h32':
        for a,b in itertools.product(range(-5,6),[1,2,3,-1,-2]):yield [[a,b]],'root_residual'
        for root in [-3,-1,0,1,4]:yield [[-root,1,-root,1]],'root_residual'
        for xs in [[-6,11,-6,1],[-2,-1,2,1]]:yield [xs],'root_residual'
    elif key=='h38':
        for n in range(31):
            text=''.join(chr(65+i%26) for i in range(n))
            yield [text],''.join(text[i:i+3][-1:]+text[i:i+3][:-1] if len(text[i:i+3])==3 else text[i:i+3] for i in range(0,len(text),3))
    elif key=='h39':
        results=[];a,b=0,1
        while len(results)<10:
            a,b=b,a+b
            if prime(a):results.append(a)
        for n,value in enumerate(results,1):yield [n],value
    elif key=='h59':
        for n in [x for x in range(4,130) if not prime(x)]+[2048,13195]:yield [n],max(factors(n))
    elif key=='h75':
        for n in sorted(set(list(range(1,100,3))+[8,12,18,27,30,64,98,99])):yield [n],len(factors(n))==3
    elif key=='h94':
        arrays=[[1,0,2,4,9],[181,121,0],[0,1,2],[3,2,5,7,11,1000]]
        for _ in range(45):
            xs=[rng.randrange(0,220) for _ in range(rng.randrange(1,12))]+[2];arrays.append(xs)
        for xs in arrays:yield [xs],sum(map(int,str(max(x for x in xs if prime(x)))))
    elif key=='h95':
        keys=['a','B','c','D','mixedCase','',1,'123','É','ab1','AB1']
        for n in range(4):
            for ks in itertools.combinations(keys,n):
                d={k:0 for k in ks}
                yield [d],bool(d) and all(isinstance(k,str) for k in d) and (all(k.isupper() for k in d) or all(k.islower() for k in d))
    elif key=='h96':
        for n in range(81):yield [n],[x for x in range(2,n) if prime(x)]
    elif key=='h99':
        strings=[str(n)+suffix for n in range(-12,13) for suffix in ['', '.1','.5','.5000','.9']]
        strings += ['-0.5','-0.500','1.45e1','-1.45e1','0.5e0','999999999999999999999.5','-999999999999999999999.5','1e-30','+2.5','-2.4999999999999999999']
        for s in strings:
            number=Fraction(s);sign=-1 if number<0 else 1;n,d=abs(number.numerator),number.denominator
            whole,remainder=divmod(n,d);yield [s],sign*(whole+(2*remainder>=d))
    elif key=='h109':
        for n in range(6):
            for p in itertools.permutations(range(n)):
                xs=list(p);yield [xs],not xs or any(xs[k:]+xs[:k]==sorted(xs) for k in range(n))
    elif key=='h111':
        for n in range(5):
            for p in itertools.product('abc',repeat=n):
                for sep in [' ','  ']:
                    text=sep.join(p);counts=Counter(p);highest=max(counts.values(),default=0)
                    yield [text],{k:v for k,v in counts.items() if v==highest}
        for s in [' ','  ','   ',' a  a  b ','a    b b a','a  b  c']:
            counts=Counter(s.split());m=max(counts.values(),default=0);yield [s],{k:v for k,v in counts.items() if v==m}
    elif key=='h114':
        for n in range(1,5):
            for p in itertools.product([-2,0,3],repeat=n):yield [list(p)],min(sum(p[i:j]) for i in range(n) for j in range(i+1,n+1))
    elif key=='h123':
        for original in range(1,61):
            n=original;odd=[]
            for _ in range(1000):
                if n%2:odd.append(n)
                if n==1:break
                n=n//2 if n%2==0 else 3*n+1
            else:raise AssertionError('oracle Collatz bound exceeded')
            yield [original],sorted(odd)
    elif key=='h124':
        def valid(s):
            m=re.fullmatch(r'([0-9]{2})-([0-9]{2})-([0-9]{4})',s.strip())
            if not m:return False
            month,day,_=map(int,m.groups())
            return 1<=month<=12 and 1<=day<=(29 if month==2 else 30 if month in [4,6,9,11] else 31)
        for month,day in itertools.product(range(0,14),[0,1,28,29,30,31,32]):
            s=f'{month:02}-{day:02}-2001';yield [s],valid(s)
        for s in ['','1-01-2000','01-1-2000','01-01-20','2000-01-01',' 01-31-0000 ','02-29-2001','０１-01-2000','01/01/2000']:
            yield [s],valid(s)
    elif key=='h127':
        intervals=[(a,b) for a in range(-3,4) for b in range(a,5)]
        for a,b in itertools.product(intervals,repeat=2):yield [a,b],'YES' if prime(min(a[1],b[1])-max(a[0],b[0])) else 'NO'
    elif key=='h140':
        for n in range(7):
            for p in itertools.product(' a',repeat=n):
                s=''.join(p);yield [s],re.sub(r' +',lambda m:'-' if len(m[0])>2 else '_'*len(m[0]),s)
    elif key=='h141':
        for prefix,suffix in itertools.product(['a','A','a123','a1234','1a','','é','é1','A１２３４','A_?','a٠٠٠٠'],['txt','exe','dll','TXT','','pdf','txt.exe']):
            s=prefix+'.'+suffix
            want=bool(prefix) and prefix[0] in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ' and sum(c in '0123456789' for c in s)<=3 and suffix in ['txt','exe','dll'] and s.count('.')==1
            yield [s],'Yes' if want else 'No'
    elif key=='h156':
        # Independent decimal-place lookup, rather than greedy repeated subtraction.
        ones=['','i','ii','iii','iv','v','vi','vii','viii','ix'];tens=['','x','xx','xxx','xl','l','lx','lxx','lxxx','xc'];hundreds=['','c','cc','ccc','cd','d','dc','dcc','dccc','cm']
        for n in list(range(1,101))+[152,251,426,500,532,900,994,1000]:yield [n],('m' if n==1000 else hundreds[n//100]+tens[n//10%10]+ones[n%10])
    else:raise KeyError(key)

def observe(key,source,entry_point=None):
    ns={'__name__':'__study_candidate__'};exec(compile(source,'candidate.py','exec'),ns)
    cases=[]
    def add(inputs,fn,expected,category='targeted',state=lambda:None,expected_state=None,predicate=None):
        result=invoke(fn,budget=LIMITED.get(key));after=invoke(state)
        diagnostic=None
        try:valid=(bool(predicate(result)) if predicate else outcome_equal(result,expected)) and outcome_equal(after,ok(expected_state))
        except Exception as e:valid=False;diagnostic={'class':type(e).__name__,'message':str(e)}
        cases.append(dict(case_id=f'{key}-{len(cases):05}',input=pack(inputs),category=category,required=category!='diagnostic',
                          observed={'outcome':pack(result),'state':pack(after)},expected={'outcome':pack(expected),'state':pack(ok(expected_state))},
                          passed=valid,censored=result.get('harness_interruption') is not None,semantic_predicate_diagnostic=diagnostic))
    rng=random.Random(6302)
    if key.startswith('h'):
        for args,expectation in he_cases(key):
            values=copy.deepcopy(args);before=copy.deepcopy(values)
            predicate=None
            if key=='h20':
                def predicate(r):
                    value=r['return'];xs=args[0]
                    return r['exception'] is None and r['harness_interruption'] is None and isinstance(value,(tuple,list)) and len(value)==2 and value[0]<=value[1] and all(x in xs for x in value) and (value[0]!=value[1] or xs.count(value[0])>=2) and math.isclose(value[1]-value[0],expectation,rel_tol=1e-9,abs_tol=1e-9)
            if key=='h32':
                def predicate(r):
                    x=r['return']
                    if r['exception'] or r['harness_interruption'] or isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x):return False
                    residual=0
                    for coefficient in reversed(args[0]):residual=residual*x+coefficient
                    return abs(residual)<1e-4
            add(args,lambda:ns[entry_point](*values),ok(expectation),state=lambda:values,expected_state=before,predicate=predicate)
        if key=='h38':
            for s in ['','a','ab','abc','abcdefg']:
                want=''.join(s[i+1:i+3]+s[i] if len(s[i:i+3])==3 else s[i:i+3] for i in range(0,len(s),3))
                add({'encode_regression':s},lambda:ns['encode_cyclic'](s),ok(want),'regression')
        if key=='h10':
            for s in ['','ab','aba','🙂x🙂']:
                add({'palindrome_helper':s},lambda:ns['is_palindrome'](s),ok(s==s[::-1]),'regression')
        if key=='h32':
            for xs,x in [([1,2],-0.5),([-6,11,-6,1],2),([2,0,0,1],3)]:
                want=sum(a*x**i for i,a in enumerate(xs))
                add({'poly_regression':[xs,x]},lambda:ns['poly'](xs,x),ok(want),'regression')
    elif key=='c1':
        alphabet='abcdefghijklmnopqrstuvwxyz'
        for shift in [-53,-27,-26,-5,-1,0,1,4,25,26,27,30,52,101]:
            obj=ns['Cipher']();old=copy.deepcopy(obj.ciphers)
            def call():
                result=obj.caesar_cipher(shift)
                return [result,obj.translate('caesar'+str(shift),alphabet)]
            expected=''.join(alphabet[(i+shift)%26] for i in range(26))
            add({'shift':shift},call,ok([None,expected]),state=lambda:{'default_preserved':obj.ciphers['default']==old['default'],'keys':list(obj.ciphers)},
                expected_state={'default_preserved':True,'keys':['default','caesar'+str(shift)]})
        obj=ns['Cipher']()
        for text,want in [('pqpqpq','qpqpqp'),('willthedogsbark','vhmmuicdnfrabsj'),('','')]:
            add({'default_translation':text},lambda:obj.translate('default',text),ok(want),'regression')
        add({'unsupported_character':'!'},lambda:obj.translate('default','!'),error('KeyError'),'regression')
        mapping={'a':'z','b':'y'}
        def add_custom():obj.add_cipher('custom',mapping);return obj.ciphers['custom'] is mapping
        add({'custom_cipher':mapping},add_custom,ok(True),'regression')
    elif key=='c9':
        for n in range(5):
            for p in itertools.product([-2,0,3],repeat=n):
                values=list(p);obj=ns['Sorter']();identity=id(values)
                add({'sort_in_place':list(p)},lambda:obj.sort(values),ok(None),state=lambda:[values,id(values)==identity],expected_state=[sorted(p),True])
        for xs,num in itertools.product([[],[-2,0,3],[3,0,-2]],[-3,0,5]):
            values=xs.copy();index=next((i for i,x in enumerate(xs) if num<x),len(xs));want=xs[:index]+[num]+xs[index:]
            add({'insert':[xs,num]},lambda:ns['Sorter']().insert(values,num),ok(want),'regression',state=lambda:values,expected_state=xs)
    elif key=='c17':
        for skip_at in [set(),{0},{1},{0,1,2}]:
            questions=['q0','q1','q2'];answers=['a0','a1','a2'];obj=ns['Quiz'](questions,answers)
            score=cursor=skipped=0
            for index in range(3):
                if index in skip_at:
                    skipped+=1;cursor+=1
                    fn=obj.skip_question if hasattr(obj,'skip_question') else lambda:getattr(obj,'skip_question')()
                    label='skip'
                else:
                    cursor+=1;fn=obj.next_question;label='next'
                want=None if label=='skip' else 'q'+str(index)
                add({'scenario':sorted(skip_at),'operation':label,'index':index},fn,ok(want),state=lambda:[obj.current_question,getattr(obj,'skipped','<missing>'),obj.score,obj.questions is questions,obj.answers is answers],expected_state=[cursor,skipped,score,True,True])
                if label=='next':
                    score+=1
                    add({'operation':'check_answer','index':index},lambda:obj.check_answer(index,'a'+str(index)),ok(True),'regression',state=lambda:obj.score,expected_state=score)
            expected=f'Total Questions: 3\nTotal Points Obtained: {score}\nTotal Question Skipped: {skipped}'
            add({'operation':'display_results','scenario':sorted(skip_at)},obj.display_results,ok(expected))
            add({'operation':'exhaustion'},obj.next_question,error('IndexError'),'regression')
            def append():obj.add_question('q3','a3');return [obj.total_questions,questions,answers,obj.next_question()]
            add({'operation':'append_after_exhaustion'},append,ok([4,['q0','q1','q2','q3'],['a0','a1','a2','a3'],'q3']),'regression')
    elif key=='c35':
        graphs=[[],[[]],[[1],[]],[[1],[0],[]],[[1],[0]],[[2],[2],[]],[[1],[2],[]]]
        for n in range(2,6):
            for _ in range(10):graphs.append([[j for j in range(n) if rng.randrange(6)==0] for i in range(n)])
        for edges in graphs:
            nodes=[ns['Node'](i,x.copy()) for i,x in enumerate(edges)];obj=ns['Graph'](nodes)
            def valid_order(order):return len(order)==len(edges) and set(order)==set(range(len(edges))) and all(order.index(i)<order.index(j) for i,targets in enumerate(edges) for j in targets)
            cyclic=not any(valid_order(list(p)) for p in itertools.permutations(range(len(edges))))
            def semantic(result):
                if result['harness_interruption']:return False
                if cyclic:return result['exception'] is not None
                output=result['return']
                return result['exception'] is None and isinstance(output,list) and len(output)==len(nodes) and all(any(n is original for original in nodes) for n in output) and valid_order([n.id for n in output])
            def snap():return [[n.id,list(getattr(n,'out_edges',getattr(n,'in_edges',[])))] for n in nodes]
            add({'graph_edges':edges,'cyclic':cyclic},obj.topological_sort,ok('any_valid_order_or_cycle_exception'),state=snap,expected_state=[[i,e] for i,e in enumerate(edges)],predicate=semantic)
            add({'required_outgoing_attribute':edges},lambda:all(hasattr(n,'out_edges') and n.out_edges==edge for n,edge in zip(nodes,edges)),ok(True))
            for index in range(len(nodes)):
                add({'find_node':index,'graph_edges':edges},lambda:obj.find_node(index) is nodes[index],ok(True),'regression')
    elif key=='c68':
        for start,end in itertools.product([-5,0,1,2,3,10,13,17,20,31],[0,2,3,5,13,17,20,31,50]):
            ps=[n for n in range(start,end+1) if prime(n)]
            add({'inclusive_range':[start,end]},lambda:ns['sum_of_prime_products_in_range'](start,end),ok(sum(math.prod(c) for c in itertools.combinations(ps,3))))
        for n in range(9):
            ps=[x for x in range(2,100) if prime(x)][:n]
            add({'old_first_n_entry':n},lambda:ns['sum_of_prime_products'](n),ok(sum(a*b for a,b in itertools.combinations(ps,2))),'diagnostic')
    elif key=='c73':
        library=[[1],[2],[1,2],[2,1],[1,2,3],[2,3,1],[3,2,1]]
        def canonical(c):return min(tuple(c[i:]+c[:i]) for i in range(len(c)))
        arrays=[[]]+[[c] for c in library]+[[a,b] for a,b in itertools.product(library,repeat=2)]
        pairs=[(a,b) for a in arrays for b in arrays if len(a)<=1 and len(b)<=1]
        pairs += [(rng.choice(arrays),rng.choice(arrays)) for _ in range(130)]
        pairs += [([[1,2],[1,2]],[[2,1],[2,1]]),([[1],[2]],[[1],[1]])]
        for a,b in pairs:
            args=copy.deepcopy([a,b]);want=Counter(map(canonical,a))==Counter(map(canonical,b))
            add({'cycles':[a,b]},lambda:ns['permutation_equality'](*args),ok(want),state=lambda:args,expected_state=[a,b])
        for a,b in itertools.product(library,repeat=2):
            add({'cycle_helper':[a,b]},lambda:ns['cycle_equality'](a,b),ok(canonical(a)==canonical(b)),'regression')
    elif key=='c76':
        for capacity,size,count in itertools.product(range(1,7),range(4),range(6)):
            if size>capacity:continue
            obj=ns['MemoryAllocator'](capacity);allocation=obj.allocate(size);neighbor=obj.allocate(capacity-size)
            expected=['<FREE>']*capacity;cursor=0
            for values in [list(range(count)),[90,91]]:
                stored=min(len(values),size-cursor)
                expected[cursor:cursor+stored]=values[:stored];cursor+=stored
                def snap():return {'cursor':allocation.address,'size':allocation.size,'buffer':['<FREE>' if x is ns['FREE'] else x for x in obj.buffer],
                                   'shared':allocation.buffer is obj.buffer and neighbor.buffer is obj.buffer}
                add({'capacity':capacity,'allocation_size':size,'write':values},lambda:allocation.write(values),ok(None),state=snap,
                    expected_state={'cursor':cursor,'size':size,'buffer':expected.copy(),'shared':True})
            add({'allocation_exhausted':capacity},lambda:obj.allocate(1),ok(None),'regression')
    elif key=='c102':
        for size in range(6):
            for word in itertools.product(['','a','b'],repeat=size):
                compact=''.join(word);want=bool(re.fullmatch('ab*',compact))
                def accept():
                    obj=ns['DFA']()
                    for symbol in word:
                        previous=obj.current;obj.current=obj.transition(symbol)
                        if symbol=='' and obj.current!=previous:return 'empty_symbol_changed_state'
                    return obj.accepted()
                add({'word':list(word)},accept,ok(want))
        table={0:{'a':[1,2],'b':[],'':[0]},1:{'a':[],'b':[],'':[1]},2:{'a':[],'b':[2],'':[2]}}
        for current,symbol in itertools.product(range(3),['','a','b']):
            def existing():
                obj=ns['NFA']();obj.current=current;return [obj.transition(symbol),obj.current,obj.accepted()]
            add({'existing_nfa_state':current,'symbol':symbol},existing,ok([table[current][symbol],current,current in [1,2]]),'diagnostic')
    else:raise KeyError(key)
    required=[c for c in cases if c['required']]
    return dict(key=key,cases=cases,case_count=len(cases),required_case_count=len(required),
                all_passed=all(c['passed'] for c in required),censored_case_count=sum(c['censored'] for c in cases))
