pub mod bundle;
pub mod compiler;
pub mod dcb;
pub mod lexer;
pub mod parser;
pub mod sha256;
pub mod vm;

#[cfg(test)]
mod tests {
    use crate::dcb::{decode_dcb, DclOpcode, DCB_MAGIC};
    use crate::sha256::sha256;
    use crate::vm::verify_and_run_dcb;

    fn build_sample_dcb(ops: &[(DclOpcode, u16)]) -> Vec<u8> {
        let const_pool = br#"[{"unit_name":"rust_test","unit_version":"0.3.0","ir_digest":"0"}]"#;
        let mut code = Vec::with_capacity(ops.len() * 3);
        for &(op, idx) in ops {
            code.push(op as u8);
            code.extend_from_slice(&idx.to_be_bytes());
        }
        let mut body = Vec::new();
        body.extend_from_slice(DCB_MAGIC);
        body.push(0);
        body.push(3);
        body.extend_from_slice(&(const_pool.len() as u32).to_be_bytes());
        body.extend_from_slice(const_pool);
        body.extend_from_slice(&(code.len() as u32).to_be_bytes());
        body.extend_from_slice(&code);
        let digest = sha256(&body);
        body.extend_from_slice(&digest);
        body
    }

    #[test]
    fn test_decode_and_execute_valid_dcb() {
        let blob = build_sample_dcb(&[
            (DclOpcode::OpRegSig, 0),
            (DclOpcode::OpNewClm, 0),
            (DclOpcode::OpSetAff, 0),
            (DclOpcode::OpVerClm, 0),
            (DclOpcode::OpPropose, 0),
            (DclOpcode::OpGuard, 0),
            (DclOpcode::OpHalt, 0),
        ]);
        let report = verify_and_run_dcb(&blob).expect("valid .dcb must pass");
        assert!(report.halted_cleanly);
        assert_eq!(report.instructions_executed, 7);
        assert_eq!(report.summary.e_bank_claims, 1);
        assert_eq!(report.summary.a_bank_affects, 1);
        assert_eq!(report.summary.g_bank_guards, 1);
    }

    #[test]
    fn test_tampered_dcb_rejected() {
        let mut blob = build_sample_dcb(&[(DclOpcode::OpHalt, 0)]);
        blob[8] ^= 0xFF;
        assert!(decode_dcb(&blob).is_err());
    }

    #[test]
    fn test_verify_without_claim_traps() {
        let blob = build_sample_dcb(&[(DclOpcode::OpVerClm, 0), (DclOpcode::OpHalt, 0)]);
        assert!(verify_and_run_dcb(&blob).is_err());
    }
}
