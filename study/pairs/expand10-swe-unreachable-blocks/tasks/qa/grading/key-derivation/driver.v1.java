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
class BlockNode{final String id;final List<BlockNode>preds=new ArrayList<>(),succs=new ArrayList<>();final List<String>insns=new ArrayList<>();BlockNode(String i,int n){id=i;for(int k=0;k<n;k++)insns.add(i+k);}List<BlockNode>getPredecessors(){return preds;}List<BlockNode>getSuccessors(){return succs;}List<String>getInstructions(){return insns;}public String toString(){return id;}}
class MethodNode{final List<BlockNode>blocks=new ArrayList<>();BlockNode enter;List<BlockNode>getBasicBlocks(){return blocks;}BlockNode getEnterBlock(){return enter;}void addWarnComment(String s){J.events.add("warn:"+s);}}
class BlockSplitter{
 static void collectSuccessors(BlockNode start,BlockNode enter,Set<BlockNode>toRemove){J.events.add("collect:"+start);Deque<BlockNode>stack=new ArrayDeque<>();stack.push(start);while(!stack.isEmpty()){BlockNode b=stack.pop();if(!toRemove.contains(b)){toRemove.add(b);for(BlockNode s:b.getSuccessors()){if(s!=enter&&toRemove.containsAll(s.getPredecessors()))stack.push(s);}}}}
 static void detachBlock(BlockNode b){J.events.add("detach:"+b);for(BlockNode p:b.preds)p.succs.remove(b);for(BlockNode s:b.succs)s.preds.remove(b);b.preds.clear();b.succs.clear();}
}
public class BlockProcessor{

	private static void removeUnreachableBlocks(MethodNode mth) {
		Set<BlockNode> toRemove = new LinkedHashSet<>();
		for (BlockNode block : mth.getBasicBlocks()) {
			computeUnreachableFromBlock(toRemove, block, mth);
		}
		removeFromMethod(toRemove, mth);
	}
	private static void computeUnreachableFromBlock(Set<BlockNode> toRemove, BlockNode block, MethodNode mth) {
		if (block.getPredecessors().isEmpty() && block != mth.getEnterBlock()) {
			BlockSplitter.collectSuccessors(block, mth.getEnterBlock(), toRemove);
		}
	}
	private static void removeFromMethod(Set<BlockNode> toRemove, MethodNode mth) {
		if (toRemove.isEmpty()) {
			return;
		}

		long notEmptyBlocks = toRemove.stream().filter(block -> !block.getInstructions().isEmpty()).count();
		if (notEmptyBlocks != 0) {
			int insnsCount = toRemove.stream().mapToInt(block -> block.getInstructions().size()).sum();
			mth.addWarnComment("Unreachable blocks removed: " + notEmptyBlocks + ", instructions: " + insnsCount);
		}

		toRemove.forEach(BlockSplitter::detachBlock);
		mth.getBasicBlocks().removeAll(toRemove);
	}
static final Object[][]C={new Object[]{"E:1 A:2 B:1|E>A A>B"},new Object[]{"E:1 A:1 X:0|E>A X>A"},new Object[]{"E:1 A:1 X:2 Y:1 Z:1|E>A A>Z X>Y Y>Z"},new Object[]{"E:1 X:1 Y:2 S:3|X>S Y>S"},new Object[]{"E:1 A:1 X:2|E>A X>X"},new Object[]{"E:2 A:1 B:0|E>A B>E"},new Object[]{"E:1 X:1 A:1 Y:0|E>A X>A Y>X"},new Object[]{"E:1 A:1 X:1|E>A A>E X>A X>E"}};
public static void main(String[]argv)throws Exception{for(int q=0;q<C.length;q++){final Object[]c=C[q];final String id="c"+q;String[]parts=J.s(c[0]).split("\\|");MethodNode m=new MethodNode();Map<String,BlockNode>byId=new LinkedHashMap<>();for(String t:parts[0].split(" ")){String[]p=t.split(":");BlockNode b=new BlockNode(p[0],Integer.parseInt(p[1]));byId.put(p[0],b);m.blocks.add(b);}m.enter=m.blocks.get(0);for(String e:parts[1].split(" ")){String[]p=e.split(">");BlockNode a=byId.get(p[0]),b=byId.get(p[1]);a.succs.add(b);b.preds.add(a);}J.run(id,()->{removeUnreachableBlocks(m);return null;},()->{List<Object>st=new ArrayList<>();for(BlockNode b:m.blocks)st.add(b.id+" preds="+b.preds+" succs="+b.succs);return st;});}}
}