use crate::error::{Result, SpatialError};
use crate::geom::{Quat, Shape, Vec3};
use crate::model::{Entity, Relationship, World};
use std::collections::HashMap;

#[derive(Debug, Clone)]
pub struct RelationResult {
    pub holds: bool,
    /// Signed margin where >= 0 means the relation holds and the magnitude is a
    /// clearance-like measure in SI (or a cosine margin for `facing`).
    pub margin: f64,
    pub detail: String,
}

fn up_vector(world: &World) -> Vec3 {
    match world.units.up_axis.as_str() {
        "Y" => Vec3::new(0.0, 1.0, 0.0),
        _ => Vec3::new(0.0, 0.0, 1.0),
    }
}

fn center_of(e: &Entity, positions: &HashMap<String, Vec3>) -> Vec3 {
    if let Some(p) = positions.get(&e.id) { return *p; }
    if let Some(p) = e.position.as_ref().and_then(|q| q.value) { return Vec3::from_array(p); }
    e.transform.translation_vec()
}

fn rotation_of(e: &Entity) -> Quat {
    e.orientation.as_ref().and_then(|q| q.value)
        .map(|q| Quat::new(q[0], q[1], q[2], q[3]))
        .unwrap_or_else(|| e.transform.quat())
}

fn support_half_extent(e: &Entity, axis: Vec3) -> f64 {
    let Some(shape) = &e.geometry else { return 0.0; };
    let local_axis = rotation_of(e).conjugate().rotate(axis);
    match shape {
        Shape::Point => 0.0,
        Shape::Line { length } => length * 0.5 * local_axis.norm(),
        Shape::Plane { .. } => 0.0,
        Shape::Sphere { radius } => *radius,
        Shape::Box { half_extents } => {
            half_extents[0] * local_axis.x.abs() + half_extents[1] * local_axis.y.abs() + half_extents[2] * local_axis.z.abs()
        }
        Shape::Capsule { radius, half_height } => radius + half_height * local_axis.z.abs(),
        Shape::Cylinder { radius, half_height } => {
            let r = (local_axis.x * local_axis.x + local_axis.y * local_axis.y).sqrt();
            radius * r + half_height * local_axis.z.abs()
        }
        Shape::Convex { points } => points.iter().map(|p| Vec3::from_array(*p).dot(local_axis).abs()).fold(0.0, f64::max),
        Shape::Mesh { points, .. } => points.iter().map(|p| Vec3::from_array(*p).dot(local_axis).abs()).fold(0.0, f64::max),
        Shape::Compound { children } => children.iter().map(|c| {
            c.transform.translation_vec().dot(local_axis).abs() + c.shape.bounding_radius()
        }).fold(0.0, f64::max),
    }
}

fn radius_of(e: &Entity) -> f64 {
    e.geometry.as_ref().map(|s| s.bounding_radius()).unwrap_or(0.0)
}

/// Evaluate an explicit relationship between entities at the supplied world positions.
/// Convention: for binary relations entities[0] is the subject and entities[1] the reference;
/// `between` uses entities [endpoint_a, subject, endpoint_b].
pub fn evaluate_relationship(world: &World, rel: &Relationship, positions: &HashMap<String, Vec3>) -> Result<RelationResult> {
    let es: Vec<&Entity> = rel.entities.iter().map(|id| world.entity(id).ok_or_else(|| SpatialError::Validation(format!("relationship {}: unknown entity {}", rel.id, id)))).collect::<Result<_>>()?;
    let up = up_vector(world).normalized().unwrap_or(Vec3::new(0.0, 0.0, 1.0));
    let clearance = rel.clearance.as_ref().and_then(|q| q.value).unwrap_or(0.0);
    let threshold = rel.threshold.as_ref().and_then(|q| q.value);
    let tol = rel.tolerance.unwrap_or(1e-3);
    match rel.relation.as_str() {
        "above" | "below" | "on_top_of" => {
            if es.len() != 2 { return Err(SpatialError::Validation("above/below/on_top_of need 2 entities".into())); }
            let (a, b) = (es[0], es[1]);
            let ca = center_of(a, positions);
            let cb = center_of(b, positions);
            let va = ca.dot(up);
            let vb = cb.dot(up);
            match rel.relation.as_str() {
                "above" => {
                    let gap = (va - support_half_extent(a, up)) - (vb + support_half_extent(b, up));
                    Ok(RelationResult { holds: gap >= clearance - tol, margin: gap - clearance, detail: format!("surface vertical gap {gap:.6} m, required clearance {clearance:.6} m") })
                }
                "below" => {
                    let gap = (vb - support_half_extent(b, up)) - (va + support_half_extent(a, up));
                    Ok(RelationResult { holds: gap >= clearance - tol, margin: gap - clearance, detail: format!("surface vertical gap below {gap:.6} m") })
                }
                _ => {
                    // on_top_of: vertical bearing and small surface gap.
                    let a_bottom = va - support_half_extent(a, up);
                    let b_top = vb + support_half_extent(b, up);
                    let gap = a_bottom - b_top;
                    let horizontal_a = ca.sub(up.scale(ca.dot(up)));
                    let horizontal_b = cb.sub(up.scale(cb.dot(up)));
                    let ha = support_half_extent(a, Vec3::new(1.0, 0.0, 0.0)).max(support_half_extent(a, Vec3::new(0.0, 1.0, 0.0)));
                    let hb = support_half_extent(b, Vec3::new(1.0, 0.0, 0.0)).max(support_half_extent(b, Vec3::new(0.0, 1.0, 0.0)));
                    let hdist = horizontal_a.distance(horizontal_b);
                    let h_ok = hdist <= ha + hb + tol;
                    let v_ok = gap <= clearance.max(tol) && gap >= -(tol + 0.05);
                    let margin = (ha + hb - hdist).min(clearance.max(tol) - gap.abs());
                    Ok(RelationResult { holds: h_ok && v_ok, margin, detail: format!("surface gap {gap:.6} m, horizontal overlap margin {:.6} m", ha + hb - hdist) })
                }
            }
        }
        "inside" | "outside" => {
            if es.len() != 2 { return Err(SpatialError::Validation("inside/outside need 2 entities".into())); }
            let (subject, container) = (es[0], es[1]);
            let cs = center_of(subject, positions);
            let cc = center_of(container, positions);
            let rs = radius_of(subject);
            let inside_margin = match container.geometry.as_ref() {
                Some(Shape::Sphere { radius }) => radius - (cs.distance(cc) + rs),
                Some(Shape::Box { half_extents }) => {
                    let local = rotation_of(container).conjugate().rotate(cs.sub(cc));
                    let m = (half_extents[0] - local.x.abs() - rs)
                        .min(half_extents[1] - local.y.abs() - rs)
                        .min(half_extents[2] - local.z.abs() - rs);
                    m
                }
                Some(Shape::Cylinder { radius, half_height }) => {
                    let local = rotation_of(container).conjugate().rotate(cs.sub(cc));
                    let radial = (local.x * local.x + local.y * local.y).sqrt();
                    (radius - radial - rs).min(half_height - local.z.abs() - rs)
                }
                Some(Shape::Compound { children }) => {
                    // Inside compound if inside any child (conservative bounding-sphere children).
                    let mut best = f64::NEG_INFINITY;
                    for c in children {
                        let child_center = cc.add(rotation_of(container).rotate(c.transform.translation_vec()));
                        let r = c.shape.bounding_radius();
                        best = best.max(r - (cs.distance(child_center) + rs));
                    }
                    best
                }
                _ => return Err(SpatialError::Unsupported(format!("inside/outside requires container geometry (entity {})", container.id))),
            };
            let inside = inside_margin >= -tol;
            let holds = if rel.relation == "inside" { inside } else { !inside };
            let margin = if rel.relation == "inside" { inside_margin } else { -inside_margin };
            Ok(RelationResult { holds, margin, detail: format!("containment margin {inside_margin:.6} m") })
        }
        "near" | "far" => {
            if es.len() != 2 { return Err(SpatialError::Validation("near/far need 2 entities".into())); }
            let th = threshold.ok_or_else(|| SpatialError::Validation(format!("relationship {}: near/far needs threshold", rel.id)))?;
            let d = center_of(es[0], positions).distance(center_of(es[1], positions));
            let holds = if rel.relation == "near" { d <= th + tol } else { d >= th - tol };
            let margin = if rel.relation == "near" { th - d } else { d - th };
            Ok(RelationResult { holds, margin, detail: format!("center distance {d:.6} m, threshold {th:.6} m") })
        }
        "attached_to" => {
            if es.len() != 2 { return Err(SpatialError::Validation("attached_to needs 2 entities".into())); }
            let d = center_of(es[0], positions).distance(center_of(es[1], positions));
            let surface_gap = d - radius_of(es[0]) - radius_of(es[1]);
            let allowed = clearance.max(tol);
            Ok(RelationResult { holds: surface_gap <= allowed, margin: allowed - surface_gap, detail: format!("surface gap {surface_gap:.6} m, allowed {allowed:.6} m") })
        }
        "intersecting" => {
            if es.len() != 2 { return Err(SpatialError::Validation("intersecting needs 2 entities".into())); }
            let d = center_of(es[0], positions).distance(center_of(es[1], positions));
            let overlap = radius_of(es[0]) + radius_of(es[1]) - d;
            Ok(RelationResult { holds: overlap >= -tol, margin: overlap, detail: format!("bounding overlap {overlap:.6} m") })
        }
        "between" => {
            if es.len() != 3 { return Err(SpatialError::Validation("between needs 3 entities".into())); }
            let a = center_of(es[0], positions);
            let b = center_of(es[1], positions);
            let c = center_of(es[2], positions);
            let ac = a.distance(c);
            let ab = a.distance(b);
            let bc = b.distance(c);
            let excess = ab + bc - ac;
            let tol_eff = tol.max(1e-4 * ac.max(1.0));
            Ok(RelationResult { holds: excess <= tol_eff, margin: tol_eff - excess, detail: format!("path excess {excess:.6} m (|ab|+|bc|-|ac|)") })
        }
        "facing" => {
            if es.len() != 2 { return Err(SpatialError::Validation("facing needs 2 entities".into())); }
            let ca = center_of(es[0], positions);
            let cb = center_of(es[1], positions);
            let to_b = cb.sub(ca);
            let n = to_b.norm();
            let forward = if let Some(d) = rel.direction {
                Vec3::from_array(d).normalized().ok_or_else(|| SpatialError::Validation("facing direction is zero".into()))?
            } else {
                rotation_of(es[0]).rotate(Vec3::new(1.0, 0.0, 0.0)).normalized().unwrap_or(Vec3::new(1.0, 0.0, 0.0))
            };
            let dot = if n > 1e-12 { forward.dot(to_b.scale(1.0 / n)) } else { 1.0 };
            let min_cos = threshold.unwrap_or(0.5);
            Ok(RelationResult { holds: dot >= min_cos - tol, margin: dot - min_cos, detail: format!("facing cosine {dot:.6}, required {min_cos:.6}") })
        }
        other => Err(SpatialError::Unsupported(format!("unknown relationship `{other}`"))),
    }
}
