pub mod bundle;
mod constant_pool;
pub mod compiler;
pub mod dcb;
pub mod lexer;
pub mod parser;
pub mod sha256;
pub mod vm;

#[cfg(test)]
mod tests {
    use crate::compiler::compile_dcog_to_dcb;
    use crate::dcb::decode_dcb;
    use crate::vm::verify_and_run_dcb;

    #[test]
    fn test_decode_and_execute_valid_dcb() {
        let src = r#"unit rust_test v3.0.0 {
            signal s : text from "local" @internal;
            claim c := "ok" state hypothesized from [s] conf 1.0;
            affect a := (V=0.5) on c;
            verify c via "test" using [s];
            propose p outcome "Test" when "done" risk R1 evidence [c];
            guard g when c is verified then p;
        }"#;
        let blob = compile_dcog_to_dcb(src).unwrap();
        let report = verify_and_run_dcb(&blob).unwrap();
        assert!(report.halted_cleanly);
        assert_eq!(report.instructions_executed, 7);
        assert_eq!(report.summary.e_bank_claims, 1);
        assert_eq!(report.summary.a_bank_affects, 1);
        assert_eq!(report.summary.g_bank_guards, 1);
    }

    #[test]
    fn test_tampered_dcb_rejected() {
        let mut blob = compile_dcog_to_dcb("unit empty v3.0.0 {}").unwrap();
        blob[8] ^= 0xFF;
        assert!(decode_dcb(&blob).is_err());
    }

    #[test]
    fn test_verify_without_claim_rejected() {
        let src = r#"unit bad v3.0.0 { verify c via "test" using []; }"#;
        assert!(compile_dcog_to_dcb(src).is_err());
    }
}
