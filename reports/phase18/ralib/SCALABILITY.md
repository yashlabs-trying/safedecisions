# RALib Scalability

- Padlock hidden register (one register, one data parameter): states n+1; time 45ms (n=4), 163ms (n=6), 1.01s (n=8); JVM peak memory for n=8 293.6 MB (JVM heap growth); 3-digit warm-up 1.6s.
- Owned-resource one-register fixture: 3 states/4 transitions, 2.2ms.
- Explicit finite counter: cap=4 did not terminate within 600s (manual termination), demonstrating explicit-state/refinement explosion for a latent counter when encoded as locations; cap 8/16 not attempted after this.
- Data parameter range/one register only; no arithmetic update. Larger action alphabets/observation alphabets require a manual finite data abstraction and more registers; not measured here.
- RALib native tests use Java/Z3 and several hundred MB peak RSS; under the 3GB track budget in isolation but heavy relative to Phase17 Python/ Rust layer.
