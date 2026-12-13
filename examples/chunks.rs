use safedecisions::{State, Value};
use std::{hint::black_box, time::Instant};
fn main() {
    for n in [1000usize, 10000, 100000, 900000] {
        for rep in 0..7 {
            let mut choices = [64, 128, 256, 512, 1024, 2048];
            if rep % 2 == 1 {
                choices.reverse();
            }
            for width in choices {
                let s = State::from_vec(vec![Value::Int(0); n], width);
                for changed in [0, 1, n / 100, n] {
                    let loops = if changed == 0 || changed == 1 { 100 } else { 1 };
                    let start = Instant::now();
                    for _ in 0..loops {
                        let mut f = s.fork();
                        for j in 0..changed {
                            f.set(j, Value::Int(1));
                        }
                        black_box(f);
                    }
                    let us = start.elapsed().as_secs_f64() * 1e6 / loops as f64;
                    let mut f = s.fork();
                    for j in 0..changed {
                        f.set(j, Value::Int(1));
                    }
                    assert_eq!(s.get(0), Value::Int(0));
                    assert!(State::from_values(&f.to_vec()).same(&f));
                    let bytes = State::unique_heap_bytes(&[s.fork(), f]) - s.logical_bytes();
                    println!("{n},{rep},{width},{changed},{us},{bytes}");
                }
            }
        }
    }
}
