use crate::expr::{parse_expr, AggKind, BinOp, CExpr, Expr, Func, Ty, UnOp};
use crate::ir::{json_to_value, DomainSpec, ParamSpec};
use crate::value;
use crate::{EngineError, Result, Value};
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum VarKind {
    State,
    Derived,
}

#[derive(Clone, Debug)]
pub struct VarInfo {
    pub name: String,
    pub kind: VarKind,
    pub ty: Ty,
    pub entity: Option<String>,
    pub n: usize,
    pub base: usize,
    pub default: Value,
    pub min: Option<f64>,
    pub max: Option<f64>,
    pub unmodeled: bool,
    pub provenance: Option<String>,
    pub init: Option<CExpr>,
    pub init_bind: Option<u32>,
}

impl VarInfo {
    pub fn slot(&self, obj: usize) -> usize {
        self.base + obj
    }
}

#[derive(Clone, Debug)]
pub struct NamedExpr {
    pub name: String,
    pub expr: CExpr,
}

#[derive(Clone, Debug)]
pub struct Effect {
    pub slot: usize,
    pub var: usize,
    pub expr: CExpr,
}

#[derive(Clone, Debug)]
pub struct Action {
    pub id: usize,
    pub schema: String,
    pub label: String,
    pub bindings: BTreeMap<String, Value>,
    pub display: BTreeMap<String, String>,
    pub cost: f64,
    pub pre: Vec<NamedExpr>,
    pub requires: Vec<NamedExpr>,
    pub effects: Vec<Effect>,
    pub unmodeled: bool,
}

/// Analysis for the restricted incremental-aggregate fast path.
#[derive(Clone, Debug)]
pub struct AggInfo {
    pub kind: AggKind,
    pub bind: u32,
    pub n: usize,
    pub body: CExpr,
    /// Variable bases referenced per object through the aggregate binding.
    pub local_bases: Vec<usize>,
}

#[derive(Clone, Debug)]
pub struct Rule {
    pub target_var: usize,
    pub foreach_bind: Option<u32>,
    pub n: usize,
    pub expr: CExpr,
    /// var-level dependencies (whole variable)
    pub dep_vars: Vec<usize>,
    /// concrete slot dependencies
    pub dep_slots: Vec<usize>,
    /// per-object dependencies: (slot base, bind id, object count)
    pub dep_bound: Vec<(usize, u32, usize)>,
    /// Present only for `sum`/`count` aggregates that can be maintained by delta.
    pub agg: Option<AggInfo>,
    pub unmodeled: bool,
    pub source: String,
}

#[derive(Clone, Debug, Default)]
pub struct CompileStats {
    pub vars: usize,
    pub slots: usize,
    pub rules: usize,
    pub actions: usize,
    pub levels: usize,
    pub max_level_width: usize,
    pub dependency_edges: usize,
}

#[derive(Clone, Debug)]
pub struct Program {
    pub name: String,
    pub version: u32,
    pub description: Option<String>,
    pub entities: BTreeMap<String, Vec<String>>,
    pub enums: BTreeMap<String, Vec<String>>,
    pub object_index: HashMap<(String, String), usize>,
    pub vars: Vec<VarInfo>,
    pub var_by_name: HashMap<String, usize>,
    pub slots: usize,
    pub slot_var: Vec<usize>,
    pub constants: HashMap<String, Value>,
    pub actions: Vec<Action>,
    pub rules: Vec<Rule>,
    pub invariants: Vec<NamedExpr>,
    pub terminations: Vec<NamedExpr>,
    pub reward: Option<CExpr>,
    pub goal: Option<CExpr>,
    pub heuristic: Option<CExpr>,
    pub horizon: u32,
    pub discount: f64,
    pub unmodeled: bool,
    pub has_unmodeled_action: bool,
    pub num_binds: usize,
    pub stats: CompileStats,
}

struct Symbols<'a> {
    vars: &'a [VarInfo],
    var_by_name: &'a HashMap<String, usize>,
    entities: &'a BTreeMap<String, Vec<String>>,
    enums: &'a BTreeMap<String, Vec<String>>,
    object_index: &'a HashMap<(String, String), usize>,
    constants: &'a HashMap<String, Value>,
}

#[derive(Clone, Debug)]
struct Binding {
    name: String,
    bind: u32,
    entity_ty: String,
}

fn type_of_value(v: &Value) -> Ty {
    match v {
        Value::Bool(_) => Ty::Bool,
        Value::Int(_) => Ty::Int,
        Value::Real(_) => Ty::Real,
    }
}

fn promote(a: Ty, b: Ty) -> Result<Ty> {
    match (a, b) {
        (Ty::Real, _) | (_, Ty::Real) => Ok(Ty::Real),
        (Ty::Int, Ty::Int) => Ok(Ty::Int),
        _ => Err(EngineError::Type(format!(
            "incompatible operand types {} and {}",
            a.name(),
            b.name()
        ))),
    }
}

fn numeric(t: Ty, what: &str) -> Result<()> {
    if t == Ty::Bool {
        Err(EngineError::Type(format!("{what} requires numeric operands, got bool")))
    } else {
        Ok(())
    }
}

/// Resolve the initialization value of a variable declared with `default`.
fn default_value(ty: Ty, json: Option<&serde_json::Value>, enums: &BTreeMap<String, Vec<String>>, enum_name: Option<&str>) -> Result<Value> {
    if let Some(j) = json {
        if let Some(name) = enum_name {
            if let Some(obj) = j.as_str() {
                let list = enums.get(name).ok_or_else(|| {
                    EngineError::Type(format!("unknown enum type '{name}'"))
                })?;
                let idx = list
                    .iter()
                    .position(|x| x == obj)
                    .ok_or_else(|| EngineError::Type(format!("'{obj}' is not an object of enum '{name}'")))?;
                return Ok(Value::Int(idx as i64));
            }
        }
        return json_to_value(j);
    }
    Ok(match ty {
        Ty::Bool => Value::Bool(false),
        Ty::Int => Value::Int(0),
        Ty::Real => Value::Real(0.0),
    })
}

fn parse_var_type(
    ty_str: &str,
    enums: &BTreeMap<String, Vec<String>>,
) -> Result<(Ty, Option<String>)> {
    match ty_str {
        "bool" => Ok((Ty::Bool, None)),
        "int" => Ok((Ty::Int, None)),
        "real" => Ok((Ty::Real, None)),
        other => {
            let enum_name = other.strip_prefix("enum:").unwrap_or(other);
            if enums.contains_key(enum_name) {
                Ok((Ty::Int, Some(enum_name.to_string())))
            } else {
                Err(EngineError::Type(format!(
                    "unknown variable type '{other}' (expected bool, int, real, or an enum type)"
                )))
            }
        }
    }
}

impl Program {
    pub fn compile(spec: &DomainSpec) -> Result<Program> {
        if spec.version.unwrap_or(1) != 1 || spec.schema_version.unwrap_or(1) != 1 {
            return Err(EngineError::Unsupported("expected domain schema version 1".into()));
        }
        if spec.name.trim().is_empty() {
            return Err(EngineError::Type("domain name must be non-empty".into()));
        }
        let mut entities: BTreeMap<String, Vec<String>> = BTreeMap::new();
        for (name, objs) in &spec.types {
            if objs.is_empty() {
                return Err(EngineError::Type(format!(
                    "entity type '{name}' has no objects"
                )));
            }
            let mut seen = HashSet::new();
            for o in objs {
                if !seen.insert(o.clone()) {
                    return Err(EngineError::Type(format!(
                        "duplicate object '{o}' in entity type '{name}'"
                    )));
                }
            }
            entities.insert(name.clone(), objs.clone());
        }
        let enums = spec.enums.clone();
        for (name, objs) in &enums {
            if entities.contains_key(name) || objs.iter().collect::<HashSet<_>>().len() != objs.len() {
                return Err(EngineError::Type("duplicate enum identifier".into()));
            }
            if objs.is_empty() {
                return Err(EngineError::Type(format!("enum '{name}' has no values")));
            }
        }

        let mut object_index: HashMap<(String, String), usize> = HashMap::new();
        for (ty, objs) in &entities {
            for (i, o) in objs.iter().enumerate() {
                object_index.insert((ty.clone(), o.clone()), i);
            }
        }

        let mut constants: HashMap<String, Value> = HashMap::new();
        for (k, v) in &spec.constants {
            constants.insert(k.clone(), json_to_value(v)?);
        }

        // ---- variables -----------------------------------------------------
        let mut vars: Vec<VarInfo> = Vec::new();
        let mut var_by_name: HashMap<String, usize> = HashMap::new();
        let mut slot_var: Vec<usize> = Vec::new();
        let mut base = 0usize;
        for vs in &spec.variables {
            if var_by_name.contains_key(&vs.name) {
                return Err(EngineError::Type(format!("duplicate variable '{}'", vs.name)));
            }
            if constants.contains_key(&vs.name) {
                return Err(EngineError::Type(format!(
                    "variable '{}' collides with a constant",
                    vs.name
                )));
            }
            let kind = match vs.kind.as_deref() {
                None | Some("state") | Some("input") => VarKind::State,
                Some("derived") => VarKind::Derived,
                Some(other) => {
                    return Err(EngineError::Type(format!(
                        "variable '{}' has unknown kind '{other}' (expected state or derived)",
                        vs.name
                    )))
                }
            };
            let (ty, enum_name) = parse_var_type(&vs.ty, &enums)?;
            let (n, entity) = match &vs.entity {
                Some(t) => {
                    let objs = entities.get(t).ok_or_else(|| {
                        EngineError::Type(format!(
                            "variable '{}' references unknown entity type '{t}'",
                            vs.name
                        ))
                    })?;
                    (objs.len(), Some(t.clone()))
                }
                None => (1usize, None),
            };
            if base + n > 1_000_000 {
                return Err(EngineError::Unsupported("resource limit: slots".into()));
            }
            if ty == Ty::Int && [vs.min, vs.max].into_iter().flatten().any(|b| b.abs() >= 9007199254740992.0) {
                return Err(EngineError::Type("integer bounds require exact real representation below 2^53".into()));
            }
            let default = coerce(default_value(ty, vs.default.as_ref(), &enums, enum_name.as_deref())?, ty)?;
            let (min, max) = match (ty, &enum_name) {
                (Ty::Int, Some(en)) => {
                    (
                        Some(0.0),
                        Some((enums.get(en).map(|v| v.len()).unwrap_or(0) as f64) - 1.0),
                    )
                }
                _ => (vs.min, vs.max),
            };
            if let Some(lo) = min {
                if default.as_f64()? < lo {
                    return Err(EngineError::Type(format!(
                        "default of '{}' is below min {lo}",
                        vs.name
                    )));
                }
            }
            if let Some(hi) = max {
                if default.as_f64()? > hi {
                    return Err(EngineError::Type(format!(
                        "default of '{}' is above max {hi}",
                        vs.name
                    )));
                }
            }
            if ty == Ty::Bool && default.as_bool().is_err() {
                return Err(EngineError::Type(format!(
                    "default of bool variable '{}' must be bool",
                    vs.name
                )));
            }
            let id = vars.len();
            var_by_name.insert(vs.name.clone(), id);
            vars.push(VarInfo {
                name: vs.name.clone(),
                kind,
                ty,
                entity,
                n,
                base,
                default,
                min,
                max,
                unmodeled: vs.unmodeled,
                provenance: vs.provenance.clone(),
                init: None,
                init_bind: None,
            });
            for _ in 0..n {
                slot_var.push(id);
            }
            base += n;
        }
        let slots = base;
        if slots == 0 {
            return Err(EngineError::Type("domain has no variables".into()));
        }

        let symbols = Symbols {
            vars: &vars,
            var_by_name: &var_by_name,
            entities: &entities,
            enums: &enums,
            object_index: &object_index,
            constants: &constants,
        };

        // ---- rules ---------------------------------------------------------
        let mut target_rule: HashMap<usize, usize> = HashMap::new();
        let mut rules: Vec<Rule> = Vec::new();
        let mut next_bind: u32 = 0;
        for rs in &spec.rules {
            let target = *var_by_name.get(&rs.target).ok_or_else(|| {
                EngineError::Type(format!("rule targets unknown variable '{}'", rs.target))
            })?;
            let tvar = &vars[target];
            if tvar.kind != VarKind::Derived {
                return Err(EngineError::Type(format!(
                    "rule targets '{}' which is not declared kind=derived",
                    rs.target
                )));
            }
            if target_rule.contains_key(&target) {
                return Err(EngineError::Type(format!(
                    "variable '{}' has more than one rule",
                    rs.target
                )));
            }
            let mut binds: Vec<Binding> = Vec::new();
            let (foreach_bind, n) = match &rs.foreach {
                Some(ty) => {
                    if tvar.entity.as_deref() != Some(ty.as_str()) {
                        return Err(EngineError::Type(format!(
                            "rule for '{}' has foreach={ty} but the variable is indexed by {:?}",
                            rs.target, tvar.entity
                        )));
                    }
                    let objs = entities.get(ty).ok_or_else(|| {
                        EngineError::Type(format!("rule foreach references unknown type '{ty}'"))
                    })?;
                    let bind = next_bind;
                    next_bind += 1;
                    binds.push(Binding {
                        name: "x".to_string(),
                        bind,
                        entity_ty: ty.clone(),
                    });
                    (Some(bind), objs.len())
                }
                None => {
                    if tvar.entity.is_some() {
                        return Err(EngineError::Type(format!(
                            "rule for '{}' must specify foreach over its entity type",
                            rs.target
                        )));
                    }
                    (None, 1usize)
                }
            };
            let ast = parse_expr(&rs.expr)?;
            let (cexpr, ety) = compile_expr(&ast, &symbols, &mut binds, &mut next_bind)?;
            check_assignable(ety, tvar.ty, &rs.target)?;
            let cexpr = cexpr.fold();
            let mut dep_vars = BTreeSet::new();
            let mut dep_slots = BTreeSet::new();
            let mut dep_bound = BTreeSet::new();
            collect_deps(
                &cexpr,
                false,
                foreach_bind,
                &slot_var,
                &mut dep_vars,
                &mut dep_slots,
                &mut dep_bound,
            );
            let rule_idx = rules.len();
            if dep_vars.contains(&target) {
                return Err(EngineError::Unsupported(format!(
                    "rule for '{}' references its own target as a whole variable (e.g. inside an aggregation); this has no unambiguous transition semantics",
                    rs.target
                )));
            }
            target_rule.insert(target, rule_idx);
            let agg = analyze_agg(&cexpr, foreach_bind, &slot_var, &vars)
                .filter(|_| tvar.ty == Ty::Int);
            rules.push(Rule {
                target_var: target,
                foreach_bind,
                n,
                expr: cexpr,
                dep_vars: dep_vars.into_iter().collect(),
                dep_slots: dep_slots.into_iter().collect(),
                dep_bound: dep_bound.into_iter().collect(),
                agg,
                unmodeled: rs.unmodeled || tvar.unmodeled,
                source: rs.expr.clone(),
            });
        }
        // every derived variable must have a rule
        for (id, v) in vars.iter().enumerate() {
            if v.kind == VarKind::Derived && !target_rule.contains_key(&id) {
                return Err(EngineError::Type(format!(
                    "derived variable '{}' has no rule",
                    v.name
                )));
            }
        }

        // ---- topological order of rules -----------------------------------
        let rules = topo_sort_rules(rules, &target_rule, &slot_var)?;
        // rebuild the target->rule index for the post-sort ordering
        let mut target_rule: HashMap<usize, usize> = HashMap::new();
        for (i, r) in rules.iter().enumerate() {
            target_rule.insert(r.target_var, i);
        }

        // ---- actions -------------------------------------------------------
        let max_ground = spec.max_ground_actions.unwrap_or(4096).min(300_000);
        let mut actions: Vec<Action> = Vec::new();
        let mut names = HashSet::new();
        for aspec in &spec.actions {
            if !names.insert(&aspec.name) {
                return Err(EngineError::Type("duplicate action".into()));
            }
            compile_action(
                aspec,
                &symbols,
                &mut actions,
                max_ground,
                &mut next_bind,
            )?;
        }
        let has_unmodeled_action = actions.iter().any(|a| a.unmodeled) || spec.actions.iter().any(|a| a.unmodeled);

        // ---- invariants / terminations / reward / goal --------------------
        let mut invariants = Vec::new();
        for (i, s) in spec.invariants.iter().enumerate() {
            let mut binds = Vec::new();
            let ast = parse_expr(s)?;
            let (e, t) = compile_expr(&ast, &symbols, &mut binds, &mut next_bind)?;
            if t != Ty::Bool {
                return Err(EngineError::Type(format!(
                    "invariant {i} must be bool, got {}",
                    t.name()
                )));
            }
            invariants.push(NamedExpr {
                name: format!("invariant[{i}]"),
                expr: e.fold(),
            });
        }
        let mut terminations = Vec::new();
        for (i, s) in spec.terminations.iter().enumerate() {
            let mut binds = Vec::new();
            let ast = parse_expr(s)?;
            let (e, t) = compile_expr(&ast, &symbols, &mut binds, &mut next_bind)?;
            if t != Ty::Bool {
                return Err(EngineError::Type(format!(
                    "termination {i} must be bool, got {}",
                    t.name()
                )));
            }
            terminations.push(NamedExpr {
                name: format!("termination[{i}]"),
                expr: e.fold(),
            });
        }
        let (reward, goal, heuristic) = {
            let mut compile_optional =
                |s: &Option<String>, what: &str| -> Result<Option<(CExpr, Ty)>> {
                    match s {
                        None => Ok(None),
                        Some(src) => {
                            let mut binds = Vec::new();
                            let ast = parse_expr(src)?;
                            let (e, t) = compile_expr(&ast, &symbols, &mut binds, &mut next_bind)?;
                            if what == "bool" && t != Ty::Bool {
                                return Err(EngineError::Type(format!(
                                    "{what} expression must be bool, got {}",
                                    t.name()
                                )));
                            }
                            if what == "numeric" && t == Ty::Bool {
                                return Err(EngineError::Type(
                                    "reward expression must be numeric, got bool".into(),
                                ));
                            }
                            Ok(Some((e.fold(), t)))
                        }
                    }
                };
            (
                compile_optional(&spec.reward, "numeric")?.map(|(e, _)| e),
                compile_optional(&spec.goal, "bool")?.map(|(e, _)| e),
                compile_optional(&spec.heuristic, "numeric")?.map(|(e, _)| e),
            )
        };

        // ---- init expressions ---------------------------------------------
        let mut init_compiled: Vec<(Option<CExpr>, Option<u32>)> = vec![(None, None); vars.len()];
        for i in 0..vars.len() {
            let init_src = spec.variables[i].init.clone();
            if let Some(src) = init_src {
                let ast = parse_expr(&src)?;
                let mut binds = Vec::new();
                let mut bind_id = None;
                if let Some(ty) = vars[i].entity.clone() {
                    let b = next_bind;
                    next_bind += 1;
                    binds.push(Binding {
                        name: "x".to_string(),
                        bind: b,
                        entity_ty: ty,
                    });
                    bind_id = Some(b);
                }
                let (e, t) = compile_expr(&ast, &symbols, &mut binds, &mut next_bind)?;
                check_assignable(t, vars[i].ty, &vars[i].name)?;
                init_compiled[i] = (Some(e.fold()), bind_id);
            }
        }
        drop(symbols);
        let mut vars_mut = vars;
        for (i, (e, b)) in init_compiled.into_iter().enumerate() {
            vars_mut[i].init = e;
            vars_mut[i].init_bind = b;
        }

        let unmodeled = vars_mut.iter().any(|v| v.unmodeled)
            || rules.iter().any(|r| r.unmodeled)
            || has_unmodeled_action;

        let dependency_edges: usize = rules.iter().map(|r| r.dep_vars.len()).sum();
        let levels = compute_levels(&rules, &target_rule, &slot_var);
        let max_level_width = levels.iter().map(|l| l.len()).max().unwrap_or(0);

        let var_count = vars_mut.len();
        Ok(Program {
            name: spec.name.clone(),
            version: spec.version.unwrap_or(1),
            description: spec.description.clone(),
            entities,
            enums,
            object_index,
            vars: vars_mut,
            var_by_name,
            slots,
            slot_var,
            constants,
            actions,
            rules,
            invariants,
            terminations,
            reward,
            goal,
            heuristic,
            horizon: spec.horizon,
            discount: spec.discount,
            unmodeled,
            has_unmodeled_action,
            num_binds: next_bind as usize,
            stats: CompileStats {
                vars: var_count,
                slots,
                rules: 0,
                actions: 0,
                levels: levels.len(),
                max_level_width,
                dependency_edges,
            },
        }
        .with_stats())
    }

    fn with_stats(mut self) -> Program {
        self.stats.rules = self.rules.len();
        self.stats.actions = self.actions.len();
        self
    }

    pub fn initial_state(&self) -> Result<Vec<Value>> {
        let mut state: Vec<Value> = Vec::with_capacity(self.slots);
        for v in &self.vars {
            for _ in 0..v.n {
                state.push(v.default);
            }
        }
        for (i, v) in self.vars.iter().enumerate() {
            if let Some(init) = &v.init {
                let mut env = vec![0usize; self.num_binds];
                match v.init_bind {
                    Some(b) => {
                        for obj in 0..v.n {
                            env[b as usize] = obj;
                            let val = init.eval(&state, &mut env)?;
                            let val = self.enforce_bounds(i, coerce(val, v.ty)?)?;
                            state[v.base + obj] = val;
                        }
                    }
                    None => {
                        let val = init.eval(&state, &mut env)?;
                        let val = self.enforce_bounds(i, coerce(val, v.ty)?)?;
                        state[v.base] = val;
                    }
                }
            }
        }
        // Establish a consistent initial state: evaluate all rules once, in
        // topological order, exactly as a full-recomputation step would.
        for rule in &self.rules {
            let tvar = &self.vars[rule.target_var];
            match rule.foreach_bind {
                None => {
                    let mut env = vec![0usize; self.num_binds];
                    let raw = rule.expr.eval(state.as_slice(), &mut env)?;
                    let v = self.coerce_var(rule.target_var, raw)?;
                    state[tvar.base] = v;
                }
                Some(b) => {
                    let mut env = vec![0usize; self.num_binds];
                    for obj in 0..rule.n {
                        env[b as usize] = obj;
                        let raw = rule.expr.eval(state.as_slice(), &mut env)?;
                        let v = self.coerce_var(rule.target_var, raw)?;
                        state[tvar.base + obj] = v;
                    }
                }
            }
        }
        Ok(state)
    }

    pub fn coerce_var(&self, var: usize, v: Value) -> Result<Value> {
        let info = &self.vars[var];
        let c = match info.ty {
            Ty::Bool => Value::Bool(v.as_bool()?),
            Ty::Int => Value::Int(v.as_int()?),
            Ty::Real => Value::real(v.as_f64()?)?,
        };
        self.enforce_bounds(var, c)
    }

    pub fn enforce_bounds(&self, var: usize, v: Value) -> Result<Value> {
        let info = &self.vars[var];
        if info.min.is_none() && info.max.is_none() {
            return Ok(v);
        }
        let x = v.as_f64()?;
        if let Some(lo) = info.min {
            if x < lo {
                return Err(EngineError::Eval(format!(
                    "value {v} of '{}' is below min {lo}",
                    info.name
                )));
            }
        }
        if let Some(hi) = info.max {
            if x > hi {
                return Err(EngineError::Eval(format!(
                    "value {v} of '{}' is above max {hi}",
                    info.name
                )));
            }
        }
        Ok(v)
    }

    pub fn state_to_map(&self, state: &[Value]) -> BTreeMap<String, Value> {
        let mut out = BTreeMap::new();
        for v in &self.vars {
            match &v.entity {
                None => {
                    out.insert(v.name.clone(), state[v.base]);
                }
                Some(ty) => {
                    let objs = &self.entities[ty];
                    for (i, o) in objs.iter().enumerate() {
                        out.insert(format!("{}({})", v.name, o), state[v.base + i]);
                    }
                }
            }
        }
        out
    }

    pub fn compile_expr_str(&self, src: &str) -> Result<(CExpr, Ty)> {
        let symbols = Symbols {
            vars: &self.vars,
            var_by_name: &self.var_by_name,
            entities: &self.entities,
            enums: &self.enums,
            object_index: &self.object_index,
            constants: &self.constants,
        };
        let mut binds = Vec::new();
        let mut nb = 0u32;
        let ast = parse_expr(src)?;
        let (e, t) = compile_expr(&ast, &symbols, &mut binds, &mut nb)?;
        Ok((e.fold(), t))
    }

    pub fn eval_bool(&self, e: &CExpr, state: &[Value]) -> Result<bool> {
        self.eval_bool_read(e, state)
    }

    pub fn eval_bool_read<S: value::ReadSlot + ?Sized>(&self, e: &CExpr, state: &S) -> Result<bool> {
        let mut env = vec![0usize; self.num_binds.max(max_bind(e) + 1)];
        e.eval(state, &mut env)?.as_bool()
    }

    pub fn eval_num(&self, e: &CExpr, state: &[Value]) -> Result<f64> {
        self.eval_num_read(e, state)
    }

    pub fn eval_num_read<S: value::ReadSlot + ?Sized>(&self, e: &CExpr, state: &S) -> Result<f64> {
        let mut env = vec![0usize; self.num_binds.max(max_bind(e) + 1)];
        e.eval(state, &mut env)?.as_f64()
    }

    pub fn find_action(&self, id: usize) -> Result<&Action> {
        self.actions
            .get(id)
            .ok_or_else(|| EngineError::Internal(format!("action id {id} out of range")))
    }

    pub fn find_action_by_label(&self, needle: &str) -> Result<&Action> {
        let mut matches = self.actions.iter().filter(|a| a.label == needle || a.schema == needle);
        match (matches.next(), matches.next()) {
            (Some(a), None) => Ok(a),
            (first, _) => Err(EngineError::ActionRejected {
                which: needle.to_string(),
                reason: if first.is_none() { "no grounded action matches" } else { "ambiguous action label" }.into(),
            }),
        }
    }
}

fn check_assignable(from: Ty, to: Ty, target: &str) -> Result<()> {
    match (from, to) {
        (a, b) if a == b => Ok(()),
        (Ty::Int, Ty::Real) | (Ty::Real, Ty::Int) => Ok(()),
        _ => Err(EngineError::Type(format!(
            "cannot assign {} to {}-typed target '{}'",
            from.name(),
            to.name(),
            target
        ))),
    }
}

fn coerce(v: Value, ty: Ty) -> Result<Value> {
    match ty {
        Ty::Bool => Ok(Value::Bool(v.as_bool()?)),
        Ty::Int => Ok(Value::Int(v.as_int()?)),
        Ty::Real => Value::real(v.as_f64()?),
    }
}

fn max_bind(e: &CExpr) -> usize {
    match e {
        CExpr::Const(_) | CExpr::Slot(_) => 0,
        CExpr::BoundSlot { bind, .. } | CExpr::BoundIndex { bind } => *bind as usize,
        CExpr::Unary(_, a) => max_bind(a),
        CExpr::Binary(_, a, b) => max_bind(a).max(max_bind(b)),
        CExpr::If(a, b, c) => max_bind(a).max(max_bind(b)).max(max_bind(c)),
        CExpr::Agg { bind, body, .. } => (*bind as usize).max(max_bind(body)),
        CExpr::Call(_, xs) => xs.iter().map(max_bind).max().unwrap_or(0),
    }
}

// ---------------------------- expression compile -----------------------------

fn compile_expr(
    e: &Expr,
    sym: &Symbols<'_>,
    binds: &mut Vec<Binding>,
    next_bind: &mut u32,
) -> Result<(CExpr, Ty)> {
    match e {
        Expr::Const(v) => Ok((CExpr::Const(*v), type_of_value(v))),
        Expr::Ident(name) => {
            if let Some(v) = sym.constants.get(name) {
                return Ok((CExpr::Const(*v), type_of_value(v)));
            }
            if let Some(&id) = sym.var_by_name.get(name) {
                let var = &sym.vars[id];
                if var.entity.is_some() {
                    return Err(EngineError::Type(format!(
                        "variable '{name}' is entity-indexed and requires an index, e.g. {name}(?x)"
                    )));
                }
                return Ok((CExpr::Slot(var.base), var.ty));
            }
            Err(EngineError::Type(format!("unknown identifier '{name}'")))
        }
        Expr::Param(name) => {
            let b = binds
                .iter()
                .rev()
                .find(|b| &b.name == name)
                .ok_or_else(|| EngineError::Type(format!("unbound parameter '?{name}'")))?;
            Ok((CExpr::BoundIndex { bind: b.bind }, Ty::Int))
        }
        Expr::Unary(op, a) => {
            let (ca, ta) = compile_expr(a, sym, binds, next_bind)?;
            match op {
                UnOp::Neg => {
                    numeric(ta, "negation")?;
                    Ok((CExpr::Unary(UnOp::Neg, Box::new(ca)), ta))
                }
                UnOp::Not => {
                    if ta != Ty::Bool {
                        return Err(EngineError::Type("'!' requires bool".into()));
                    }
                    Ok((CExpr::Unary(UnOp::Not, Box::new(ca)), Ty::Bool))
                }
            }
        }
        Expr::Binary(op, a, b) => {
            let (ca, ta) = compile_expr(a, sym, binds, next_bind)?;
            let (cb, tb) = compile_expr(b, sym, binds, next_bind)?;
            match op {
                BinOp::Add | BinOp::Sub | BinOp::Mul => {
                    numeric(ta, "arithmetic")?;
                    numeric(tb, "arithmetic")?;
                    let t = promote(ta, tb)?;
                    Ok((CExpr::Binary(*op, Box::new(ca), Box::new(cb)), t))
                }
                BinOp::Div => {
                    numeric(ta, "division")?;
                    numeric(tb, "division")?;
                    Ok((CExpr::Binary(*op, Box::new(ca), Box::new(cb)), Ty::Real))
                }
                BinOp::Mod => {
                    if ta != Ty::Int || tb != Ty::Int {
                        return Err(EngineError::Type("'%' requires integer operands".into()));
                    }
                    Ok((CExpr::Binary(*op, Box::new(ca), Box::new(cb)), Ty::Int))
                }
                BinOp::Lt | BinOp::Le | BinOp::Gt | BinOp::Ge => {
                    numeric(ta, "comparison")?;
                    numeric(tb, "comparison")?;
                    Ok((CExpr::Binary(*op, Box::new(ca), Box::new(cb)), Ty::Bool))
                }
                BinOp::Eq | BinOp::Ne => {
                    if ta == Ty::Bool || tb == Ty::Bool {
                        if ta != tb {
                            return Err(EngineError::Type(
                                "cannot compare bool and numeric values".into(),
                            ));
                        }
                    } else {
                        numeric(ta, "comparison")?;
                        numeric(tb, "comparison")?;
                    }
                    Ok((CExpr::Binary(*op, Box::new(ca), Box::new(cb)), Ty::Bool))
                }
                BinOp::And | BinOp::Or | BinOp::Implies => {
                    if ta != Ty::Bool || tb != Ty::Bool {
                        return Err(EngineError::Type(format!(
                            "logical '{:?}' requires bool operands",
                            op
                        )));
                    }
                    Ok((CExpr::Binary(*op, Box::new(ca), Box::new(cb)), Ty::Bool))
                }
            }
        }
        Expr::If(c, a, b) => {
            let (cc, tc) = compile_expr(c, sym, binds, next_bind)?;
            if tc != Ty::Bool {
                return Err(EngineError::Type("if condition must be bool".into()));
            }
            let (ca, ta) = compile_expr(a, sym, binds, next_bind)?;
            let (cb, tb) = compile_expr(b, sym, binds, next_bind)?;
            let t = if ta == tb {
                ta
            } else if ta != Ty::Bool && tb != Ty::Bool {
                promote(ta, tb)?
            } else {
                return Err(EngineError::Type(
                    "if branches must have compatible types".into(),
                ));
            };
            Ok((CExpr::If(Box::new(cc), Box::new(ca), Box::new(cb)), t))
        }
        Expr::Agg { kind, var, ty, body } => {
            let objs = sym
                .entities
                .get(ty)
                .ok_or_else(|| EngineError::Type(format!("aggregation over unknown entity type '{ty}'")))?;
            let bind = *next_bind;
            *next_bind += 1;
            binds.push(Binding {
                name: var.clone(),
                bind,
                entity_ty: ty.clone(),
            });
            let (cb, tb) = compile_expr(body, sym, binds, next_bind)?;
            binds.pop();
            match kind {
                AggKind::Count | AggKind::Forall | AggKind::Exists => {
                    if tb != Ty::Bool {
                        return Err(EngineError::Type(format!(
                            "{:?} body must be bool",
                            kind
                        )));
                    }
                    let out_ty = if matches!(kind, AggKind::Count) {
                        Ty::Int
                    } else {
                        Ty::Bool
                    };
                    Ok((
                        CExpr::Agg {
                            kind: *kind,
                            bind,
                            n: objs.len(),
                            body: Box::new(cb),
                        },
                        out_ty,
                    ))
                }
                AggKind::Sum | AggKind::Min | AggKind::Max => {
                    numeric(tb, "aggregation")?;
                    Ok((
                        CExpr::Agg {
                            kind: *kind,
                            bind,
                            n: objs.len(),
                            body: Box::new(cb),
                        },
                        tb,
                    ))
                }
            }
        }
        Expr::Call(name, args) => {
            if let Some(&id) = sym.var_by_name.get(name) {
                let var = &sym.vars[id];
                match &var.entity {
                    None => {
                        if !args.is_empty() {
                            return Err(EngineError::Type(format!(
                                "global variable '{name}' does not take an index"
                            )));
                        }
                        Ok((CExpr::Slot(var.base), var.ty))
                    }
                    Some(ety) => {
                        if args.len() != 1 {
                            return Err(EngineError::Type(format!(
                                "entity-indexed variable '{name}' takes exactly one index"
                            )));
                        }
                        let idx = resolve_index(&args[0], sym, binds, ety, name)?;
                        Ok((idx, var.ty))
                    }
                }
            } else if let Some(func) = parse_func(name) {
                compile_func(func, args, sym, binds, next_bind)
            } else {
                Err(EngineError::Type(format!("unknown function '{name}'")))
            }
        }
    }
}

fn resolve_index(
    arg: &Expr,
    sym: &Symbols<'_>,
    binds: &[Binding],
    entity_ty: &str,
    var_name: &str,
) -> Result<CExpr> {
    match arg {
        Expr::Param(p) => {
            let b = binds
                .iter()
                .rev()
                .find(|b| &b.name == p)
                .ok_or_else(|| EngineError::Type(format!("unbound parameter '?{p}'")))?;
            if b.entity_ty != entity_ty {
                return Err(EngineError::Type(format!(
                    "index '?{p}' has type '{}' but variable '{var_name}' is indexed by '{entity_ty}'",
                    b.entity_ty
                )));
            }
            Ok(CExpr::BoundSlot {
                base: sym.vars[sym.var_by_name[var_name]].base,
                n: sym.vars[sym.var_by_name[var_name]].n,
                bind: b.bind,
            })
        }
        Expr::Ident(obj) => {
            let idx = sym
                .object_index
                .get(&(entity_ty.to_string(), obj.clone()))
                .ok_or_else(|| {
                    EngineError::Type(format!(
                        "'{obj}' is not an object of entity type '{entity_ty}'"
                    ))
                })?;
            let var = &sym.vars[sym.var_by_name[var_name]];
            Ok(CExpr::Slot(var.base + idx))
        }
        Expr::Const(Value::Int(i)) => {
            let var = &sym.vars[sym.var_by_name[var_name]];
            if *i < 0 || *i as usize >= var.n {
                return Err(EngineError::Type(format!(
                    "index {i} out of range for '{var_name}' ({} objects)",
                    var.n
                )));
            }
            Ok(CExpr::Slot(var.base + *i as usize))
        }
        other => Err(EngineError::Unsupported(format!(
            "dynamic index on '{var_name}' is not supported (found {other:?}); use an entity parameter, an object name, or an integer literal"
        ))),
    }
}

fn parse_func(name: &str) -> Option<Func> {
    match name {
        "abs" => Some(Func::Abs),
        "sqrt" => Some(Func::Sqrt),
        "floor" => Some(Func::Floor),
        "ceil" => Some(Func::Ceil),
        "round" => Some(Func::Round),
        "pow" => Some(Func::Pow),
        "min" => Some(Func::Min),
        "max" => Some(Func::Max),
        "clamp" => Some(Func::Clamp),
        "int" => Some(Func::ToInt),
        "real" => Some(Func::ToReal),
        _ => None,
    }
}

fn compile_func(
    f: Func,
    args: &[Expr],
    sym: &Symbols<'_>,
    binds: &mut Vec<Binding>,
    next_bind: &mut u32,
) -> Result<(CExpr, Ty)> {
    let mut cargs = Vec::with_capacity(args.len());
    let mut tys = Vec::with_capacity(args.len());
    for a in args {
        let (c, t) = compile_expr(a, sym, binds, next_bind)?;
        cargs.push(c);
        tys.push(t);
    }
    let arity = |n: usize| -> Result<()> {
        if cargs.len() != n {
            Err(EngineError::Type(format!(
                "function expects {n} args, got {}",
                cargs.len()
            )))
        } else {
            Ok(())
        }
    };
    let out = match f {
        Func::Abs => {
            arity(1)?;
            numeric(tys[0], "abs")?;
            tys[0]
        }
        Func::Sqrt => {
            arity(1)?;
            numeric(tys[0], "sqrt")?;
            Ty::Real
        }
        Func::Floor | Func::Ceil | Func::Round => {
            arity(1)?;
            numeric(tys[0], "rounding")?;
            Ty::Int
        }
        Func::Pow => {
            arity(2)?;
            numeric(tys[0], "pow")?;
            numeric(tys[1], "pow")?;
            Ty::Real
        }
        Func::Min | Func::Max => {
            arity(2)?;
            numeric(tys[0], "min/max")?;
            numeric(tys[1], "min/max")?;
            promote(tys[0], tys[1])?
        }
        Func::Clamp => {
            arity(3)?;
            for t in &tys {
                numeric(*t, "clamp")?;
            }
            Ty::Real
        }
        Func::ToInt => {
            arity(1)?;
            numeric(tys[0], "int()")?;
            Ty::Int
        }
        Func::ToReal => {
            arity(1)?;
            numeric(tys[0], "real()")?;
            Ty::Real
        }
    };
    Ok((CExpr::Call(f, cargs), out))
}

// ------------------------------ dependencies --------------------------------

// ------------------------ incremental aggregate analysis --------------------

fn infer_ty(e: &CExpr, slot_var: &[usize], vars: &[VarInfo]) -> Ty {
    match e {
        CExpr::Const(v) => type_of_value(v),
        CExpr::Slot(s) => vars[slot_var[*s]].ty,
        CExpr::BoundSlot { base, .. } => vars[slot_var[*base]].ty,
        CExpr::BoundIndex { .. } => Ty::Int,
        CExpr::Unary(UnOp::Neg, a) => infer_ty(a, slot_var, vars),
        CExpr::Unary(UnOp::Not, _) => Ty::Bool,
        CExpr::Binary(op, a, b) => match op {
            BinOp::Add | BinOp::Sub | BinOp::Mul => {
                let ta = infer_ty(a, slot_var, vars);
                let tb = infer_ty(b, slot_var, vars);
                if ta == Ty::Real || tb == Ty::Real {
                    Ty::Real
                } else {
                    Ty::Int
                }
            }
            BinOp::Div => Ty::Real,
            BinOp::Mod => Ty::Int,
            _ => Ty::Bool,
        },
        CExpr::If(_, a, b) => {
            let ta = infer_ty(a, slot_var, vars);
            let tb = infer_ty(b, slot_var, vars);
            if ta == Ty::Real || tb == Ty::Real {
                Ty::Real
            } else {
                ta
            }
        }
        CExpr::Agg { kind, body, .. } => match kind {
            AggKind::Count => Ty::Int,
            AggKind::Forall | AggKind::Exists => Ty::Bool,
            AggKind::Sum | AggKind::Min | AggKind::Max => infer_ty(body, slot_var, vars),
        },
        CExpr::Call(f, xs) => match f {
            Func::Abs => xs
                .first()
                .map(|x| infer_ty(x, slot_var, vars))
                .unwrap_or(Ty::Int),
            Func::Floor | Func::Ceil | Func::Round | Func::ToInt => Ty::Int,
            Func::Min | Func::Max => xs
                .first()
                .map(|x| infer_ty(x, slot_var, vars))
                .unwrap_or(Ty::Int),
            Func::Sqrt | Func::Pow | Func::Clamp | Func::ToReal => Ty::Real,
        },
    }
}

fn collect_local_bases(
    e: &CExpr,
    bind: u32,
    slot_var: &[usize],
    out: &mut BTreeSet<usize>,
) -> bool {
    match e {
        CExpr::Const(_) => true,
        CExpr::BoundIndex { bind: b } => *b == bind,
        CExpr::Slot(_) => false,
        CExpr::BoundSlot { base, bind: b, .. } => {
            if *b != bind {
                return false;
            }
            out.insert(slot_var[*base]);
            true
        }
        CExpr::Unary(_, a) => collect_local_bases(a, bind, slot_var, out),
        CExpr::Binary(_, a, b) => {
            collect_local_bases(a, bind, slot_var, out)
                && collect_local_bases(b, bind, slot_var, out)
        }
        CExpr::If(a, b, c) => {
            collect_local_bases(a, bind, slot_var, out)
                && collect_local_bases(b, bind, slot_var, out)
                && collect_local_bases(c, bind, slot_var, out)
        }
        CExpr::Agg { .. } => false,
        CExpr::Call(_, xs) => xs
            .iter()
            .all(|x| collect_local_bases(x, bind, slot_var, out)),
    }
}

fn analyze_agg(
    e: &CExpr,
    rule_bind: Option<u32>,
    slot_var: &[usize],
    vars: &[VarInfo],
) -> Option<AggInfo> {
    if rule_bind.is_some() {
        return None;
    }
    let (kind, bind, n, body) = match e {
        CExpr::Agg { kind, bind, n, body } if matches!(kind, AggKind::Sum | AggKind::Count) => {
            (*kind, *bind, *n, body.as_ref())
        }
        _ => return None,
    };
    let mut bases = BTreeSet::new();
    if !collect_local_bases(body, bind, slot_var, &mut bases) {
        return None;
    }
    for &b in &bases {
        if vars[slot_var[b]].n != n {
            return None;
        }
    }
    let bt = infer_ty(body, slot_var, vars);
    match kind {
        AggKind::Sum if bt == Ty::Int => {}
        AggKind::Count if bt == Ty::Bool => {}
        _ => return None,
    }
    Some(AggInfo {
        kind,
        bind,
        n,
        body: body.clone(),
        local_bases: bases.into_iter().collect(),
    })
}

fn collect_deps(
    e: &CExpr,
    under_agg: bool,
    rule_bind: Option<u32>,
    slot_var: &[usize],
    var_deps: &mut BTreeSet<usize>,
    slot_deps: &mut BTreeSet<usize>,
    bound_deps: &mut BTreeSet<(usize, u32, usize)>,
) {
    match e {
        CExpr::Const(_) | CExpr::BoundIndex { .. } => {}
        CExpr::Slot(s) => {
            // concrete-slot dependency: triggers precisely, and topo ordering
            // derives the producing rule from the slot's owning variable.
            slot_deps.insert(*s);
        }
        CExpr::BoundSlot { base, n, bind } => {
            let var = slot_var[*base];
            if under_agg || Some(*bind) != rule_bind {
                var_deps.insert(var);
            } else {
                bound_deps.insert((*base, *bind, *n));
            }
        }
        CExpr::Unary(_, a) => collect_deps(a, under_agg, rule_bind, slot_var, var_deps, slot_deps, bound_deps),
        CExpr::Binary(_, a, b) => {
            collect_deps(a, under_agg, rule_bind, slot_var, var_deps, slot_deps, bound_deps);
            collect_deps(b, under_agg, rule_bind, slot_var, var_deps, slot_deps, bound_deps);
        }
        CExpr::If(a, b, c) => {
            collect_deps(a, under_agg, rule_bind, slot_var, var_deps, slot_deps, bound_deps);
            collect_deps(b, under_agg, rule_bind, slot_var, var_deps, slot_deps, bound_deps);
            collect_deps(c, under_agg, rule_bind, slot_var, var_deps, slot_deps, bound_deps);
        }
        CExpr::Agg { body, .. } => {
            collect_deps(body, true, rule_bind, slot_var, var_deps, slot_deps, bound_deps)
        }
        CExpr::Call(_, xs) => {
            for x in xs {
                collect_deps(x, under_agg, rule_bind, slot_var, var_deps, slot_deps, bound_deps);
            }
        }
    }
}

fn topo_sort_rules(
    rules: Vec<Rule>,
    target_rule: &HashMap<usize, usize>,
    slot_var: &[usize],
) -> Result<Vec<Rule>> {
    let n = rules.len();
    let mut producers: Vec<Vec<usize>> = vec![Vec::new(); n];
    let mut indeg = vec![0usize; n];
    for (i, r) in rules.iter().enumerate() {
        let mut dvars: Vec<usize> = r.dep_vars.clone();
        for s in &r.dep_slots {
            dvars.push(slot_var[*s]);
        }
        dvars.sort_unstable();
        dvars.dedup();
        for dv in dvars {
            if let Some(&p) = target_rule.get(&dv) {
                if p != i {
                    producers[p].push(i);
                }
            }
        }
    }
    for i in 0..n {
        producers[i].sort_unstable();
        producers[i].dedup();
    }
    for p in 0..n {
        for &c in &producers[p] {
            indeg[c] += 1;
        }
    }
    let mut ready: BTreeSet<usize> = (0..n).filter(|i| indeg[*i] == 0).collect();
    let mut order = Vec::with_capacity(n);
    while let Some(&i) = ready.iter().next() {
        ready.remove(&i);
        order.push(i);
        for &c in &producers[i] {
            indeg[c] -= 1;
            if indeg[c] == 0 {
                ready.insert(c);
            }
        }
    }
    if order.len() != n {
        let stuck: Vec<String> = (0..n)
            .filter(|i| indeg[*i] > 0)
            .map(|i| format!("#{i}->{}", rules[i].target_var))
            .collect();
        return Err(EngineError::Cycle(format!(
            "rules form a dependency cycle (only self-reference is allowed): {}",
            stuck.join(", ")
        )));
    }
    let mut old = rules;
    let mut slots: Vec<Option<Rule>> = old.drain(..).map(Some).collect();
    Ok(order
        .into_iter()
        .map(|i| slots[i].take().unwrap())
        .collect())
}

fn compute_levels(
    rules: &[Rule],
    target_rule: &HashMap<usize, usize>,
    slot_var: &[usize],
) -> Vec<Vec<usize>> {
    let n = rules.len();
    let mut level_of = vec![0usize; n];
    for i in 0..n {
        let mut dvars: Vec<usize> = rules[i].dep_vars.clone();
        for s in &rules[i].dep_slots {
            dvars.push(slot_var[*s]);
        }
        dvars.sort_unstable();
        dvars.dedup();
        for dv in dvars {
            if let Some(&p) = target_rule.get(&dv) {
                if p != i {
                    level_of[i] = level_of[i].max(level_of[p] + 1);
                }
            }
        }
    }
    let max = level_of.iter().copied().max().unwrap_or(0);
    let mut levels = vec![Vec::new(); max + 1];
    for (i, l) in level_of.into_iter().enumerate() {
        levels[l].push(i);
    }
    levels
}

// -------------------------------- actions -----------------------------------

fn param_domain(
    p: &ParamSpec,
    sym: &Symbols<'_>,
) -> Result<Vec<(Value, String)>> {
    if let Some(objs) = sym.entities.get(&p.ty) {
        return Ok(objs
            .iter()
            .enumerate()
            .map(|(i, o)| (Value::Int(i as i64), o.clone()))
            .collect());
    }
    if let Some(vals) = sym.enums.get(&p.ty) {
        return Ok(vals
            .iter()
            .enumerate()
            .map(|(i, o)| (Value::Int(i as i64), o.clone()))
            .collect());
    }
    match p.ty.as_str() {
        "bool" => Ok(vec![
            (Value::Bool(false), "false".to_string()),
            (Value::Bool(true), "true".to_string()),
        ]),
        "int" => {
            if let Some(vals) = &p.values {
                let mut out = Vec::new();
                for v in vals {
                    let val = json_to_value(v)?;
                    if !matches!(val, Value::Int(_)) {
                        return Err(EngineError::Type(format!(
                            "int parameter '{}' has a non-integer domain value",
                            p.name
                        )));
                    }
                    out.push((val, val.to_string()));
                }
                if out.is_empty() {
                    return Err(EngineError::Type(format!("parameter '{}' has empty domain", p.name)));
                }
                Ok(out)
            } else {
                let lo = p.min.ok_or_else(|| {
                    EngineError::Type(format!(
                        "int parameter '{}' needs values, min, or max",
                        p.name
                    ))
                })?;
                let hi = p.max.ok_or_else(|| {
                    EngineError::Type(format!(
                        "int parameter '{}' needs values, min, or max",
                        p.name
                    ))
                })?;
                if lo > hi {
                    return Err(EngineError::Type(format!(
                        "parameter '{}' has min {lo} > max {hi}",
                        p.name
                    )));
                }
                if hi.abs_diff(lo) > 100_000 {
                    return Err(EngineError::Unsupported(format!(
                        "parameter '{}' domain is too large ({lo}..={hi}); bound it explicitly",
                        p.name
                    )));
                }
                Ok((lo..=hi).map(|i| (Value::Int(i), i.to_string())).collect())
            }
        }
        "real" => {
            let vals = p.values.as_ref().ok_or_else(|| {
                EngineError::Type(format!(
                    "real parameter '{}' requires an explicit finite values list",
                    p.name
                ))
            })?;
            let mut out = Vec::new();
            for v in vals {
                let val = json_to_value(v)?;
                let f = val.as_f64()?;
                out.push((Value::Real(f), val.to_string()));
            }
            if out.is_empty() {
                return Err(EngineError::Type(format!("parameter '{}' has empty domain", p.name)));
            }
            Ok(out)
        }
        other => Err(EngineError::Type(format!(
            "parameter '{}' has unknown type '{other}'",
            p.name
        ))),
    }
}

fn substitute(e: &Expr, binds: &BTreeMap<String, Value>, shadow: Option<&str>) -> Result<Expr> {
    Ok(match e {
        Expr::Param(p) => {
            if Some(p.as_str()) == shadow {
                Expr::Param(p.clone())
            } else {
                match binds.get(p) {
                    Some(v) => Expr::Const(*v),
                    None => {
                        return Err(EngineError::Type(format!(
                            "unbound action parameter '?{p}'"
                        )))
                    }
                }
            }
        }
        Expr::Const(v) => Expr::Const(*v),
        Expr::Ident(s) => Expr::Ident(s.clone()),
        Expr::Unary(op, a) => Expr::Unary(*op, Box::new(substitute(a, binds, shadow)?)),
        Expr::Binary(op, a, b) => Expr::Binary(
            *op,
            Box::new(substitute(a, binds, shadow)?),
            Box::new(substitute(b, binds, shadow)?),
        ),
        Expr::If(c, a, b) => Expr::If(
            Box::new(substitute(c, binds, shadow)?),
            Box::new(substitute(a, binds, shadow)?),
            Box::new(substitute(b, binds, shadow)?),
        ),
        Expr::Agg { kind, var, ty, body } => Expr::Agg {
            kind: *kind,
            var: var.clone(),
            ty: ty.clone(),
            body: Box::new(substitute(body, binds, Some(var))?),
        },
        Expr::Call(name, args) => Expr::Call(
            name.clone(),
            args.iter()
                .map(|a| substitute(a, binds, shadow))
                .collect::<Result<Vec<_>>>()?,
        ),
    })
}

fn compile_action(
    aspec: &crate::ir::ActionSpec,
    sym: &Symbols<'_>,
    out: &mut Vec<Action>,
    max_ground: usize,
    next_bind: &mut u32,
) -> Result<()> {
    if !aspec.cost.is_finite() || aspec.cost < 0.0 {
        return Err(EngineError::Type("action costs must be finite and nonnegative".into()));
    }
    if aspec.name.trim().is_empty() {
        return Err(EngineError::Type("action name must be non-empty".into()));
    }
    let mut seen = HashSet::new();
    for p in &aspec.params {
        if !seen.insert(p.name.clone()) {
            return Err(EngineError::Type(format!(
                "action '{}' has duplicate parameter '{}'",
                aspec.name, p.name
            )));
        }
    }
    let mut domains: Vec<Vec<(Value, String)>> = Vec::new();
    let mut total: usize = 1;
    for p in &aspec.params {
        let d = param_domain(p, sym)?;
        total = total.saturating_mul(d.len());
        if total > max_ground {
            return Err(EngineError::Unsupported(format!(
                "action '{}' would ground to more than {max_ground} concrete actions; bound its parameters",
                aspec.name
            )));
        }
        domains.push(d);
    }

    if total > max_ground.saturating_sub(out.len()) {
        return Err(EngineError::Unsupported("resource limit: aggregate grounding".into()));
    }
    // enumerate cartesian product deterministically (last parameter varies fastest)
    let mut combos: Vec<Vec<usize>> = vec![Vec::new()];
    for d in &domains {
        let mut next = Vec::new();
        for c in &combos {
            for i in 0..d.len() {
                let mut cc = c.clone();
                cc.push(i);
                next.push(cc);
            }
        }
        combos = next;
    }

    for combo in combos {
        let mut binds: BTreeMap<String, Value> = BTreeMap::new();
        let mut display: BTreeMap<String, String> = BTreeMap::new();
        for (k, p) in aspec.params.iter().enumerate() {
            let (v, d) = &domains[k][combo[k]];
            binds.insert(p.name.clone(), *v);
            display.insert(p.name.clone(), d.clone());
        }
        let label = format!(
            "{}({})",
            aspec.name,
            aspec
                .params
                .iter()
                .map(|p| display[&p.name].clone())
                .collect::<Vec<_>>()
                .join(",")
        );

        let mut pre = Vec::new();
        for (i, s) in aspec.pre.iter().enumerate() {
            let ast = substitute(&parse_expr(s)?, &binds, None)?;
            let mut bs = Vec::new();
            let (e, t) = compile_expr(&ast, sym, &mut bs, next_bind)?;
            if t != Ty::Bool {
                return Err(EngineError::Type(format!(
                    "precondition {i} of '{}' must be bool, got {}",
                    aspec.name,
                    t.name()
                )));
            }
            pre.push(NamedExpr {
                name: format!("pre[{i}]"),
                expr: e.fold(),
            });
        }
        let mut req = Vec::new();
        for (i, s) in aspec.requires.iter().enumerate() {
            let ast = substitute(&parse_expr(s)?, &binds, None)?;
            let mut bs = Vec::new();
            let (e, t) = compile_expr(&ast, sym, &mut bs, next_bind)?;
            if t != Ty::Bool {
                return Err(EngineError::Type(format!(
                    "requirement {i} of '{}' must be bool, got {}",
                    aspec.name,
                    t.name()
                )));
            }
            req.push(NamedExpr {
                name: format!("requires[{i}]"),
                expr: e.fold(),
            });
        }
        let mut effects = Vec::new();
        let mut written: HashSet<usize> = HashSet::new();
        for es in &aspec.effects {
            let var_id = *sym.var_by_name.get(&es.target).ok_or_else(|| {
                EngineError::Type(format!(
                    "action '{}' writes unknown variable '{}'",
                    aspec.name, es.target
                ))
            })?;
            let var = &sym.vars[var_id];
            if var.kind != VarKind::State {
                return Err(EngineError::Type(format!(
                    "action '{}' writes '{}', which is derived and may only be computed by a rule",
                    aspec.name, es.target
                )));
            }
            let slot = match (&var.entity, &es.index) {
                (None, None) => var.base,
                (None, Some(_)) => {
                    return Err(EngineError::Type(format!(
                        "action '{}' indexes global variable '{}'",
                        aspec.name, es.target
                    )))
                }
                (Some(_ety), None) => {
                    return Err(EngineError::Type(format!(
                        "action '{}' must index entity-indexed variable '{}'",
                        aspec.name, es.target
                    )))
                }
                (Some(ety), Some(idx_src)) => {
                    let idx_ast = substitute(&parse_expr(idx_src)?, &binds, None)?;
                    match idx_ast {
                        Expr::Const(Value::Int(i)) => {
                            if i < 0 || i as usize >= var.n {
                                return Err(EngineError::Type(format!(
                                    "action '{}' index {i} out of range for '{}'",
                                    aspec.name, es.target
                                )));
                            }
                            var.base + i as usize
                        }
                        Expr::Ident(obj) => {
                            let i = sym
                                .object_index
                                .get(&(ety.clone(), obj.clone()))
                                .ok_or_else(|| {
                                    EngineError::Type(format!(
                                        "'{obj}' is not an object of '{ety}'"
                                    ))
                                })?;
                            var.base + i
                        }
                        other => {
                            return Err(EngineError::Unsupported(format!(
                                "action '{}' effect index must resolve to one object, found {other:?}",
                                aspec.name
                            )))
                        }
                    }
                }
            };
            if !written.insert(slot) {
                return Err(EngineError::Type(format!(
                    "action '{}' writes slot {slot} of '{}' more than once",
                    aspec.name, es.target
                )));
            }
            let val_ast = substitute(&parse_expr(&es.value)?, &binds, None)?;
            let mut bs = Vec::new();
            let (e, t) = compile_expr(&val_ast, sym, &mut bs, next_bind)?;
            check_assignable(t, var.ty, &es.target)?;
            effects.push(Effect {
                slot,
                var: var_id,
                expr: e.fold(),
            });
        }
        out.push(Action {
            id: out.len(),
            schema: aspec.name.clone(),
            label,
            bindings: binds,
            display,
            cost: aspec.cost,
            pre,
            requires: req,
            effects,
            unmodeled: aspec.unmodeled,
        });
    }
    Ok(())
}
