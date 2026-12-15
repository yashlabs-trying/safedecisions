"""Author a small valid OpenUSD physics scene with native usd-core (Pixar OpenUSD 26.11)."""
from pxr import Usd, UsdGeom, UsdPhysics, Gf, Sdf
from pathlib import Path
stage = Usd.Stage.CreateInMemory()
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(stage, 1.0)
UsdPhysics.SetStageKilogramsPerUnit(stage, 1.0)
world = UsdGeom.Xform.Define(stage, "/World")
stage.SetDefaultPrim(world.GetPrim())

# Physics material
mat = stage.DefinePrim("/World/PhysicsMaterial", "Material")
UsdPhysics.MaterialAPI.Apply(mat)
mat.GetAttribute("physics:staticFriction").Set(0.6)
mat.GetAttribute("physics:dynamicFriction").Set(0.45)
mat.GetAttribute("physics:restitution").Set(0.2)

ground = UsdGeom.Cube.Define(stage, "/World/Ground")
ground.CreateSizeAttr(0.5)
gt = ground.AddTranslateOp(); gt.Set(Gf.Vec3d(0, 0, -0.25))
UsdPhysics.CollisionAPI.Apply(ground.GetPrim())

ball = UsdGeom.Sphere.Define(stage, "/World/Ball")
ball.CreateRadiusAttr(0.25)
bt = ball.AddTranslateOp(); bt.Set(Gf.Vec3d(0, 0, 2.0))
UsdPhysics.RigidBodyAPI.Apply(ball.GetPrim())
UsdPhysics.CollisionAPI.Apply(ball.GetPrim())
UsdPhysics.MassAPI.Apply(ball.GetPrim())
ball.GetPrim().GetAttribute("physics:mass").Set(1.5)
ball.GetPrim().GetAttribute("physics:centerOfMass").Set(Gf.Vec3f(0, 0, 0))
ball.GetPrim().GetAttribute("physics:diagonalInertia").Set(Gf.Vec3f(0.03, 0.03, 0.03))
ball.GetPrim().CreateRelationship("material:binding").SetTargets([Sdf.Path("/World/PhysicsMaterial")])

# A nested frame with rotation/scale for hierarchy preservation checks.
platform = UsdGeom.Xform.Define(stage, "/World/Platform")
pt = platform.AddTranslateOp(); pt.Set(Gf.Vec3d(2.0, 0, 0.5))
po = platform.AddOrientOp(); po.Set(Gf.Quatf(0.7071068, 0.7071068, 0, 0))  # 90 deg about X, real-first
ps = platform.AddScaleOp(); ps.Set(Gf.Vec3f(1.5, 1.5, 1.5))
pad = UsdGeom.Cylinder.Define(stage, "/World/Platform/Pad")
pad.CreateRadiusAttr(0.2); pad.CreateHeightAttr(0.1)
UsdPhysics.CollisionAPI.Apply(pad.GetPrim())

stage.GetRootLayer().Export(str(Path(__file__).resolve().parents[1] / "examples" / "scenes" / "sample.usda"))
# Validate by reading it back from disk.
w = Usd.Stage.Open(str(Path(__file__).resolve().parents[1] / "examples" / "scenes" / "sample.usda"))
print("usd stage valid:", bool(w), "prims:", sum(1 for _ in w.Traverse()), "upAxis:", UsdGeom.GetStageUpAxis(w), "mpu:", UsdGeom.GetStageMetersPerUnit(w))
