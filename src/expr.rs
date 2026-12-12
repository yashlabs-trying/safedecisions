//! A small, explicit expression language plus its compiled form.
//!
//! Grammar (informal):
//!   expr    := implies
//!   implies := or ('=>' implies)?
//!   or      := and ('||' and)*
//!   and     := not ('&&' not)*
//!   not     := '!' not | compare
//!   compare := add (('=='|'!='|'<='|'>='|'<'|'>') add)?
//!   add     := mul (('+'|'-') mul)*
//!   mul     := unary (('*'|'/'|'%') unary)*
//!   unary   := '-' unary | '!' unary | primary
//!   primary := number | 'true' | 'false'
//!            | 'if' expr 'then' expr 'else' expr
//!            | ('sum'|'min'|'max'|'count'|'forall'|'exists')
//!                 '(' '?'id 'in' type ',' expr ')'
//!            | id '(' args ')' | '?'id | id | '(' expr ')'
//!
//! There are no implicit coercions from unknown values: an undefined variable,
//! a type mismatch, or a dynamic index is a compile error.

use crate::value;
use crate::{EngineError, Result, Value};

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum UnOp {
    Neg,
    Not,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum BinOp {
    Add,
    Sub,
    Mul,
    Div,
    Mod,
    Eq,
    Ne,
    Lt,
    Le,
    Gt,
    Ge,
    And,
    Or,
    Implies,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum AggKind {
    Sum,
    Min,
    Max,
    Count,
    Forall,
    Exists,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Func {
    Abs,
    Sqrt,
    Floor,
    Ceil,
    Round,
    Pow,
    Min,
    Max,
    Clamp,
    ToInt,
    ToReal,
}

#[derive(Clone, Debug)]
pub enum Expr {
    Const(Value),
    Ident(String),
    Param(String),
    Unary(UnOp, Box<Expr>),
    Binary(BinOp, Box<Expr>, Box<Expr>),
    If(Box<Expr>, Box<Expr>, Box<Expr>),
    Agg {
        kind: AggKind,
        var: String,
        ty: String,
        body: Box<Expr>,
    },
    Call(String, Vec<Expr>),
}

// ------------------------------- tokenizer -----------------------------------

#[derive(Clone, Debug, PartialEq)]
enum Tok {
    Num(Value),
    Ident(String),
    Param(String),
    Op(&'static str),
    LParen,
    RParen,
    Comma,
    Eof,
}

fn tokenize(src: &str) -> Result<Vec<Tok>> {
    let bytes = src.as_bytes();
    let mut i = 0usize;
    let mut out = Vec::new();
    while i < bytes.len() {
        if out.len() >= MAX_TOKENS {
            return Err(EngineError::Parse("expression token limit exceeded".into()));
        }
        let c = bytes[i] as char;
        if c.is_whitespace() {
            i += 1;
            continue;
        }
        if c == '#' || (c == '/' && i + 1 < bytes.len() && bytes[i + 1] == b'/') {
            while i < bytes.len() && bytes[i] != b'\n' {
                i += 1;
            }
            continue;
        }
        if c == '(' {
            out.push(Tok::LParen);
            i += 1;
            continue;
        }
        if c == ')' {
            out.push(Tok::RParen);
            i += 1;
            continue;
        }
        if c == ',' {
            out.push(Tok::Comma);
            i += 1;
            continue;
        }
        if c == '?' {
            i += 1;
            let start = i;
            while i < bytes.len() && is_ident_char(bytes[i] as char) {
                i += 1;
            }
            if start == i {
                return Err(EngineError::Parse("expected parameter name after '?'".into()));
            }
            out.push(Tok::Param(src[start..i].to_string()));
            continue;
        }
        if c.is_ascii_digit() || (c == '.' && i + 1 < bytes.len() && (bytes[i + 1] as char).is_ascii_digit()) {
            let start = i;
            let mut is_real = false;
            while i < bytes.len() && (bytes[i] as char).is_ascii_digit() {
                i += 1;
            }
            if i < bytes.len() && bytes[i] == b'.' {
                is_real = true;
                i += 1;
                while i < bytes.len() && (bytes[i] as char).is_ascii_digit() {
                    i += 1;
                }
            }
            if i < bytes.len() && (bytes[i] == b'e' || bytes[i] == b'E') {
                is_real = true;
                i += 1;
                if i < bytes.len() && (bytes[i] == b'+' || bytes[i] == b'-') {
                    i += 1;
                }
                while i < bytes.len() && (bytes[i] as char).is_ascii_digit() {
                    i += 1;
                }
            }
            let text = &src[start..i];
            if is_real {
                let f: f64 = text
                    .parse()
                    .map_err(|_| EngineError::Parse(format!("invalid number '{text}'")))?;
                out.push(Tok::Num(Value::real(f)?));
            } else {
                let v: i64 = text
                    .parse()
                    .map_err(|_| EngineError::Parse(format!("invalid integer '{text}'")))?;
                out.push(Tok::Num(Value::Int(v)));
            }
            continue;
        }
        if is_ident_start(c) {
            let start = i;
            while i < bytes.len() && is_ident_char(bytes[i] as char) {
                i += 1;
            }
            out.push(Tok::Ident(src[start..i].to_string()));
            continue;
        }
        // operators, longest match first
        let two = src.get(i..i + 2).unwrap_or("");
        let op2: Option<&'static str> = match two {
            "==" => Some("=="),
            "!=" => Some("!="),
            "<=" => Some("<="),
            ">=" => Some(">="),
            "&&" => Some("&&"),
            "||" => Some("||"),
            "=>" => Some("=>"),
            _ => None,
        };
        if let Some(op) = op2 {
            out.push(Tok::Op(op));
            i += 2;
            continue;
        }
        let op1: Option<&'static str> = match c {
            '+' => Some("+"),
            '-' => Some("-"),
            '*' => Some("*"),
            '/' => Some("/"),
            '%' => Some("%"),
            '<' => Some("<"),
            '>' => Some(">"),
            '!' => Some("!"),
            _ => None,
        };
        if let Some(op) = op1 {
            out.push(Tok::Op(op));
            i += 1;
            continue;
        }
        return Err(EngineError::Parse(format!(
            "unexpected character '{}' at byte {i}",
            c
        )));
    }
    out.push(Tok::Eof);
    Ok(out)
}

fn is_ident_start(c: char) -> bool {
    c.is_ascii_alphabetic() || c == '_'
}
fn is_ident_char(c: char) -> bool {
    c.is_ascii_alphanumeric() || c == '_' || c == '-'
}

// -------------------------------- parser -------------------------------------

pub struct Parser {
    toks: Vec<Tok>,
    pos: usize,
    depth: usize,
}

// Parentheses recurse through all precedence levels. Leave room for those
// frames on the default test thread stack, including in debug builds.
const MAX_DEPTH: usize = 128;
// A flat operator chain also builds a recursive tree, independent of nesting.
const MAX_TOKENS: usize = 512;

impl Parser {
    pub fn new(src: &str) -> Result<Parser> {
        let toks = tokenize(src)?;
        if toks.len() > MAX_TOKENS {
            return Err(EngineError::Parse(format!(
                "expression exceeds {MAX_TOKENS} tokens"
            )));
        }
        Ok(Parser {
            toks,
            pos: 0,
            depth: 0,
        })
    }

    fn enter(&mut self) -> Result<()> {
        self.depth += 1;
        if self.depth > MAX_DEPTH {
            self.depth -= 1;
            return Err(EngineError::Parse(format!(
                "expression nesting exceeds {MAX_DEPTH} levels"
            )));
        }
        Ok(())
    }
    fn leave(&mut self) {
        self.depth = self.depth.saturating_sub(1);
    }

    fn peek(&self) -> &Tok {
        &self.toks[self.pos]
    }
    fn peek_at(&self, k: usize) -> &Tok {
        self.toks.get(self.pos + k).unwrap_or(&Tok::Eof)
    }
    fn bump(&mut self) -> Tok {
        let t = self.toks[self.pos].clone();
        self.pos += 1;
        t
    }
    fn eat_op(&mut self, op: &str) -> bool {
        if let Tok::Op(o) = self.peek() {
            if *o == op {
                self.pos += 1;
                return true;
            }
        }
        false
    }
    fn expect_lparen(&mut self) -> Result<()> {
        if matches!(self.peek(), Tok::LParen) {
            self.pos += 1;
            Ok(())
        } else {
            Err(EngineError::Parse(format!("expected '(', found {:?}", self.peek())))
        }
    }
    fn expect_rparen(&mut self) -> Result<()> {
        if matches!(self.peek(), Tok::RParen) {
            self.pos += 1;
            Ok(())
        } else {
            Err(EngineError::Parse(format!("expected ')', found {:?}", self.peek())))
        }
    }
    fn eat_ident(&mut self, kw: &str) -> bool {
        if let Tok::Ident(s) = self.peek() {
            if s == kw {
                self.pos += 1;
                return true;
            }
        }
        false
    }

    pub fn parse(mut self) -> Result<Expr> {
        let e = self.parse_implies()?;
        match self.peek() {
            Tok::Eof => Ok(e),
            other => Err(EngineError::Parse(format!("trailing tokens: {other:?}"))),
        }
    }

    fn parse_implies(&mut self) -> Result<Expr> {
        self.enter()?;
        let r = self.parse_implies_inner();
        self.leave();
        r
    }

    fn parse_implies_inner(&mut self) -> Result<Expr> {
        let lhs = self.parse_or()?;
        if self.eat_op("=>") {
            let rhs = self.parse_implies()?;
            return Ok(Expr::Binary(BinOp::Implies, Box::new(lhs), Box::new(rhs)));
        }
        Ok(lhs)
    }

    fn parse_or(&mut self) -> Result<Expr> {
        let mut lhs = self.parse_and()?;
        while self.eat_op("||") {
            let rhs = self.parse_and()?;
            lhs = Expr::Binary(BinOp::Or, Box::new(lhs), Box::new(rhs));
        }
        Ok(lhs)
    }

    fn parse_and(&mut self) -> Result<Expr> {
        let mut lhs = self.parse_not()?;
        while self.eat_op("&&") {
            let rhs = self.parse_not()?;
            lhs = Expr::Binary(BinOp::And, Box::new(lhs), Box::new(rhs));
        }
        Ok(lhs)
    }

    fn parse_not(&mut self) -> Result<Expr> {
        self.enter()?;
        let r = self.parse_not_inner();
        self.leave();
        r
    }

    fn parse_not_inner(&mut self) -> Result<Expr> {
        if self.eat_op("!") {
            return Ok(Expr::Unary(UnOp::Not, Box::new(self.parse_not()?)));
        }
        self.parse_compare()
    }

    fn parse_compare(&mut self) -> Result<Expr> {
        let mut lhs = self.parse_add()?;
        loop {
            let op = match self.peek() {
                Tok::Op(o) => match *o {
                    "==" => Some(BinOp::Eq),
                    "!=" => Some(BinOp::Ne),
                    "<" => Some(BinOp::Lt),
                    "<=" => Some(BinOp::Le),
                    ">" => Some(BinOp::Gt),
                    ">=" => Some(BinOp::Ge),
                    _ => None,
                },
                _ => None,
            };
            match op {
                Some(op) => {
                    self.pos += 1;
                    let rhs = self.parse_add()?;
                    lhs = Expr::Binary(op, Box::new(lhs), Box::new(rhs));
                }
                None => break,
            }
        }
        Ok(lhs)
    }

    fn parse_add(&mut self) -> Result<Expr> {
        let mut lhs = self.parse_mul()?;
        loop {
            let op = if self.eat_op("+") {
                Some(BinOp::Add)
            } else if self.eat_op("-") {
                Some(BinOp::Sub)
            } else {
                None
            };
            match op {
                Some(op) => {
                    let rhs = self.parse_mul()?;
                    lhs = Expr::Binary(op, Box::new(lhs), Box::new(rhs));
                }
                None => break,
            }
        }
        Ok(lhs)
    }

    fn parse_mul(&mut self) -> Result<Expr> {
        let mut lhs = self.parse_unary()?;
        loop {
            let op = if self.eat_op("*") {
                Some(BinOp::Mul)
            } else if self.eat_op("/") {
                Some(BinOp::Div)
            } else if self.eat_op("%") {
                Some(BinOp::Mod)
            } else {
                None
            };
            match op {
                Some(op) => {
                    let rhs = self.parse_unary()?;
                    lhs = Expr::Binary(op, Box::new(lhs), Box::new(rhs));
                }
                None => break,
            }
        }
        Ok(lhs)
    }

    fn parse_unary(&mut self) -> Result<Expr> {
        self.enter()?;
        let r = self.parse_unary_inner();
        self.leave();
        r
    }

    fn parse_unary_inner(&mut self) -> Result<Expr> {
        if self.eat_op("-") {
            return Ok(Expr::Unary(UnOp::Neg, Box::new(self.parse_unary()?)));
        }
        self.parse_primary()
    }

    fn parse_primary(&mut self) -> Result<Expr> {
        match self.bump() {
            Tok::Num(v) => Ok(Expr::Const(v)),
            Tok::Param(p) => Ok(Expr::Param(p)),
            Tok::LParen => {
                let e = self.parse_implies()?;
                self.expect_rparen()?;
                Ok(e)
            }
            Tok::Ident(id) => {
                if id == "true" {
                    return Ok(Expr::Const(Value::Bool(true)));
                }
                if id == "false" {
                    return Ok(Expr::Const(Value::Bool(false)));
                }
                if id == "if" {
                    let c = self.parse_implies()?;
                    if !self.eat_ident("then") {
                        return Err(EngineError::Parse("expected 'then'".into()));
                    }
                    let a = self.parse_implies()?;
                    if !self.eat_ident("else") {
                        return Err(EngineError::Parse("expected 'else'".into()));
                    }
                    let b = self.parse_implies()?;
                    return Ok(Expr::If(Box::new(c), Box::new(a), Box::new(b)));
                }
                if let Some(kind) = parse_agg_name(&id) {
                    // aggregation iff next is '(' Param 'in'
                    if matches!(self.peek_at(0), Tok::LParen)
                        && matches!(self.peek_at(1), Tok::Param(_))
                    {
                        if let Tok::Ident(kw) = self.peek_at(2) {
                            if kw == "in" {
                                return self.parse_agg(kind);
                            }
                        }
                    }
                }
                if matches!(self.peek(), Tok::LParen) {
                    self.pos += 1;
                    let mut args = Vec::new();
                    if !matches!(self.peek(), Tok::RParen) {
                        loop {
                            args.push(self.parse_implies()?);
                            if matches!(self.peek(), Tok::Comma) {
                                self.pos += 1;
                                continue;
                            }
                            break;
                        }
                    }
                    self.expect_rparen()?;
                    return Ok(Expr::Call(id, args));
                }
                Ok(Expr::Ident(id))
            }
            other => Err(EngineError::Parse(format!("unexpected token {other:?}"))),
        }
    }

    fn parse_agg(&mut self, kind: AggKind) -> Result<Expr> {
        self.expect_lparen()?;
        let var = match self.bump() {
            Tok::Param(p) => p,
            other => return Err(EngineError::Parse(format!("expected '?var', found {other:?}"))),
        };
        if !self.eat_ident("in") {
            return Err(EngineError::Parse("expected 'in'".into()));
        }
        let ty = match self.bump() {
            Tok::Ident(t) => t,
            other => return Err(EngineError::Parse(format!("expected type name, found {other:?}"))),
        };
        if !matches!(self.peek(), Tok::Comma) {
            return Err(EngineError::Parse("expected ',' after aggregation binding".into()));
        }
        self.pos += 1;
        let body = self.parse_implies()?;
        self.expect_rparen()?;
        Ok(Expr::Agg {
            kind,
            var,
            ty,
            body: Box::new(body),
        })
    }
}

fn parse_agg_name(id: &str) -> Option<AggKind> {
    match id {
        "sum" => Some(AggKind::Sum),
        "min" => Some(AggKind::Min),
        "max" => Some(AggKind::Max),
        "count" => Some(AggKind::Count),
        "forall" => Some(AggKind::Forall),
        "exists" => Some(AggKind::Exists),
        _ => None,
    }
}

pub fn parse_expr(src: &str) -> Result<Expr> {
    Parser::new(src)?.parse()
}

// ------------------------------ compiled form --------------------------------

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Ty {
    Bool,
    Int,
    Real,
}

impl Ty {
    pub fn name(&self) -> &'static str {
        match self {
            Ty::Bool => "bool",
            Ty::Int => "int",
            Ty::Real => "real",
        }
    }
}

#[derive(Clone, Debug)]
pub enum CExpr {
    Const(Value),
    Slot(usize),
    /// Slot `base + env[bind]`.
    BoundSlot { base: usize, n: usize, bind: u32 },
    /// Integer value of a bound entity index.
    BoundIndex { bind: u32 },
    Unary(UnOp, Box<CExpr>),
    Binary(BinOp, Box<CExpr>, Box<CExpr>),
    If(Box<CExpr>, Box<CExpr>, Box<CExpr>),
    Agg {
        kind: AggKind,
        bind: u32,
        n: usize,
        body: Box<CExpr>,
    },
    Call(Func, Vec<CExpr>),
}

pub const EMPTY: &[Value] = &[];

impl CExpr {
    pub fn eval<S: value::ReadSlot + ?Sized>(&self, state: &S, env: &mut [usize]) -> Result<Value> {
        match self {
            CExpr::Const(v) => Ok(*v),
            CExpr::Slot(i) => state
                .read(*i)
                .ok_or_else(|| EngineError::Internal(format!("slot {i} out of bounds"))),
            CExpr::BoundSlot { base, n, bind } => {
                let idx = *env.get(*bind as usize).unwrap_or(&0);
                if idx >= *n {
                    return Err(EngineError::Internal(format!(
                        "binding index {idx} out of range for {n} objects"
                    )));
                }
                let slot = base + idx;
                state
                    .read(slot)
                    .ok_or_else(|| EngineError::Internal(format!("slot {slot} out of bounds")))
            }
            CExpr::BoundIndex { bind } => {
                Ok(Value::Int(*env.get(*bind as usize).unwrap_or(&0) as i64))
            }
            CExpr::Unary(op, a) => {
                let va = a.eval(state, env)?;
                match op {
                    UnOp::Neg => value::neg(va),
                    UnOp::Not => Ok(Value::Bool(!va.as_bool()?)),
                }
            }
            CExpr::Binary(op, a, b) => {
                // Short-circuit boolean ops so an unevaluated branch cannot
                // cause spurious errors (e.g. divide-by-zero).
                match op {
                    BinOp::And => {
                        if !a.eval(state, env)?.as_bool()? {
                            return Ok(Value::Bool(false));
                        }
                        return Ok(Value::Bool(b.eval(state, env)?.as_bool()?));
                    }
                    BinOp::Or => {
                        if a.eval(state, env)?.as_bool()? {
                            return Ok(Value::Bool(true));
                        }
                        return Ok(Value::Bool(b.eval(state, env)?.as_bool()?));
                    }
                    BinOp::Implies => {
                        if !a.eval(state, env)?.as_bool()? {
                            return Ok(Value::Bool(true));
                        }
                        return Ok(Value::Bool(b.eval(state, env)?.as_bool()?));
                    }
                    _ => {}
                }
                let va = a.eval(state, env)?;
                let vb = b.eval(state, env)?;
                eval_binary(*op, va, vb)
            }
            CExpr::If(c, a, b) => {
                if c.eval(state, env)?.as_bool()? {
                    a.eval(state, env)
                } else {
                    b.eval(state, env)
                }
            }
            CExpr::Agg { kind, bind, n, body } => {
                let b = *bind as usize;
                if b >= env.len() {
                    return Err(EngineError::Internal("binding slot out of range".into()));
                }
                match kind {
                    AggKind::Count => {
                        let mut count = 0i64;
                        for i in 0..*n {
                            env[b] = i;
                            if body.eval(state, env)?.as_bool()? {
                                count += 1;
                            }
                        }
                        Ok(Value::Int(count))
                    }
                    AggKind::Forall => {
                        for i in 0..*n {
                            env[b] = i;
                            if !body.eval(state, env)?.as_bool()? {
                                return Ok(Value::Bool(false));
                            }
                        }
                        Ok(Value::Bool(true))
                    }
                    AggKind::Exists => {
                        for i in 0..*n {
                            env[b] = i;
                            if body.eval(state, env)?.as_bool()? {
                                return Ok(Value::Bool(true));
                            }
                        }
                        Ok(Value::Bool(false))
                    }
                    AggKind::Sum => {
                        let mut acc: Option<Value> = None;
                        for i in 0..*n {
                            env[b] = i;
                            let v = body.eval(state, env)?;
                            acc = Some(match acc {
                                None => v,
                                Some(a) => value::add(a, v)?,
                            });
                        }
                        Ok(acc.unwrap_or(Value::Int(0)))
                    }
                    AggKind::Min | AggKind::Max => {
                        let mut acc: Option<Value> = None;
                        for i in 0..*n {
                            env[b] = i;
                            let v = body.eval(state, env)?;
                            acc = Some(match acc {
                                None => v,
                                Some(a) => {
                                    let cmp = value::sub(v, a)?.as_f64()?;
                                    let take = match kind {
                                        AggKind::Min => cmp < 0.0,
                                        _ => cmp > 0.0,
                                    };
                                    if take {
                                        v
                                    } else {
                                        a
                                    }
                                }
                            });
                        }
                        acc.ok_or_else(|| EngineError::Eval("aggregation over empty domain".into()))
                    }
                }
            }
            CExpr::Call(f, args) => {
                let mut vals = Vec::with_capacity(args.len());
                for a in args {
                    vals.push(a.eval(state, env)?);
                }
                eval_func(*f, &vals)
            }
        }
    }

    /// True if the expression contains no state slot or binding reference.
    pub fn is_const(&self) -> bool {
        match self {
            CExpr::Const(_) => true,
            CExpr::Slot(_) | CExpr::BoundSlot { .. } | CExpr::BoundIndex { .. } => false,
            CExpr::Unary(_, a) => a.is_const(),
            CExpr::Binary(_, a, b) => a.is_const() && b.is_const(),
            CExpr::If(c, a, b) => c.is_const() && a.is_const() && b.is_const(),
            CExpr::Agg { .. } => false,
            CExpr::Call(_, xs) => xs.iter().all(|x| x.is_const()),
        }
    }

    pub fn fold(self) -> CExpr {
        match self {
            CExpr::Unary(op, a) => {
                let a = a.fold();
                let e = CExpr::Unary(op, Box::new(a));
                if e.is_const() {
                    if let Ok(v) = e.eval(EMPTY, &mut []) {
                        return CExpr::Const(v);
                    }
                }
                e
            }
            CExpr::Binary(op, a, b) => {
                let a = a.fold();
                let b = b.fold();
                if a.is_const() && b.is_const() {
                    if let (Ok(va), Ok(vb)) = (a.eval(EMPTY, &mut []), b.eval(EMPTY, &mut [])) {
                        if let Ok(v) = eval_binary(op, va, vb) {
                            return CExpr::Const(v);
                        }
                    }
                }
                CExpr::Binary(op, Box::new(a), Box::new(b))
            }
            CExpr::If(c, a, b) => {
                let c = c.fold();
                let a = a.fold();
                let b = b.fold();
                if c.is_const() {
                    if let Ok(v) = c.eval(EMPTY, &mut []) {
                        return if v.as_bool().unwrap_or(false) { a } else { b };
                    }
                }
                CExpr::If(Box::new(c), Box::new(a), Box::new(b))
            }
            CExpr::Call(f, xs) => {
                let xs: Vec<CExpr> = xs.into_iter().map(|x| x.fold()).collect();
                if xs.iter().all(|x| x.is_const()) {
                    let mut vals = Vec::with_capacity(xs.len());
                    let mut ok = true;
                    for x in &xs {
                        match x.eval(EMPTY, &mut []) {
                            Ok(v) => vals.push(v),
                            Err(_) => {
                                ok = false;
                                break;
                            }
                        }
                    }
                    if ok {
                        if let Ok(v) = eval_func(f, &vals) {
                            return CExpr::Const(v);
                        }
                    }
                }
                CExpr::Call(f, xs)
            }
            CExpr::Agg { kind, bind, n, body } => CExpr::Agg {
                kind,
                bind,
                n,
                body: Box::new(body.fold()),
            },
            other => other,
        }
    }
}

fn eval_binary(op: BinOp, a: Value, b: Value) -> Result<Value> {
    match op {
        BinOp::Add => value::add(a, b),
        BinOp::Sub => value::sub(a, b),
        BinOp::Mul => value::mul(a, b),
        BinOp::Div => value::div(a, b),
        BinOp::Mod => value::int_mod(a, b),
        BinOp::Eq => Ok(Value::Bool(a == b)),
        BinOp::Ne => Ok(Value::Bool(!(a == b))),
        BinOp::Lt => Ok(Value::Bool(match (a, b) {
            (Value::Int(x), Value::Int(y)) => x < y,
            _ => a.as_f64()? < b.as_f64()?,
        })),
        BinOp::Le => Ok(Value::Bool(match (a, b) {
            (Value::Int(x), Value::Int(y)) => x <= y,
            _ => a.as_f64()? <= b.as_f64()?,
        })),
        BinOp::Gt => Ok(Value::Bool(match (a, b) {
            (Value::Int(x), Value::Int(y)) => x > y,
            _ => a.as_f64()? > b.as_f64()?,
        })),
        BinOp::Ge => Ok(Value::Bool(match (a, b) {
            (Value::Int(x), Value::Int(y)) => x >= y,
            _ => a.as_f64()? >= b.as_f64()?,
        })),
        BinOp::And => Ok(Value::Bool(a.as_bool()? && b.as_bool()?)),
        BinOp::Or => Ok(Value::Bool(a.as_bool()? || b.as_bool()?)),
        BinOp::Implies => Ok(Value::Bool(!a.as_bool()? || b.as_bool()?)),
    }
}

fn eval_func(f: Func, args: &[Value]) -> Result<Value> {
    let arity = |n: usize| -> Result<()> {
        if args.len() != n {
            Err(EngineError::Type(format!(
                "function expects {n} args, got {}",
                args.len()
            )))
        } else {
            Ok(())
        }
    };
    match f {
        Func::Abs => {
            arity(1)?;
            match args[0] {
                Value::Int(i) => i
                    .checked_abs()
                    .map(Value::Int)
                    .ok_or_else(|| EngineError::Overflow(format!("abs({i})"))),
                v => Value::real(v.as_f64()?.abs()),
            }
        }
        Func::Sqrt => {
            arity(1)?;
            let x = args[0].as_f64()?;
            if x < 0.0 {
                return Err(EngineError::Eval(format!("sqrt of negative {x}")));
            }
            Value::real(x.sqrt())
        }
        Func::Floor => {
            arity(1)?;
            match args[0] {
                Value::Int(_) => Ok(args[0]),
                v => Value::Real(v.as_f64()?.floor()).as_int().map(Value::Int),
            }
        }
        Func::Ceil => {
            arity(1)?;
            match args[0] {
                Value::Int(_) => Ok(args[0]),
                v => Value::Real(v.as_f64()?.ceil()).as_int().map(Value::Int),
            }
        }
        Func::Round => {
            arity(1)?;
            match args[0] {
                Value::Int(_) => Ok(args[0]),
                v => Value::Real(v.as_f64()?.round()).as_int().map(Value::Int),
            }
        }
        Func::Pow => {
            arity(2)?;
            value::pow(args[0], args[1])
        }
        Func::Min => {
            arity(2)?;
            if args[0].as_f64()? <= args[1].as_f64()? {
                Ok(args[0])
            } else {
                Ok(args[1])
            }
        }
        Func::Max => {
            arity(2)?;
            if args[0].as_f64()? >= args[1].as_f64()? {
                Ok(args[0])
            } else {
                Ok(args[1])
            }
        }
        Func::Clamp => {
            arity(3)?;
            let x = args[0].as_f64()?;
            let lo = args[1].as_f64()?;
            let hi = args[2].as_f64()?;
            if lo > hi {
                return Err(EngineError::Eval("clamp with lo > hi".into()));
            }
            Value::real(x.max(lo).min(hi))
        }
        Func::ToInt => {
            arity(1)?;
            Ok(Value::Int(args[0].as_int()?))
        }
        Func::ToReal => {
            arity(1)?;
            Value::real(args[0].as_f64()?)
        }
    }
}
