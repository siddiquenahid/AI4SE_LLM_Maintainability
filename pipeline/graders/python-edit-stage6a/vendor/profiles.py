"""Finite observations with expectations authored from task rules, not reference execution."""
import ast
import copy
import itertools
import math
import random
import re
from typing import get_args

def capture(fn):
    try:return {'return':fn(),'exception':None}
    except Exception as e:return {'return':None,'exception':{'class':type(e).__name__,'message':str(e)}}

def ok(value):return {'return':value,'exception':None}
def error(name):return {'return':None,'exception':{'class':name}}

def normalize(value, messages=True):
    if isinstance(value,dict):return {k:normalize(v,messages) for k,v in value.items() if messages or k!='message'}
    if isinstance(value,(tuple,list)):return [normalize(v,messages) for v in value]
    if isinstance(value,str):return re.sub(r'0x[0-9a-fA-F]+','<object-address>',value)
    return value

def equal(a,b):
    a,b=normalize(a,False),normalize(b,False)
    def same(x,y):
        if isinstance(x,(int,float)) and not isinstance(x,bool) and isinstance(y,(int,float)) and not isinstance(y,bool):
            if isinstance(x,int) and isinstance(y,int):return x==y
            return math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-9)
        if type(x)!=type(y):return False
        if isinstance(x,dict):return x.keys()==y.keys() and all(same(x[k],y[k]) for k in x)
        if isinstance(x,list):return len(x)==len(y) and all(same(u,v) for u,v in zip(x,y))
        return x==y
    return same(a,b)

def observe(key, source):
    ns={'__name__':'__study_candidate__'}
    exec(compile(source,'candidate.py','exec'),ns)
    cases=[]
    def add(inputs,fn,expected,category='targeted',state=lambda:None,expected_state=None):
        actual={'outcome':capture(fn),'state':capture(state)}
        wanted={'outcome':expected,'state':ok(expected_state)}
        cases.append(dict(case_id=f'{key}-{len(cases):04}',category=category,required=category!='diagnostic',
                          input=inputs,observed=actual,expected=wanted,passed=equal(actual,wanted)))
    rng=random.Random(60113)

    if key=='c12':
        def make(values):
            result=ns['Empty']()
            for x in reversed(values):result=ns['Cons'](x,result)
            return result
        def values(node):
            if node is None:return None
            result=[]
            for _ in range(100):
                if isinstance(node,ns['Empty']):return result
                result.append(node.first);node=node.rest
            raise ValueError('unexpected cycle or oversized list')
        def identity_state(node):
            result=[]
            for _ in range(100):
                if isinstance(node,ns['Empty']):return result
                result.append(node.first);node=node.rest
            return 'cycle'
        def links(node):
            result=[]
            while isinstance(node,ns['Cons']):result.append((node,node.rest));node=node.rest
            return result
        def unchanged(node,previous):
            return {'values':identity_state(node),'original_links_preserved':all(n.rest is tail for n,tail in previous)}
        inputs=[list(x) for n in range(5) for x in itertools.product([-1,0,2],repeat=n)]
        for xs in inputs:
            for target in [-1,0,2,9]:
                node=make(xs);previous=links(node);want=xs.copy()
                if target in want:want.remove(target)
                add({'values':xs,'remove':target},lambda:values(node.remove(element=target)),ok(want),
                    state=lambda:unchanged(node,previous),expected_state={'values':xs,'original_links_preserved':True})
            node=make(xs);previous=links(node)
            add({'values':xs,'method':'sort'},lambda:values(node.sort()),ok(sorted(xs)),'regression',
                state=lambda:unchanged(node,previous),expected_state={'values':xs,'original_links_preserved':True})
        for xs in [[],[-1],[0,2],[-1,0,0,2]]:
            for x in [-2,0,3]:
                node=make(xs);previous=links(node)
                add({'sorted_values':xs,'insert':x},lambda:values(node.insert(element=x)),ok(sorted(xs+[x])),'regression',
                    state=lambda:unchanged(node,previous),expected_state={'values':xs,'original_links_preserved':True})

    elif key=='c14':
        def data(n,m,offset):return [[offset+i*3-j for j in range(m)] for i in range(n)]
        for n,m,a,b in itertools.product(range(1,4),repeat=4):
            for op in ['add','subtract']:
                x=data(n,m,0);y=data(a,b,7);left=ns['Matrix'](copy.deepcopy(x));right=ns['Matrix'](copy.deepcopy(y))
                same=n==a and m==b
                expected=ok([[u+v if op=='add' else u-v for u,v in zip(rx,ry)] for rx,ry in zip(x,y)]) if same else error('ValueError')
                add({'left':x,'right':y,'method':op},lambda:getattr(left,op)(right).matrix,expected,
                    'regression' if same else 'targeted',state=lambda:[left.matrix,right.matrix],expected_state=[x,y])
            probe=ns['Matrix'](x)
            def helper():
                fn=getattr(probe,'same_size',None) or ns.get('same_size')
                return fn(x,y)
            add({'same_size':[x,y]},helper,ok(same))
        for n,m in itertools.product(range(1,5),repeat=2):
            x=data(n,m,2);obj=ns['Matrix'](copy.deepcopy(x))
            add({'transpose':x},lambda:obj.transpose().matrix,ok([list(row) for row in zip(*x)]),'regression',
                state=lambda:obj.matrix,expected_state=x)

    elif key=='c19':
        factors={'FourWayIntersection':1.2,'TIntersection':1.1,'Roundabout':0.7}
        def make(spec):
            if spec is None:return None
            name,pop,traffic,kind,left,right=spec
            return ns['CityIntersection'](make(left),make(right),ns['City'](name,pop,traffic),kind)
        def expect(spec,out=None):
            if out is None:out={}
            if spec:
                name,pop,traffic,kind,left,right=spec
                out[name]={'type':kind,'traffic_volume':pop*traffic*factors[kind]}
                expect(left,out);expect(right,out)
            return out
        def snap(node):
            if node is None:return None
            return [node.city.name,node.city.population,node.city.traffic,node.type,snap(node.intersection1),snap(node.intersection2)]
        trees=[]
        for kind in factors:
            trees.append(['A',100,0.5,kind,None,None])
        for i in range(30):
            kinds=list(factors)
            left=['repeat' if i%2==0 else 'L',100+i,0.25,kinds[i%3],None,None]
            right=['repeat' if i%2==0 else 'R',300+i,0.75,kinds[(i+1)%3],None,None]
            trees.append(['root',200+i,0.5,kinds[(i+2)%3],left,right])
        trees.append(['root',10,0.5,'Roundabout',trees[8],trees[12]])
        for spec in trees:
            root=make(spec);visitor=ns['TrafficAnalysisVisitor']()
            def invoke():
                value=root.accept(visitor)
                return {'return':value,'data':visitor.traffic_data,'insertion_order':list(visitor.traffic_data)}
            want=expect(spec)
            add({'intersection_tree':spec},invoke,ok({'return':None,'data':want,'insertion_order':list(want)}),
                'regression' if spec[3]!='Roundabout' and spec[4] is None else 'targeted',state=lambda:snap(root),expected_state=spec)
        for method,kind in [('analyze_four_way_intersection','FourWayIntersection'),('analyze_t_intersection','TIntersection')]:
            spec=['leaf',80,0.25,kind,None,None];root=make(spec);visitor=ns['TrafficAnalysisVisitor']()
            def invoke():
                value=getattr(visitor,method)(root)
                return [value,visitor.traffic_data]
            add({'public_method':method},invoke,ok([None,expect(spec)]),'regression')
        add({'type_alias':'Roundabout'},lambda:'Roundabout' in get_args(ns['IntersectionType']),ok(True))

    elif key=='c51':
        # DSL: [manager_name, children], with strings representing ICs.
        trees=[['CEO',[]],['CEO',['Alice','Bob']],['CEO',[['M',['Alice','Bob']],'Alice']],
               ['CEO',[['M',[['N',['Alice','Bob']], 'Alice']],['M',['Alice']]]],
               ['root',[['X',[['Y',[['Z',['leaf']]]]]]]]]
        def make(spec):
            return ns['IC'](spec) if isinstance(spec,str) else ns['Manager'](spec[0],[make(c) for c in spec[1]])
        def snap(node):
            return [node.name,[snap(c) for c in node.team]] if isinstance(node,ns['Manager']) else node.name
        def oracle(spec,target,n):
            found=[]
            def walk(node,path):
                name=node if isinstance(node,str) else node[0]
                if name==target and len(path)>=n:found.append(path[-n])
                if isinstance(node,list):
                    for child in node[1]:walk(child,path+[name])
            walk(spec,[])
            return sorted(set(found))
        for spec,target,n in itertools.product(trees,['CEO','M','N','Alice','Bob','leaf','missing'],[1,2,3,4,5]):
            root=make(spec)
            add({'hierarchy':spec,'name':target,'depth':n},lambda:root.find_manager_n(name=target,n=n),ok(oracle(spec,target,n)),
                state=lambda:snap(root),expected_state=spec)
            if n==2:
                add({'hierarchy':spec,'name':target,'old_entry':'find_managers_manager'},
                    lambda:root.find_managers_manager(name=target),ok(oracle(spec,target,2)),'diagnostic',
                    state=lambda:snap(root),expected_state=spec)
        for n in [-1,0]:
            root=make(trees[2]);add({'invalid_depth':n},lambda:root.find_manager_n('Alice',n),error('AssertionError'))
        child=ns['Manager']('M',[ns['IC']('Alice')]);root=ns['Manager']('CEO',[child,child])
        add({'shared_manager_reference':True,'depth':1},lambda:root.find_manager_n('Alice',1),ok(['M']))
        add({'shared_manager_reference':True,'depth':2},lambda:root.find_manager_n('Alice',2),ok(['CEO']))

    elif key=='c101':
        def make(h):return ns['House'](tuple(h[0]),h[1],h[2])
        def snapshot(houses):return [[list(h.location),h.bedrooms,h.bathrooms] for h in houses]
        def price(h,others):
            # Independent ordered selection by squared distance; sqrt is monotone here.
            indices=sorted(range(len(others)),key=lambda i:(h[0][0]-others[i][0][0])**2+(h[0][1]-others[i][0][1])**2)[:5]
            return sum(10000*(2*others[i][1]+others[i][2]) for i in indices)/len(indices)
        neighborhoods=[]
        for size in [1,2,3,5,6,8,10]:
            for _ in range(5):neighborhoods.append([[[rng.randrange(-20,21),rng.randrange(-20,21)],rng.randrange(1,7),rng.randrange(1,5)] for _ in range(size)])
        for specs in neighborhoods:
            own=[[13,-9],3,2];others=[make(s) for s in specs];house=make(own)
            ordered=sorted(range(len(specs)),key=lambda i:abs(price(specs[i],specs)-price(own,specs)))[:5]
            want=[sum(specs[i][0][axis] for i in ordered)/len(ordered) for axis in [0,1]]
            add({'receiver':own,'others':specs,'method':'estimate_location'},lambda:house.estimate_location(others),ok(want),
                state=lambda:snapshot([house]+others),expected_state=[own]+specs)
            add({'receiver':own,'others':specs,'method':'estimate_price'},lambda:house.estimate_price(others),ok(price(own,specs)),'regression',
                state=lambda:snapshot([house]+others),expected_state=[own]+specs)
            other=others[0]
            dist=math.hypot(own[0][0]-specs[0][0][0],own[0][1]-specs[0][0][1])
            add({'receiver':own,'other':specs[0],'method':'distance_to'},lambda:house.distance_to(other),ok(dist),'regression')
        house=make([[0,0],1,1])
        add({'existing_price_empty_input':[]},lambda:house.estimate_price([]),error('ZeroDivisionError'),'regression')

    elif key=='c72':
        def cycles(permutation,start):
            # Independent orbit construction with a dictionary keyed by public labels.
            successor=dict(zip(range(start,start+len(permutation)),permutation))
            remaining=set(successor);result=[]
            while remaining:
                first=min(remaining);group=[first];current=successor[first]
                while current!=first:
                    group.append(current);current=successor[current]
                result.append(group);remaining.difference_update(group)
            return result
        for size in range(6):
            for p in itertools.permutations(range(1,size+1)):
                xs=list(p)
                add({'one_based_permutation':list(p)},lambda:ns['find_cycles'](xs),ok(cycles(p,1)),
                    state=lambda:xs.copy(),expected_state=list(p))
                zero=[x-1 for x in p]
                add({'existing_zero_based_permutation':zero.copy()},lambda:ns['find_cycles'](zero),ok(cycles(zero,0)),
                    'diagnostic',state=lambda:zero.copy(),expected_state=[x-1 for x in p])

    elif key=='c79':
        def encode(n,bases,letters):
            chars=[]
            for place in itertools.count():
                if n<=0:break
                base=bases[place%len(bases)]
                digit=(n-1)%base;n=(n-1)//base
                chars.append(chr(letters[place%len(letters)]+digit))
            return ''.join(reversed(chars))
        numbers=list(range(100))+[259,260,261,2599,2600,2601,23623,10**6,10**12,10**18]
        numbers += [rng.randrange(1,10**16) for _ in range(70)]
        for n in numbers:
            encoder=ns['UpperAlphaNumericEncoder']()
            add({'mixed_radix_input':n},lambda:encoder.encode(n=n),ok(encode(n,[26,10,10],[65,48,48])),
                'regression' if n<=260 else 'targeted',state=lambda:vars(encoder).copy(),expected_state={})
            for cls,offset in [('LowerAlphaEncoder',97),('UpperAlphaEncoder',65)]:
                encoder=ns[cls]()
                add({'unchanged_encoder':cls,'input':n},lambda:encoder.encode(n=n),ok(encode(n,[26],[offset])),'regression')

    elif key=='c81':
        values=[[],[1],[1,2],[1,2,1],[-1,0,-1,2]]
        values += [[rng.randrange(-2,4) for _ in range(rng.randrange(3,12))] for _ in range(35)]
        def snap(root):
            vals=[];node=root.head
            for _ in range(100):
                if node is None:return vals
                vals.append(node.value);node=node.next
            return 'cycle'
        for xs,target in itertools.product(values,[-2,-1,0,1,2,3,8]):
            obj=ns['LinkedList']()
            for x in xs:obj.add(x)
            stored=[];node=obj.head
            while node:stored.append(node);node=node.next
            head=obj.head;links=[node.next for node in stored]
            def find_state():
                return {'values':snap(obj),'head_preserved':obj.head is head,
                        'original_links_preserved':all(node.next is after for node,after in zip(stored,links))}
            def find():
                result=obj.find(value=target)
                if result is None:return None
                return next((i for i,n in enumerate(stored) if result is n),'not-an-existing-node')
            want=xs.index(target) if target in xs else None
            add({'list':xs,'find':target},find,ok(want),state=find_state,
                expected_state={'values':xs,'head_preserved':True,'original_links_preserved':True})
            after=xs.copy()
            if target in after:after.remove(target)
            add({'list':xs,'delete':target},lambda:obj.delete(value=target),ok(None),'regression',
                state=lambda:snap(obj),expected_state=after)

    elif key=='c87':
        for count in range(5):
            for annotations in itertools.product([None,'int','str','bool'],repeat=count):
                labels=[f'a{i}'+('' if t is None else ': '+t) for i,t in enumerate(annotations)]
                code='def example('+', '.join(labels)+') -> str:\n    """A function.\n\n    Details.\n    """\n    return ""\n'
                want=[['example('+', '.join(labels)+'): str','A function.\n\nDetails.']]
                add({'python_source':code},lambda:ns['build_documentation'](code),ok(want),
                    'regression' if count==0 else 'targeted')
        code='def outer(x: int):\n    """Outer."""\n    def inner(y):\n        pass\n    return x\n\ndef sibling(z: bool) -> int:\n    return 0\n'
        add({'python_source':code},lambda:ns['build_documentation'](code),
            ok([['outer(x: int): None','Outer.'],['sibling(z: bool): int',''],['inner(y): None','']]))
        add({'invalid_python':'def ('},lambda:ns['build_documentation']('def ('),error('SyntaxError'),'regression')

    elif key=='c104':
        # DSL [name, content] is a regular file; [name, [children...]] is a directory.
        trees=[['empty',[]],['file','a'],['root',[['a','one'],['b','two']]],
               ['root',[['empty',[]],['nested',[['a','one'],['deeper',[['b','two']]]]],['c','three']]]]
        def random_tree(depth,label):
            if depth==0 or rng.randrange(3)==0:return [label,'value-'+str(rng.randrange(20))]
            return [label,[random_tree(depth-1,label+str(i)) for i in range(rng.randrange(4))]]
        fixed_deep=trees[-1]
        trees += [random_tree(4,'root'+str(i)) for i in range(25)]
        def make(spec):
            name,payload=spec
            return ns['RegularFile'](name,0o640,'owner',payload) if isinstance(payload,str) else ns['Directory'](name,0o750,'owner',[make(s) for s in payload])
        def snap(obj):
            return dict(kind=type(obj).__name__,name=obj.name,permissions=obj.permissions,owner=obj.owner,
                        content=obj.content if hasattr(obj,'content') else [snap(c) for c in obj.files])
        def shape(spec,transform_content=lambda x:x,transform_name=lambda x:x):
            name,payload=spec
            return dict(kind='RegularFile' if isinstance(payload,str) else 'Directory',name=transform_name(name),permissions=0o640 if isinstance(payload,str) else 0o750,owner='owner',
                        content=transform_content(payload) if isinstance(payload,str) else [shape(c,transform_content,transform_name) for c in payload])
        def leaf_contents(spec):
            return [spec[1]] if isinstance(spec[1],str) else sum([leaf_contents(c) for c in spec[1]],[])
        def names(spec):return [spec[0]] if isinstance(spec[1],str) else [spec[0]]+sum([names(c) for c in spec[1]],[])
        for spec,mode in itertools.product(trees,['upper','bracket','identity']):
            tree=make(spec);events=[]
            def callback(content):
                events.append(content if isinstance(content,str) else {'unexpected_type':type(content).__name__})
                return content.upper() if mode=='upper' else '['+content+']' if mode=='bracket' else content
            def invoke():
                result=tree.map_content(callback)
                return {'tree':snap(result),'new_root':result is not tree}
            fn={'upper':str.upper,'bracket':lambda x:'['+x+']','identity':lambda x:x}[mode]
            add({'tree':spec,'map_content':mode},invoke,ok({'tree':shape(spec,fn),'new_root':True}),state=lambda:{'input_after':snap(tree),'callback_arguments':events},
                expected_state={'input_after':shape(spec),'callback_arguments':leaf_contents(spec)})
        for spec in trees:
            tree=make(spec);events=[]
            def callback(file):events.append(file.name);file.name=file.name.upper()
            add({'tree':spec,'map_files':'uppercase_names'},lambda:tree.map_files(callback),ok(None),
                state=lambda:{'tree':snap(tree),'events':events},expected_state={'tree':shape(spec,transform_name=str.upper),'events':names(spec)})
        spec=fixed_deep;tree=make(spec);events=[]
        def fails(content):
            events.append(content if isinstance(content,str) else {'unexpected_type':type(content).__name__})
            if content=='two':raise RuntimeError('callback stopped')
            return content.upper()
        add({'tree':spec,'content_callback_raises_at':'two'},lambda:tree.map_content(fails),error('RuntimeError'),
            state=lambda:{'input_after':snap(tree),'events':events},expected_state={'input_after':shape(spec),'events':['one','two']})
        tree=make(spec);events=[]
        def file_fails(file):
            events.append(file.name);file.name=file.name.upper()
            if len(events)==4:raise RuntimeError('fourth visit stopped')
        expected=shape(spec)
        # Preorder of the fixed tree: root, empty, nested, a, deeper, b, c.
        expected['name']='ROOT';expected['content'][0]['name']='EMPTY'
        expected['content'][1]['name']='NESTED';expected['content'][1]['content'][0]['name']='A'
        add({'tree':spec,'file_callback_raises_on_visit':4},lambda:tree.map_files(file_fails),error('RuntimeError'),
            state=lambda:{'input_after':snap(tree),'events':events},expected_state={'input_after':expected,'events':['root','empty','nested','a']})
        for permissions in [-1,0o1000]:
            add({'invalid_permissions':permissions},lambda:ns['RegularFile']('x',permissions,'u','x'),error('AssertionError'),'regression')
    else:raise KeyError(key)
    required=[c for c in cases if c['required']]
    return dict(key=key,cases=cases,case_count=len(cases),required_case_count=len(required),
                all_passed=all(c['passed'] for c in required),
                targeted_passed=all(c['passed'] for c in required if c['category']=='targeted'),
                regression_passed=all(c['passed'] for c in required if c['category']=='regression'))
