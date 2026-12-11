use safedecisions::value::Value;
use safedecisions::State;

fn v(i: i64) -> Value {
    Value::Int(i)
}

#[test]
fn fork_isolates_writes() {
    let base = State::from_vec((0..256).map(v).collect(), 16);
    let mut a = base.fork();
    let mut b = base.fork();
    a.set(5, v(999));
    b.set(200, v(-7));
    assert_eq!(base.get(5), v(5), "parent contaminated by child a");
    assert_eq!(base.get(200), v(200), "parent contaminated by child b");
    assert_eq!(a.get(5), v(999));
    assert_eq!(a.get(200), v(200), "siblings contaminated");
    assert_eq!(b.get(5), v(5), "siblings contaminated");
    assert_eq!(b.get(200), v(-7));
}

#[test]
fn hash_tracks_mutations_and_roundtrips() {
    let mut s = State::from_vec((0..100).map(v).collect(), 8);
    let h0 = s.hash();
    s.set(42, v(1234));
    let h1 = s.hash();
    assert_ne!(h0, h1);
    let rebuilt = State::from_values(&s.to_vec());
    assert_eq!(h1, rebuilt.hash());
    assert!(s.same(&rebuilt));
    s.set(42, v(42));
    assert_eq!(s.hash(), h0, "restoring the original value restores the hash");
}

#[test]
fn nested_branches_are_independent() {
    let root = State::from_vec((0..64).map(v).collect(), 8);
    let mut mid = root.fork();
    mid.set(10, v(100));
    let mut leaf = mid.fork();
    leaf.set(10, v(200));
    leaf.set(20, v(300));
    assert_eq!(root.get(10), v(10));
    assert_eq!(mid.get(10), v(100));
    assert_eq!(leaf.get(10), v(200));
    assert_eq!(mid.get(20), v(20));
    assert_eq!(leaf.get(20), v(300));
}

#[test]
fn cow_memory_sharing_is_real() {
    let base = State::from_vec((0..10_000).map(v).collect(), 64);
    let mut branches = vec![base.fork(); 1000];
    for (i, b) in branches.iter_mut().enumerate() {
        b.set(i % 10_000, v(i as i64));
    }
    let unique = State::unique_heap_bytes(&branches);
    let naive = base.logical_bytes() * branches.len();
    assert!(
        unique < naive / 2,
        "expected substantial sharing: unique={unique} naive={naive}"
    );
}

#[test]
fn same_detects_value_differences() {
    let a = State::from_values(&[v(1), v(2), v(3)]);
    let b = State::from_values(&[v(1), v(2), v(4)]);
    assert!(!a.same(&b));
    assert_ne!(a.hash(), b.hash());
}
