use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use crate::error::{Result, SpatialError};

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct Vec3 {
    pub x: f64,
    pub y: f64,
    pub z: f64,
}

impl Vec3 {
    pub const ZERO: Vec3 = Vec3 { x: 0.0, y: 0.0, z: 0.0 };
    pub fn new(x: f64, y: f64, z: f64) -> Vec3 { Vec3 { x, y, z } }
    pub fn from_array(a: [f64; 3]) -> Vec3 { Vec3 { x: a[0], y: a[1], z: a[2] } }
    pub fn to_array(self) -> [f64; 3] { [self.x, self.y, self.z] }
    pub fn is_finite(self) -> bool { self.x.is_finite() && self.y.is_finite() && self.z.is_finite() }
    pub fn add(self, o: Vec3) -> Vec3 { Vec3::new(self.x + o.x, self.y + o.y, self.z + o.z) }
    pub fn sub(self, o: Vec3) -> Vec3 { Vec3::new(self.x - o.x, self.y - o.y, self.z - o.z) }
    pub fn scale(self, s: f64) -> Vec3 { Vec3::new(self.x * s, self.y * s, self.z * s) }
    pub fn dot(self, o: Vec3) -> f64 { self.x * o.x + self.y * o.y + self.z * o.z }
    pub fn cross(self, o: Vec3) -> Vec3 {
        Vec3::new(self.y * o.z - self.z * o.y, self.z * o.x - self.x * o.z, self.x * o.y - self.y * o.x)
    }
    pub fn norm(self) -> f64 { self.dot(self).sqrt() }
    pub fn norm_sq(self) -> f64 { self.dot(self) }
    pub fn normalized(self) -> Option<Vec3> {
        let n = self.norm();
        if n > 1e-15 && n.is_finite() { Some(self.scale(1.0 / n)) } else { None }
    }
    pub fn distance(self, o: Vec3) -> f64 { self.sub(o).norm() }
}

/// Quaternion stored scalar-first: (w, x, y, z).
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct Quat {
    pub w: f64,
    pub x: f64,
    pub y: f64,
    pub z: f64,
}

impl Quat {
    pub const IDENTITY: Quat = Quat { w: 1.0, x: 0.0, y: 0.0, z: 0.0 };
    pub fn new(w: f64, x: f64, y: f64, z: f64) -> Quat { Quat { w, x, y, z } }
    pub fn norm(self) -> f64 { (self.w * self.w + self.x * self.x + self.y * self.y + self.z * self.z).sqrt() }
    pub fn is_finite(self) -> bool { self.w.is_finite() && self.x.is_finite() && self.y.is_finite() && self.z.is_finite() }
    pub fn normalize(self) -> Result<Quat> {
        if !self.is_finite() { return Err(SpatialError::NonFinite("quaternion".into())); }
        let n = self.norm();
        if n < 1e-12 { return Err(SpatialError::Validation("zero-norm quaternion".into())); }
        Ok(Quat::new(self.w / n, self.x / n, self.y / n, self.z / n))
    }
    pub fn mul(self, o: Quat) -> Quat {
        Quat::new(
            self.w * o.w - self.x * o.x - self.y * o.y - self.z * o.z,
            self.w * o.x + self.x * o.w + self.y * o.z - self.z * o.y,
            self.w * o.y - self.x * o.z + self.y * o.w + self.z * o.x,
            self.w * o.z + self.x * o.y - self.y * o.x + self.z * o.w,
        )
    }
    pub fn conjugate(self) -> Quat { Quat::new(self.w, -self.x, -self.y, -self.z) }
    pub fn into_array(self) -> [f64; 4] { [self.w, self.x, self.y, self.z] }
    pub fn rotate(self, v: Vec3) -> Vec3 {
        let qv = Quat::new(0.0, v.x, v.y, v.z);
        let r = self.mul(qv).mul(self.conjugate());
        Vec3::new(r.x, r.y, r.z)
    }
    pub fn from_axis_angle(axis: Vec3, angle_rad: f64) -> Result<Quat> {
        let a = axis.normalized().ok_or_else(|| SpatialError::Validation("rotation axis is zero".into()))?;
        let half = angle_rad * 0.5;
        let s = half.sin();
        Ok(Quat::new(half.cos(), a.x * s, a.y * s, a.z * s).normalize()?)
    }
    pub fn to_rotation_matrix(self) -> [[f64; 3]; 3] {
        let (w, x, y, z) = (self.w, self.x, self.y, self.z);
        [
            [1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)],
            [2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)],
            [2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)],
        ]
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct Transform {
    #[serde(default)]
    pub translation: [f64; 3],
    /// Scalar-first quaternion (w, x, y, z).
    #[serde(default = "identity_quat_array")]
    pub rotation: [f64; 4],
    #[serde(default = "unit_scale_array")]
    pub scale: [f64; 3],
}

fn unit_scale_array() -> [f64; 3] { [1.0, 1.0, 1.0] }

fn identity_quat_array() -> [f64; 4] { [1.0, 0.0, 0.0, 0.0] }

impl Default for Transform {
    fn default() -> Self { Transform { translation: [0.0; 3], rotation: identity_quat_array(), scale: unit_scale_array() } }
}

impl Transform {
    pub fn new(translation: [f64; 3], rotation: [f64; 4]) -> Transform { Transform { translation, rotation, scale: unit_scale_array() } }
    pub fn with_scale(translation: [f64; 3], rotation: [f64; 4], scale: [f64; 3]) -> Transform { Transform { translation, rotation, scale } }
    pub fn identity() -> Transform { Transform::default() }
    pub fn quat(&self) -> Quat { Quat::new(self.rotation[0], self.rotation[1], self.rotation[2], self.rotation[3]) }
    pub fn translation_vec(&self) -> Vec3 { Vec3::from_array(self.translation) }
    pub fn validate(&self, context: &str) -> Result<()> {
        if self.translation.iter().any(|v| !v.is_finite()) {
            return Err(SpatialError::NonFinite(format!("{context} translation")));
        }
        if self.scale.iter().any(|v| !v.is_finite() || *v == 0.0) {
            return Err(SpatialError::NonFinite(format!("{context} scale")));
        }
        let q = self.quat();
        let n = q.norm();
        if !q.is_finite() { return Err(SpatialError::NonFinite(format!("{context} rotation"))); }
        if (n - 1.0).abs() > 1e-3 {
            return Err(SpatialError::Validation(format!("{context} rotation is not normalized (|q|={n})")));
        }
        Ok(())
    }
    /// Compose parent * child.
    pub fn compose(&self, child: &Transform) -> Transform {
        let pq = self.quat();
        let cq = child.quat();
        let q = pq.mul(cq);
        let scaled_t = Vec3::new(child.translation[0] * self.scale[0], child.translation[1] * self.scale[1], child.translation[2] * self.scale[2]);
        let t = pq.rotate(scaled_t).add(Vec3::from_array(self.translation));
        let scale = [self.scale[0] * child.scale[0], self.scale[1] * child.scale[1], self.scale[2] * child.scale[2]];
        Transform { translation: t.to_array(), rotation: [q.w, q.x, q.y, q.z], scale }
    }
    pub fn inverse(&self) -> Transform {
        let q = self.quat().conjugate();
        let inv_scale = [1.0 / self.scale[0], 1.0 / self.scale[1], 1.0 / self.scale[2]];
        let scaled_t = Vec3::new(self.translation[0] * inv_scale[0], self.translation[1] * inv_scale[1], self.translation[2] * inv_scale[2]);
        let t = q.rotate(scaled_t.scale(-1.0));
        Transform { translation: t.to_array(), rotation: [q.w, q.x, q.y, q.z], scale: inv_scale }
    }
    pub fn apply_point(&self, p: Vec3) -> Vec3 {
        let scaled = Vec3::new(p.x * self.scale[0], p.y * self.scale[1], p.z * self.scale[2]);
        self.quat().rotate(scaled).add(Vec3::from_array(self.translation))
    }
    pub fn apply_vector(&self, v: Vec3) -> Vec3 {
        let scaled = Vec3::new(v.x * self.scale[0], v.y * self.scale[1], v.z * self.scale[2]);
        self.quat().rotate(scaled)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "shape", rename_all = "snake_case")]
pub enum Shape {
    Point,
    Line { length: f64 },
    Plane { normal: [f64; 3], offset: f64 },
    Sphere { radius: f64 },
    Box { half_extents: [f64; 3] },
    Capsule { radius: f64, half_height: f64 },
    Cylinder { radius: f64, half_height: f64 },
    Convex { points: Vec<[f64; 3]> },
    Mesh { points: Vec<[f64; 3]>, triangles: Vec<[u32; 3]> },
    Compound { children: Vec<CompoundChild> },
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompoundChild {
    #[serde(default)]
    pub transform: Transform,
    #[serde(flatten)]
    pub shape: Shape,
}

impl Shape {
    pub fn validate(&self, context: &str) -> Result<()> {
        let pos = |v: f64, name: &str| -> Result<()> {
            if !v.is_finite() { Err(SpatialError::NonFinite(format!("{context} {name}"))) }
            else if v <= 0.0 { Err(SpatialError::Validation(format!("{context} {name} must be > 0, got {v}"))) }
            else { Ok(()) }
        };
        match self {
            Shape::Point => Ok(()),
            Shape::Line { length } => pos(*length, "line length"),
            Shape::Plane { normal, offset } => {
                let n = Vec3::from_array(*normal);
                if !n.is_finite() || !offset.is_finite() { return Err(SpatialError::NonFinite(format!("{context} plane"))); }
                if n.norm() < 1e-12 { return Err(SpatialError::Validation(format!("{context} plane normal is zero"))); }
                Ok(())
            }
            Shape::Sphere { radius } => pos(*radius, "sphere radius"),
            Shape::Box { half_extents } => {
                for (i, v) in half_extents.iter().enumerate() { pos(*v, &format!("box half_extent[{i}]"))?; }
                Ok(())
            }
            Shape::Capsule { radius, half_height } => { pos(*radius, "capsule radius")?; pos(*half_height, "capsule half_height") }
            Shape::Cylinder { radius, half_height } => { pos(*radius, "cylinder radius")?; pos(*half_height, "cylinder half_height") }
            Shape::Convex { points } => {
                if points.len() < 4 { return Err(SpatialError::Validation(format!("{context} convex shape needs >= 4 points"))); }
                for p in points {
                    if p.iter().any(|v| !v.is_finite()) { return Err(SpatialError::NonFinite(format!("{context} convex point"))); }
                }
                // Reject exactly coplanar point sets: they are not a 3D convex solid.
                let a = Vec3::from_array(points[0]);
                let mut volume_proxy = 0.0;
                for i in 1..points.len() {
                    for j in i + 1..points.len() {
                        for k in j + 1..points.len() {
                            let b = Vec3::from_array(points[i]).sub(a);
                            let c = Vec3::from_array(points[j]).sub(a);
                            let d = Vec3::from_array(points[k]).sub(a);
                            volume_proxy += b.cross(c).dot(d).abs();
                        }
                    }
                }
                if volume_proxy <= 1e-18 {
                    return Err(SpatialError::Validation(format!("{context} convex points are coplanar/degenerate")));
                }
                Ok(())
            }
            Shape::Mesh { points, triangles } => {
                if points.len() < 3 { return Err(SpatialError::Validation(format!("{context} mesh needs >= 3 points"))); }
                for p in points { if p.iter().any(|v| !v.is_finite()) { return Err(SpatialError::NonFinite(format!("{context} mesh point"))); } }
                if triangles.is_empty() { return Err(SpatialError::Validation(format!("{context} mesh has no triangles"))); }
                for t in triangles {
                    if t.iter().any(|i| *i as usize >= points.len()) { return Err(SpatialError::Validation(format!("{context} mesh triangle index out of range"))); }
                }
                Ok(())
            }
            Shape::Compound { children } => {
                if children.is_empty() { return Err(SpatialError::Validation(format!("{context} compound has no children"))); }
                for (i, c) in children.iter().enumerate() {
                    c.transform.validate(&format!("{context}.child[{i}]"))?;
                    c.shape.validate(&format!("{context}.child[{i}]"))?;
                }
                Ok(())
            }
        }
    }

    /// Approximate volume in SI (m^3). Convex uses tetrahedral fan from centroid.
    pub fn volume(&self) -> f64 {
        match self {
            Shape::Point => 0.0,
            Shape::Line { length } => 0.0,
            Shape::Plane { .. } => 0.0,
            Shape::Sphere { radius } => 4.0 / 3.0 * std::f64::consts::PI * radius.powi(3),
            Shape::Box { half_extents: h } => 8.0 * h[0] * h[1] * h[2],
            Shape::Capsule { radius, half_height } => {
                std::f64::consts::PI * radius.powi(2) * (2.0 * half_height) + 4.0 / 3.0 * std::f64::consts::PI * radius.powi(3)
            }
            Shape::Cylinder { radius, half_height } => std::f64::consts::PI * radius.powi(2) * 2.0 * half_height,
            Shape::Convex { points } => {
                let n = points.len() as f64;
                let mut c = Vec3::ZERO;
                for p in points { c = c.add(Vec3::from_array(*p)); }
                c = c.scale(1.0 / n);
                let mut v = 0.0;
                for i in 0..points.len() {
                    for j in i + 1..points.len() {
                        for k in j + 1..points.len() {
                            let a = Vec3::from_array(points[i]).sub(c);
                            let b = Vec3::from_array(points[j]).sub(c);
                            let d = Vec3::from_array(points[k]).sub(c);
                            v += a.cross(b).dot(d).abs() / 6.0;
                        }
                    }
                }
                v
            }
            Shape::Mesh { .. } => 0.0,
            Shape::Compound { children } => children.iter().map(|c| c.shape.volume()).sum(),
        }
    }

    /// Bounding sphere radius in the local frame.
    pub fn bounding_radius(&self) -> f64 {
        match self {
            Shape::Point => 0.0,
            Shape::Line { length } => *length * 0.5,
            Shape::Plane { .. } => f64::INFINITY,
            Shape::Sphere { radius } => *radius,
            Shape::Box { half_extents: h } => (h[0] * h[0] + h[1] * h[1] + h[2] * h[2]).sqrt(),
            Shape::Capsule { radius, half_height } => radius + half_height,
            Shape::Cylinder { radius, half_height } => (radius * radius + half_height * half_height).sqrt(),
            Shape::Convex { points } => points.iter().map(|p| Vec3::from_array(*p).norm()).fold(0.0, f64::max),
            Shape::Mesh { points, .. } => points.iter().map(|p| Vec3::from_array(*p).norm()).fold(0.0, f64::max),
            Shape::Compound { children } => children.iter().map(|c| c.transform.translation_vec().norm() + c.shape.bounding_radius()).fold(0.0, f64::max),
        }
    }
}

/// World-space transform resolution for a hierarchy of frames.
pub fn resolve_world_transforms(parents: &HashMap<String, Option<String>>, local: &HashMap<String, Transform>) -> Result<HashMap<String, Transform>> {
    fn resolve(
        id: &str,
        parents: &HashMap<String, Option<String>>,
        local: &HashMap<String, Transform>,
        out: &mut HashMap<String, Transform>,
        stack: &mut Vec<String>,
    ) -> Result<Transform> {
        if let Some(t) = out.get(id) { return Ok(*t); }
        if stack.iter().any(|s| s == id) {
            return Err(SpatialError::Validation(format!("frame hierarchy cycle at {id}")));
        }
        stack.push(id.to_string());
        let lt = local.get(id).copied().ok_or_else(|| SpatialError::Validation(format!("unknown frame {id}")))?;
        lt.validate(id)?;
        let world = match parents.get(id).and_then(|p| p.clone()) {
            None => lt,
            Some(parent) => {
                let pt = resolve(&parent, parents, local, out, stack)?;
                pt.compose(&lt)
            }
        };
        stack.pop();
        out.insert(id.to_string(), world);
        Ok(world)
    }
    let mut out = HashMap::new();
    let mut stack = Vec::new();
    let ids: Vec<String> = local.keys().cloned().collect();
    for id in ids { resolve(&id, parents, local, &mut out, &mut stack)?; }
    Ok(out)
}

/// Axis-aligned slab test for sphere-sphere and point-in-box helpers.
pub fn spheres_intersect(a_center: Vec3, a_radius: f64, b_center: Vec3, b_radius: f64) -> bool {
    a_center.distance(b_center) <= a_radius + b_radius
}
pub fn point_in_aabb(p: Vec3, center: Vec3, half_extents: Vec3) -> bool {
    (p.x - center.x).abs() <= half_extents.x
        && (p.y - center.y).abs() <= half_extents.y
        && (p.z - center.z).abs() <= half_extents.z
}

/// Inertia tensor validation: symmetric positive-definite with principal moments
/// satisfying the triangle inequality (physically realizable body).
pub fn validate_inertia(tensor: &[[f64; 3]; 3], tol: f64) -> Result<()> {
    for row in tensor {
        if row.iter().any(|v| !v.is_finite()) { return Err(SpatialError::NonFinite("inertia tensor".into())); }
    }
    for i in 0..3 {
        for j in 0..3 {
            if (tensor[i][j] - tensor[j][i]).abs() > tol {
                return Err(SpatialError::Validation(format!("inertia tensor is not symmetric at ({i},{j})")));
            }
        }
    }
    // Principal moments via Jacobi eigen-decomposition for a symmetric 3x3 matrix.
    let mut a = *tensor;
    for _ in 0..64 {
        let mut p = 0; let mut q = 1; let mut max = a[0][1].abs();
        for (i, j) in [(0usize, 2usize), (1, 2)] {
            if a[i][j].abs() > max { max = a[i][j].abs(); p = i; q = j; }
        }
        if max < 1e-14 { break; }
        let theta = 0.5 * (2.0 * a[p][q]).atan2(a[q][q] - a[p][p]);
        let (c, s) = (theta.cos(), theta.sin());
        let app = c * c * a[p][p] - 2.0 * s * c * a[p][q] + s * s * a[q][q];
        let aqq = s * s * a[p][p] + 2.0 * s * c * a[p][q] + c * c * a[q][q];
        for k in 0..3 {
            if k != p && k != q {
                let akp = c * a[k][p] - s * a[k][q];
                let akq = s * a[k][p] + c * a[k][q];
                a[k][p] = akp; a[p][k] = akp;
                a[k][q] = akq; a[q][k] = akq;
            }
        }
        a[p][p] = app; a[q][q] = aqq; a[p][q] = 0.0; a[q][p] = 0.0;
    }
    let mut eig = [a[0][0], a[1][1], a[2][2]];
    eig.sort_by(|x, y| x.partial_cmp(y).unwrap());
    if eig[0] <= 0.0 {
        return Err(SpatialError::Validation(format!("inertia tensor not positive definite: eigenvalues {eig:?}")));
    }
    if eig[0] + eig[1] + tol < eig[2] {
        return Err(SpatialError::Validation(format!("inertia principal moments violate triangle inequality: {eig:?}")));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn quaternion_rotation_is_right_handed() {
        let q = Quat::from_axis_angle(Vec3::new(0.0, 0.0, 1.0), std::f64::consts::FRAC_PI_2).unwrap();
        let v = q.rotate(Vec3::new(1.0, 0.0, 0.0));
        assert!((v.x - 0.0).abs() < 1e-12 && (v.y - 1.0).abs() < 1e-12);
    }

    #[test]
    fn transform_hierarchy_composes() {
        let parent = Transform::new([1.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0]);
        let child = Transform::new([0.0, 2.0, 0.0], [1.0, 0.0, 0.0, 0.0]);
        let world = parent.compose(&child);
        assert_eq!(world.translation, [1.0, 2.0, 0.0]);
    }

    #[test]
    fn inertia_triangle_inequality_enforced() {
        assert!(validate_inertia(&[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 5.0]], 1e-9).is_err());
        assert!(validate_inertia(&[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], 1e-9).is_ok());
    }
}
