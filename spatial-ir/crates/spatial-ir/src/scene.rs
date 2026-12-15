//! Scene construction: structured JSON, a minimal dependency-free OpenUSD USDA
//! importer, and a restricted Scenic-like declarative scene importer.
//!
//! Neither importer treats a sampled scene as a verified reconstruction.

use crate::error::{Result, SpatialError};
use crate::geom::{Quat, Shape, Transform, Vec3};
use crate::model::*;
use crate::units::Unit;
use crate::validate::missing_information;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct SceneImportReport {
    pub source: String,
    pub ir_version: String,
    pub entities_imported: usize,
    pub supported_schemas: Vec<String>,
    pub unsupported_schemas: Vec<String>,
    pub exact_quantities: Vec<String>,
    pub allowed_regions: Vec<String>,
    pub sampled_quantities: Vec<String>,
    pub unknown_quantities: Vec<String>,
    pub notes: Vec<String>,
    pub missing_information: Vec<String>,
}

impl SceneImportReport {
    pub fn with_world(mut self, world: &World) -> SceneImportReport {
        self.ir_version = world.ir_version.clone();
        self.entities_imported = world.entities.len();
        self.missing_information = missing_information(world);
        self
    }
}

/// Structured JSON/typed scene description: validated Spatial IR JSON.
pub fn load_world_json(text: &str) -> Result<(World, SceneImportReport)> {
    let world = World::from_json(text)?;
    let mut report = SceneImportReport { source: "structured-json".into(), ..Default::default() };
    for e in &world.entities {
        if let Some(pos) = &e.position {
            if pos.value.is_some() { report.exact_quantities.push(format!("{}.position={:?}", e.id, pos.value)); }
        }
        if let Some(m) = &e.mass {
            if m.value.is_some() { report.exact_quantities.push(format!("{}.mass={:?} {}", e.id, m.value, m.unit)); }
            else { report.unknown_quantities.push(format!("{}.mass", e.id)); }
        }
    }
    for m in &world.mechanisms {
        for l in &m.limitations { report.notes.push(format!("{}: {}", m.id, l)); }
    }
    report = report.with_world(&world);
    Ok((world, report))
}

// ---------------------------------------------------------------------------
// Minimal OpenUSD (USDA ASCII) importer
// ---------------------------------------------------------------------------

#[derive(Debug, Clone)]
struct UsdPrim {
    type_name: String,
    name: String,
    path: String,
    parent: Option<String>,
    api_schemas: Vec<String>,
    attrs: HashMap<String, String>,
    children: Vec<UsdPrim>,
}

fn split_top_level(s: &str, sep: char) -> Vec<String> {
    let mut out = Vec::new();
    let mut depth = 0i32;
    let mut cur = String::new();
    for c in s.chars() {
        match c {
            '(' | '[' | '{' => { depth += 1; cur.push(c); }
            ')' | ']' | '}' => { depth -= 1; cur.push(c); }
            _ if c == sep && depth == 0 => { out.push(cur.trim().to_string()); cur.clear(); }
            _ => cur.push(c),
        }
    }
    if !cur.trim().is_empty() { out.push(cur.trim().to_string()); }
    out
}

fn parse_number_list(s: &str) -> Vec<f64> {
    s.trim().trim_start_matches('(').trim_end_matches(')').trim_start_matches('[').trim_end_matches(']')
        .split(',').filter_map(|t| t.trim().parse::<f64>().ok()).collect()
}

fn extract_numbers(s: &str) -> Vec<f64> {
    let mut out = Vec::new();
    let chars: Vec<char> = s.chars().collect();
    let mut i = 0;
    while i < chars.len() {
        if chars[i].is_ascii_digit() || (chars[i] == '-' && i + 1 < chars.len() && (chars[i + 1].is_ascii_digit() || chars[i + 1] == '.')) {
            let start = i;
            i += 1;
            while i < chars.len() && (chars[i].is_ascii_digit() || chars[i] == '.' || chars[i] == 'e' || chars[i] == 'E') { i += 1; }
            let tok: String = chars[start..i].iter().collect();
            if let Ok(v) = tok.parse::<f64>() { out.push(v); }
        } else { i += 1; }
    }
    out
}

fn parse_string_list(s: &str) -> Vec<String> {
    s.trim().trim_start_matches('[').trim_end_matches(']')
        .split(',').map(|t| t.trim().trim_matches('"').to_string()).filter(|t| !t.is_empty()).collect()
}

fn parse_usda(text: &str) -> Result<(Option<String>, f64, f64, String, Vec<UsdPrim>, Vec<String>)> {
    let mut default_prim: Option<String> = None;
    let mut meters_per_unit = 1.0f64;
    let mut kilograms_per_unit = 1.0f64;
    let mut up_axis = "Z".to_string();
    let mut roots: Vec<UsdPrim> = Vec::new();
    let mut stack: Vec<UsdPrim> = Vec::new();
    let mut unsupported: Vec<String> = Vec::new();
    let _header_seen = text.lines().any(|l| l.trim_start().starts_with("#usda"));
    // Merge multiline prim declarations (metadata blocks before "{") into single logical lines.
    let mut logical: Vec<String> = Vec::new();
    let raw_lines: Vec<&str> = text.lines().collect();
    let mut ri = 0usize;
    while ri < raw_lines.len() {
        let stripped = raw_lines[ri].split('#').next().unwrap_or("").trim();
        if stripped == "(" || (stripped.starts_with('(') && !stripped.contains(')')) {
            let mut acc = stripped.to_string();
            while !acc.contains(')') && ri + 1 < raw_lines.len() {
                ri += 1;
                let nxt = raw_lines[ri].split('#').next().unwrap_or("").trim();
                acc.push(' ');
                acc.push_str(nxt);
            }
            logical.push(acc);
        } else if stripped.starts_with("def ") || stripped.starts_with("over ") {
            let mut acc = stripped.to_string();
            while !acc.contains('{') && ri + 1 < raw_lines.len() {
                ri += 1;
                let nxt = raw_lines[ri].split('#').next().unwrap_or("").trim();
                acc.push(' ');
                acc.push_str(nxt);
            }
            logical.push(acc);
        } else if stripped == ")" || stripped == "{" {
            // part of a merged declaration or empty block opener; ignore standalone
        } else {
            logical.push(stripped.to_string());
        }
        ri += 1;
    }
    let lines: Vec<&str> = logical.iter().map(|s| s.as_str()).collect();
    let mut i = 0usize;
    while i < lines.len() {
        let raw = lines[i];
        let line = raw.split('#').next().unwrap_or("").trim();
        i += 1;
        if line.is_empty() { continue; }
        if line.starts_with('(') {
            // Stage metadata block (pre-merged to a single logical line).
            let mut block = line.to_string();
            while !block.contains(')') && i < lines.len() {
                block.push(' '); block.push_str(lines[i].split('#').next().unwrap_or("").trim()); i += 1;
            }
            let inner = block.trim().trim_start_matches('(').trim_end_matches(')');
            let keys = ["defaultPrim", "metersPerUnit", "kilogramsPerUnit", "upAxis"];
            for (ki, key) in keys.iter().enumerate() {
                if let Some(pos) = inner.find(key) {
                    let after = &inner[pos + key.len()..];
                    if let Some(eq) = after.find('=') {
                        let val_part = after[eq + 1..].trim_start();
                        // value ends at the next metadata key or end of block
                        let mut end = val_part.len();
                        for next_key in &keys {
                            if let Some(np) = val_part.find(next_key) { end = end.min(np); }
                        }
                        let val = val_part[..end].trim().trim_end_matches(',').trim().trim_matches('"');
                        match *key {
                            "defaultPrim" => default_prim = Some(val.to_string()),
                            "metersPerUnit" => { meters_per_unit = val.parse().map_err(|_| SpatialError::Parse(format!("bad metersPerUnit {val}")))?; }
                            "kilogramsPerUnit" => { kilograms_per_unit = val.parse().map_err(|_| SpatialError::Parse(format!("bad kilogramsPerUnit {val}")))?; }
                            "upAxis" => up_axis = val.to_string(),
                            _ => {}
                        }
                    }
                }
            }
            continue;
        }
        if line == "}" {
            if let Some(prim) = stack.pop() {
                if let Some(parent) = stack.last_mut() { parent.children.push(prim); } else { roots.push(prim); }
            }
            continue;
        }
        if line.starts_with("def ") || line.starts_with("over ") {
            let rest = line.split_once(' ').map(|(_, r)| r.trim()).unwrap_or("");
            let (type_name, after_type) = rest.split_once(' ').map(|(a, b)| (a.trim().to_string(), b.trim())).unwrap_or((rest.trim().to_string(), ""));
            let name = {
                let at = after_type.trim();
                if let Some(start) = at.find('"') {
                    let rest = &at[start + 1..];
                    rest.find('"').map(|end| rest[..end].to_string()).unwrap_or_else(|| rest.split_whitespace().next().unwrap_or("").to_string())
                } else {
                    at.split_whitespace().next().unwrap_or("").to_string()
                }
            };
            let meta = if let Some(pos) = line.find('(') { line[pos..].trim() } else { "" };
            let mut api_schemas = Vec::new();
            if let Some(pos) = meta.find("apiSchemas") {
                let tail = &meta[pos..];
                if let Some(eq) = tail.find('=') {
                    let list_start = tail[eq..].find('[');
                    if let Some(ls) = list_start {
                        let list_end = tail[eq + ls..].find(']').map(|e| eq + ls + e + 1).unwrap_or(tail.len());
                        api_schemas = parse_string_list(&tail[eq + ls..list_end]);
                    }
                }
            }
            let parent_path = stack.last().map(|p| p.path.clone());
            let path = match &parent_path { Some(p) => format!("{p}/{name}"), None => format!("/{name}") };
            let prim = UsdPrim { type_name, name, path, parent: parent_path, api_schemas, attrs: HashMap::new(), children: Vec::new() };
            if line.ends_with('{') {
                stack.push(prim);
            } else {
                if let Some(parent) = stack.last_mut() { parent.children.push(prim); } else { roots.push(prim); }
            }
            continue;
        }
        if let Some(prim) = stack.last_mut() {
            if let Some((lhs, rhs)) = line.split_once('=') {
                let lhs = lhs.trim();
                let name = lhs.split_whitespace().last().unwrap_or(lhs).to_string();
                let rhs = rhs.trim().trim_end_matches(';').trim();
                // Flatten simple array attributes that span lines.
                let mut value = rhs.to_string();
                if value.starts_with('[') && !value.ends_with(']') {
                    while i < lines.len() && !value.ends_with(']') {
                        value.push(' '); value.push_str(lines[i].split('#').next().unwrap_or("").trim()); i += 1;
                    }
                }
                if name == "xformOpOrder" || name.contains("unnamed") { /* ordering handled by apply order below */ }
                prim.attrs.insert(name, value);
            }
        }
    }
    while let Some(prim) = stack.pop() {
        if let Some(parent) = stack.last_mut() { parent.children.push(prim); } else { roots.push(prim); }
    }
    let supported_types = ["Xform", "Cube", "Sphere", "Cylinder", "Capsule", "Mesh", "Material", "Scope"];
    fn scan_unsupported(prims: &[UsdPrim], supported: &[&str], out: &mut Vec<String>) {
        for p in prims {
            if !supported.contains(&p.type_name.as_str()) { out.push(format!("prim type {}", p.type_name)); }
            for api in &p.api_schemas {
                if !matches!(api.as_str(), "PhysicsRigidBodyAPI" | "PhysicsCollisionAPI" | "PhysicsMassAPI" | "PhysicsMaterialAPI" | "MaterialBindingAPI") {
                    out.push(format!("apiSchema {api}"));
                }
            }
            scan_unsupported(&p.children, supported, out);
        }
    }
    scan_unsupported(&roots, &supported_types, &mut unsupported);
    unsupported.sort(); unsupported.dedup();
    Ok((default_prim, meters_per_unit, kilograms_per_unit, up_axis, roots, unsupported))
}

fn usd_shape(p: &UsdPrim, length_scale: f64, notes: &mut Vec<String>) -> Option<Shape> {
    let get_f = |key: &str| -> Option<f64> { p.attrs.get(key).and_then(|v| v.trim().parse::<f64>().ok()) };
    match p.type_name.as_str() {
        "Cube" => {
            let size = get_f("size").unwrap_or(2.0) * length_scale;
            Some(Shape::Box { half_extents: [size * 0.5; 3] })
        }
        "Sphere" => {
            let radius = get_f("radius").unwrap_or(1.0) * length_scale;
            Some(Shape::Sphere { radius })
        }
        "Cylinder" => {
            let radius = get_f("radius").unwrap_or(1.0) * length_scale;
            let height = get_f("height").unwrap_or(2.0) * length_scale;
            Some(Shape::Cylinder { radius, half_height: height * 0.5 })
        }
        "Capsule" => {
            let radius = get_f("radius").unwrap_or(0.5) * length_scale;
            let height = get_f("height").unwrap_or(1.0) * length_scale;
            Some(Shape::Capsule { radius, half_height: (height * 0.5).max(0.0) })
        }
        "Mesh" => {
            let pts = p.attrs.get("points").map(|s| parse_number_list(s)).unwrap_or_default();
            if pts.len() % 3 != 0 || pts.is_empty() {
                notes.push(format!("{}: mesh points unsupported or empty; skipped", p.path));
                return None;
            }
            let mut points = Vec::new();
            for c in pts.chunks(3) { points.push([c[0] * length_scale, c[1] * length_scale, c[2] * length_scale]); }
            let mut triangles = Vec::new();
            if let Some(idx_str) = p.attrs.get("faceVertexIndices") {
                let idx: Vec<u32> = parse_number_list(idx_str).into_iter().map(|v| v as u32).collect();
                let counts: Vec<u32> = p.attrs.get("faceVertexCounts").map(|s| parse_number_list(s).into_iter().map(|v| v as u32).collect()).unwrap_or_else(|| vec![3; idx.len() / 3]);
                let mut cursor = 0usize;
                for c in counts {
                    if c == 3 && cursor + 3 <= idx.len() { triangles.push([idx[cursor], idx[cursor + 1], idx[cursor + 2]]); cursor += 3; }
                    else { notes.push(format!("{}: non-triangle mesh face skipped", p.path)); cursor += c as usize; }
                }
            } else {
                for i in 1..points.len().saturating_sub(1) { triangles.push([0, i as u32 + 1, i as u32 + 2]); }
                notes.push(format!("{}: mesh had no faceVertexIndices; used point-fan triangulation", p.path));
            }
            Some(Shape::Mesh { points, triangles })
        }
        _ => None,
    }
}

fn usd_local_transform(p: &UsdPrim, length_scale: f64, angle_scale: f64, notes: &mut Vec<String>) -> Result<Transform> {
    let mut t = Transform::identity();
    let mut has_op = false;
    if let Some(v) = p.attrs.get("xformOp:translate") {
        let a = parse_number_list(v);
        if a.len() == 3 { t.translation = [a[0] * length_scale, a[1] * length_scale, a[2] * length_scale]; has_op = true; }
    }
    if let Some(v) = p.attrs.get("xformOp:orient") {
        let a = parse_number_list(v);
        if a.len() == 4 {
            // USD quatd is real-first (w, x, y, z) in ASCII files: (real, i, j, k).
            let q = Quat::new(a[0], a[1], a[2], a[3]);
            t.rotation = [q.w, q.x, q.y, q.z];
            has_op = true;
        }
    }
    if let Some(v) = p.attrs.get("xformOp:rotateZ") {
        let a = parse_number_list(v);
        if let Some(deg) = a.first() {
            let q = Quat::from_axis_angle(Vec3::new(0.0, 0.0, 1.0), deg * angle_scale)?;
            t.rotation = [q.w, q.x, q.y, q.z];
            has_op = true;
        }
    }
    if let Some(v) = p.attrs.get("xformOp:scale") {
        let a = parse_number_list(v);
        if a.len() == 3 { t.scale = [a[0], a[1], a[2]]; has_op = true; }
    }
    if p.attrs.get("xformOp:transform").is_some() {
        notes.push(format!("{}: xformOp:transform matrix op unsupported; ignored", p.path));
    }
    let _ = has_op;
    Ok(t)
}

/// Import a practical subset of USDA into Spatial IR without any graphics runtime.
pub fn import_usda(text: &str) -> Result<(World, SceneImportReport)> {
    let (default_prim, meters_per_unit, kilograms_per_unit, up_axis, roots, unsupported) = parse_usda(text)?;
    if !(meters_per_unit > 0.0) || !meters_per_unit.is_finite() { return Err(SpatialError::Validation("metersPerUnit must be > 0".into())); }
    if !(kilograms_per_unit > 0.0) || !kilograms_per_unit.is_finite() { return Err(SpatialError::Validation("kilogramsPerUnit must be > 0".into())); }
    let mut world = World {
        ir_version: SPATIAL_IR_VERSION.into(),
        name: "usd-import".into(),
        description: Some("Imported from OpenUSD USDA subset".into()),
        ..default_world()
    };
    world.units.up_axis = up_axis.clone();
    if !matches!(up_axis.as_str(), "Y" | "Z") {
        return Err(SpatialError::Unsupported(format!("USD upAxis `{up_axis}` is unsupported")));
    }
    world.provenance = Provenance {
        source: Some("OpenUSD USDA importer".into()),
        kind: ProvenanceKind::Imported,
        imported_from: Some("application/usda".into()),
        upstream_commit: Some("ab07024aeea89536be6a150ec7464fa73aaf27a2".into()),
        assumptions: vec!["metersPerUnit scaled to SI meters".into(), "kilogramsPerUnit scaled to SI kilograms".into()],
        notes: Some(format!("metersPerUnit={meters_per_unit}, kilogramsPerUnit={kilograms_per_unit}, upAxis={up_axis}")),
    };
    let mut report = SceneImportReport { source: "openusd-usda-subset".into(), unsupported_schemas: unsupported, ..Default::default() };
    report.supported_schemas = vec!["Xform".into(), "Cube".into(), "Sphere".into(), "Cylinder".into(), "Capsule".into(), "Mesh(triangles)".into(), "UsdPhysicsRigidBodyAPI".into(), "UsdPhysicsCollisionAPI".into(), "UsdPhysicsMassAPI".into(), "physics:material(stage attrs)".into()];
    report.notes.push("scale: length *= metersPerUnit; mass *= kilogramsPerUnit; upAxis preserved, not silently converted".into());

    // Material definitions indexed by prim path (stage-level friction/restitution attrs).
    #[derive(Default, Clone)]
    struct MatDef { friction: Option<Quantity>, restitution: Option<Quantity> }
    let mut materials: HashMap<String, MatDef> = HashMap::new();
    fn collect_materials(prims: &[UsdPrim], out: &mut HashMap<String, MatDef>) {
        for p in prims {
            if p.type_name == "Material" {
                let mut m = MatDef::default();
                if let Some(v) = p.attrs.get("physics:staticFriction").or_else(|| p.attrs.get("physics:dynamicFriction")) {
                    if let Ok(x) = v.trim().parse::<f64>() { m.friction = Some(Quantity::known(x, "1", ProvenanceKind::Imported)); }
                }
                if let Some(v) = p.attrs.get("physics:restitution") {
                    if let Ok(x) = v.trim().parse::<f64>() { m.restitution = Some(Quantity::known(x, "1", ProvenanceKind::Imported)); }
                }
                out.insert(p.path.clone(), m);
            }
            collect_materials(&p.children, out);
        }
    }
    collect_materials(&roots, &mut materials);

    let mut frames = Vec::new();
    let mut entities = Vec::new();

    fn visit(
        p: &UsdPrim,
        parent_frame: Option<String>,
        parent_world: &Transform,
        parent_path: &str,
        mpu: f64,
        kpu: f64,
        meters_per_unit: f64,
        materials: &HashMap<String, MatDef>,
        frames: &mut Vec<Frame>,
        entities: &mut Vec<Entity>,
        report: &mut SceneImportReport,
        world_name: &str,
    ) -> Result<()> {
        let full_path = if parent_path.is_empty() { p.path.clone() } else { format!("{parent_path}{}", p.path) };
        let _ = full_path;
        let local = usd_local_transform(p, meters_per_unit, std::f64::consts::PI / 180.0, &mut report.notes)?;
        let world_xform = parent_world.compose(&local);
        let prim_key = p.path.trim_start_matches('/').replace('/', "_");
        let this_scope = if p.type_name == "Xform" || p.type_name == "Scope" {
            let frame_id = format!("frame:{prim_key}");
            frames.push(Frame { id: frame_id.clone(), parent: parent_frame.clone(), transform: local, description: Some(format!("USD {} {}", p.type_name, p.path)) });
            Some(frame_id)
        } else { None };

        let is_material = p.type_name == "Material";
        let shape = if is_material { None } else { usd_shape(p, meters_per_unit, &mut report.notes) };
        let is_geometry = shape.is_some();
        if is_geometry {
            let body_api = p.api_schemas.iter().any(|s| s == "PhysicsRigidBodyAPI") || p.attrs.get("physics:rigidBodyEnabled").map(|v| v.trim() == "1" || v.trim() == "true").unwrap_or(false);
            let kinematic = p.attrs.get("physics:kinematicEnabled").map(|v| v.trim() == "1" || v.trim() == "true").unwrap_or(false);
            let collision_api = p.api_schemas.iter().any(|s| s == "PhysicsCollisionAPI") || p.attrs.get("physics:collisionEnabled").map(|v| v.trim() == "1" || v.trim() == "true").unwrap_or(false);
            let kind = if body_api && kinematic { EntityKind::Kinematic } else if body_api { EntityKind::RigidBody } else { EntityKind::Static };
            let mut mass = None;
            if let Some(v) = p.attrs.get("physics:mass") {
                if let Ok(x) = v.trim().parse::<f64>() {
                    mass = Some(Quantity::known(x * kpu, "kg", ProvenanceKind::Imported));
                }
            }
            let mut collision = CollisionSpec { enabled: collision_api, friction: None, restitution: None, sensor: false };
            // Material binding relationship (e.g. rel material:binding = </World/PhysicsMaterial>).
            if let Some(binding) = p.attrs.get("material:binding") {
                let mat_path = binding.trim().trim_start_matches('<').trim_end_matches('>').trim();
                if let Some(mat) = materials.get(mat_path) {
                    collision.friction = mat.friction.clone();
                    collision.restitution = mat.restitution.clone();
                } else {
                    report.notes.push(format!("{}: material binding `{mat_path}` not found", p.path));
                }
            }
            if let Some(v) = p.attrs.get("physics:staticFriction").or_else(|| p.attrs.get("physics:dynamicFriction")) {
                if let Ok(x) = v.trim().parse::<f64>() { collision.friction = Some(Quantity::known(x, "1", ProvenanceKind::Imported)); }
            }
            if let Some(v) = p.attrs.get("physics:restitution") {
                if let Ok(x) = v.trim().parse::<f64>() { collision.restitution = Some(Quantity::known(x, "1", ProvenanceKind::Imported)); }
            }
            let id = prim_key.clone();
            let t = if let Some(scope) = &this_scope {
                // Geometry prims under an Xform frame store transform relative to the frame.
                // If the prim itself is at the scope path no additional frame was created.
                let _ = scope;
                local
            } else { local };
            // When parent is a frame, entity transform is local to that frame; when parent_frame is None, use world transform.
            let entity_transform = if parent_frame.is_some() { t } else { world_xform };
            let center_of_mass = p.attrs.get("physics:centerOfMass").map(|v| {
                let a = parse_number_list(v);
                [a.first().copied().unwrap_or(0.0) * meters_per_unit, a.get(1).copied().unwrap_or(0.0) * meters_per_unit, a.get(2).copied().unwrap_or(0.0) * meters_per_unit]
            });
            let mut entity = Entity {
                id, entity_type: Some(p.type_name.clone()), kind, parent: parent_frame.clone(), transform: entity_transform,
                geometry: shape, mass, center_of_mass,
                inertia: None, material: None, collision: Some(collision),
                position: None, orientation: None, linear_velocity: None, angular_velocity: None,
                external_force: None, connections: vec![], internal_state: Default::default(), evidence: vec![EvidenceRef { id: format!("usd:{}", p.path), kind: "import".into(), description: Some(format!("OpenUSD prim {}", p.path)), uri: Some("usda".into()) }],
                uncertainty: vec![], provenance: Some(Provenance { source: Some("OpenUSD USDA importer".into()), kind: ProvenanceKind::Imported, imported_from: Some(p.path.clone()), upstream_commit: Some("ab07024aeea89536be6a150ec7464fa73aaf27a2".into()), assumptions: vec![], notes: None }),
            };
            if let Some(v) = p.attrs.get("physics:diagonalInertia") {
                let a = parse_number_list(v);
                if a.len() == 3 && a.iter().all(|x| *x > 0.0) {
                    // Diagonal inertia in principal frame; imported as diagonal tensor in local frame.
                    entity.inertia = Some(InertiaSpec { tensor: Some([[a[0] * kpu * meters_per_unit * meters_per_unit, 0.0, 0.0], [0.0, a[1] * kpu * meters_per_unit * meters_per_unit, 0.0], [0.0, 0.0, a[2] * kpu * meters_per_unit * meters_per_unit]]), unit: "kg*m^2".into(), provenance: ProvenanceKind::Imported, uncertainty: None, note: Some("USD diagonalInertia (principal axes assumed aligned with local frame; principalAxes rotation not applied)".into()) });
                }
            }
            if entity.mass.is_none() { report.unknown_quantities.push(format!("{}.mass", entity.id)); }
            if !entity.collision.as_ref().map(|c| c.enabled).unwrap_or(false) { report.unknown_quantities.push(format!("{}.collision", entity.id)); }
            if entity.collision.as_ref().and_then(|c| c.friction.as_ref()).and_then(|q| q.value).is_none() { report.unknown_quantities.push(format!("{}.friction", entity.id)); }
            if entity.collision.as_ref().and_then(|c| c.restitution.as_ref()).and_then(|q| q.value).is_none() { report.unknown_quantities.push(format!("{}.restitution", entity.id)); }
            report.exact_quantities.push(format!("{}.position={:?}", entity.id, entity.transform.translation));
            entities.push(entity);
        }
        for child in &p.children {
            let next_parent_frame = this_scope.clone().or_else(|| parent_frame.clone());
            let next_parent_world = if this_scope.is_some() { Transform::identity() } else { world_xform };
            visit(child, next_parent_frame, &next_parent_world, "", mpu, kpu, meters_per_unit, materials, frames, entities, report, world_name)?;
        }
        Ok(())
    }
    let root_world = Transform::identity();
    for r in &roots {
        if let Some(dp) = &default_prim {
            if !r.name.eq_ignore_ascii_case(dp) && roots.len() > 1 {
                report.notes.push(format!("root prim {} is not the declared defaultPrim {}", r.path, dp));
            }
        }
        visit(r, None, &root_world, "", meters_per_unit, kilograms_per_unit, meters_per_unit, &materials, &mut frames, &mut entities, &mut report, "usd-import")?;
    }
    world.frames = frames;
    world.entities = entities;
    report = report.with_world(&world);
    Ok((world, report))
}

// ---------------------------------------------------------------------------
// Restricted Scenic-like declarative importer
// ---------------------------------------------------------------------------

/// Import a restricted line-oriented Scenic-like declarative scene.
///
/// Supported statements:
/// `scene Name`, `seed N`, `param name = value unit`,
/// `new Shape id`, indented `radius N`, `half_extents (x,y,z)`, `position (x,y,z)`,
/// `position in BoxRegion(center=(x,y,z), size=(x,y,z))` or `SphereRegion(center=(x,y,z), radius=r)`,
/// `sample position in ...` (marked sampled), `mass VALUE unit`, `velocity (x,y,z) unit`,
/// `friction VALUE`, `restitution VALUE`, `orientation (w,x,y,z)`,
/// `require A above B | below | inside | outside | near N | far N | on top of | attached to | intersecting | facing | between A B C`.
/// Degrees/radians must be explicit; quantities without units keep "1"; `unknown` is preserved as unknown.
pub fn import_scenic_subset(text: &str, seed: u64) -> Result<(World, SceneImportReport)> {
    let mut world = World { ir_version: SPATIAL_IR_VERSION.into(), name: "scenic-subset".into(), description: Some("Imported from restricted Scenic-like declarative subset".into()), ..default_world() };
    world.provenance = Provenance { source: Some("Scenic subset importer (local)".into()), kind: ProvenanceKind::Imported, imported_from: Some("scenic-subset".into()), upstream_commit: Some("87e72ae9582098d64a8abd2de4d44bd5dc8907d1".into()), assumptions: vec!["Only the documented declarative subset is parsed; full Scenic programs are not translated.".into()], notes: None };
    let mut report = SceneImportReport { source: "scenic-subset".into(), supported_schemas: vec!["exact position".into(), "allowed region".into(), "sampled position".into(), "spatial relationships".into()], ..Default::default() };
    let mut current: Option<Entity> = None;
    // Pre-scan a `seed` directive in the text; an explicit CLI seed (non-zero) overrides it.
    let file_seed = text.lines().find_map(|l| {
        let t = l.split('#').next().unwrap_or("").trim();
        let parts: Vec<&str> = t.split_whitespace().collect();
        if parts.len() >= 2 && parts[0] == "seed" { parts[1].parse::<u64>().ok() } else { None }
    }).unwrap_or(0);
    let effective_seed = if seed != 0 { seed } else { file_seed };
    let rng_cell = std::cell::Cell::new(effective_seed ^ 0x9E3779B97F4A7C15);
    let mut next_u = || { let mut x = rng_cell.get(); x = x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407); rng_cell.set(x); ((x >> 11) as f64) / ((1u64 << 53) as f64) };
    let mut pending_relations: Vec<(String, Vec<String>, Option<Quantity>, String)> = Vec::new();
    for (lineno, raw_line) in text.lines().enumerate() {
        let raw_no_comment = raw_line.split('#').next().unwrap_or("");
        if raw_no_comment.trim().is_empty() { continue; }
        let indent = raw_no_comment.len() - raw_no_comment.trim_start().len();
        let line = raw_no_comment.trim();
        let tokens: Vec<&str> = line.split_whitespace().collect();
        let ctx = format!("line {}", lineno + 1);
        if tokens.is_empty() { continue; }
        match tokens[0] {
            "scene" => {
                if let Some(n) = tokens.get(1) { world.name = n.to_string(); }
            }
            "seed" => { if seed == 0 { if let Some(n) = tokens.get(1) { if let Ok(s) = n.parse::<u64>() { rng_cell.set(s ^ 0x9E3779B97F4A7C15); } } } }
            "units" => {
                // units meters kg seconds rad Z right (full unit words normalized to SI symbols)
                let norm = |u: &str| -> String { match u { "meters" | "meter" => "m", "kilograms" | "kilogram" => "kg", "seconds" | "second" => "s", "radians" | "radian" => "rad", other => other }.to_string() };
                let vals: Vec<String> = tokens[1..].iter().map(|t| norm(t)).collect();
                if vals.len() >= 4 { world.units.length = vals[0].clone(); world.units.mass = vals[1].clone(); world.units.time = vals[2].clone(); world.units.angle = vals[3].clone(); }
                if vals.len() >= 5 { world.units.up_axis = vals[4].clone(); }
                if vals.len() >= 6 { world.units.handedness = vals[5].clone(); }
            }
            "param" => {
                // param name = value unit
                if tokens.len() >= 5 && tokens[2] == "=" {
                    let name = tokens[1].to_string();
                    let value = tokens[3].parse::<f64>().map_err(|_| SpatialError::Parse(format!("{ctx}: bad param value")))?;
                    let unit = tokens[4].to_string();
                    Unit::parse(&unit)?;
                    world.parameters.push(Parameter { name, value: Some(value), unit, provenance: ProvenanceKind::Modeled, uncertainty: None, min: None, max: None, description: None, source: Some("scenic-subset".into()) });
                }
            }
            "new" => {
                if let Some(e) = current.take() { world.entities.push(e); }
                if tokens.len() < 3 { return Err(SpatialError::Parse(format!("{ctx}: `new Shape id` expected"))); }
                let shape_name = tokens[1];
                let id = tokens[2].to_string();
                let geometry = match shape_name {
                    "Sphere" => Shape::Sphere { radius: 0.5 },
                    "Box" => Shape::Box { half_extents: [0.5, 0.5, 0.5] },
                    "Cylinder" => Shape::Cylinder { radius: 0.5, half_height: 0.5 },
                    "Capsule" => Shape::Capsule { radius: 0.5, half_height: 0.5 },
                    "Point" => Shape::Point,
                    other => return Err(SpatialError::Unsupported(format!("{ctx}: Scenic subset shape `{other}` unsupported"))),
                };
                current = Some(Entity {
                    id, entity_type: Some(shape_name.into()), kind: EntityKind::RigidBody, parent: None, transform: Transform::identity(),
                    geometry: Some(geometry), mass: None, center_of_mass: None, inertia: None, material: None, collision: None,
                    position: None, orientation: None, linear_velocity: None, angular_velocity: None, external_force: None,
                    connections: vec![], internal_state: Default::default(), evidence: vec![], uncertainty: vec![],
                    provenance: Some(Provenance { source: Some("scenic-subset".into()), kind: ProvenanceKind::Modeled, imported_from: None, upstream_commit: None, assumptions: vec![], notes: Some(format!("declared at {ctx}")) }),
                });
            }
            "require" => {
                // require A above B [clearance X unit] / require A near B distance X unit ...
                if tokens.len() < 4 { return Err(SpatialError::Parse(format!("{ctx}: malformed require"))); }
                let a = tokens[1].to_string();
                // relation phrases
                let mut idx = 2;
                let rel = match tokens[idx] {
                    "on" if tokens.get(3) == Some(&"top") && tokens.get(4) == Some(&"of") => { idx = 5; "on_top_of".to_string() }
                    "attached" if tokens.get(3) == Some(&"to") => { idx = 4; "attached_to".to_string() }
                    "inside" | "outside" | "above" | "below" | "near" | "far" | "intersecting" | "facing" | "between" => { idx += 1; tokens[2].to_string() }
                    other => return Err(SpatialError::Unsupported(format!("{ctx}: Scenic subset relation `{other}` unsupported"))),
                };
                let b = tokens.get(idx).ok_or_else(|| SpatialError::Parse(format!("{ctx}: missing relationship target")))?.to_string();
                idx += 1;
                let mut entities = vec![a, b];
                if rel == "between" {
                    let c = tokens.get(idx).ok_or_else(|| SpatialError::Parse(format!("{ctx}: between requires three entities")))?.to_string();
                    idx += 1;
                    entities = vec![entities[0].clone(), entities[1].clone(), c];
                }
                let mut qty: Option<Quantity> = None;
                while idx < tokens.len() {
                    match tokens[idx] {
                        "clearance" | "distance" | "threshold" => {
                            let v = tokens.get(idx + 1).and_then(|t| t.parse::<f64>().ok()).ok_or_else(|| SpatialError::Parse(format!("{ctx}: missing number after {}", tokens[idx])))?;
                            let unit = tokens.get(idx + 2).filter(|u| Unit::parse(u).is_ok()).map(|u| u.to_string()).unwrap_or_else(|| "1".into());
                            Unit::parse(&unit)?;
                            qty = Some(Quantity::known(v, &unit, ProvenanceKind::Modeled));
                            idx += 2 + if tokens.get(idx + 2).map(|u| Unit::parse(u).is_ok()).unwrap_or(false) { 1 } else { 0 };
                        }
                        "unknown" => { qty = Some(Quantity::unknown("1")); idx += 1; }
                        other => return Err(SpatialError::Unsupported(format!("{ctx}: unsupported require token `{other}`"))),
                    }
                }
                pending_relations.push((rel, entities, qty, ctx));
            }
            _ => {
                // Entity property lines (indented or flat).
                let e = current.as_mut().ok_or_else(|| SpatialError::Parse(format!("{ctx}: property `{}` outside `new`", tokens[0])))?;
                let _ = indent;
                match tokens[0] {
                    "radius" => {
                        let r = tokens.get(1).and_then(|t| t.parse::<f64>().ok()).ok_or_else(|| SpatialError::Parse(format!("{ctx}: bad radius")))?;
                        if r <= 0.0 { return Err(SpatialError::Validation(format!("{ctx}: radius must be > 0"))); }
                        match &mut e.geometry { Some(Shape::Sphere { radius }) => *radius = r, Some(Shape::Cylinder { radius, .. }) => *radius = r, Some(Shape::Capsule { radius, .. }) => *radius = r, _ => return Err(SpatialError::Parse(format!("{ctx}: radius not applicable"))) }
                    }
                    "half_extents" => {
                        let a = parse_number_list(&line[tokens[0].len()..]);
                        if a.len() != 3 || a.iter().any(|v| *v <= 0.0) { return Err(SpatialError::Validation(format!("{ctx}: half_extents needs 3 positive numbers"))); }
                        e.geometry = Some(Shape::Box { half_extents: [a[0], a[1], a[2]] });
                    }
                    "position" => {
                        if tokens.get(1) == Some(&"in") {
                            // position in BoxRegion(center=(..), size=(..)) or SphereRegion(center=(..), radius=r)
                            let rest = line[line.find("in").unwrap() + 2..].trim();
                            let sampled = rest.starts_with("sample");
                            let region = rest.trim_start_matches("sample").trim();
                            let sampled_pos = if region.starts_with("BoxRegion") {
                                let nums = extract_numbers(&region[region.find('(').unwrap_or(0)..]);
                                // expects center xyz then size xyz
                                if nums.len() >= 6 {
                                    let center = Vec3::new(nums[0], nums[1], nums[2]);
                                    let size = Vec3::new(nums[3], nums[4], nums[5]);
                                    if sampled { Some(Vec3::new(center.x + (next_u() - 0.5) * size.x, center.y + (next_u() - 0.5) * size.y, center.z + (next_u() - 0.5) * size.z)) } else { None }
                                } else { return Err(SpatialError::Parse(format!("{ctx}: BoxRegion expects center and size"))); }
                            } else if region.starts_with("SphereRegion") {
                                let nums = extract_numbers(&region[region.find('(').unwrap_or(0)..]);
                                if nums.len() >= 4 {
                                    let center = Vec3::new(nums[0], nums[1], nums[2]);
                                    let radius = nums[3];
                                    if sampled {
                                        let u = next_u() * 2.0 - 1.0; let theta = next_u() * 2.0 * std::f64::consts::PI;
                                        let r = radius * next_u().cbrt();
                                        let s = (1.0 - u * u).sqrt();
                                        Some(Vec3::new(center.x + r * s * theta.cos(), center.y + r * s * theta.sin(), center.z + r * u))
                                    } else { None }
                                } else { return Err(SpatialError::Parse(format!("{ctx}: SphereRegion expects center and radius"))); }
                            } else { return Err(SpatialError::Unsupported(format!("{ctx}: unsupported region `{region}`"))); };
                            report.allowed_regions.push(format!("{}.position in {}", e.id, region));
                            e.evidence.push(EvidenceRef { id: format!("scenic:{}", e.id), kind: if sampled { "sampled_region".into() } else { "allowed_region".into() }, description: Some(format!("{} region `{}`; {}", if sampled { "sampled plausible position" } else { "allowed region, position not fixed" }, e.id, region)), uri: None });
                            if let Some(p) = sampled_pos {
                                e.position = Some(VecQuantity { value: Some(p.to_array()), unit: "m".into(), provenance: ProvenanceKind::Conditional, uncertainty: None, note: Some("sampled from allowed region; NOT a verified observation".into()) });
                                report.sampled_quantities.push(format!("{}.position sampled={:?}", e.id, p.to_array()));
                            } else if let Some(q) = &e.position { let _ = q; }
                        } else {
                            let rest = line[tokens[0].len()..].trim();
                            let unit = if rest.ends_with("cm") { "cm" } else if rest.ends_with("mm") { "mm" } else if rest.ends_with("km") { "km" } else { "m" };
                            let nums = parse_number_list(rest.trim_end_matches(unit));
                            if nums.len() != 3 { return Err(SpatialError::Parse(format!("{ctx}: position expects 3 numbers"))); }
                            let scale = Unit::parse(unit)?.scale;
                            let p = [nums[0] * scale, nums[1] * scale, nums[2] * scale];
                            e.transform.translation = p;
                            e.position = Some(VecQuantity { value: Some(p), unit: "m".into(), provenance: ProvenanceKind::Modeled, uncertainty: None, note: Some("exact declared position".into()) });
                            report.exact_quantities.push(format!("{}.position={:?} m", e.id, p));
                        }
                    }
                    "mass" => {
                        if tokens.get(1) == Some(&"unknown") { e.mass = Some(Quantity::unknown("kg")); report.unknown_quantities.push(format!("{}.mass", e.id)); }
                        else {
                            let v = tokens.get(1).and_then(|t| t.parse::<f64>().ok()).ok_or_else(|| SpatialError::Parse(format!("{ctx}: bad mass")))?;
                            let unit = tokens.get(2).map(|s| s.to_string()).unwrap_or_else(|| "kg".into());
                            Unit::parse(&unit)?;
                            e.mass = Some(Quantity::known(v, &unit, ProvenanceKind::Modeled));
                        }
                    }
                    "velocity" => {
                        let rest = line[tokens[0].len()..].trim();
                        let unit = if rest.contains("cm/s") { "cm/s" } else { "m/s" };
                        let nums = parse_number_list(rest.trim_end_matches(unit));
                        if nums.len() != 3 { return Err(SpatialError::Parse(format!("{ctx}: velocity expects 3 numbers"))); }
                        e.linear_velocity = Some(VecQuantity { value: Some([nums[0], nums[1], nums[2]]), unit: unit.into(), provenance: ProvenanceKind::Modeled, uncertainty: None, note: None });
                    }
                    "friction" | "restitution" => {
                        let v = if tokens.get(1) == Some(&"unknown") { None } else { Some(tokens.get(1).and_then(|t| t.parse::<f64>().ok()).ok_or_else(|| SpatialError::Parse(format!("{ctx}: bad {}", tokens[0])))?) };
                        let q = Quantity { value: v, unit: "1".into(), provenance: if v.is_some() { ProvenanceKind::Modeled } else { ProvenanceKind::Unknown }, uncertainty: None, note: None, source: None };
                        let col = e.collision.get_or_insert_with(CollisionSpec::default);
                        if tokens[0] == "friction" { col.friction = Some(q); } else { col.restitution = Some(q); }
                        if v.is_none() { report.unknown_quantities.push(format!("{}.{}", e.id, tokens[0])); }
                    }
                    "orientation" => {
                        let nums = parse_number_list(&line[tokens[0].len()..]);
                        if nums.len() != 4 { return Err(SpatialError::Parse(format!("{ctx}: orientation expects quaternion (w,x,y,z)"))); }
                        let q = Quat::new(nums[0], nums[1], nums[2], nums[3]).normalize()?;
                        e.transform.rotation = [q.w, q.x, q.y, q.z];
                        e.orientation = Some(QuatQuantity { value: Some([q.w, q.x, q.y, q.z]), provenance: ProvenanceKind::Modeled, uncertainty: None, note: None });
                    }
                    other => return Err(SpatialError::Unsupported(format!("{ctx}: Scenic subset property `{other}` unsupported"))),
                }
            }
        }
    }
    if let Some(e) = current.take() { world.entities.push(e); }
    for (i, (rel, entities, qty, _ctx)) in pending_relations.into_iter().enumerate() {
        let mut r = Relationship { id: format!("rel_{i}_{rel}"), relation: rel.clone(), entities, mode: "constraint".into(), clearance: None, threshold: None, tolerance: Some(1e-3), direction: None, description: Some("translated from Scenic-like spatial relationship into explicit geometric constraint".into()), provenance: ProvenanceKind::Modeled, evidence: vec![] };
        if matches!(rel.as_str(), "near" | "far") { r.threshold = qty; } else { r.clearance = qty; }
        world.relationships.push(r);
    }
    report = report.with_world(&world);
    Ok((world, report))
}

pub fn default_world() -> World {
    World {
        ir_version: SPATIAL_IR_VERSION.into(), name: String::new(), description: None, units: Default::default(), backend: Default::default(),
        frames: vec![], entities: vec![], state: Default::default(), controls: vec![], parameters: vec![], mechanisms: vec![], actions: vec![],
        joints: vec![], constraints: vec![], invariants: vec![], relationships: vec![], observations: vec![], uncertainty: vec![], validation_scope: Default::default(),
        provenance: Default::default(), memory_refs: vec![], reward: None, termination: None, extra: serde_json::Value::Null,
    }
}
