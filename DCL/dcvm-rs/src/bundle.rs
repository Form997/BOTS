//! Native Rust Stage-1 `.dcogm` (DCLM/0.1) Sealed Mesh Bundle verifier and boot runner.

use crate::sha256::{hex_encode, sha256};
use crate::dcb::decode_dcb;
use std::collections::{BTreeMap, VecDeque};
use crate::vm::{verify_and_run_dcb, NativeVmReport};

pub const DCM_MAGIC: &[u8; 4] = b"DCLM";

#[derive(Debug, Clone)]
pub struct NativeBundleBootReport {
    pub version: (u8, u8),
    pub bundle_sha256: String,
    pub unit_count: usize,
    pub total_instructions: usize,
    pub unit_reports: Vec<NativeVmReport>,
}

pub fn boot_dcogm_bundle(bundle: &[u8]) -> Result<NativeBundleBootReport, String> {
    if bundle.len() > 128 * 1024 * 1024 { return Err("Bundle exceeds development profile size limit.".into()); }
    if bundle.len() < 4 + 2 + 2 + 32 {
        return Err("Bundle is too short to be valid .dcogm.".into());
    }
    if &bundle[0..4] != DCM_MAGIC {
        return Err("Invalid .dcogm magic header (expected 'DCLM').".into());
    }

    let payload = &bundle[..bundle.len() - 32];
    let claimed = &bundle[bundle.len() - 32..];
    let actual = sha256(payload);
    if actual.as_slice() != claimed {
        return Err("Bundle SHA-256 integrity check failed (tampered .dcogm).".into());
    }

    let ver_major = payload[4];
    let ver_minor = payload[5];
    let unit_count = u16::from_be_bytes([payload[6], payload[7]]) as usize;
    if (ver_major, ver_minor) != (0, 1) || unit_count == 0 { return Err("Unsupported or empty DCLM bundle.".into()); }
    let mut offset = 8usize;
    let mut names = Vec::new();
    let mut dependencies = BTreeMap::new();

    let mut unit_reports = Vec::with_capacity(unit_count);
    let mut total_instructions = 0usize;

    for i in 0..unit_count {
        if offset + 4 > payload.len() {
            return Err(format!("Truncated .dcogm length header at unit {}.", i));
        }
        let dcb_len = u32::from_be_bytes([
            payload[offset],
            payload[offset + 1],
            payload[offset + 2],
            payload[offset + 3],
        ]) as usize;
        offset += 4;
        if dcb_len > payload.len() - offset {
            return Err(format!("Truncated .dcogm payload at unit {}.", i));
        }
        let dcb_slice = &payload[offset..offset + dcb_len];
        offset += dcb_len;

        let decoded = decode_dcb(dcb_slice)?;
        if dependencies.insert(decoded.unit_name.clone(), decoded.imports).is_some() { return Err("Duplicate unit in mesh.".into()); }
        names.push(decoded.unit_name);
        let rep = verify_and_run_dcb(dcb_slice)?;
        total_instructions += rep.instructions_executed;
        unit_reports.push(rep);
    }

    if offset != payload.len() {
        return Err("Unexpected trailing bytes in .dcogm bundle.".into());
    }

    // Match Stage-0 deterministic topological link order.
    let mut degrees: BTreeMap<_,_> = dependencies.iter().map(|(k,v)|(k.clone(),v.len())).collect();
    let mut children: BTreeMap<String, Vec<String>> = dependencies.keys().map(|k|(k.clone(),Vec::new())).collect();
    for (name, deps) in &dependencies {
        for dep in deps { children.get_mut(dep).ok_or("Missing imported unit.")?.push(name.clone()); }
    }
    let mut queue: VecDeque<_> = degrees.iter().filter(|(_,v)| **v == 0).map(|(k,_)| k.clone()).collect();
    let mut ordered = Vec::new();
    while let Some(name) = queue.pop_front() {
        for child in &children[&name] { let d = degrees.get_mut(child).unwrap(); *d -= 1; if *d == 0 { queue.push_back(child.clone()); } }
        ordered.push(name);
    }
    if ordered != names { return Err("Unresolved/cyclic import or noncanonical mesh order.".into()); }
    Ok(NativeBundleBootReport {
        version: (ver_major, ver_minor),
        bundle_sha256: hex_encode(&actual),
        unit_count,
        total_instructions,
        unit_reports,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::compiler::compile_dcog_to_dcb;

    #[test]
    fn test_native_rust_boot_dcogm_bundle_and_tamper_reject() {
        let src = r#"
            unit rust_bundle_unit v0.3.0 {
                signal s1 : telemetry from "hd-dots:node:n1" @internal;
                claim c1 := "ok" state observed from [s1] conf 1.0;
            }
        "#;
        let dcb = compile_dcog_to_dcb(src).expect("compile ok");
        let mut body = Vec::new();
        body.extend_from_slice(DCM_MAGIC);
        body.push(0);
        body.push(1);
        body.extend_from_slice(&1u16.to_be_bytes());
        body.extend_from_slice(&(dcb.len() as u32).to_be_bytes());
        body.extend_from_slice(&dcb);
        let digest = sha256(&body);
        body.extend_from_slice(&digest);

        let rep = boot_dcogm_bundle(&body).expect("bundle boot must pass");
        assert_eq!(rep.unit_count, 1);
        assert_eq!(rep.total_instructions, 3);

        let mut tampered = body.clone();
        tampered[10] ^= 0xFF;
        assert!(boot_dcogm_bundle(&tampered).is_err());
    }
}
