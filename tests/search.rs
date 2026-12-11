use safedecisions::compile::Program;
use safedecisions::exec::IncrementalExecutor;
use safedecisions::ir::DomainSpec;
use safedecisions::search::{plan, SearchAlgorithm, SearchConfig};
use serde_json::json;

fn counter_prog() -> Program {
    let spec = json!({
        "name":"counter",
        "variables":[
            {"name":"x","kind":"state","type":"int","default":0,"min":0,"max":10},
            {"name":"twice","kind":"derived","type":"int","default":0}
        ],
        "rules":[{"target":"twice","expr":"2 * x"}],
        "actions":[
            {"name":"inc","pre":["x < 10"],"effects":[{"target":"x","value":"x + 1"}],"cost":1.0},
            {"name":"add2","pre":["x + 2 <= 10"],"effects":[{"target":"x","value":"x + 2"}],"cost":2.0}
        ],
        "goal":"x >= 4",
        "reward":"twice",
        "horizon":6
    });
    Program::compile(&DomainSpec::from_json_str(&spec.to_string()).unwrap()).unwrap()
}

fn cfg(algo: SearchAlgorithm, budget: usize, horizon: usize) -> SearchConfig {
    SearchConfig {
        algorithm: algo,
        horizon,
        max_expansions: budget,
        beam_width: 8,
        seed: 3,
        goal: None,
        avoid_unsafe: true,
    }
}

#[test]
fn bfs_finds_shortest_plan() {
    let prog = counter_prog();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let res = plan(&prog, &start, &cfg(SearchAlgorithm::Bfs, 1000, 6)).unwrap();
    assert!(res.found, "{}", res.termination);
    // add2 reaches x=4 in two actions; inc needs four
    assert_eq!(res.depth, 2, "BFS must return the shortest plan: {:?}", res.labels);
    let v = safedecisions::verify::check_plan(&prog, &start, &res.actions).unwrap();
    assert_eq!(v.kind, safedecisions::verify::VerdictKind::Safe);
}

#[test]
fn ucs_respects_costs() {
    let prog = counter_prog();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let res = plan(&prog, &start, &cfg(SearchAlgorithm::Ucs, 1000, 6)).unwrap();
    assert!(res.found);
    assert_eq!(res.depth, 2, "uniform-cost picks two cost-1 incs over two add2s");
}

#[test]
fn astar_runs_and_finds_plan() {
    let prog = counter_prog();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let res = plan(&prog, &start, &cfg(SearchAlgorithm::Astar, 1000, 6)).unwrap();
    assert!(res.found, "{}", res.termination);
}

#[test]
fn beam_and_mcts_run() {
    let prog = counter_prog();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    for algo in [SearchAlgorithm::Beam, SearchAlgorithm::Mcts] {
        let res = plan(&prog, &start, &cfg(algo, 2000, 6)).unwrap();
        assert!(res.generated > 0, "{algo:?} generated no successors");
        if res.found {
            let v = safedecisions::verify::check_plan(&prog, &start, &res.actions).unwrap();
            assert_eq!(v.kind, safedecisions::verify::VerdictKind::Safe);
        }
    }
}

#[test]
fn budget_zero_is_incomplete() {
    let prog = counter_prog();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let res = plan(&prog, &start, &cfg(SearchAlgorithm::Bfs, 0, 6)).unwrap();
    assert!(!res.found);
    assert!(!res.complete);
    assert_eq!(res.termination, "budget");
}

#[test]
fn unsafe_successors_are_pruned() {
    // goal is unreachable without violating an invariant, so BFS must not claim
    // a plan when avoid_unsafe is on.
    let spec = json!({
        "name":"unsafe_goal",
        "variables":[
            {"name":"x","kind":"state","type":"int","default":0,"min":0,"max":10}
        ],
        "actions":[{"name":"inc","effects":[{"target":"x","value":"x + 1"}]}],
        "invariants":["x <= 2"],
        "goal":"x >= 3",
        "reward":"x",
        "horizon":5
    });
    let prog = Program::compile(&DomainSpec::from_json_str(&spec.to_string()).unwrap()).unwrap();
    let start = IncrementalExecutor::new(&prog).initial_state().unwrap();
    let res = plan(&prog, &start, &cfg(SearchAlgorithm::Bfs, 1000, 5)).unwrap();
    assert!(!res.found);
    assert!(res.unsafe_successors > 0);
    assert!(res.complete, "search should exhaust the safe fragment");
}
