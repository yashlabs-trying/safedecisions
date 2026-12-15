# Composition and Hidden-Dependency Testing

## V2 categories

- **Unfamiliar visible compositions** (paired counters/resource, mode routes, cascade, threshold alarm, two-stage workflow): 12/20 exact resynced, 13/20 strict open-loop 80-step complete; individual kinds: mode_routes 3/4, cascade_gate 4/4, two_stage_workflow 4/4, threshold_alarm 1/4, coupled_counters 0/4. Visible coupled mechanisms sometimes learn; resource coupling/counters and extra threshold state expose overfit/spurious rules or timeouts.
- **Hidden latent shared resources/state**: 0/20 construction success; 2/20 accidentally complete one random trajectory, 0 success both; qualified acceptance coverage 100% with 83.2% accuracy means composition/hidden interactions are accepted as confident predictions. Root cause: state representation omits latent variable; Phase17 has no hidden-state abstraction, only deterministic function of visible state; it returns UNKNOWN only when contradictory observations happen to be observed in same features (e.g., stochastic/step-change), otherwise fits spurious visible rules.
- **Entity/multi-entity permission composition**: entity_permissions 0/5; multi-entity conditionals/derived counts with 10 booleans/ints at budget250 fail exactness; precondition/derived synthesis overfits explored contexts.

## Dedicated composition stress (new CompEnv fixtures)

| Scenario | Success | Notes |
|---|---:|---|
| Order-dependent actions (`a` uses y, `b` uses x) | 2/2 | visible sequential dependence learned |
| Shared visible resource between two actions | 2/2 | shared resource/precondition learned |
| Hidden shared resource (internal non-Markov counter) | 0/2 | hidden state not represented; spurious model |
| Delayed visible cascade (queue pending, tick completes/activates) | 0/2 | delayed cascade not learned within budget; interactions missed |
| Local transitions vs global constraint | 2/2 | precondition/constraint learned from rejections |
| Three interacting rules | 2/2 | simple visible interactions learned |

## Assessment

Individually correct rules did **not** compose safely in all cases: hidden shared resource (0/2), delayed cascade (0/2), coupled counters (0/4), and multi-entity permissions (0/5) fail; the system does not explicitly verify global composition or abstain from believing spurious local fits. In contrast simple visible order/shared-resource/constraint compositions succeed (8/8). Long-horizon V2 failures (12 first errors among successful models) include late rare boundary/trigger_rebind interactions, showing composition/rare transition issues beyond initial discovery.
