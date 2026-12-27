//! Binary `.dcb` (DOTS Cognitive Bytecode, DCLB/3.0) decoder and disassembler.

use crate::sha256::{hex_encode, sha256};
use crate::constant_pool::validate_pool;

pub const MAX_DCB_BYTES: usize = 16 * 1024 * 1024;
pub const DCB_MAGIC: &[u8; 4] = b"DCLB";

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u8)]
pub enum DclOpcode {
    OpRegSig = 0x10,
    OpNewClm = 0x11,
    OpSetAff = 0x12,
    OpVerClm = 0x13,
    OpPropose = 0x14,
    OpStgCmd = 0x15,
    OpIngMem = 0x16,
    OpRegRfx = 0x17,
    OpNewSbx = 0x18,
    OpRegNod = 0x19,
    OpAbstain = 0x1A,
    OpUseMod = 0x1B,
    OpRoute = 0x1C,
    OpGuard = 0x1D,
    OpRegAgt = 0x1E,
    OpDelegate = 0x1F,
    OpDispute = 0x20,
    OpRecall = 0x21,
    OpPlan = 0x22,
    OpRevoke = 0x23,
    OpReflect = 0x24,
    OpHalt = 0xFF,
}

impl DclOpcode {
    pub fn from_byte(b: u8) -> Result<Self, String> {
        match b {
            0x10 => Ok(Self::OpRegSig),
            0x11 => Ok(Self::OpNewClm),
            0x12 => Ok(Self::OpSetAff),
            0x13 => Ok(Self::OpVerClm),
            0x14 => Ok(Self::OpPropose),
            0x15 => Ok(Self::OpStgCmd),
            0x16 => Ok(Self::OpIngMem),
            0x17 => Ok(Self::OpRegRfx),
            0x18 => Ok(Self::OpNewSbx),
            0x19 => Ok(Self::OpRegNod),
            0x1A => Ok(Self::OpAbstain),
            0x1B => Ok(Self::OpUseMod),
            0x1C => Ok(Self::OpRoute),
            0x1D => Ok(Self::OpGuard),
            0x1E => Ok(Self::OpRegAgt),
            0x1F => Ok(Self::OpDelegate),
            0x20 => Ok(Self::OpDispute),
            0x21 => Ok(Self::OpRecall),
            0x22 => Ok(Self::OpPlan),
            0x23 => Ok(Self::OpRevoke),
            0x24 => Ok(Self::OpReflect),
            0xFF => Ok(Self::OpHalt),
            other => Err(format!("Unknown DCL opcode: 0x{:02X}", other)),
        }
    }

    pub fn mnemonic(self) -> &'static str {
        match self {
            Self::OpRegSig => "OP_REG_SIG",
            Self::OpNewClm => "OP_NEW_CLM",
            Self::OpSetAff => "OP_SET_AFF",
            Self::OpVerClm => "OP_VER_CLM",
            Self::OpPropose => "OP_PROPOSE",
            Self::OpStgCmd => "OP_STG_CMD",
            Self::OpIngMem => "OP_ING_MEM",
            Self::OpRegRfx => "OP_REG_RFX",
            Self::OpNewSbx => "OP_NEW_SBX",
            Self::OpRegNod => "OP_REG_NOD",
            Self::OpAbstain => "OP_ABSTAIN",
            Self::OpUseMod => "OP_USE_MOD",
            Self::OpRoute => "OP_ROUTE",
            Self::OpGuard => "OP_GUARD",
            Self::OpRegAgt => "OP_REG_AGT",
            Self::OpDelegate => "OP_DELEGATE",
            Self::OpDispute => "OP_DISPUTE",
            Self::OpRecall => "OP_RECALL",
            Self::OpPlan => "OP_PLAN",
            Self::OpRevoke => "OP_REVOKE",
            Self::OpReflect => "OP_REFLECT",
            Self::OpHalt => "OP_HALT",
        }
    }
}

#[derive(Debug, Clone)]
pub struct DecodedDcb {
    pub version: (u8, u8),
    pub const_pool_utf8: String,
    pub unit_name: String,
    pub imports: Vec<String>,
    pub instructions: Vec<(DclOpcode, u16)>,
    pub sha256_hex: String,
}

pub fn decode_dcb(blob: &[u8]) -> Result<DecodedDcb, String> {
    if blob.len() > MAX_DCB_BYTES { return Err("Bytecode exceeds the development profile size limit.".into()); }
    if blob.len() < 4 + 2 + 4 + 4 + 32 {
        return Err("Bytecode artifact is too short to be valid .dcb.".into());
    }
    if &blob[0..4] != DCB_MAGIC {
        return Err("Invalid .dcb magic header (expected 'DCLB').".into());
    }

    let payload = &blob[..blob.len() - 32];
    let claimed = &blob[blob.len() - 32..];
    let actual = sha256(payload);
    if actual.as_slice() != claimed {
        return Err("Bytecode SHA-256 integrity check failed (tampered .dcb).".into());
    }

    let ver_major = payload[4];
    let ver_minor = payload[5];
    if (ver_major, ver_minor) != (3, 0) { return Err("Unsupported DCLB version; recompile to DCLB/3.0.".into()); }
    let mut offset = 6usize;

    let const_len = u32::from_be_bytes([
        payload[offset],
        payload[offset + 1],
        payload[offset + 2],
        payload[offset + 3],
    ]) as usize;
    offset += 4;
    if const_len > payload.len() - offset - 4 {
        return Err("Corrupted .dcb constant pool length.".into());
    }
    let const_pool_utf8 = String::from_utf8(payload[offset..offset + const_len].to_vec())
        .map_err(|_| "Invalid UTF-8 in .dcb constant pool.".to_string())?;
    offset += const_len;

    let code_len = u32::from_be_bytes([
        payload[offset],
        payload[offset + 1],
        payload[offset + 2],
        payload[offset + 3],
    ]) as usize;
    offset += 4;
    if code_len != payload.len() - offset || code_len == 0 || code_len % 3 != 0 || code_len / 3 > 65536 {
        return Err("Corrupted .dcb instruction stream length.".into());
    }

    let mut instructions = Vec::with_capacity(code_len / 3);
    for (pc, chunk) in payload[offset..offset + code_len].chunks_exact(3).enumerate() {
        let op = DclOpcode::from_byte(chunk[0])?;
        let const_idx = u16::from_be_bytes([chunk[1], chunk[2]]);
        if pc + 1 == code_len / 3 {
            if op != DclOpcode::OpHalt || const_idx != 0 { return Err("Final instruction must be OP_HALT constant 0.".into()); }
        } else if op == DclOpcode::OpHalt || usize::from(const_idx) != pc + 1 {
            return Err("Noncanonical instruction order or premature OP_HALT.".into());
        }
        instructions.push((op, const_idx));
    }

    let (unit_name, imports) = validate_pool(&const_pool_utf8, &instructions)?;
    Ok(DecodedDcb {
        version: (ver_major, ver_minor),
        const_pool_utf8,
        unit_name,
        imports,
        instructions,
        sha256_hex: hex_encode(&actual),
    })
}

pub fn disassemble_dcb(blob: &[u8]) -> Result<Vec<String>, String> {
    let decoded = decode_dcb(blob)?;
    let mut lines = vec![format!(
        "; DCLB v{}.{} sha256={}... ops={}",
        decoded.version.0,
        decoded.version.1,
        &decoded.sha256_hex[..16],
        decoded.instructions.len()
    )];
    for (pc, (op, idx)) in decoded.instructions.iter().enumerate() {
        lines.push(format!("{:04}  {:<12}  #{}", pc, op.mnemonic(), idx));
    }
    Ok(lines)
}
