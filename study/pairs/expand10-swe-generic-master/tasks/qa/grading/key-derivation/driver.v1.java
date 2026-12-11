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
class Holder<T>{List<String>a;Map<Integer,String>b;List<List<String>>c;List d;List<? extends Number>f;T g;List<int[]>h;List<String>[]k;Map.Entry<Long,String>l;}
public class GenericMaster{

    public Class<?> getGenericType(Field field) {
        Type generic = field.getGenericType();
        return getaClass(generic);
    }
    private Class<?> getaClass(Type generic) {
        if (generic instanceof ParameterizedType) {
            Type actual = ((ParameterizedType) generic).getActualTypeArguments()[0];
            if (actual instanceof Class) {
                return (Class<?>) actual;
            } else if (actual instanceof ParameterizedType) {
                // in case of nested generics we don't go deep
                return (Class<?>) ((ParameterizedType) actual).getRawType();
            }
        }

        return Object.class;
    }
static final Object[][]C={new Object[]{"a"},new Object[]{"b"},new Object[]{"c"},new Object[]{"d"},new Object[]{"f"},new Object[]{"g"},new Object[]{"h"},new Object[]{"k"},new Object[]{"l"},new Object[]{"null"}};
public static void main(String[]argv)throws Exception{for(int q=0;q<C.length;q++){final Object[]c=C[q];final String id="c"+q;GenericMaster x=new GenericMaster();String n=J.s(c[0]);J.run(id,()->{Field f=n.equals("null")?null:Holder.class.getDeclaredField(n);return x.getGenericType(f).getSimpleName();},()->null);}}
}