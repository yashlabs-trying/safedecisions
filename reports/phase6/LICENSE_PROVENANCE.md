# License and Provenance

| Component | Provenance | Use |
|---|---|---|
| Native matching/ordering | independently written for this repository | production fast path |
| Fast Downward | pinned upstream `00e3620`; not vendored | external comparison only |
| OR-Tools | pinned upstream `098e831`; package `9.15.6755` | external comparison only |
| Mini-SWE-Agent | pinned upstream `04d809c` | prior external comparison |

No competitor source was copied into the production crate. The matching algorithm is a
standard bipartite matching/topological-order implementation written locally. No new
crate dependency was added. OR-Tools/Fast Downward remain optional benchmark tools and
are not required to build or run the product.

License review is required before distributing any optional external solver bundle.
