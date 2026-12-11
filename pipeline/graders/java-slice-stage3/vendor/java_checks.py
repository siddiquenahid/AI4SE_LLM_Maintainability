"""Run exact Java source (or a declared verbatim slice) against local test doubles.

Uses the installed JDK 17. Writes temporary class files only; no project builds.
External doubles are contracts, not claims about full repository behavior.
"""
import json,re,subprocess,tempfile
from pathlib import Path
from common import OUT,ROOT,JDK,java_method,dump,save,sha

JSON_SUPPORT=r'''
class J {
 static java.util.Map<String,Object> obj(Object... a) { java.util.Map<String,Object> m=new java.util.LinkedHashMap<>();for(int i=0;i<a.length;i+=2)m.put((String)a[i],a[i+1]);return m; }
 static String json(Object o) {
  if(o==null)return "null";
  if(o instanceof String){String s=(String)o;return "\""+s.replace("\\","\\\\").replace("\"","\\\"").replace("\n","\\n").replace("\r","\\r").replace("\t","\\t")+"\"";}
  if(o instanceof java.util.Map){java.util.List<String> a=new java.util.ArrayList<>();for(Object e0:((java.util.Map<?,?>)o).entrySet()){java.util.Map.Entry<?,?> e=(java.util.Map.Entry<?,?>)e0;a.add(json(e.getKey())+":"+json(e.getValue()));}return "{"+String.join(",",a)+"}";}
  if(o instanceof java.lang.Iterable){java.util.List<String>a=new java.util.ArrayList<>();for(Object x:(Iterable<?>)o)a.add(json(x));return "["+String.join(",",a)+"]";}
  return o.toString();
 }
 static void emit(Object o){System.out.println(json(o));}
}
'''

PATH_DRIVER=r'''
public class Driver {
 static class Model implements org.hibernate.search.engine.mapper.model.spi.MappableTypeModel {
  final String name;Model(String n){name=n;}public boolean isSubTypeOf(org.hibernate.search.engine.mapper.model.spi.MappableTypeModel o){return this==o;}public String toString(){return name;}
 }
 static Set<String> set(String...a){return new LinkedHashSet<>(Arrays.asList(a));}
 static Object state(IndexSchemaFilter f)throws Exception{
  Field d=IndexSchemaFilter.class.getDeclaredField("remainingCompositionDepth");d.setAccessible(true);
  Field p=IndexSchemaFilter.class.getDeclaredField("explicitlyIncludedPaths");p.setAccessible(true);
  return J.obj("depth",d.get(f),"paths",new ArrayList<>(new TreeSet<>((Set<String>)p.get(f))),"excluded",f.isEveryPathExcluded(),"city",f.isPathIncluded("city"),"zip",f.isPathIncluded("zip"),"street.name",f.isPathIncluded("street.name"));
 }
 public static void main(String[]args)throws Exception{
  IndexSchemaFilter p=IndexSchemaFilter.root().composeWithNested(new Model("A"),"author.",null,set("name.first","address.city","address.zip","books.title"));
  J.emit(J.obj("case","parent","state",state(p)));
  for(int c=0;c<3;c++){
   Set<String> includes=c==0?set("city","street.name","zip.code"):c==1?null:set("street");
   Integer depth=c==2?1:null;
   IndexSchemaFilter f=p.composeWithNested(new Model("B"),"address.",depth,includes);
   J.emit(J.obj("case","child"+c,"state",state(f)));
  }
  Integer[] depths={null,-1,0,1,2};Set<String>[] sets=new Set[]{null,set(),set("a.b"),set("a","a.b","a.c"),set("b","a.b.c")};
  int n=0;
  for(Integer d:depths)for(Set<String>s:sets)for(Integer e:depths)for(Set<String>t:sets){
   Set<String>s0=s==null?null:new LinkedHashSet<>(s),t0=t==null?null:new LinkedHashSet<>(t);
   IndexSchemaFilter f=IndexSchemaFilter.root().composeWithNested(new Model("P"),"p.",d,s);
   IndexSchemaFilter g=f.composeWithNested(new Model("Q"),"a.",e,t);
   J.emit(J.obj("case","grid"+(n++),"parent_depth",d,"parent_paths",s==null?null:new ArrayList<>(s),"nested_depth",e,"nested_paths",t==null?null:new ArrayList<>(t),"state",state(g),"input_sets_unchanged",Objects.equals(s,s0)&&Objects.equals(t,t0)));
  }
 }
}
'''

TYPE_DRIVER=r'''
class Fixture<T,U extends Number> {
 List<T> single;Map<T,?> mixed;Map<T,T> repeat;Map<T,U> multi;
 Map<?,?> none;List<? extends Number> boundedWildcard;List<String> concrete;
 List<U> boundedVariable;Map<?,T> secondSlot;Map<T,? extends Number> boundedAfterVariable;Map<T,? super T> lowerAfterVariable;Map<String,T> concreteFirst;
 T[] array;U[] boundedArray;List<? super T> lowerWildcard;
}
public class Driver {
 public static void main(String[]args)throws Exception{
  org.hibernate.search.mapper.pojo.model.spi.PojoBootstrapIntrospector i=new org.hibernate.search.mapper.pojo.model.spi.PojoBootstrapIntrospector();
  TypePatternMatcherFactory factory=new TypePatternMatcherFactory(i);
  Type t=Fixture.class.getTypeParameters()[0],u=Fixture.class.getTypeParameters()[1];
  Map<String,Type> patterns=new LinkedHashMap<>();
  for(String n:new String[]{"single","mixed","repeat","multi","none","boundedWildcard","concrete","array","boundedArray","lowerWildcard","boundedVariable","secondSlot","boundedAfterVariable","lowerAfterVariable","concreteFirst"})patterns.put(n,Fixture.class.getDeclaredField(n).getGenericType());
  patterns.put("raw",String.class);patterns.put("variable",t);patterns.put("wildcard",((ParameterizedType)patterns.get("none")).getActualTypeArguments()[0]);
  for(Map.Entry<String,Type> p:patterns.entrySet())for(String e:new String[]{"T","U","String"}){
   i.calls.clear();Type extract=e.equals("T")?t:e.equals("U")?u:String.class;
   Object result=null;String error=null,message=null;
   try{result=factory.createExtractingMatcher(p.getValue(),extract).toString();}catch(Throwable x){error=x.getClass().getSimpleName();message=x.getMessage();}
   J.emit(J.obj("case",p.getKey()+"/"+e,"result",result,"exception",error,"message",message,"introspector_calls",new ArrayList<>(i.calls)));
  }
 }
}
'''

ANALYSIS_DRIVER=r'''
class ParseException extends RuntimeException {ParseException(String s){super(s);}}
class PMDException extends Exception {PMDException(String s,Throwable t){super(s,t);}}
class RuleViolation {final String label;RuleViolation(String s){label=s;}}
class RuleContext {
 String getSourceCodeFile(){return "Input.java";}
 Report getReport(){return new Report();}
}
class Report {void addRuleViolation(RuleViolation v){Driver.events.add("report:"+v.label);if(Driver.mode.equals("cached-report-fails")&&v.label.equals("B"))throw new IllegalStateException("R");}}
class Cache {
 boolean isUpToDate(String f){Driver.events.add("cache-check");return Driver.mode.startsWith("cached");}
 List<RuleViolation> getCachedViolations(String f){return Arrays.asList(new RuleViolation("A"),new RuleViolation("B"));}
 void analysisFailed(String f){Driver.events.add("analysis-failed");if(Driver.mode.equals("failure-record-fails"))throw new IllegalArgumentException("F");}
}
class Configuration {Cache getAnalysisCache(){return new Cache();}}
class Initializer {static void initialize(){Driver.events.add("initialize");}}
class RuleSets {
 boolean applies(String f){Driver.events.add("applies");return !Driver.mode.equals("not-applies");}
 void start(RuleContext c){Driver.events.add("start");if(Driver.mode.equals("start-fails"))throw new IllegalArgumentException("S");}
 void end(RuleContext c){Driver.events.add("end");if(Driver.mode.equals("parse-and-end-fail")||Driver.mode.equals("end-fails"))throw new IllegalStateException("E");}
}
public class Driver {
 static String mode;static List<String>events=new ArrayList<>();
 public static void main(String[]args)throws Exception{
  for(String m:new String[]{"success","not-applies","cached","cached-report-fails","start-fails","parse-fails","processing-fails","parse-and-end-fail","failure-record-fails","end-fails"}){
   mode=m;events.clear();String error=null,message=null,cause=null;
   try{new Processor().processSourceCode(new StringReader("x"),new RuleSets(),new RuleContext());}catch(Throwable t){error=t.getClass().getSimpleName();message=t.getMessage();cause=t.getCause()==null?null:t.getCause().getClass().getSimpleName();}
   J.emit(J.obj("case",m,"events",new ArrayList<>(events),"exception",error,"message",message,"cause",cause));
  }
 }
}
'''

VIOLATION_DRIVER=r'''
public class Driver {
 public static void main(String[]args)throws Exception{
  Method method=InlineConfigParser.class.getDeclaredMethod("setViolations",TestInputConfiguration.Builder.class,List.class,boolean.class);method.setAccessible(true);
  List<List<String>> cases=Arrays.asList(
   Arrays.asList("// violation 'base'","// 2 violations above","// filtered violation below 'hidden'","// violation below 'lower'","// 0 violations","// none"),
   Arrays.asList("// violation 'kept'","// 2147483648 violations","// violation 'unreached'"),
   Arrays.asList("// violation above","// 3 violations below","// filtered violation above 'x'","// filtered violation")
  );
  for(int n=0;n<cases.size();n++)for(boolean filtered:new boolean[]{false,true}){
   TestInputConfiguration.Builder b=new TestInputConfiguration.Builder();String error=null;
   try{method.invoke(null,b,cases.get(n),filtered);}catch(InvocationTargetException e){error=e.getCause().getClass().getSimpleName();}
   J.emit(J.obj("case",n+"/"+filtered,"lines",cases.get(n),"ordinary",b.ordinary,"filtered",b.filtered,"exception",error));
  }
 }
}
'''

TREE_DRIVER=r'''
public class Driver {
 public static void main(String[]args){
  for(boolean squeeze:new boolean[]{false,true})for(boolean delimiters:new boolean[]{false,true}){
   ToStringStyle s=new ToStringStyle();s.squeezeObjectsInList=squeeze;
   if(!delimiters){s.startObject="";s.endObject="";s.startList="";s.endList="";}
   ToStringTreeBuilder b=new ToStringTreeBuilder(s);
   b.startObject("root").startList("items").startObject().attribute("name","A").attribute("kind","B").endObject().startObject().attribute("name","C").endObject().endList().attribute("tail",7).endObject();
   J.emit(J.obj("case",squeeze+"/"+delimiters,"rendered",b.toString()));
  }
  for(int n=0;n<3;n++){
   ToStringTreeBuilder b=new ToStringTreeBuilder(new ToStringStyle());String err=null;
   try{if(n==0)b.endObject();else if(n==1)b.startList().endObject();else b.startObject().value("x").endList();}catch(Throwable t){err=t.getClass().getSimpleName()+":"+t.getMessage();}
   J.emit(J.obj("case","invalid"+n,"rendered",b.toString(),"exception",err));
  }
 }
}
'''

def bundle(pid,source):
    package=re.search(r'(?m)^package ([^;]+);',source)
    package=package[1] if package else ''
    prefix='package '+package+';\n' if package else ''
    class_name=re.search(r'(?m)^(?:public )?(?:final )?class (\w+)',source)[1]
    files={package.replace('.','/')+'/'+class_name+'.java':source}
    driver=None;extract=[]
    if pid=='swe-path-filter':
        driver=PATH_DRIVER
        files['org/hibernate/search/engine/mapper/model/spi/MappableTypeModel.java']='package org.hibernate.search.engine.mapper.model.spi; public interface MappableTypeModel {boolean isSubTypeOf(MappableTypeModel other);}'
        files['org/hibernate/search/util/SearchException.java']='package org.hibernate.search.util; public class SearchException extends RuntimeException {public SearchException(String s){super(s);}}'
    elif pid=='swe-type-pattern':
        driver=TYPE_DRIVER
        spi='org/hibernate/search/mapper/pojo/model/spi/'
        files[spi+'PojoRawTypeModel.java']='package org.hibernate.search.mapper.pojo.model.spi; public class PojoRawTypeModel<T> {public final String name;public PojoRawTypeModel(String n){name=n;}}'
        files[spi+'PojoGenericTypeModel.java']='package org.hibernate.search.mapper.pojo.model.spi; public class PojoGenericTypeModel<T> {public final String name;public PojoGenericTypeModel(String n){name=n;}}'
        files[spi+'PojoBootstrapIntrospector.java']='''package org.hibernate.search.mapper.pojo.model.spi; public class PojoBootstrapIntrospector {
 public java.util.List<String>calls=new java.util.ArrayList<>();
 public PojoRawTypeModel<?> getTypeModel(Class<?> c){calls.add("raw:"+c.getSimpleName());return new PojoRawTypeModel<>(c.getSimpleName());}
 public PojoGenericTypeModel<?> getGenericTypeModel(Class<?> c){calls.add("generic:"+c.getSimpleName());return new PojoGenericTypeModel<>(c.getSimpleName());}}'''
        files['org/hibernate/search/util/common/AssertionFailure.java']='package org.hibernate.search.util.common; public class AssertionFailure extends RuntimeException {public AssertionFailure(String s){super(s);}}'
        local='''interface TypePatternMatcher{} interface ExtractingTypePatternMatcher extends TypePatternMatcher{}
class ExactRawTypeMatcher implements TypePatternMatcher {ExactRawTypeMatcher(Object x){}}
class RawSuperTypeMatcher implements TypePatternMatcher {RawSuperTypeMatcher(Object x){}}
class ArrayElementTypeMatcher implements ExtractingTypePatternMatcher {public String toString(){return "array-element";}}
class ParameterizedTypeArgumentMatcher implements ExtractingTypePatternMatcher {final Class<?>raw;final int index;ParameterizedTypeArgumentMatcher(Class<?>r,int i){raw=r;index=i;}public String toString(){return "parameterized:"+raw.getSimpleName()+":"+index;}}
class ConstantExtractingTypePatternMatcherAdapter implements ExtractingTypePatternMatcher {final org.hibernate.search.mapper.pojo.model.spi.PojoGenericTypeModel<?> type;ConstantExtractingTypePatternMatcherAdapter(Object x,org.hibernate.search.mapper.pojo.model.spi.PojoGenericTypeModel<?> t){type=t;}public String toString(){return "constant:"+type.name;}}
'''
        files[package.replace('.','/')+'/Matchers.java']=prefix+local
    elif pid=='swe-analysis':
        package='';prefix='';driver=ANALYSIS_DRIVER
        names=['processSourceCode']
        for name in ['isCacheUpToDate','reportCachedRuleViolations','processSourceCodeWithoutCache']:
            if re.search(r'private [^\n]+\b'+name+r'\(',source):names.append(name)
        extract=[java_method(source,name,1 if name=='processSourceCode' else 0) for name in names]
        methods='\n'.join(m['text'] for m in extract)
        # Declared slice: unchanged processSource internals are a throwing collaborator.
        processor='''import java.io.*; class Processor {
 Configuration configuration=new Configuration();
 void determineLanguage(RuleContext c){Driver.events.add("determine-language");}
 void processSource(Reader r,RuleSets s,RuleContext c){Driver.events.add("process");if(Driver.mode.startsWith("parse-"))throw new ParseException("P");if(Driver.mode.equals("processing-fails")||Driver.mode.equals("failure-record-fails"))throw new IllegalArgumentException("Q");}
'''+methods+'\n}'
        files={'Processor.java':processor}
    elif pid=='swe-violations':
        driver=VIOLATION_DRIVER
        files['com/puppycrawl/tools/checkstyle/api/CheckstyleException.java']='package com.puppycrawl.tools.checkstyle.api;public class CheckstyleException extends Exception {public CheckstyleException(String s){super(s);}public CheckstyleException(String s,Throwable t){super(s,t);}}'
        stubs='''class TestInputConfiguration {static class Builder {
 java.util.List<Object>ordinary=new java.util.ArrayList<>(),filtered=new java.util.ArrayList<>();
 void addViolation(int n,String s){ordinary.add(java.util.Arrays.asList(n,s));}
 void addFilteredViolation(int n,String s){filtered.add(java.util.Arrays.asList(n,s));}
 void addChildModule(Object o){} TestInputConfiguration build(){return new TestInputConfiguration();}}}
class ModuleInputConfiguration {static class Builder {void setModuleName(String s){} void addModuleMessage(String k,String v){}void addNonDefaultProperty(String k,String v){}void addDefaultProperty(String k,String v){}Object build(){return null;}}}
'''
        files[package.replace('.','/')+'/ConfigurationStubs.java']=prefix+stubs
    elif pid=='swe-tree-indent':
        driver=TREE_DRIVER
        files['org/hibernate/search/util/common/AssertionFailure.java']='package org.hibernate.search.util.common;public class AssertionFailure extends RuntimeException{public AssertionFailure(String s){super(s);}}'
        stubs=r'''class ToStringStyle {
 String startObject="{",endObject="}",startList="[",endList="]",entrySeparator=",",nameValueSeparator="=",newline="\n",indentInObject="  ",indentInListBulletPoint="- ",indentInListNoBulletPoint="  ";
 boolean squeezeObjectsInList=true;static ToStringStyle inlineDelimiterStructure(){return new ToStringStyle();}}
interface ToStringTreeAppendable {void appendTo(ToStringTreeBuilder b);}
class StringHelper {static boolean isEmpty(String s){return s==null||s.isEmpty();}static boolean isNotEmpty(String s){return !isEmpty(s);}}
'''
        files[package.replace('.','/')+'/StyleStubs.java']=prefix+stubs
    else:raise ValueError(pid)
    files[(package.replace('.','/')+'/' if package else '')+'Driver.java']=prefix+'import java.util.*;import java.lang.reflect.*;import java.io.*;\n'+driver+JSON_SUPPORT
    return files,(package+'.' if package else '')+'Driver',extract

def observe(pid,source,retain=False,label='reference'):
    files,main,extract=bundle(pid,source)
    if retain:
        for name,body in files.items():save(f'private/java-harness/{pid}/{label}/{name}',body)
        dump(f'private/java-harness/{pid}/{label}/scope.json',{'scope':'verbatim method slice plus explicit collaborators' if extract else 'complete exact source file plus explicit external collaborators','extracted_methods':[{k:v for k,v in m.items() if k not in ['text','start','end']}|{'sha256':sha(m['text'])} for m in extract],'jdk':str(JDK),'stub_warning':'Collaborator doubles bound the evidence; these are not full repository tests.'})
    with tempfile.TemporaryDirectory(prefix='maint-java-') as t:
        p=Path(t);paths=[]
        for name,body in files.items():
            f=p/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(body);paths.append(str(f))
        try:c=subprocess.run([str(JDK/'javac'),'-encoding','UTF-8','-d',str(p/'classes'),*paths],capture_output=True,text=True,timeout=25)
        except subprocess.TimeoutExpired:return {'compile':False,'stderr':'Compilation exceeded 25 seconds','timeout':'compile'}
        if c.returncode:return {'compile':False,'stderr':c.stderr}
        try:r=subprocess.run([str(JDK/'java'),'-Xmx128m','-cp',str(p/'classes'),main],capture_output=True,text=True,timeout=15)
        except subprocess.TimeoutExpired:return {'compile':True,'run':False,'stderr':'Execution exceeded 15 seconds','timeout':'execution'}
        if r.returncode:return {'compile':True,'run':False,'stderr':r.stderr}
        return {'compile':True,'run':True,'cases':[json.loads(s) for s in r.stdout.splitlines()],'limits':{'heap_max_mb':128,'compile_wall_seconds':25,'run_wall_seconds':15},'scope':'verbatim changed-region slice' if extract else 'complete exact source with explicit test doubles'}

if __name__=='__main__':
    from common import rows
    for p in rows(OUT/'manifests/pairs.jsonl'):
        if not p['pair_id'].startswith('swe-'):continue
        results=[]
        for v,path in p['variant_paths'].items():
            r=observe(p['pair_id'],(ROOT/path).read_text(),True,v+'-r4')
            dump(f'validation/java/{p["pair_id"]}/{v}-r4.json',r);results.append(r)
        assert results[0]['compile'] and results[0].get('run'),results[0]
        assert results[1]['compile'] and results[1].get('run'),results[1]
        assert results[0]==results[1],p['pair_id']
        print(p['pair_id'],len(results[0]['cases']),'matching cases')
