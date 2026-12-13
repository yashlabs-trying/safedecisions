//! CPU-only repeated randomized trajectories. No external effects.
use safedecisions::{ir::DomainSpec, session::Session, Program, ReferenceExecutor};
use serde_json::json;
use std::{
    fs,
    sync::atomic::AtomicBool,
    thread,
    time::{Duration, Instant},
};

fn main() {
    let workers: usize = std::env::args().nth(1).unwrap().parse().unwrap();
    assert!((1..=2).contains(&workers));
    let start = Instant::now();
    let names: Vec<_> = (0..100).map(|i| format!("e{i}")).collect();
    let actions:Vec<_>=names.iter().enumerate().map(|(i,name)|json!({"name":format!("flip{i}"),"effects":[{"target":"x","index":name,"value":format!("1 - x({name})")}]})).collect();
    let spec:DomainSpec=serde_json::from_value(json!({"name":"pressure","types":{"E":names},"variables":[{"name":"x","entity":"E","type":"int","min":0,"max":1},{"name":"total","kind":"derived","type":"int"}],"rules":[{"target":"total","expr":"sum(?i in E,x(?i))"}],"actions":actions,"invariants":["forall(?i in E,x(?i)>=0)","total<=2"],"reward":"total"})).unwrap();
    let p = Program::compile(&spec).unwrap();
    let run = |seed: u64| {
        let c = AtomicBool::new(false);
        let mut s = Session::new(&p, 10000000, start + Duration::from_secs(300), &c).unwrap();
        let r = ReferenceExecutor::new(&p);
        let initial = r.initial_state().unwrap();
        let mut rng = seed;
        let mut digest = 0u64;
        let mut references = 0;
        for i in 0..500000 {
            rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1);
            let a = (rng >> 32) as usize % 100;
            let b = (rng >> 16) as usize % 100;
            s.reset().unwrap();
            let mut branch = s.fork().unwrap();
            let first = branch.step(a).unwrap();
            let mut replay = s.fork().unwrap();
            let again = replay.step(a).unwrap();
            assert_eq!(first.reward, again.reward);
            assert!(branch.observe().same(replay.observe()));
            let second = branch.step(b).unwrap();
            assert_eq!(second.reward, if a == b { 0.0 } else { 2.0 });
            assert_eq!(s.observe().hash(), first.before);
            digest = digest.rotate_left(3) ^ first.after ^ second.after;
            if i % 100 == 0 {
                let one = r.step(&initial, &p.actions[a]).unwrap();
                let two = r.step(&one.next, &p.actions[b]).unwrap();
                assert_eq!(replay.observe().to_vec(), one.next);
                assert_eq!(branch.observe().to_vec(), two.next);
                assert_eq!(
                    (second.invariants, second.reward, second.terminated),
                    (two.invariants, two.reward, two.terminated)
                );
                references += 1;
            }
            if i % 10000 == 9999 {
                let mem = fs::read_to_string("/proc/self/status").unwrap();
                let rss = mem
                    .lines()
                    .find(|s| s.starts_with("VmRSS:"))
                    .unwrap()
                    .split_whitespace()
                    .nth(1)
                    .unwrap()
                    .parse::<usize>()
                    .unwrap();
                println!(
                    "{}",
                    json!({"seed":seed,"completed":i+1,"rss_kib":rss,"elapsed_s":start.elapsed().as_secs_f64(),"digest":digest,"references":references})
                );
            }
        }
        digest
    };
    let result = if workers == 2 {
        thread::scope(|scope| {
            let other = scope.spawn(|| run(43));
            [run(17), other.join().unwrap()]
        })
    } else {
        [run(17), run(43)]
    };
    println!(
        "{}",
        json!({"digests":result,"workers":workers,"episodes":1000000,"elapsed_s":start.elapsed().as_secs_f64()})
    );
}
