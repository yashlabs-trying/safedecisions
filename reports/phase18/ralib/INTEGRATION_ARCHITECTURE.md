# RALib Experimental Integration Architecture

## Smallest feasible bridge

RALib expects `ParameterizedSymbol` inputs/outputs carrying typed `DataValue`s and a `DataWordSUL`/`DataWordOracle`. The SafeDecisions environment interface exposes **fixed-length heterogeneous observation tuples** and finite action labels, with hidden internal state and arithmetic counters in V2.

Proposed bridge (not claimed implemented for V2):
1. Parse action labels into a finite input alphabet; encode finite action parameters as `DataValue` parameters.
2. Encode observable scalar components as output symbols with data values; for multidimensional observations use symbol families for finite components and data registers for values.
3. Implement a `DataWordSUL` that resets a disposable V2 environment and executes actions, returning the observed output symbol(s).
4. Translate learned register automaton locations/guards/assignments into Graph IR only where guards are equality/inequality over finite registers; otherwise return UNKNOWN/unsupported.

## Why the V2 hidden 20 were not claimed solved

- V2 hidden_gate/resource/mode/delay/counter environments require arithmetic observation/counter updates and/or multi-component observations. RALib's IntegerEqualityTheory/inequality theory constrain registers by equality/order; there is no counter increment/add register assignment in the actual implementation.
- A faithful interface needs an abstraction function from visible vectors/history to finite data values and output symbols. We did not invent an environment-specific abstraction (that would be manually supplied semantics and invalid for this evaluation).
- Therefore the 20 V2 hidden cases are **BLOCKED** for direct RALib bridge execution; native hidden-register analogues were executed instead. This is a representation/interface gap, not evidence that RALib solved V2 hidden state.

## Candidate Graph IR expressiveness gap

Graph IR has typed variables/state/derived rules but no register/parameterized data symbol abstraction or finite-register equality guard construct; arithmetic latent counters require ordinary state variables (explicit state) or a new theoretical extension.
