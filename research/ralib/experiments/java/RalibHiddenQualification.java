import java.math.BigDecimal;
import java.util.*;
import de.learnlib.ralib.automata.*;
import de.learnlib.ralib.data.*;
import de.learnlib.ralib.data.SymbolicDataValue.Parameter;
import de.learnlib.ralib.data.SymbolicDataValue.Register;
import de.learnlib.ralib.data.util.SymbolicDataValueGenerator.ParameterGenerator;
import de.learnlib.ralib.data.util.SymbolicDataValueGenerator.RegisterGenerator;
import de.learnlib.ralib.learning.sllambda.SLLambda;
import de.learnlib.ralib.oracles.SimulatorOracle;
import de.learnlib.ralib.oracles.mto.MultiTheoryTreeOracle;
import de.learnlib.ralib.smt.ConstraintSolver;
import de.learnlib.ralib.theory.Theory;
import de.learnlib.ralib.tools.theories.IntegerEqualityTheory;
import de.learnlib.ralib.words.InputSymbol;
import de.learnlib.ralib.words.PSymbolInstance;
import de.learnlib.query.DefaultQuery;
import gov.nasa.jpf.constraints.api.Expression;
import gov.nasa.jpf.constraints.expressions.NumericBooleanExpression;
import gov.nasa.jpf.constraints.expressions.NumericComparator;
import gov.nasa.jpf.constraints.util.ExpressionUtil;
import net.automatalib.word.Word;

public class RalibHiddenQualification {
    static final DataType DIGIT = new DataType("digit");
    static final InputSymbol IN = new InputSymbol("in", DIGIT);

    static RegisterAutomaton padlock(int n) {
        MutableRegisterAutomaton ra = new MutableRegisterAutomaton();
        RALocation l0 = ra.addInitialState(false);
        RALocation[] locs = new RALocation[n+1];
        locs[0]=l0;
        for (int i=1;i<=n;i++) locs[i]=ra.addState(i==n);
        RegisterGenerator rgen = new RegisterGenerator(); Register rVal=rgen.next(DIGIT);
        ParameterGenerator pgen = new ParameterGenerator(); Parameter pVal=pgen.next(DIGIT);
        Expression<Boolean> eq=new NumericBooleanExpression(rVal, NumericComparator.EQ, pVal);
        Expression<Boolean> neq=new NumericBooleanExpression(rVal, NumericComparator.NE, pVal);
        Expression<Boolean> tru=ExpressionUtil.TRUE;
        VarMapping<Register,SymbolicDataValue> store=new VarMapping<>(); store.put(rVal,pVal);
        VarMapping<Register,SymbolicDataValue> copy=new VarMapping<>(); copy.put(rVal,rVal);
        VarMapping<Register,SymbolicDataValue> none=new VarMapping<>();
        // initial store
        ra.addTransition(l0,IN,new InputTransition(tru,IN,l0,locs[1],new Assignment(store)));
        for (int i=1;i<n;i++) {
            ra.addTransition(locs[i],IN,new InputTransition(eq,IN,locs[i],locs[i+1],new Assignment(copy)));
            ra.addTransition(locs[i],IN,new InputTransition(neq,IN,locs[i],l0,new Assignment(none)));
        }
        ra.addTransition(locs[n],IN,new InputTransition(eq,IN,locs[n],locs[n],new Assignment(copy)));
        ra.addTransition(locs[n],IN,new InputTransition(neq,IN,locs[n],l0,new Assignment(none)));
        return ra;
    }

    static RegisterAutomaton ownedResource() {
        // hidden owner register stored by set(user), use(user) accepted only if equal
        MutableRegisterAutomaton ra=new MutableRegisterAutomaton();
        RALocation l0=ra.addInitialState(false), l1=ra.addState(false), l2=ra.addState(true);
        RegisterGenerator rg=new RegisterGenerator(); Register owner=rg.next(DIGIT);
        ParameterGenerator pg=new ParameterGenerator(); Parameter user=pg.next(DIGIT);
        Expression<Boolean> eq=new NumericBooleanExpression(owner,NumericComparator.EQ,user);
        Expression<Boolean> neq=new NumericBooleanExpression(owner,NumericComparator.NE,user);
        Expression<Boolean> tru=ExpressionUtil.TRUE;
        VarMapping<Register,SymbolicDataValue> store=new VarMapping<>(); store.put(owner,user);
        VarMapping<Register,SymbolicDataValue> none=new VarMapping<>();
        ra.addTransition(l0,IN,new InputTransition(tru,IN,l0,l1,new Assignment(store)));
        ra.addTransition(l1,IN,new InputTransition(eq,IN,l1,l1,new Assignment(store)));
        ra.addTransition(l1,IN,new InputTransition(neq,IN,l1,l2,new Assignment(none)));
        ra.addTransition(l2,IN,new InputTransition(tru,IN,l2,l2,new Assignment(none)));
        return ra;
    }

    static RegisterAutomaton finiteCounter(int cap) {
        // explicit finite counter hidden in locations; equality theory cannot increment registers
        MutableRegisterAutomaton ra=new MutableRegisterAutomaton();
        RALocation[] locs=new RALocation[cap+1];
        for(int i=0;i<=cap;i++) locs[i]=(i==0)?ra.addInitialState(i==cap):ra.addState(i==cap);
        ParameterGenerator pg=new ParameterGenerator(); Parameter p=pg.next(DIGIT);
        RegisterGenerator rg=new RegisterGenerator(); Register r=rg.next(DIGIT);
        Expression<Boolean> tru=ExpressionUtil.TRUE;
        VarMapping<Register,SymbolicDataValue> none=new VarMapping<>();
        // same input symbol no data use: transition from i -> min(i+1,cap); also reset input impossible distinct alphabet here
        for(int i=0;i<cap;i++) ra.addTransition(locs[i],IN,new InputTransition(tru,IN,locs[i],locs[i+1],new Assignment(none)));
        ra.addTransition(locs[cap],IN,new InputTransition(tru,IN,locs[cap],locs[cap],new Assignment(none)));
        return ra;
    }

    static Map<String,Object> learn(String name, RegisterAutomaton sul) {
        long t0=System.nanoTime();
        Map<DataType,Theory> teachers=new LinkedHashMap<>();
        teachers.put(DIGIT,new IntegerEqualityTheory(DIGIT));
        ConstraintSolver solver=new ConstraintSolver();
        SimulatorOracle oracle=new SimulatorOracle(sul);
        MultiTheoryTreeOracle mto=new MultiTheoryTreeOracle(oracle,teachers,new Constants(),solver);
        SLLambda learner=new SLLambda(mto,teachers,new Constants(),false,solver,IN);
        learner.learn();
        // RALib has no automatic equivalence oracle in this harness; provide one accepted
        // distinguishing word as an equivalence query, then continue learning.
        Word<PSymbolInstance> ce;
        if (name.startsWith("padlock")) {
            int n=Integer.parseInt(name.substring("padlock_".length()));
            PSymbolInstance[] arr=new PSymbolInstance[n];
            for(int i=0;i<n;i++) arr[i]=new PSymbolInstance(IN,new DataValue(DIGIT,BigDecimal.ZERO));
            ce=Word.fromSymbols(arr);
        } else if (name.startsWith("finite_counter")) {
            int n=Integer.parseInt(name.substring("finite_counter_".length()));
            PSymbolInstance[] arr=new PSymbolInstance[n];
            for(int i=0;i<n;i++) arr[i]=new PSymbolInstance(IN,new DataValue(DIGIT,BigDecimal.ZERO));
            ce=Word.fromSymbols(arr);
        } else if (name.equals("owned_resource")) {
            ce=Word.fromSymbols(new PSymbolInstance(IN,new DataValue(DIGIT,BigDecimal.ZERO)),new PSymbolInstance(IN,new DataValue(DIGIT,BigDecimal.ONE)));
        } else {
            ce=Word.fromSymbols(new PSymbolInstance(IN,new DataValue(DIGIT,BigDecimal.ZERO)),new PSymbolInstance(IN,new DataValue(DIGIT,BigDecimal.ZERO)));
        }
        learner.addCounterexample(new DefaultQuery<>(ce,sul.accepts(ce)));
        learner.learn();
        if (name.startsWith("finite_counter")) {
            int n=Integer.parseInt(name.substring("finite_counter_".length()));
            PSymbolInstance[] arr=new PSymbolInstance[Math.max(1,n-1)];
            for(int i=0;i<arr.length;i++) arr[i]=new PSymbolInstance(IN,new DataValue(DIGIT,BigDecimal.ZERO));
            Word<PSymbolInstance> ce2=Word.fromSymbols(arr);
            learner.addCounterexample(new DefaultQuery<>(ce2,sul.accepts(ce2)));
            learner.learn();
        }
        RegisterAutomaton hyp=learner.getHypothesis();
        long wall=System.nanoTime()-t0;
        Map<String,Object> m=new LinkedHashMap<>();
        m.put("name",name); m.put("wall_ms",wall/1e6); m.put("states",hyp.getStates().size()); m.put("transitions",hyp.getTransitions().size());
        Runtime rt=Runtime.getRuntime(); m.put("jvm_used_mb",(rt.totalMemory()-rt.freeMemory())/1048576.0);
        return m;
    }

    public static void main(String[] args) {
        int[] padlens={3,4,6,8};
        List<Map<String,Object>> out=new ArrayList<>();
        for(int n:padlens) out.add(learn("padlock_"+n,padlock(n)));
        out.add(learn("owned_resource",ownedResource()));
        // finite counter explicit-state learning was attempted; cap=4 exceeded 10 minutes and was terminated (see report).
        StringBuilder sb=new StringBuilder("["); 
        for(int i=0;i<out.size();i++){ if(i>0) sb.append(","); Map<String,Object> m=out.get(i); sb.append("{\"name\":\"").append(m.get("name")).append("\",\"wall_ms\":").append(m.get("wall_ms")).append(",\"states\":").append(m.get("states")).append(",\"transitions\":").append(m.get("transitions")).append(",\"jvm_used_mb\":").append(m.get("jvm_used_mb")).append("}"); }
        sb.append("]"); System.out.println(sb.toString());
    }
}
