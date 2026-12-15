"""Execute scene-construction and import verification (structured JSON, OpenUSD USDA, Scenic subset)."""
import json, subprocess, tempfile, os, time, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "spatial-ir" / "target" / "release" / "spatial-ir-cli"
if not CLI.exists():
    CLI = ROOT / "spatial-ir" / "target" / "debug" / "spatial-ir-cli"
OUT = ROOT / "reports" / "spatial-ir" / "raw"

def run(cmd, check=True):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"command failed: {cmd}\n{p.stdout}\n{p.stderr}")
    return p

def import_usd(path, out_world, out_report):
    run([CLI, "import-usd", path, "--world-out", out_world, "--report-out", out_report])
    return json.load(open(out_world)), json.load(open(out_report))

def main():
    results = {}
    t0 = time.perf_counter()
    # 1. Structured JSON validation + information report.
    json_world = ROOT / "spatial-ir" / "examples" / "worlds" / "free_fall.json"
    p = run([CLI, "validate", json_world])
    info = run([CLI, "info", json_world])
    results["structured_json"] = {"validate": json.loads(p.stdout), "info": json.loads(info.stdout)}
    # 2. USD authored by native usd-core.
    usd_path = ROOT / "spatial-ir" / "examples" / "scenes" / "sample.usda"
    with tempfile.TemporaryDirectory() as td:
        w, rep = import_usd(usd_path, f"{td}/w.json", f"{td}/r.json")
        ent = {e["id"]: e for e in w["entities"]}
        frames = {f["id"]: f for f in w["frames"]}
        checks = {
            "entity_count": len(w["entities"]) == 3,
            "up_axis_preserved_Z": w["units"]["up_axis"] == "Z",
            "ball_rigid_body": ent["World_Ball"]["kind"] == "rigid_body",
            "ball_mass_1_5": abs(ent["World_Ball"]["mass"]["value"] - 1.5) < 1e-12,
            "ball_inertia_diag": ent["World_Ball"]["inertia"]["tensor"][0][0] == 0.03 and ent["World_Ball"]["inertia"]["tensor"][2][2] == 0.03,
            "ball_translation_2": abs(ent["World_Ball"]["transform"]["translation"][2] - 2.0) < 1e-12,
            "ball_material_binding_friction": abs(ent["World_Ball"]["collision"]["friction"]["value"] - 0.6) < 1e-12,
            "ball_material_binding_restitution": abs(ent["World_Ball"]["collision"]["restitution"]["value"] - 0.2) < 1e-12,
            "ground_static_collision": ent["World_Ground"]["kind"] == "static" and ent["World_Ground"]["collision"]["enabled"],
            "ground_size_half_extents": abs(ent["World_Ground"]["geometry"]["half_extents"][0] - 0.25) < 1e-12,
            "platform_hierarchy": ent["World_Platform_Pad"]["parent"] == "frame:World_Platform" and frames["frame:World_Platform"]["parent"] == "frame:World",
            "platform_transform_preserved": frames["frame:World_Platform"]["transform"]["translation"] == [2.0, 0.0, 0.5] and abs(frames["frame:World_Platform"]["transform"]["scale"][0] - 1.5) < 1e-12 and abs(frames["frame:World_Platform"]["transform"]["rotation"][0] - 0.7071068) < 1e-6,
            "provenance_imported": ent["World_Ball"]["provenance"]["kind"] == "imported",
            "no_unsupported_schemas": rep["unsupported_schemas"] == [],
            "missing_info_reported": any("Ground.friction" in x for x in rep["unknown_quantities"]),
        }
        results["openusd"] = {"checks": checks, "passed": sum(checks.values()), "total": len(checks), "report": rep,
                              "source": "native usd-core authored sample.usda imported by dependency-free USDA subset importer"}
        # Unsupported schema reporting.
        with open(f"{td}/unsupported.usda", "w") as f:
            f.write('#usda 1.0\n(\n defaultPrim = "World"\n)\ndef Xform "World"\n{\n def PhysicsRevoluteJoint "J" {}\n}\n')
        w2, rep2 = import_usd(f"{td}/unsupported.usda", f"{td}/w2.json", f"{td}/r2.json")
        results["openusd_unsupported_report"] = {"unsupported_schemas": rep2["unsupported_schemas"], "reported": len(rep2["unsupported_schemas"]) > 0}
        # Unit scaling test: metersPerUnit=0.01, kilogramsPerUnit=0.001.
        with open(f"{td}/scaled.usda", "w") as f:
            f.write('#usda 1.0\n(\n defaultPrim = "World"\n metersPerUnit = 0.01\n kilogramsPerUnit = 0.001\n upAxis = "Y"\n)\ndef Xform "World"\n{\n def Sphere "Ball" (\n  prepend apiSchemas = ["PhysicsRigidBodyAPI", "PhysicsCollisionAPI", "PhysicsMassAPI"]\n )\n {\n  double radius = 50\n  float physics:mass = 2000\n  double3 xformOp:translate = (100, 0, 0)\n }\n}\n')
        w3, rep3 = import_usd(f"{td}/scaled.usda", f"{td}/w3.json", f"{td}/r3.json")
        e3 = w3["entities"][0]
        checks_scale = {
            "length_scaled_to_m": abs(e3["geometry"]["radius"] - 0.5) < 1e-12 and abs(e3["transform"]["translation"][0] - 1.0) < 1e-12,
            "mass_scaled_to_kg": abs(e3["mass"]["value"] - 2.0) < 1e-12,
            "up_axis_Y_preserved": w3["units"]["up_axis"] == "Y",
        }
        results["openusd_scaled"] = {"checks": checks_scale, "passed": sum(checks_scale.values()), "total": len(checks_scale)}
        # 3. Scenic subset importer: exact vs region vs sampled preservation + seed reproducibility.
        scenic_path = ROOT / "spatial-ir" / "examples" / "scenes" / "sample.scenic"
        run([CLI, "import-scenic", scenic_path, "--seed", "42", "--world-out", f"{td}/sw.json", "--report-out", f"{td}/sr.json"])
        sw = json.load(open(f"{td}/sw.json")); sr = json.load(open(f"{td}/sr.json"))
        run([CLI, "import-scenic", scenic_path, "--seed", "42", "--world-out", f"{td}/sw2.json", "--report-out", f"{td}/sr2.json"])
        sw2 = json.load(open(f"{td}/sw2.json"))
        run([CLI, "import-scenic", scenic_path, "--seed", "43", "--world-out", f"{td}/sw3.json", "--report-out", f"{td}/sr3.json"])
        sw3 = json.load(open(f"{td}/sw3.json"))
        lake = next(e for e in sw["entities"] if e["id"] == "lake")
        lake2 = next(e for e in sw2["entities"] if e["id"] == "lake")
        lake3 = next(e for e in sw3["entities"] if e["id"] == "lake")
        checks_scenic = {
            "exact_quantities_reported": any("person.position" in x for x in sr["exact_quantities"]),
            "allowed_region_reported": len(sr["allowed_regions"]) >= 1,
            "sampled_distinguished": len(sr["sampled_quantities"]) == 1 and lake["position"]["provenance"] == "conditional" and "NOT a verified observation" in lake["position"]["note"],
            "sampled_seed_reproducible": lake["position"]["value"] == lake2["position"]["value"],
            "sampled_seed_changes": lake["position"]["value"] != lake3["position"]["value"],
            "unknown_mass_preserved": lake["mass"]["value"] is None and "lake.mass" in sr["unknown_quantities"],
            "relations_translated": len(sw["relationships"]) == 5 and {r["relation"] for r in sw["relationships"]} == {"above","on_top_of","outside","near","below"},
            "scenic_world_valid": json.loads(run([CLI, "validate", f"{td}/sw.json"], check=False).stdout)["valid"],
        }
        results["scenic_subset"] = {"checks": checks_scenic, "passed": sum(checks_scenic.values()), "total": len(checks_scenic),
                                    "report": sr, "scenic_world_valid_issues": json.loads(run([CLI, "validate", f"{td}/sw.json"], check=False).stdout),
                                    "native_scenic_execution": "not executed: full Scenic 3.2.0b1 requires heavy graphics/OS dependencies (opencv, trimesh, manifold3d, pygame); source was audited and restricted declarative subset importer tested locally"}
    results["elapsed_s"] = time.perf_counter() - t0
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "scene_import_results.json").write_text(json.dumps(results, indent=2))
    for k in ["openusd", "openusd_scaled", "scenic_subset"]:
        print(k, results[k]["passed"], "/", results[k]["total"], results[k]["checks"])
    print("structured_json valid:", results["structured_json"]["validate"]["valid"])
    print("unsupported reported:", results["openusd_unsupported_report"])

if __name__ == "__main__":
    main()
