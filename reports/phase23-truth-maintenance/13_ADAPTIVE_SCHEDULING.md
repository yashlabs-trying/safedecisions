# Adaptive Scheduling
- Phase23 removes fixed20% reserve; continuous verification is triggered on model revision/adoption/candidate disagreement within same action budget; proactive root probes D+ spend up to20% early only for state sufficiency; scheduler flag F+ sets scheduling semantics but frozen F results equal/near D (no improvement).
- Budget500 comparison (hidden/construction/accuracy/hall):
  - Historical: A21/26/85.6/6.03; C20/25/83.0/5.60; D23/29/87.7/4.25; F21/27/84.7/4.67; H19/25/79.1/4.99; I18/24/76.3/5.15.
  - Phase22-sealed: A12/17/78.2/7.47; C13/18/79.9/6.04; D15/22/82.5/5.22; F12/19/78.3/5.62; H12/19/78.3/5.62; I11/18/77.2/5.74.
  - Phase22-fresh: A14/16/70.3/12.87; C15/17/72.3/10.75; D15/18/72.3/10.72; F14/17/71.2/10.96; H14/17/71.2/9.13; I15/18/72.3/8.91.
  - Phase23 sealed23: A5/14/66.7/24.47; D4/15/76.1/11.0; E/F/G/H/I4/15 same; B2/12.
- **Adaptive/continuous D is best simple configuration**; fixed20% Phase22 reserve was worse. But Phase23 scheduler F did not beat D; E competing/no extra; H/I cert/uncertainty cost some construction/coverage for safety/refusal logs. No random/fixed50/discovery-first/verification-first schedules were run in frozen Phase23; cannot claim adaptive scheduling superiority beyond removing harmful fixed reserve and early continuous refit. Remaining scheduling need: allocate extra probes only on candidate disagreement/uncertainty, stop successful construction early to free verification, and implement event/periodic simulation correction modes (not done).
