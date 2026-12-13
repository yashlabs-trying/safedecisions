//! Identical instrumented release harness for the frozen and candidate libraries.
use safedecisions::{ir::DomainSpec, session::Session, Program, ReferenceExecutor, State, Value};
use serde_json::json;
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
    time::{Duration, Instant},
};
struct Meter;
static LIVE: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let p = System.alloc(l);
        if !p.is_null() {
            LIVE.fetch_add(l.size(), Relaxed);
            CALLS.fetch_add(1, Relaxed);
            BYTES.fetch_add(l.size(), Relaxed);
        }
        p
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        LIVE.fetch_sub(l.size(), Relaxed);
        System.dealloc(p, l)
    }
}
#[global_allocator]
static ALLOC: Meter = Meter;
fn measure(n: usize, kind: &str, reps: usize, mut f: impl FnMut()) {
    let mut samples = Vec::with_capacity(reps);
    let c = CALLS.load(Relaxed);
    let b = BYTES.load(Relaxed);
    for _ in 0..reps {
        let t = Instant::now();
        f();
        samples.push(t.elapsed().as_nanos() as u64)
    }
    let bytes = BYTES.load(Relaxed) - b;
    let calls = CALLS.load(Relaxed) - c;
    samples.sort_unstable();
    let q = |i: usize| samples[(i * reps).div_ceil(100) - 1];
    println!(
        "{}",
        json!({"n":n,"kind":kind,"reps":reps,"p50_ns":q(50),"p95_ns":q(95),"p99_ns":q(99),"sum_ns":samples.iter().sum::<u64>(),"alloc_bytes":bytes,"alloc_calls":calls})
    );
}
fn domain(n: usize, global: bool) -> DomainSpec {
    let names: Vec<_> = (0..n).map(|i| format!("e{i}")).collect();
    let actions:Vec<_>=(0..n.min(100)).map(|i|json!({"name":format!("a{i}"),"effects":[{"target":"x","index":names[i],"value":format!("1 - x(e{i})")}]})).collect();
    serde_json::from_value(json!({"name":"profile","types":{"E":names},"variables":[{"name":"x","entity":"E","type":"int","min":0,"max":1},{"name":"y","entity":"E","kind":"derived","type":"int"}],"rules":[{"foreach":"E","target":"y","expr":"x(?x)+1"}],"actions":actions,"invariants":[if global{"forall(?i in E,y(?i)<=2)"}else{"y(e0)<=2"}]})).unwrap()
}
fn sample(n: usize, global: bool) {
    let init = Instant::now();
    let spec = domain(n, global);
    let p = Program::compile(&spec).unwrap();
    let cancel = AtomicBool::new(false);
    let mut s = Session::new(
        &p,
        10000000,
        Instant::now() + Duration::from_secs(600),
        &cancel,
    )
    .unwrap();
    let init_us = init.elapsed().as_micros() as u64;
    let root = s.observe().fork();
    let full = ReferenceExecutor::new(&p)
        .step(&root.to_vec(), &p.actions[0])
        .unwrap();
    let mut first = s.fork().unwrap();
    let pred = first.step(0).unwrap();
    assert_eq!(first.observe().to_vec(), full.next);
    assert_eq!(pred.invariants, full.invariants);
    println!(
        "{}",
        json!({"n":n,"global":global,"init_us":init_us,"live_bytes":LIVE.load(Relaxed)})
    );
    if global {
        measure(n, "snapshot", 1000, || {
            black_box(root.fork());
        });
        measure(n, "full_copy", 100, || {
            black_box(root.to_vec());
        });
        measure(n, "hash", 1000, || {
            black_box(black_box(&root).hash());
        });
        measure(n, "write", 200, || {
            let mut b = root.fork();
            b.set(0, Value::Int(1));
            black_box(b);
        });
        let values = root.to_vec();
        measure(n, "materialize_hash", 20, || {
            black_box(State::from_values(&values));
        });
        let data = serde_json::to_vec(&values).unwrap();
        measure(n, "serialize", 10, || {
            black_box(serde_json::to_vec(&values).unwrap());
        });
        measure(n, "decode_json", 10, || {
            black_box(serde_json::from_slice::<serde_json::Value>(&data).unwrap());
        });
        for width in [100, 1000, 10000] {
            let mut children = Vec::with_capacity(width);
            let start = LIVE.load(Relaxed);
            for i in 0..width {
                let mut b = root.fork();
                b.set(i % n, Value::Int(1));
                children.push(b)
            }
            let extra = LIVE.load(Relaxed) - start;
            children.clear();
            assert_eq!(start, LIVE.load(Relaxed));
            println!(
                "{}",
                json!({"n":n,"width":width,"private_bytes":extra,"released":true})
            );
        }
    }
    for (label, repeat) in if global {
        [("global_repeat", true), ("global_random", false)]
    } else {
        [("local_repeat", true), ("local_random", false)]
    } {
        let mut rng = 17u64;
        let mut prev = None;
        let mut duplicates = 0;
        measure(n, label, if global { 200 } else { 2000 }, || {
            s.reset().unwrap();
            rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1);
            let id = if repeat {
                0
            } else {
                (rng >> 32) as usize % p.actions.len()
            };
            duplicates += usize::from(prev == Some(id));
            prev = Some(id);
            black_box(s.step(id).unwrap());
        });
        println!(
            "{}",
            json!({"n":n,"trace":label,"consecutive_duplicates":duplicates})
        );
    }
    if !global {
        s.reset().unwrap();
        measure(n, "deep", 1000, || {
            black_box(s.step(0).unwrap());
        });
        assert!(s.observe().same(&root));
    }
}
fn main() {
    for n in [10, 100, 1000, 10000, 100000] {
        sample(n, true);
        sample(n, false)
    }
    let values = vec![Value::Int(0); 1000000];
    let s = State::from_values(&values);
    measure(values.len(), "snapshot", 1000, || {
        black_box(s.fork());
    });
    measure(values.len(), "write", 1000, || {
        let mut b = s.fork();
        b.set(9, Value::Int(1));
        black_box(b);
    });
}
