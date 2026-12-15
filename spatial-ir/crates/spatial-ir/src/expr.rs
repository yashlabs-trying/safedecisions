use crate::error::{Result, SpatialError};
use crate::geom::Vec3;
use crate::units::{Dimension, Unit};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

/// Runtime value of a typed expression.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Value {
    Scalar(f64),
    Vec3(Vec3),
    Bool(bool),
}

impl Value {
    pub fn as_scalar(&self, context: &str) -> Result<f64> {
        match self {
            Value::Scalar(v) => Ok(*v),
            _ => Err(SpatialError::Type(format!("{context}: expected scalar")),
        )}
    }
    pub fn as_vec(&self) -> Result<Vec3> {
        match self {
            Value::Vec3(v) => Ok(*v),
            _ => Err(SpatialError::Type("expected vector".into())),
        }
    }
    pub fn as_bool(&self) -> Result<bool> {
        match self {
            Value::Bool(v) => Ok(*v),
            _ => Err(SpatialError::Type("expected bool".into())),
        }
    }
    pub fn is_finite(&self) -> bool {
        match self {
            Value::Scalar(v) => v.is_finite(),
            Value::Vec3(v) => v.is_finite(),
            Value::Bool(_) => true,
        }
    }
}

/// Statically inferred type: dimension is tracked for every scalar and vector.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Type {
    Scalar(Dimension),
    Vec3(Dimension),
    Bool,
}

impl Type {
    pub fn dim(&self) -> Option<Dimension> {
        match self { Type::Scalar(d) | Type::Vec3(d) => Some(*d), Type::Bool => None }
    }
    pub fn describe(&self) -> String {
        match self {
            Type::Scalar(d) => format!("scalar[{d}]"),
            Type::Vec3(d) => format!("vec3[{d}]"),
            Type::Bool => "bool".into(),
        }
    }
    fn expect_same(self, other: Type, context: &str) -> Result<Type> {
        if self == other { Ok(self) } else {
            Err(SpatialError::DimensionMismatch {
                expected: self.describe(),
                found: other.describe(),
                context: context.to_string(),
            })
        }
    }
}

pub type TypeEnv = HashMap<String, Type>;
pub type EvalEnv = HashMap<String, Value>;

#[derive(Debug, Clone, PartialEq)]
pub enum Expr {
    Const(f64),
    BoolConst(bool),
    ConstUnit(f64, Dimension, String),
    Var(String),
    Unary { op: UnaryOp, arg: Box<Expr> },
    Binary { op: BinOp, left: Box<Expr>, right: Box<Expr> },
    Call { name: String, args: Vec<Expr> },
    If { cond: Box<Expr>, then: Box<Expr>, else_: Box<Expr> },
    /// Serialized form used to compile discovered equations.
    Json(Box<JsonExpr>),
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "op", rename_all = "snake_case")]
pub enum JsonExpr {
    Const { value: f64 },
    Var { name: String },
    Add { left: Box<JsonExpr>, right: Box<JsonExpr> },
    Sub { left: Box<JsonExpr>, right: Box<JsonExpr> },
    Mul { left: Box<JsonExpr>, right: Box<JsonExpr> },
    Div { left: Box<JsonExpr>, right: Box<JsonExpr> },
    Neg { arg: Box<JsonExpr> },
    Call { name: String, args: Vec<JsonExpr> },
}

impl JsonExpr {
    pub fn to_expr(&self) -> Expr {
        match self {
            JsonExpr::Const { value } => Expr::Const(*value),
            JsonExpr::Var { name } => Expr::Var(name.clone()),
            JsonExpr::Add { left, right } => Expr::Binary { op: BinOp::Add, left: Box::new(left.to_expr()), right: Box::new(right.to_expr()) },
            JsonExpr::Sub { left, right } => Expr::Binary { op: BinOp::Sub, left: Box::new(left.to_expr()), right: Box::new(right.to_expr()) },
            JsonExpr::Mul { left, right } => Expr::Binary { op: BinOp::Mul, left: Box::new(left.to_expr()), right: Box::new(right.to_expr()) },
            JsonExpr::Div { left, right } => Expr::Binary { op: BinOp::Div, left: Box::new(left.to_expr()), right: Box::new(right.to_expr()) },
            JsonExpr::Neg { arg } => Expr::Unary { op: UnaryOp::Neg, arg: Box::new(arg.to_expr()) },
            JsonExpr::Call { name, args } => Expr::Call { name: name.clone(), args: args.iter().map(|a| a.to_expr()).collect() },
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum UnaryOp { Neg, Not }

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum BinOp { Add, Sub, Mul, Div, Lt, Le, Gt, Ge, Eq, Ne, And, Or }

impl Expr {
    pub fn parse(source: &str) -> Result<Expr> {
        let tokens = tokenize(source)?;
        let mut p = Parser { tokens, pos: 0 };
        let e = p.parse_or()?;
        if p.pos != p.tokens.len() {
            return Err(SpatialError::Parse(format!("unexpected token {:?} in `{source}`", p.tokens[p.pos])));
        }
        Ok(e)
    }

    /// Parse and statically type-check against the supplied variable types.
    pub fn compile(source: &str, env: &TypeEnv) -> Result<(Expr, Type)> {
        let e = Expr::parse(source)?;
        let t = e.type_of(env)?;
        Ok((e, t))
    }

    pub fn type_of(&self, env: &TypeEnv) -> Result<Type> {
        match self {
            Expr::Const(_) => Ok(Type::Scalar(Dimension::NONE)),
            Expr::BoolConst(_) => Ok(Type::Bool),
            Expr::ConstUnit(_, d, _) => Ok(Type::Scalar(*d)),
            Expr::Var(name) => env.get(name).copied().ok_or_else(|| SpatialError::UnknownVariable(name.clone())),
            Expr::Json(j) => j.to_expr().type_of(env),
            Expr::Unary { op, arg } => {
                let at = arg.type_of(env)?;
                match op {
                    UnaryOp::Neg => match at {
                        Type::Scalar(_) | Type::Vec3(_) => Ok(at),
                        Type::Bool => Err(SpatialError::Type("cannot negate bool".into())),
                    },
                    UnaryOp::Not => match at {
                        Type::Bool => Ok(Type::Bool),
                        _ => Err(SpatialError::Type("`!` requires bool".into())),
                    },
                }
            }
            Expr::Binary { op, left, right } => {
                let lt = left.type_of(env)?;
                let rt = right.type_of(env)?;
                match op {
                    BinOp::Add | BinOp::Sub => match (lt, rt) {
                        (Type::Scalar(a), Type::Scalar(b)) => {
                            let t = Type::Scalar(a).expect_same(Type::Scalar(b), "add/sub")?;
                            // preserve dimension (same)
                            let _ = t;
                            Ok(Type::Scalar(a))
                        }
                        (Type::Vec3(a), Type::Vec3(b)) => {
                            Type::Vec3(a).expect_same(Type::Vec3(b), "vector add/sub")?;
                            Ok(Type::Vec3(a))
                        }
                        _ => Err(SpatialError::DimensionMismatch {
                            expected: lt.describe(), found: rt.describe(), context: "add/sub".into()
                        }),
                    },
                    BinOp::Mul => match (lt, rt) {
                        (Type::Scalar(a), Type::Scalar(b)) => Ok(Type::Scalar(a.add(b))),
                        (Type::Scalar(a), Type::Vec3(b)) => Ok(Type::Vec3(a.add(b))),
                        (Type::Vec3(a), Type::Scalar(b)) => Ok(Type::Vec3(a.add(b))),
                        _ => Err(SpatialError::Type(format!("cannot multiply {} by {}", lt.describe(), rt.describe()))),
                    },
                    BinOp::Div => match (lt, rt) {
                        (Type::Scalar(a), Type::Scalar(b)) => Ok(Type::Scalar(a.sub(b))),
                        (Type::Vec3(a), Type::Scalar(b)) => Ok(Type::Vec3(a.sub(b))),
                        _ => Err(SpatialError::Type(format!("cannot divide {} by {}", lt.describe(), rt.describe()))),
                    },
                    BinOp::Lt | BinOp::Le | BinOp::Gt | BinOp::Ge => match (lt, rt) {
                        (Type::Scalar(a), Type::Scalar(b)) => {
                            if a != b { return Err(SpatialError::DimensionMismatch { expected: lt.describe(), found: rt.describe(), context: "comparison".into() }); }
                            Ok(Type::Bool)
                        }
                        _ => Err(SpatialError::Type("ordered comparison requires scalars of equal dimension".into())),
                    },
                    BinOp::Eq | BinOp::Ne => {
                        if lt == rt { Ok(Type::Bool) } else {
                            Err(SpatialError::DimensionMismatch { expected: lt.describe(), found: rt.describe(), context: "equality".into() })
                        }
                    }
                    BinOp::And | BinOp::Or => {
                        if lt != Type::Bool || rt != Type::Bool {
                            return Err(SpatialError::Type("boolean operator requires bools".into()));
                        }
                        Ok(Type::Bool)
                    }
                }
            }
            Expr::If { cond, then, else_ } => {
                if cond.type_of(env)? != Type::Bool {
                    return Err(SpatialError::Type("if condition must be bool".into()));
                }
                let tt = then.type_of(env)?;
                let et = else_.type_of(env)?;
                if tt != et {
                    return Err(SpatialError::DimensionMismatch {
                        expected: tt.describe(), found: et.describe(), context: "if branches".into()
                    });
                }
                Ok(tt)
            }
            Expr::Call { name, args } => {
                let types: Vec<Type> = args.iter().map(|a| a.type_of(env)).collect::<Result<_>>()?;
                let need = |idx: usize| -> Result<Type> {
                    types.get(idx).copied().ok_or_else(|| SpatialError::Type(format!("{name} missing argument {idx}")))
                };
                let scalar_dim = |t: Type, ctx: &str| -> Result<Dimension> {
                    match t { Type::Scalar(d) => Ok(d), _ => Err(SpatialError::Type(format!("{name}: {ctx} must be scalar"))) }
                };
                let vec_dim = |t: Type| -> Result<Dimension> {
                    match t { Type::Vec3(d) => Ok(d), _ => Err(SpatialError::Type(format!("{name}: expected vector"))) }
                };
                match name.as_str() {
                    "sin" | "cos" | "tan" => {
                        if types.len() != 1 { return Err(SpatialError::Type(format!("{name} takes 1 argument"))); }
                        let d = scalar_dim(need(0)?, "argument")?;
                        if !d.is_dimensionless() {
                            return Err(SpatialError::DimensionMismatch { expected: "angle (dimensionless radian) or dimensionless".into(), found: d.to_string(), context: name.clone() });
                        }
                        Ok(Type::Scalar(Dimension::NONE))
                    }
                    "exp" | "log" | "ln" => {
                        if types.len() != 1 { return Err(SpatialError::Type(format!("{name} takes 1 argument"))); }
                        let d = scalar_dim(need(0)?, "argument")?;
                        if !d.is_dimensionless() {
                            return Err(SpatialError::DimensionMismatch { expected: "1".into(), found: d.to_string(), context: name.clone() });
                        }
                        Ok(Type::Scalar(Dimension::NONE))
                    }
                    "sqrt" => {
                        if types.len() != 1 { return Err(SpatialError::Type("sqrt takes 1 argument".into())); }
                        let d = scalar_dim(need(0)?, "argument")?;
                        let half = Dimension {
                            length: d.length / 2, mass: d.mass / 2, time: d.time / 2, current: d.current / 2,
                            temperature: d.temperature / 2, amount: d.amount / 2, angle: d.angle / 2,
                        };
                        // only even exponents are supported by the integer dimension lattice
                        if (Dimension { length: half.length * 2, mass: half.mass * 2, time: half.time * 2, current: half.current * 2, temperature: half.temperature * 2, amount: half.amount * 2, angle: half.angle * 2 }) != d {
                            return Err(SpatialError::DimensionMismatch { expected: "even exponents".into(), found: d.to_string(), context: "sqrt".into() });
                        }
                        Ok(Type::Scalar(half))
                    }
                    "abs" => {
                        if types.len() != 1 { return Err(SpatialError::Type("abs takes 1 argument".into())); }
                        match need(0)? {
                            Type::Scalar(d) => Ok(Type::Scalar(d)),
                            Type::Vec3(d) => Ok(Type::Scalar(d)),
                            _ => Err(SpatialError::Type("abs expects scalar or vector".into())),
                        }
                    }
                    "norm" | "length" => {
                        if types.len() != 1 { return Err(SpatialError::Type(format!("{name} takes 1 argument"))); }
                        let d = vec_dim(need(0)?)?;
                        Ok(Type::Scalar(d))
                    }
                    "dot" => {
                        if types.len() != 2 { return Err(SpatialError::Type("dot takes 2 arguments".into())); }
                        let a = vec_dim(need(0)?)?;
                        let b = vec_dim(need(1)?)?;
                        Ok(Type::Scalar(a.add(b)))
                    }
                    "cross" => {
                        if types.len() != 2 { return Err(SpatialError::Type("cross takes 2 arguments".into())); }
                        let a = vec_dim(need(0)?)?;
                        let b = vec_dim(need(1)?)?;
                        Ok(Type::Vec3(a.add(b)))
                    }
                    "pow_int" => {
                        if types.len() != 2 { return Err(SpatialError::Type("pow_int takes 2 arguments".into())); }
                        let d = scalar_dim(need(0)?, "base")?;
                        let exp = match args[1] { Expr::Const(v) if v.fract() == 0.0 => v as i8, _ => return Err(SpatialError::Type("pow_int exponent must be constant integer".into())) };
                        Ok(Type::Scalar(d.scale(exp)))
                    }
                    "vec" => {
                        if types.len() != 3 { return Err(SpatialError::Type("vec takes 3 arguments".into())); }
                        let a = scalar_dim(need(0)?, "component")?;
                        if scalar_dim(need(1)?, "component")? != a || scalar_dim(need(2)?, "component")? != a {
                            return Err(SpatialError::DimensionMismatch { expected: a.to_string(), found: "mixed".into(), context: "vec".into() });
                        }
                        Ok(Type::Vec3(a))
                    }
                    "min" | "max" => {
                        if types.len() != 2 { return Err(SpatialError::Type(format!("{name} takes 2 arguments"))); }
                        let a = scalar_dim(need(0)?, "argument")?;
                        let b = scalar_dim(need(1)?, "argument")?;
                        if a != b { return Err(SpatialError::DimensionMismatch { expected: a.to_string(), found: b.to_string(), context: name.clone() }); }
                        Ok(Type::Scalar(a))
                    }
                    "clamp" => {
                        if types.len() != 3 { return Err(SpatialError::Type("clamp takes 3 arguments".into())); }
                        let a = scalar_dim(need(0)?, "value")?;
                        if scalar_dim(need(1)?, "min")? != a || scalar_dim(need(2)?, "max")? != a {
                            return Err(SpatialError::DimensionMismatch { expected: a.to_string(), found: "mixed".into(), context: "clamp".into() });
                        }
                        Ok(Type::Scalar(a))
                    }
                    "if" => {
                        if types.len() != 3 { return Err(SpatialError::Type("if takes 3 arguments".into())); }
                        if need(0)? != Type::Bool { return Err(SpatialError::Type("if condition must be bool".into())); }
                        let a = need(1)?; let b = need(2)?;
                        if a != b { return Err(SpatialError::DimensionMismatch { expected: a.describe(), found: b.describe(), context: "if".into() }); }
                        Ok(a)
                    }
                    _ => Err(SpatialError::UnknownVariable(format!("function {name}"))),
                }
            }
        }
    }

    pub fn eval(&self, env: &EvalEnv) -> Result<Value> {
        let v = match self {
            Expr::Const(v) => Value::Scalar(*v),
            Expr::BoolConst(b) => Value::Bool(*b),
            Expr::ConstUnit(v, _, _) => Value::Scalar(*v),
            Expr::Var(name) => *env.get(name).ok_or_else(|| SpatialError::UnknownVariable(name.clone()))?,
            Expr::Json(j) => return j.to_expr().eval(env),
            Expr::Unary { op, arg } => {
                let a = arg.eval(env)?;
                match op {
                    UnaryOp::Neg => match a {
                        Value::Scalar(x) => Value::Scalar(-x),
                        Value::Vec3(v) => Value::Vec3(v.scale(-1.0)),
                        Value::Bool(_) => return Err(SpatialError::Type("cannot negate bool".into())),
                    },
                    UnaryOp::Not => Value::Bool(!a.as_bool()?),
                }
            }
            Expr::Binary { op, left, right } => match op {
                BinOp::And => {
                    let l = left.eval(env)?.as_bool()?;
                    if !l { Value::Bool(false) } else { Value::Bool(right.eval(env)?.as_bool()?) }
                }
                BinOp::Or => {
                    let l = left.eval(env)?.as_bool()?;
                    if l { Value::Bool(true) } else { Value::Bool(right.eval(env)?.as_bool()?) }
                }
                _ => {
                    let l = left.eval(env)?;
                    let r = right.eval(env)?;
                    match (op, l, r) {
                        (BinOp::Add, Value::Scalar(a), Value::Scalar(b)) => Value::Scalar(a + b),
                        (BinOp::Sub, Value::Scalar(a), Value::Scalar(b)) => Value::Scalar(a - b),
                        (BinOp::Mul, Value::Scalar(a), Value::Scalar(b)) => Value::Scalar(a * b),
                        (BinOp::Div, Value::Scalar(a), Value::Scalar(b)) => {
                            if b == 0.0 { return Err(SpatialError::Numerical("division by zero".into())); }
                            Value::Scalar(a / b)
                        }
                        (BinOp::Add, Value::Vec3(a), Value::Vec3(b)) => Value::Vec3(a.add(b)),
                        (BinOp::Sub, Value::Vec3(a), Value::Vec3(b)) => Value::Vec3(a.sub(b)),
                        (BinOp::Mul, Value::Scalar(a), Value::Vec3(b)) => Value::Vec3(b.scale(a)),
                        (BinOp::Mul, Value::Vec3(a), Value::Scalar(b)) => Value::Vec3(a.scale(b)),
                        (BinOp::Div, Value::Vec3(a), Value::Scalar(b)) => {
                            if b == 0.0 { return Err(SpatialError::Numerical("division by zero".into())); }
                            Value::Vec3(a.scale(1.0 / b))
                        }
                        (BinOp::Lt, Value::Scalar(a), Value::Scalar(b)) => Value::Bool(a < b),
                        (BinOp::Le, Value::Scalar(a), Value::Scalar(b)) => Value::Bool(a <= b),
                        (BinOp::Gt, Value::Scalar(a), Value::Scalar(b)) => Value::Bool(a > b),
                        (BinOp::Ge, Value::Scalar(a), Value::Scalar(b)) => Value::Bool(a >= b),
                        (BinOp::Eq, a, b) => Value::Bool(values_equal(a, b)?),
                        (BinOp::Ne, a, b) => Value::Bool(!values_equal(a, b)?),
                        _ => return Err(SpatialError::Type(format!("invalid operands for {op:?}"))),
                    }
                }
            },
            Expr::If { cond, then, else_ } => {
                if cond.eval(env)?.as_bool()? { then.eval(env)? } else { else_.eval(env)? }
            }
            Expr::Call { name, args } => {
                let mut vals = Vec::with_capacity(args.len());
                for a in args { vals.push(a.eval(env)?); }
                let s = |i: usize| -> Result<f64> { vals[i].as_scalar(name) };
                let v = |i: usize| -> Result<Vec3> { vals[i].as_vec() };
                let result = match name.as_str() {
                    "sin" => Value::Scalar(s(0)?.sin()),
                    "cos" => Value::Scalar(s(0)?.cos()),
                    "tan" => Value::Scalar(s(0)?.tan()),
                    "exp" => Value::Scalar(s(0)?.exp()),
                    "log" | "ln" => {
                        let x = s(0)?;
                        if x <= 0.0 { return Err(SpatialError::Numerical("log of non-positive value".into())); }
                        Value::Scalar(x.ln())
                    }
                    "sqrt" => {
                        let x = s(0)?;
                        if x < 0.0 { return Err(SpatialError::Numerical("sqrt of negative value".into())); }
                        Value::Scalar(x.sqrt())
                    }
                    "abs" => match vals[0] {
                        Value::Scalar(x) => Value::Scalar(x.abs()),
                        Value::Vec3(x) => Value::Scalar(x.norm()),
                        Value::Bool(_) => return Err(SpatialError::Type("abs on bool".into())),
                    },
                    "norm" | "length" => Value::Scalar(v(0)?.norm()),
                    "dot" => Value::Scalar(v(0)?.dot(v(1)?)),
                    "cross" => Value::Vec3(v(0)?.cross(v(1)?)),
                    "pow_int" => {
                        let exp = match args[1] { Expr::Const(v) => v as i32, _ => return Err(SpatialError::Type("pow_int exponent must be constant".into())) };
                        Value::Scalar(s(0)?.powi(exp))
                    }
                    "vec" => Value::Vec3(Vec3::new(s(0)?, s(1)?, s(2)?)),
                    "min" => Value::Scalar(s(0)?.min(s(1)?)),
                    "max" => Value::Scalar(s(0)?.max(s(1)?)),
                    "clamp" => {
                        let (x, lo, hi) = (s(0)?, s(1)?, s(2)?);
                        if lo > hi { return Err(SpatialError::Numerical("clamp min > max".into())); }
                        Value::Scalar(x.max(lo).min(hi))
                    }
                    "if" => match vals[0].as_bool()? { true => vals[1], false => vals[2] },
                    _ => return Err(SpatialError::UnknownVariable(format!("function {name}"))),
                };
                if !result.is_finite() {
                    return Err(SpatialError::NonFinite(format!("result of {name}")));
                }
                result
            }
        };
        if !v.is_finite() { return Err(SpatialError::NonFinite("expression result".into())); }
        Ok(v)
    }

    pub fn eval_scalar(&self, env: &EvalEnv) -> Result<f64> { self.eval(env)?.as_scalar("scalar expression") }
    pub fn eval_vec(&self, env: &EvalEnv) -> Result<Vec3> { self.eval(env)?.as_vec() }
    pub fn eval_bool(&self, env: &EvalEnv) -> Result<bool> { self.eval(env)?.as_bool() }

    /// If the top-level node is a scalar comparison, return the signed margin
    /// `left - right` for continuous event detection. Returns None otherwise.
    pub fn guard_margin(&self, env: &EvalEnv) -> Result<Option<f64>> {
        match self {
            Expr::Binary { op, left, right } if matches!(op, BinOp::Lt | BinOp::Le | BinOp::Gt | BinOp::Ge) => {
                let l = left.eval_scalar(env)?;
                let r = right.eval_scalar(env)?;
                let margin = match op {
                    BinOp::Lt | BinOp::Le => l - r,
                    BinOp::Gt | BinOp::Ge => r - l,
                    _ => unreachable!(),
                };
                Ok(Some(margin))
            }
            Expr::Binary { op: BinOp::And, left, right } => {
                match (left.guard_margin(env)?, right.guard_margin(env)?) {
                    (Some(a), Some(b)) => Ok(Some(a.max(b))),
                    _ => Ok(None),
                }
            }
            Expr::Binary { op: BinOp::Or, left, right } => {
                match (left.guard_margin(env)?, right.guard_margin(env)?) {
                    (Some(a), Some(b)) => Ok(Some(a.min(b))),
                    _ => Ok(None),
                }
            }
            Expr::Unary { op: UnaryOp::Not, arg } => Ok(arg.guard_margin(env)?.map(|m| -m)),
            _ => Ok(None),
        }
    }
}

fn values_equal(a: Value, b: Value) -> Result<bool> {
    match (a, b) {
        (Value::Scalar(x), Value::Scalar(y)) => Ok((x - y).abs() <= 1e-12 * x.abs().max(y.abs()).max(1.0)),
        (Value::Vec3(x), Value::Vec3(y)) => Ok(x.sub(y).norm() <= 1e-12),
        (Value::Bool(x), Value::Bool(y)) => Ok(x == y),
        _ => Err(SpatialError::Type("equality on incompatible values".into())),
    }
}

#[derive(Debug, Clone, PartialEq)]
enum Token {
    Number(f64),
    Ident(String),
    Str(String),
    LParen, RParen, Comma, Caret,
    Plus, Minus, Star, Slash,
    Lt, Le, Gt, Ge, EqEq, NotEq,
    And, Or, Bang,
}

fn tokenize(src: &str) -> Result<Vec<Token>> {
    let chars: Vec<char> = src.chars().collect();
    let mut i = 0;
    let mut out = Vec::new();
    while i < chars.len() {
        let c = chars[i];
        if c.is_whitespace() { i += 1; continue; }
        if c.is_ascii_digit() || (c == '.' && i + 1 < chars.len() && chars[i + 1].is_ascii_digit()) {
            let start = i;
            while i < chars.len() && (chars[i].is_ascii_digit() || chars[i] == '.' || chars[i] == 'e' || chars[i] == 'E' || ((chars[i] == '+' || chars[i] == '-') && i > start && (chars[i - 1] == 'e' || chars[i - 1] == 'E'))) { i += 1; }
            let s: String = chars[start..i].iter().collect();
            let v: f64 = s.parse().map_err(|_| SpatialError::Parse(format!("invalid number `{s}`")))?;
            out.push(Token::Number(v));
            continue;
        }
        if c.is_alphabetic() || c == '_' {
            let start = i;
            while i < chars.len() && (chars[i].is_alphanumeric() || chars[i] == '_' || chars[i] == '.') { i += 1; }
            out.push(Token::Ident(chars[start..i].iter().collect()));
            continue;
        }
        if c == '"' {
            i += 1;
            let start = i;
            while i < chars.len() && chars[i] != '"' { i += 1; }
            if i >= chars.len() { return Err(SpatialError::Parse("unterminated string".into())); }
            out.push(Token::Str(chars[start..i].iter().collect()));
            i += 1;
            continue;
        }
        let next = chars.get(i + 1).copied();
        match (c, next) {
            ('(', _) => { out.push(Token::LParen); i += 1; }
            (')', _) => { out.push(Token::RParen); i += 1; }
            (',', _) => { out.push(Token::Comma); i += 1; }
            ('+', _) => { out.push(Token::Plus); i += 1; }
            ('-', _) => { out.push(Token::Minus); i += 1; }
            ('*', _) => { out.push(Token::Star); i += 1; }
            ('/', _) => { out.push(Token::Slash); i += 1; }
            ('^', _) => { out.push(Token::Caret); i += 1; }
            ('<', Some('=')) => { out.push(Token::Le); i += 2; }
            ('>', Some('=')) => { out.push(Token::Ge); i += 2; }
            ('<', _) => { out.push(Token::Lt); i += 1; }
            ('>', _) => { out.push(Token::Gt); i += 1; }
            ('=', Some('=')) => { out.push(Token::EqEq); i += 2; }
            ('!', Some('=')) => { out.push(Token::NotEq); i += 2; }
            ('&', Some('&')) => { out.push(Token::And); i += 2; }
            ('|', Some('|')) => { out.push(Token::Or); i += 2; }
            ('!', _) => { out.push(Token::Bang); i += 1; }
            _ => return Err(SpatialError::Parse(format!("unexpected character `{c}`"))),
        }
    }
    if out.len() > 20_000 { return Err(SpatialError::Parse("expression token limit exceeded".into())); }
    Ok(out)
}

struct Parser { tokens: Vec<Token>, pos: usize }

impl Parser {
    fn peek(&self) -> Option<&Token> { self.tokens.get(self.pos) }
    fn next(&mut self) -> Option<Token> { let t = self.tokens.get(self.pos).cloned(); if t.is_some() { self.pos += 1; } t }
    fn expect(&mut self, tok: Token) -> Result<()> {
        if self.peek() == Some(&tok) { self.pos += 1; Ok(()) } else { Err(SpatialError::Parse(format!("expected {tok:?}, found {:?}", self.peek()))) }
    }
    fn parse_or(&mut self) -> Result<Expr> {
        let mut left = self.parse_and()?;
        while self.peek() == Some(&Token::Or) {
            self.pos += 1;
            let right = self.parse_and()?;
            left = Expr::Binary { op: BinOp::Or, left: Box::new(left), right: Box::new(right) };
        }
        Ok(left)
    }
    fn parse_and(&mut self) -> Result<Expr> {
        let mut left = self.parse_cmp()?;
        while self.peek() == Some(&Token::And) {
            self.pos += 1;
            let right = self.parse_cmp()?;
            left = Expr::Binary { op: BinOp::And, left: Box::new(left), right: Box::new(right) };
        }
        Ok(left)
    }
    fn parse_cmp(&mut self) -> Result<Expr> {
        let left = self.parse_add()?;
        let op = match self.peek() {
            Some(Token::Lt) => BinOp::Lt, Some(Token::Le) => BinOp::Le,
            Some(Token::Gt) => BinOp::Gt, Some(Token::Ge) => BinOp::Ge,
            Some(Token::EqEq) => BinOp::Eq, Some(Token::NotEq) => BinOp::Ne,
            _ => return Ok(left),
        };
        self.pos += 1;
        let right = self.parse_add()?;
        Ok(Expr::Binary { op, left: Box::new(left), right: Box::new(right) })
    }
    fn parse_add(&mut self) -> Result<Expr> {
        let mut left = self.parse_mul()?;
        loop {
            let op = match self.peek() { Some(Token::Plus) => BinOp::Add, Some(Token::Minus) => BinOp::Sub, _ => break };
            self.pos += 1;
            let right = self.parse_mul()?;
            left = Expr::Binary { op, left: Box::new(left), right: Box::new(right) };
        }
        Ok(left)
    }
    fn parse_mul(&mut self) -> Result<Expr> {
        let mut left = self.parse_unary()?;
        loop {
            let op = match self.peek() { Some(Token::Star) => BinOp::Mul, Some(Token::Slash) => BinOp::Div, _ => break };
            self.pos += 1;
            let right = self.parse_unary()?;
            left = Expr::Binary { op, left: Box::new(left), right: Box::new(right) };
        }
        Ok(left)
    }
    fn parse_unary(&mut self) -> Result<Expr> {
        match self.peek() {
            Some(Token::Minus) => { self.pos += 1; Ok(Expr::Unary { op: UnaryOp::Neg, arg: Box::new(self.parse_unary()?) }) }
            Some(Token::Bang) => { self.pos += 1; Ok(Expr::Unary { op: UnaryOp::Not, arg: Box::new(self.parse_unary()?) }) }
            _ => self.parse_pow(),
        }
    }
    fn parse_pow(&mut self) -> Result<Expr> {
        let base = self.parse_primary()?;
        if self.peek() == Some(&Token::Caret) {
            self.pos += 1;
            let exp = match self.next() {
                Some(Token::Number(v)) if v.fract() == 0.0 && v.abs() <= 12.0 => v as i32,
                other => return Err(SpatialError::Parse(format!("exponent must be an integer literal, got {other:?}"))),
            };
            return Ok(Expr::Call { name: "pow_int".into(), args: vec![base, Expr::Const(exp as f64)] });
        }
        Ok(base)
    }
    fn parse_primary(&mut self) -> Result<Expr> {
        match self.next() {
            Some(Token::Number(v)) => Ok(Expr::Const(v)),
            Some(Token::Ident(name)) => {
                if self.peek() == Some(&Token::LParen) {
                    self.pos += 1;
                    if name == "const" {
                        let v = match self.next() { Some(Token::Number(v)) => v, other => return Err(SpatialError::Parse(format!("const expects numeric literal, got {other:?}"))) };
                        self.expect(Token::Comma)?;
                        let unit_str = match self.next() { Some(Token::Str(s)) => s, other => return Err(SpatialError::Parse(format!("const expects unit string, got {other:?}"))) };
                        self.expect(Token::RParen)?;
                        let u = Unit::parse(&unit_str)?;
                        if !(v * u.scale).is_finite() { return Err(SpatialError::NonFinite("const".into())); }
                        return Ok(Expr::ConstUnit(v * u.scale, u.dim, unit_str));
                    }
                    let mut args = Vec::new();
                    if self.peek() != Some(&Token::RParen) {
                        loop {
                            args.push(self.parse_or()?);
                            if self.peek() == Some(&Token::Comma) { self.pos += 1; continue; }
                            break;
                        }
                    }
                    self.expect(Token::RParen)?;
                    Ok(Expr::Call { name, args })
                } else if name == "true" {
                    Ok(Expr::BoolConst(true))
                } else if name == "false" {
                    Ok(Expr::BoolConst(false))
                } else if name == "pi" {
                    Ok(Expr::Const(std::f64::consts::PI))
                } else {
                    Ok(Expr::Var(name))
                }
            }
            Some(Token::LParen) => {
                let e = self.parse_or()?;
                self.expect(Token::RParen)?;
                Ok(e)
            }
            other => Err(SpatialError::Parse(format!("unexpected token {other:?}"))),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::units::Dimension;

    fn env() -> (TypeEnv, EvalEnv) {
        let mut t = TypeEnv::new();
        let mut v = EvalEnv::new();
        t.insert("x".into(), Type::Scalar(Dimension::L));
        t.insert("v".into(), Type::Scalar(Dimension::VELOCITY));
        t.insert("m".into(), Type::Scalar(Dimension::M));
        t.insert("t".into(), Type::Scalar(Dimension::T));
        t.insert("g".into(), Type::Scalar(Dimension::ACCEL));
        t.insert("pos".into(), Type::Vec3(Dimension::L));
        v.insert("x".into(), Value::Scalar(2.0));
        v.insert("v".into(), Value::Scalar(3.0));
        v.insert("m".into(), Value::Scalar(4.0));
        v.insert("t".into(), Value::Scalar(1.0));
        v.insert("g".into(), Value::Scalar(9.81));
        v.insert("pos".into(), Value::Vec3(Vec3::new(1.0, 2.0, 3.0)));
        (t, v)
    }

    #[test]
    fn rejects_velocity_plus_mass() {
        let (t, _) = env();
        let err = Expr::compile("v + m", &t).unwrap_err();
        assert!(matches!(err, SpatialError::DimensionMismatch { .. }));
    }

    #[test]
    fn accepts_energy_expression() {
        let (t, v) = env();
        let (e, ty) = Expr::compile("0.5*m*v^2 + x*g*m", &t).unwrap();
        assert_eq!(ty, Type::Scalar(Dimension::ENERGY));
        let value = e.eval_scalar(&v).unwrap();
        assert!((value - (0.5 * 4.0 * 9.0 + 2.0 * 9.81 * 4.0)).abs() < 1e-9);
    }

    #[test]
    fn rejects_trigonometric_function_of_velocity() {
        let (t, _) = env();
        let err = Expr::compile("sin(v)", &t).unwrap_err();
        assert!(matches!(err, SpatialError::DimensionMismatch { .. }));
    }

    #[test]
    fn rejects_division_by_zero_at_runtime() {
        let (t, v) = env();
        let (e, _) = Expr::compile("x / 0", &t).unwrap();
        assert!(e.eval_scalar(&v).is_err());
    }

    #[test]
    fn vector_ops_are_typed() {
        let (t, v) = env();
        let (e, ty) = Expr::compile("dot(pos, pos)", &t).unwrap();
        assert_eq!(ty, Type::Scalar(Dimension { length: 2, ..Dimension::NONE }));
        assert!((e.eval_scalar(&v).unwrap() - 14.0).abs() < 1e-12);
    }
}
