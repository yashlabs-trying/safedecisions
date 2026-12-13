//! Version 1 is exactly unit-cost, capacity-one matching with mandatory jobs.
//! Row and column indices are the canonical wN and sN identifiers.
use crate::assign::{matching, order, Edge};
use crate::{EngineError, Result};
use serde::Deserialize;
use serde_json::{json, Value};
use std::time::Instant;

#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum Compatibility {
    Complete,
    Rows(Vec<Vec<usize>>),
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    version: u32,
    slots: usize,
    dependencies: Vec<Vec<usize>>,
    compatibility: Compatibility,
}

/// Immutable metadata. Source rows are retained for independent witness checks.
pub struct Assignment {
    input: Input,
    edges: Vec<Vec<Edge>>,
    offsets: Vec<usize>,
}

fn invalid() -> EngineError {
    EngineError::Unsupported("expected canonical unit matching v1".into())
}

impl Assignment {
    pub fn parse(bytes: &[u8]) -> Result<Self> {
        if bytes.len() > 4 << 20 {
            return Err(EngineError::Budget("compact input".into()));
        }
        let input: Input =
            serde_json::from_slice(bytes).map_err(|e| EngineError::Parse(e.to_string()))?;
        let n = input.dependencies.len();
        let m = input.slots;
        if input.version != 1 || !(1..=10000).contains(&n) || !(1..=10000).contains(&m) {
            return Err(invalid());
        }
        if matches!(&input.compatibility,Compatibility::Rows(rows) if rows.len()!=n) {
            return Err(invalid());
        }
        let mut count = 0;
        let mut seen = vec![usize::MAX; n.max(m)];
        for (i, row) in input.dependencies.iter().enumerate() {
            count += row.len();
            for &j in row {
                if j >= n || seen[j] == i {
                    return Err(invalid());
                }
                seen[j] = i;
            }
        }
        if count > 300000 {
            return Err(EngineError::Budget("dependencies".into()));
        }
        seen.fill(usize::MAX);
        let mut edges = Vec::with_capacity(n);
        let mut offsets = Vec::with_capacity(n);
        let mut id = 0;
        for w in 0..n {
            offsets.push(id);
            match &input.compatibility {
                Compatibility::Complete => {
                    // A diagonal witness exists iff n <= m. No dense expansion.
                    edges.push(if w < m { vec![(w, id + w)] } else { vec![] });
                    id += m;
                }
                Compatibility::Rows(rows) => {
                    if id + rows[w].len() > 300000 {
                        return Err(EngineError::Budget("edges".into()));
                    }
                    let mut row = Vec::with_capacity(rows[w].len());
                    for &s in &rows[w] {
                        if s >= m || seen[s] == w {
                            return Err(invalid());
                        }
                        seen[s] = w;
                        row.push((s, id));
                        id += 1;
                    }
                    edges.push(row);
                }
            }
        }
        Ok(Self {
            input,
            edges,
            offsets,
        })
    }

    pub fn solve(&self) -> Result<Value> {
        let t = Instant::now();
        let n = self.edges.len();
        let witness = matching(n, &self.edges).and_then(|choice| {
            order(n, &self.input.dependencies, &choice, &self.edges).map(|ids| (choice, ids))
        });
        let plan_ms = t.elapsed().as_secs_f64() * 1000.;
        let Some((choice, ids)) = witness else {
            return Ok(
                json!({"version":1,"algorithm":"assign","found":false,"complete":true,
                "termination":"infeasible","plan":[],"action_ids":[],"elapsed_ms":plan_ms}),
            );
        };
        let t = Instant::now();
        let mut done = vec![false; n];
        let mut used = vec![false; self.input.slots];
        let mut labels = Vec::with_capacity(n);
        for &id in &ids {
            let w = self.offsets.partition_point(|&start| start <= id) - 1;
            let offset = id - self.offsets[w];
            let s = match &self.input.compatibility {
                Compatibility::Complete => offset,
                Compatibility::Rows(rows) => *rows[w].get(offset).ok_or_else(invalid)?,
            };
            if done[w]
                || s >= used.len()
                || used[s]
                || choice[w] != s
                || self.input.dependencies[w].iter().any(|&j| !done[j])
            {
                return Err(EngineError::Internal("invalid matching witness".into()));
            }
            done[w] = true;
            used[s] = true;
            labels.push(format!("assign_w{w}_s{s}"));
        }
        if !done.iter().all(|&x| x) {
            return Err(invalid());
        }
        Ok(
            json!({"version":1,"algorithm":"assign","found":true,"complete":true,
            "termination":"goal","plan":labels,"action_ids":ids,"cost":n,"elapsed_ms":plan_ms,
            "plan_verification":{"verdict":"SAFE","scope":"unit matching v1",
                "stats":{"elapsed_ms":t.elapsed().as_secs_f64()*1000.}}}),
        )
    }
}
