"""Trusted fixture worker: bounded CPU/wall via parent; no arbitrary-code isolation claim."""
import ast,copy,json,math,resource,sys,textwrap,traceback
resource.setrlimit(resource.RLIMIT_CPU,(6,7))
class BudgetExceeded(BaseException):pass

def norm(x):
 if x is None or isinstance(x,(str,bool,int)):return x
 if isinstance(x,float):return x if math.isfinite(x) else {'float':str(x)}
 if isinstance(x,tuple):return {'tuple':[norm(v) for v in x]}
 if isinstance(x,list):return [norm(v) for v in x]
 if isinstance(x,set):return {'set':sorted([norm(v) for v in x],key=lambda v:json.dumps(v,sort_keys=True))}
 if isinstance(x,dict):return {'dict':sorted([[norm(k),norm(v)] for k,v in x.items()],key=lambda v:json.dumps(v[0],sort_keys=True))}
 raise TypeError('Unsupported observation '+type(x).__name__)

def main():
 payload=json.load(open(sys.argv[1]));code=open(payload['source']).read();ns={'__name__':'candidate'};exec(compile(code,'<candidate>','exec'),ns);results=[]
 if payload.get('test'):
  try:
   exec(payload['test'],ns)
   if payload.get('check'):ns['check'](ns[payload['entry']])
   tests={'passed':True}
  except BaseException as e:tests={'passed':False,'exception':type(e).__name__,'message':str(e)}
 else:tests={'passed':True,'status':'no supplied assertion script'}
 contract=payload.get('contract')
 if contract:
  fn=next(n for n in ast.parse(code).body if isinstance(n,ast.FunctionDef) and n.name==payload['entry']);fn=copy.deepcopy(fn);fn.name='_validate_contract';fn.decorator_list=[];fn.body=ast.parse(textwrap.dedent(contract)).body or [ast.Pass()];exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),'<contract>','exec'),ns)
 for case in payload['cases']:
  args=copy.deepcopy(case.get('args',[]));steps=[0]
  def trace(frame,event,arg):
   if event=='line' and frame.f_code.co_filename in ['<candidate>','<probe>']:
    steps[0]+=1
    if steps[0]>60000:raise BudgetExceeded()
   return trace
  if contract:
   try:ns['_validate_contract'](*args)
   except BaseException as e:results.append(dict(id=case['id'],invalid_contract=True,error=type(e).__name__));continue
  value=None;err=None;censored=False;sys.settrace(trace)
  try:
   if 'probe' in case:
    exec(compile(case['probe'],'<probe>','exec'),ns);value=ns['_result']
   else:value=ns[payload['entry']](*args)
  except BaseException as e:err=type(e).__name__;censored=isinstance(e,BudgetExceeded)
  finally:sys.settrace(None)
  results.append(dict(id=case['id'],input=case.get('args',case.get('probe')),observed=dict(value=norm(value),exception=err,arguments_after=norm(args)),censored=censored,line_events=steps[0]))
 print(json.dumps(dict(tests=tests,cases=results)))
if __name__=='__main__':
 try:main()
 except BaseException as e:print(json.dumps(dict(initialization_error=type(e).__name__,message=str(e))));sys.exit(1)
