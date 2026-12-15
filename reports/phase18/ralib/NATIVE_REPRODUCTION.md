# RALib Native Reproduction

Commands:
```
mvn -q -DskipTests package assembly:single
mvn -q -Dtest=de.learnlib.ralib.learning.slstar.LearnRepeaterTest test
mvn -q -Dtest=de.learnlib.ralib.learning.sllambda.LearnPadlock test
java -cp /tmp/ralib_q:target/ralib-0.3-SNAPSHOT-jar-with-dependencies.jar RalibHiddenQualification
```
Representative native tests executed successfully:
- LearnRepeaterTest: 2.72s, 313.9 MB peak RSS.
- LearnPadlock: 2.46s, 243.9 MB peak RSS.
- LearnLoginTest: 2.12s, 224.2 MB peak RSS.

Custom independent hidden-register harness (`research/ralib/experiments/java/RalibHiddenQualification.java`) with one accepted distinguishing counterexample:
```json
{"padlock_3": {"states":4,"transitions":6,"wall_ms":1645.8},
 "padlock_4": {"states":5,"transitions":8,"wall_ms":45.4},
 "padlock_6": {"states":7,"transitions":12,"wall_ms":163.2},
 "padlock_8": {"states":9,"transitions":16,"wall_ms":1005.9,"jvm_used_mb":293.6},
 "owned_resource": {"states":3,"transitions":4,"wall_ms":2.2}}
```
The n-digit padlock hidden register is recovered with n+1 states, demonstrating real hidden-register/equality learning. Query counts were not captured in the harness; RALib exposes QueryStatistics/Measurements but our main path used SimulatorOracle and did not instrument it (missing measurement).
