# Stitch Native Reproduction

```
cd research/stitch/upstream
cargo build --release
./target/release/compress data/basic/simple1.json --max-arity=2 --iterations=2
./target/release/compress data/cogsci/nuts-bolts.json --max-arity=3 --iterations=3
```
- simple1: 1 invention, cost 604→402 (1.50×), 0ms.
- nuts-bolts: 3 inventions, cost 1,919,558→316,890 (6.06×), 37ms, peak RSS 25.87MB.
- Our learned-rule corpus (23 programs): 5 inventions, cost 32,398→19,672 (1.647×), 7ms; output/log saved in `research/stitch/raw/stitch_rule_compress.log`.
- `ex1.json` from README is not present in this upstream checkout; we used actual available data files. All native execution used actual upstream `stitch` binary, not a reimplementation.
