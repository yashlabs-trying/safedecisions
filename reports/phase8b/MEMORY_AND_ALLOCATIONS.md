# Allocation audit

The audited Rust ABI remains safe Rust. src/state.rs:36–64 builds COW chunks
from a borrowed slice and avoids a temporary whole-state clone. Hashes remain
incremental. src/search.rs:300–440 uses node indices in the closed set, retaining
different arrivals when their depth and cost are incomparable. This can increase
the number of retained labels relative to the old unsound cost-only rule.
src/assign.rs:134–212 uses heap worklists for graph traversal. The selected
action IDs are replayed in the original plan order.

raw/heap_before.txt and raw/heap_after.txt trace the same 50-job dense input.
Allocation calls fell 36,895 to 36,731, cumulative bytes 4,105,187 to 4,099,466.
These are small changes. For comparison, the earlier grounding optimization
had removed most of the avoidable allocations before this audit began.

The dense 500-job median peak was 335,298 versus 335,254 KiB in raw/pair500.jsonl.
wait4 records the child high-water mark, which can include inherited Python
pages before exec. The integrated scale runner originally loaded optional solver
modules in its parent, especially affecting smaller inputs. The optional industry
import now occurs only on request. No small-case RSS improvement is inferred.
There is no process-tree measurement, allocator-enforced global limit, leak proof
or idle resident-service footprint. See SCALABILITY_AUDIT.md for the bounded
process settings.
