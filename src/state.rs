use crate::value::{ReadSlot, Value};
use std::collections::HashSet;
use std::sync::Arc;

pub const DEFAULT_CHUNK: usize = 64;

/// Chunked copy-on-write state.
///
/// * `fork()` shares the directory in O(1).
/// * The first changed write detaches a shared directory and the affected chunk.
/// * the hash is maintained incrementally in O(1) per write.
#[derive(Clone, Debug)]
pub struct State {
    chunks: Arc<Vec<Arc<Vec<Value>>>>,
    n: usize,
    chunk_size: usize,
    hash: u64,
}

fn splitmix64(mut x: u64) -> u64 {
    x = x.wrapping_add(0x9E3779B97F4A7C15);
    x = (x ^ (x >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94D049BB133111EB);
    x ^ (x >> 31)
}

pub fn slot_key(i: usize, v: &Value) -> u64 {
    splitmix64((i as u64).wrapping_mul(0x9E3779B97F4A7C15) ^ v.key())
}

impl State {
    pub fn from_vec(values: Vec<Value>, chunk_size: usize) -> State {
        Self::from_slice(&values, chunk_size)
    }

    fn from_slice(values: &[Value], chunk_size: usize) -> State {
        assert!(chunk_size > 0);
        let n = values.len();
        let mut chunks = Vec::with_capacity(n.div_ceil(chunk_size));
        let mut hash = 0u64;
        let mut i = 0usize;
        while i < n {
            let end = (i + chunk_size).min(n);
            for (j, v) in values[i..end].iter().enumerate() {
                hash ^= slot_key(i + j, v);
            }
            chunks.push(Arc::new(values[i..end].to_vec()));
            i = end;
        }
        State {
            chunks: Arc::new(chunks),
            n,
            chunk_size,
            hash,
        }
    }

    pub fn from_values(values: &[Value]) -> State {
        // Balance cloned pointer directories against the first private
        // chunk per branch. Keep small planning states fine grained.
        let width = match values.len() {
            65_536.. => 512,
            16_384.. => 256,
            _ => DEFAULT_CHUNK,
        };
        State::from_slice(values, width)
    }

    pub fn len(&self) -> usize {
        self.n
    }
    pub fn is_empty(&self) -> bool {
        self.n == 0
    }
    pub fn chunk_size(&self) -> usize {
        self.chunk_size
    }
    pub fn hash(&self) -> u64 {
        self.hash
    }

    pub fn get(&self, i: usize) -> Value {
        let c = i / self.chunk_size;
        let o = i % self.chunk_size;
        self.chunks[c][o]
    }

    pub fn set(&mut self, i: usize, v: Value) {
        let old = self.get(i);
        if old.identical(&v) {
            return;
        }
        self.hash ^= slot_key(i, &old) ^ slot_key(i, &v);
        let c = i / self.chunk_size;
        let o = i % self.chunk_size;
        // copy-on-write: clones the chunk only when it is shared with a parent
        Arc::make_mut(&mut Arc::make_mut(&mut self.chunks)[c])[o] = v;
    }

    pub fn to_vec(&self) -> Vec<Value> {
        let mut out = Vec::with_capacity(self.n);
        for c in self.chunks.iter() {
            out.extend_from_slice(c);
        }
        out
    }

    pub fn fork(&self) -> State {
        self.clone()
    }

    pub fn same(&self, other: &State) -> bool {
        if self.n != other.n || self.hash != other.hash {
            return false;
        }
        if Arc::ptr_eq(&self.chunks, &other.chunks) {
            return true;
        }
        if self.chunk_size == other.chunk_size {
            return self.chunks.iter().zip(other.chunks.iter()).all(|(a, b)| {
                Arc::ptr_eq(a, b) || a.iter().zip(b.iter()).all(|(x, y)| x.identical(y))
            });
        }
        for i in 0..self.n {
            if !self.get(i).identical(&other.get(i)) {
                return false;
            }
        }
        true
    }

    /// Number of value slots times the logical value width. This is the cost
    /// a naive full copy would pay.
    pub fn logical_bytes(&self) -> usize {
        self.n * std::mem::size_of::<Value>()
    }

    /// Sum of unique chunk allocations reachable from a set of states. This is
    /// the actual shared-memory footprint of a branching frontier.
    pub fn unique_heap_bytes(states: &[State]) -> usize {
        let mut seen: HashSet<*const Vec<Value>> = HashSet::new();
        let mut bytes = 0usize;
        for s in states {
            for c in s.chunks.iter() {
                let p = Arc::as_ptr(c);
                if seen.insert(p) {
                    bytes += c.capacity() * std::mem::size_of::<Value>();
                }
            }
        }
        bytes
    }
}

impl ReadSlot for State {
    fn read(&self, i: usize) -> Option<Value> {
        if i >= self.n {
            None
        } else {
            Some(self.get(i))
        }
    }
}

impl PartialEq for State {
    fn eq(&self, other: &Self) -> bool {
        self.same(other)
    }
}
impl Eq for State {}

impl std::hash::Hash for State {
    fn hash<H: std::hash::Hasher>(&self, h: &mut H) {
        h.write_u64(self.hash);
        h.write_usize(self.n);
    }
}

/// Explicit branch handle used by the branching API and benchmarks.
#[derive(Clone, Debug)]
pub struct Branch {
    pub state: State,
    pub parent: Option<usize>,
    pub depth: usize,
}

#[cfg(test)]
mod collision {
    use super::*;
    #[test]
    fn equal_hash_does_not_establish_state_identity() {
        let a = State::from_values(&vec![Value::Int(1); 130]);
        let mut b = a.fork();
        b.set(129, Value::Int(2));
        b.hash = a.hash;
        assert!(!a.same(&b));
        assert!(a.same(&State::from_vec(a.to_vec(), 17)));
    }
}
