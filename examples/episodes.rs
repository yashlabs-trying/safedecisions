//! Bounded local RL smoke/soak. One immutable domain, no daemon or external effects.
use safedecisions::{
    ir::DomainSpec, search, session::Session, Program, ReferenceExecutor, SearchConfig, State,
};
use serde_json::json;
use std::{
    fs,
    hint::black_box,
    sync::atomic::{AtomicBool, Ordering},
    time::{Duration, Instant},
};

fn main() {
    let seconds = std::env::args()
        .nth(1)
        .unwrap_or("5".into())
        .parse::<u64>()
        .unwrap()
        .min(7200);
    let raw = include_str!("../tasks/health_00.json");
    let start = Instant::now();
    let p = Program::compile(&DomainSpec::from_json_str(raw).unwrap()).unwrap();
    let cancel = AtomicBool::new(false);
    let deadline = start + Duration::from_secs(seconds + 30);
    let mut s = Session::new(&p, 10_000_000, deadline, &cancel).unwrap();
    let root = s.observe().fork();
    let cfg = SearchConfig::default();
    let oracle = ReferenceExecutor::new(&p);
    let first = oracle
        .step(&oracle.initial_state().unwrap(), &p.actions[1])
        .unwrap();
    let init_us = start.elapsed().as_secs_f64() * 1e6;
    let mut batch = 0;
    let mut episodes = 0;
    loop {
        let now = Instant::now();
        let mut reset_ns = 0;
        for _ in 0..100 {
            let stamp = Instant::now();
            s.reset().unwrap();
            reset_ns += stamp.elapsed().as_nanos();
            assert!(root.same(s.observe()));
            let out = s.step(1).unwrap();
            assert_eq!(out.goal, Some(true));
            assert_eq!(first.next, s.observe().to_vec());
            assert_eq!(first.reward, out.reward);
            for id in s.available().unwrap() {
                let mut branch = s.fork().unwrap();
                let step = branch.step(id).unwrap();
                let r = oracle.step(&first.next, &p.actions[id]).unwrap();
                assert_eq!(r.next, branch.observe().to_vec());
                assert_eq!(r.reward, step.reward);
                assert_eq!(r.invariants, step.invariants);
                assert_eq!(r.terminated, step.terminated);
                assert_eq!(first.next, s.observe().to_vec());
            }
            episodes += 1;
        }
        let active_us = now.elapsed().as_secs_f64() * 1e6;
        s.reset().unwrap();
        cancel.store(true, Ordering::Relaxed);
        assert!(s.step(0).unwrap_err().to_string().contains("CANCELLED"));
        cancel.store(false, Ordering::Relaxed);
        assert!(s.step(usize::MAX).is_err() && s.step(2).is_err() && root.same(s.observe()));
        let mut empty = Session::new(&p, 0, deadline, &cancel).unwrap();
        assert!(empty.reset().is_err());
        assert!(DomainSpec::from_json_str("{").is_err());
        let mut branches = vec![];
        for _ in 0..255 {
            branches.push(s.fork().unwrap());
        }
        assert!(s.fork().is_err());
        let bytes = State::unique_heap_bytes(
            &branches
                .iter()
                .map(|b| b.observe().fork())
                .collect::<Vec<_>>(),
        );
        drop(branches);
        let t = Instant::now();
        let plan = search::plan(&p, &root, &cfg).unwrap();
        assert!(plan.found && s.verify(&plan.actions).unwrap().kind.as_str() == "SAFE");
        let warm_us = t.elapsed().as_secs_f64() * 1e6;
        assert!(
            !search::plan(
                &p,
                &root,
                &SearchConfig {
                    max_expansions: 0,
                    ..Default::default()
                }
            )
            .unwrap()
            .complete
        );
        let t = Instant::now();
        let cold = Program::compile(&DomainSpec::from_json_str(raw).unwrap()).unwrap();
        let cold_root = State::from_values(&cold.initial_state().unwrap());
        let result = search::plan(&cold, &cold_root, &cfg).unwrap();
        black_box(safedecisions::verify::check_plan(&cold, &cold_root, &result.actions).unwrap());
        let cold_us = t.elapsed().as_secs_f64() * 1e6;
        batch += 1;
        if batch <= 5 || batch % 30 == 0 || start.elapsed().as_secs() >= seconds {
            let status = fs::read_to_string("/proc/self/status").unwrap();
            let mem: Vec<_> = status
                .lines()
                .filter(|l| l.starts_with("VmRSS") || l.starts_with("VmHWM"))
                .collect();
            println!(
                "{}",
                json!({"batch":batch,"episodes":episodes,"elapsed_s":start.elapsed().as_secs_f64(),
                "init_us":init_us,"warm_plan_us":warm_us,"cold_plan_us":cold_us,"active_us":active_us,
                "reset_ns":reset_ns/100,"mem":mem,"fds":fs::read_dir("/proc/self/fd").unwrap().count(),
                "children":fs::read_to_string(format!("/proc/self/task/{}/children",std::process::id())).unwrap(),
                "temp_entries":fs::read_dir(std::env::temp_dir()).unwrap().count(),"branch_payload_bytes":bytes})
            );
        }
        if start.elapsed().as_secs() >= seconds {
            break;
        }
        std::thread::sleep(Duration::from_secs(1).saturating_sub(now.elapsed()));
    }
}
