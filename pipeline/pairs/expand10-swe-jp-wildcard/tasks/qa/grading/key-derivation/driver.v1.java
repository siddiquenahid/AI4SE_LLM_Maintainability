import java.io.*; import java.util.*; import java.util.function.*; import java.util.regex.*;
import java.lang.reflect.*; import java.text.*; import java.util.concurrent.*; import java.util.concurrent.atomic.*;
import java.util.stream.*; import java.sql.SQLException; import java.nio.charset.StandardCharsets;
import java.nio.file.*; import java.time.*;

@java.lang.annotation.Target({java.lang.annotation.ElementType.TYPE_USE,java.lang.annotation.ElementType.PARAMETER,java.lang.annotation.ElementType.METHOD}) @interface Nullable {}
class J {
 static List<Object> events=new ArrayList<>(); static String mode="";
 interface T { Object get() throws Throwable; }
 static Map<String,Object> obj(Object...a){Map<String,Object>r=new LinkedHashMap<>();for(int i=0;i<a.length;i+=2)r.put((String)a[i],a[i+1]);return r;}
 static Object ex(Throwable t){if(t==null)return null;List<String>s=new ArrayList<>();for(Throwable x:t.getSuppressed())s.add(x.getClass().getSimpleName());return obj("type",t.getClass().getSimpleName(),"cause",t.getCause()==null?null:t.getCause().getClass().getSimpleName(),"suppressed",s);}
 static void run(String id,T body,T state){events=new ArrayList<>();Object value=null;Throwable failure=null;try{value=body.get();}catch(Throwable x){failure=x;}Object st=null;try{st=state.get();}catch(Throwable x){st="state-error:"+x.getClass().getSimpleName();}Map<String,Object>e=failure==null?null:(Map<String,Object>)ex(failure);System.out.println(json(obj("case",id,"result",obj("value",value,"exception",failure==null?null:failure.getClass().getSimpleName(),"cause",failure==null||failure.getCause()==null?null:failure.getCause().getClass().getSimpleName(),"suppressed",failure==null?List.of():e.get("suppressed"),"events",events,"state",st),"diagnostic_message",failure==null?null:failure.getMessage())));}
 static int i(Object x){return ((Number)x).intValue();}static boolean b(Object x){return (Boolean)x;}static String s(Object x){return (String)x;}
 static String json(Object x){if(x==null)return "null";if(x instanceof String||x instanceof Character){StringBuilder b=new StringBuilder("\"");for(char c:x.toString().toCharArray()){if(c=='"'||c=='\\')b.append('\\').append(c);else if(c<32)b.append(String.format("\\u%04x",(int)c));else b.append(c);}return b.append('"').toString();}if(x instanceof Number||x instanceof Boolean)return x.toString();if(x instanceof Map){List<String>a=new ArrayList<>();for(Object entry:((Map)x).entrySet()){Map.Entry e=(Map.Entry)entry;a.add(json(e.getKey())+":"+json(e.getValue()));}return "{"+String.join(",",a)+"}";}if(x instanceof Iterable){List<String>a=new ArrayList<>();for(Object v:(Iterable)x)a.add(json(v));return "["+String.join(",",a)+"]";}if(x.getClass().isArray()){List<String>a=new ArrayList<>();for(int i=0;i<Array.getLength(x);i++)a.add(json(Array.get(x,i)));return "["+String.join(",",a)+"]";}return json(x.toString());}
}
class TypeSolver{}
class Node{Node parent;Optional<Node>getParentNode(){return Optional.ofNullable(parent);}}
abstract class Type extends Node{boolean isUnknownType(){return false;}}
abstract class ReferenceType extends Type{}
class SimpleName{final String id;SimpleName(String s){id=s;}String getId(){return id;}}
class NodeList<T> extends ArrayList<T>{}
class ClassOrInterfaceType extends ReferenceType{ClassOrInterfaceType scope;SimpleName name;NodeList<Type>args;ClassOrInterfaceType(ClassOrInterfaceType s,String n,Type...a){scope=s;name=new SimpleName(n);if(a.length>0){args=new NodeList<>();args.addAll(Arrays.asList(a));}}SimpleName getName(){return name;}Optional<ClassOrInterfaceType>getScope(){return Optional.ofNullable(scope);}Optional<NodeList<Type>>getTypeArguments(){return Optional.ofNullable(args);}}
class PrimitiveType extends Type{enum Primitive{INT,BOOLEAN}final Primitive p;PrimitiveType(Primitive x){p=x;}Primitive getType(){return p;}}
class WildcardType extends Type{ReferenceType ext,sup;WildcardType(ReferenceType e,ReferenceType s){ext=e;sup=s;}Optional<ReferenceType>getExtendedType(){return Optional.ofNullable(ext);}Optional<ReferenceType>getSuperType(){return Optional.ofNullable(sup);}public String toString(){return "wildcard-with-both-bounds";}}
class VoidType extends Type{}
class ArrayType extends ReferenceType{Type comp;ArrayType(Type c){comp=c;}Type getComponentType(){return comp;}}
class UnionType extends Type{NodeList<ReferenceType>els=new NodeList<>();NodeList<ReferenceType>getElements(){return els;}}
class VarType extends Type{}
class Expression{ResolvedType calculateResolvedType(){return null;}}
class VariableDeclarator extends Node{Optional<Expression>getInitializer(){return Optional.empty();}}
interface ResolvedType{String describe();}
class ResolvedPrimitiveType implements ResolvedType{final String n;ResolvedPrimitiveType(String s){n=s;}static ResolvedType byName(String s){J.events.add("primitive:"+s);return new ResolvedPrimitiveType(s.toLowerCase());}public String describe(){return n;}}
class ResolvedWildcard implements ResolvedType{final String kind;final ResolvedType b;ResolvedWildcard(String k,ResolvedType x){kind=k;b=x;}static final ResolvedWildcard UNBOUNDED=new ResolvedWildcard("?",null);static ResolvedWildcard extendsBound(ResolvedType t){return new ResolvedWildcard("? extends",t);}static ResolvedWildcard superBound(ResolvedType t){return new ResolvedWildcard("? super",t);}public String describe(){return b==null?kind:kind+" "+b.describe();}}
class ResolvedVoidType implements ResolvedType{static final ResolvedVoidType INSTANCE=new ResolvedVoidType();public String describe(){return "void";}}
class ResolvedArrayType implements ResolvedType{final ResolvedType c;ResolvedArrayType(ResolvedType x){c=x;}public String describe(){return c.describe()+"[]";}}
class ResolvedUnionType implements ResolvedType{final List<ResolvedType>e;ResolvedUnionType(List<ResolvedType>x){e=x;}public String describe(){return e.stream().map(ResolvedType::describe).collect(Collectors.joining(" | "));}}
interface ResolvedTypeDeclaration{boolean isTypeParameter();String getQualifiedName();}
interface ResolvedReferenceTypeDeclaration extends ResolvedTypeDeclaration{}
interface ResolvedTypeParameterDeclaration extends ResolvedTypeDeclaration{}
class ClassDecl implements ResolvedReferenceTypeDeclaration{final String q;ClassDecl(String s){q=s;}public boolean isTypeParameter(){return false;}public String getQualifiedName(){return q;}}
class ParamDecl implements ResolvedTypeParameterDeclaration{final String q;ParamDecl(String s){q=s;}public boolean isTypeParameter(){return true;}public String getQualifiedName(){return q;}}
class JavaParserTypeVariableDeclaration implements ResolvedTypeDeclaration{final String q;JavaParserTypeVariableDeclaration(String s){q=s;}public boolean isTypeParameter(){return true;}public String getQualifiedName(){return q;}ResolvedTypeParameterDeclaration asTypeParameter(){J.events.add("as-type-parameter:"+q);return new ParamDecl(q);}}
class ResolvedTypeVariable implements ResolvedType{final ResolvedTypeParameterDeclaration d;ResolvedTypeVariable(ResolvedTypeParameterDeclaration x){d=x;}public String describe(){return d.getQualifiedName();}}
class ReferenceTypeImpl implements ResolvedType{final ResolvedReferenceTypeDeclaration d;final List<ResolvedType>ps;ReferenceTypeImpl(ResolvedReferenceTypeDeclaration x,List<ResolvedType>p,TypeSolver s){d=x;ps=p;}public String describe(){return d.getQualifiedName()+(ps.isEmpty()?"":"<"+ps.stream().map(ResolvedType::describe).collect(Collectors.joining(", "))+">");}}
class SymbolReference<T>{final T d;SymbolReference(T x){d=x;}boolean isSolved(){return d!=null;}T getCorrespondingDeclaration(){if(d==null)throw new IllegalStateException();return d;}}
class UnsolvedSymbolException extends RuntimeException{UnsolvedSymbolException(String n){super(n);}}
class Context{final Map<String,ResolvedTypeDeclaration>m=new HashMap<>();SymbolReference<ResolvedTypeDeclaration>solveType(String n){J.events.add("solve:"+n);return new SymbolReference<>(m.get(n));}}
public class JavaParserFacade{
TypeSolver typeSolver=new TypeSolver();
    private String qName(ClassOrInterfaceType classOrInterfaceType) {
        String name = classOrInterfaceType.getName().getId();
        if (classOrInterfaceType.getScope().isPresent()) {
            return qName(classOrInterfaceType.getScope().get()) + "." + name;
        }
        return name;
    }
    protected ResolvedType convertToUsage(Type type, Context context) {
        if (context == null) {
            throw new NullPointerException("Context should not be null");
        }
        if (type instanceof ClassOrInterfaceType) {
            return convertToUsage((ClassOrInterfaceType) type, context);
        } else if (type instanceof PrimitiveType) {
            return ResolvedPrimitiveType.byName(((PrimitiveType) type).getType().name());
        } else if (type instanceof WildcardType) {
            return convertToUsage((WildcardType) type, context);
        } else if (type instanceof VoidType) {
            return ResolvedVoidType.INSTANCE;
        } else if (type instanceof ArrayType) {
            ArrayType jpArrayType = (ArrayType) type;
            return new ResolvedArrayType(convertToUsage(jpArrayType.getComponentType(), context));
        } else if (type instanceof UnionType) {
            UnionType unionType = (UnionType) type;
            return new ResolvedUnionType(unionType.getElements().stream().map(el -> convertToUsage(el, context)).collect(Collectors.toList()));
        } else if (type instanceof VarType) {
            Node parent = type.getParentNode().get();
            if (!(parent instanceof VariableDeclarator)) {
                throw new IllegalStateException("Trying to resolve a `var` which is not in a variable declaration.");
            }
            final VariableDeclarator variableDeclarator = (VariableDeclarator) parent;
            return variableDeclarator.getInitializer()
                    .map(Expression::calculateResolvedType)
                    .orElseThrow(() -> new IllegalStateException("Cannot resolve `var` which has no initializer."));
        } else {
            throw new UnsupportedOperationException(type.getClass().getCanonicalName());
        }
    }
    protected ResolvedType convertToUsage(ClassOrInterfaceType classOrInterfaceType, Context context) {
        String name = qName(classOrInterfaceType);
        SymbolReference<ResolvedTypeDeclaration> ref = context.solveType(name);
        if (!ref.isSolved()) {
            throw new UnsolvedSymbolException(name);
        }
        ResolvedTypeDeclaration typeDeclaration = ref.getCorrespondingDeclaration();
        List<ResolvedType> typeParameters = Collections.emptyList();
        if (classOrInterfaceType.getTypeArguments().isPresent()) {
            typeParameters = classOrInterfaceType.getTypeArguments().get().stream().map((pt) -> convertToUsage(pt, context)).collect(Collectors.toList());
        }
        if (typeDeclaration.isTypeParameter()) {
            if (typeDeclaration instanceof ResolvedTypeParameterDeclaration) {
                return new ResolvedTypeVariable((ResolvedTypeParameterDeclaration) typeDeclaration);
            } else {
                JavaParserTypeVariableDeclaration javaParserTypeVariableDeclaration = (JavaParserTypeVariableDeclaration) typeDeclaration;
                return new ResolvedTypeVariable(javaParserTypeVariableDeclaration.asTypeParameter());
            }
        } else {
            return new ReferenceTypeImpl((ResolvedReferenceTypeDeclaration) typeDeclaration, typeParameters, typeSolver);
        }
    }
    protected ResolvedType convertToUsage(WildcardType wildcardType, Context context) {
        if (wildcardType.getExtendedType().isPresent() && !wildcardType.getSuperType().isPresent()) {
            return ResolvedWildcard.extendsBound(convertToUsage(wildcardType.getExtendedType().get(), context)); // removed (ReferenceTypeImpl)
        } else if (!wildcardType.getExtendedType().isPresent() && wildcardType.getSuperType().isPresent()) {
            return ResolvedWildcard.superBound(convertToUsage(wildcardType.getSuperType().get(), context)); // removed (ReferenceTypeImpl)
        } else if (!wildcardType.getExtendedType().isPresent() && !wildcardType.getSuperType().isPresent()) {
            return ResolvedWildcard.UNBOUNDED;
        } else {
            throw new UnsupportedOperationException(wildcardType.toString());
        }
    }
static final Object[][]C={new Object[]{"? extends String"},new Object[]{"? super Integer"},new Object[]{"?"},new Object[]{"? extends A super B"},new Object[]{"List<? extends Number[]>"},new Object[]{"? extends Missing"},new Object[]{"Map<?,? super T>"},new Object[]{"? extends Outer.Inner"},new Object[]{"? super int[]"}};
public static void main(String[]argv)throws Exception{for(int q=0;q<C.length;q++){final Object[]c=C[q];final String id="c"+q;Context ctx=new Context();ctx.m.put("String",new ClassDecl("java.lang.String"));ctx.m.put("Integer",new ClassDecl("java.lang.Integer"));ctx.m.put("Number",new ClassDecl("java.lang.Number"));ctx.m.put("List",new ClassDecl("java.util.List"));ctx.m.put("Map",new ClassDecl("java.util.Map"));ctx.m.put("Outer.Inner",new ClassDecl("pkg.Outer.Inner"));ctx.m.put("T",new JavaParserTypeVariableDeclaration("T"));ctx.m.put("U",new ParamDecl("U"));
String n=J.s(c[0]);Function<String,ClassOrInterfaceType>t=s->new ClassOrInterfaceType(null,s);JavaParserFacade x=new JavaParserFacade();
Type ty=switch(n){
 case "String"->t.apply("String");
 case "missing"->t.apply("Missing");
 case "List<String>"->new ClassOrInterfaceType(null,"List",t.apply("String"));
 case "T"->t.apply("T");
 case "U"->t.apply("U");
 case "T<String>"->new ClassOrInterfaceType(null,"T",t.apply("String"));
 case "List<Missing>"->new ClassOrInterfaceType(null,"List",t.apply("Missing"));
 case "Outer.Inner<int[]>"->new ClassOrInterfaceType(t.apply("Outer"),"Inner",new ArrayType(new PrimitiveType(PrimitiveType.Primitive.INT)));
 case "Map<U,List<T>>"->new ClassOrInterfaceType(null,"Map",t.apply("U"),new ClassOrInterfaceType(null,"List",t.apply("T")));
 case "? extends String"->new WildcardType(t.apply("String"),null);
 case "? super Integer"->new WildcardType(null,t.apply("Integer"));
 case "?"->new WildcardType(null,null);
 case "? extends A super B"->new WildcardType(t.apply("A"),t.apply("B"));
 case "List<? extends Number[]>"->new ClassOrInterfaceType(null,"List",new WildcardType(new ArrayType(t.apply("Number")),null));
 case "? extends Missing"->new WildcardType(t.apply("Missing"),null);
 case "Map<?,? super T>"->new ClassOrInterfaceType(null,"Map",new WildcardType(null,null),new WildcardType(null,t.apply("T")));
 case "? extends Outer.Inner"->new WildcardType(new ClassOrInterfaceType(t.apply("Outer"),"Inner"),null);
 case "? super int[]"->new WildcardType(null,new ArrayType(new PrimitiveType(PrimitiveType.Primitive.INT)));
 default->throw new IllegalArgumentException(n);};
J.run(id,()->x.convertToUsage(ty,ctx).describe(),()->null);}}
}