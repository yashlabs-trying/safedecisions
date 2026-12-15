# Coordinate and Unit System

## Unit handling
- Base dimensions tracked: length `L`, mass `M`, time `T`, electric current `I`, temperature `Θ`, amount `N` (angle treated SI-correctly as dimensionless radian with explicit scale conversion; `deg` = π/180, `rad` = 1). Conversion factors are applied whenever quantities enter the engine (`to_si`/`from_si`).
- Aliases: `m, km, cm, mm, um, ft, in`; `kg, g, mg, lb`; `s, ms, us, min, h`; `rad, deg`; `K`; `A, mol`; derived `N, kN, J, kJ, W, Hz, Pa, Ns, kgf`; compound expressions with `*`, `/`, integer `^`.
- Temperature is affine-physical in this prototype: absolute temperatures use K dimension Θ; constants added to temperatures must carry K units (`T - const(300,"K")`), preventing silent mixing with bare numbers. ΔT units (K differences) use same dimension; no offset conversions (no °C↔K offset implemented → unsupported, not silently converted).
- Derived dimension names: velocity `m/s`, acceleration `m/s^2`, force `N`, energy `J`, momentum `kg*m/s`, power `W`, angular velocity `rad/s` (dimension T^-1 because rad is dimensionless).
- Handedness: `right` or `left` metadata; quaternion rotations implemented right-handed; left-handed convention is preserved as metadata only (no automatic coordinate mirror; unsupported transformations explicitly reported).
- Up-axis: `Z` (default) or `Y`; used by relationship geometry; preserved on import (USD `upAxis`), not silently converted. Rapier gravity is supplied explicitly in world coordinates.
- Scale: USDA `metersPerUnit` multiplies lengths and geometry; `kilogramsPerUnit` multiplies masses; verified 3/3 in `openusd_scaled`: radius 50 cm→0.5 m, translation 100 cm→1.0 m, mass 2000 g→2.0 kg, upAxis Y preserved. Transform hierarchy scale is composed; uniform scale supported for Rapier colliders, non-uniform scale rejected explicitly.

## Dimensional analysis
Every expression is statically typed with dimension tracking before execution. Examples:
- accepted: `v' = -(k*x + c*v)/m` with `k: N/m`, `c: N*s/m`, `m: kg` → `m/s^2`; energy `0.5*m*v^2 + 0.5*k*x^2` → J; dissipation `c*v^2` → W.
- rejected: `v + m` (L/T vs M), `sin(v)`, `z < 0` without matching length unit (`0*const(1,"m")` required), `T - 300` for temperature in K without K unit, `0` as a derivative with target dimension (must write `0*const(1,"m/s^2")` or a zero-valued unit-bearing expression), energy invariant involving `omega^2` with wrong dimension after treating rad as dimensionless (checked).
- runtime rejects division by zero, sqrt of negative, log of non-positive, clamp min>max, non-finite results.

## Reference frames
Frames stored as `{id,parent,transform}`. `resolve_world_transforms` recursively composes parent*child with cycle detection; `Transform::compose` applies parent rotation and scale to child translation, multiplies rotations, multiplies scales; `apply_point` scales then rotates then translates. Tests confirm arm rotation 90° about Z with child offset yields tip at `(2,1,0)` exactly; frame cycle rejected. Entity world pose = parent frame world composed with local transform; orientation override quaternion normalized and validated.

## Angles in practice
User request “never silently mix degrees and radians” is satisfied through explicit unit scale factors on every quantity/constant (`deg` vs `rad`, `const(30,"deg")` → 0.5235987756 SI radians); numeric state values are stored in SI radians; `rad` is dimless per SI and trigonometric functions require dimensionless/angle quantities (so `sin(velocity)` or `sin(length)` is rejected). This design choice lets mechanical energy expressions (`0.5*m*L^2*omega^2 + m*g*L*(1-cos(theta))`) be dimensionally consistent without artificial rad² factors. Limitation: a unitless numeric literal added to an angle is accepted as dimensionless radians, so unit annotation discipline remains the user's responsibility; documented in code/report.
