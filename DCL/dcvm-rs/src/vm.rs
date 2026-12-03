//! Native Rust DCVM executor with physically separated E/A/G/M register-bank counters.

use crate::dcb::{decode_dcb, DclOpcode};

#[derive(Debug, Default, Clone, PartialEq, Eq)]
pub struct VmBankSummary {
    pub e_bank_signals: usize,
    pub e_bank_claims: usize,
    pub e_bank_verifications: usize,
    pub e_bank_abstentions: usize,
    pub a_bank_affects: usize,
    pub g_bank_proposals: usize,
    pub g_bank_commands: usize,
    pub g_bank_reflexes: usize,
    pub g_bank_sandboxes: usize,
    pub g_bank_nodes: usize,
    pub g_bank_imports: usize,
    pub g_bank_routes: usize,
    pub g_bank_guards: usize,
    pub g_bank_agents: usize,
    pub g_bank_delegations: usize,
    pub g_bank_plans: usize,
    pub g_bank_revocations: usize,
    pub a_bank_reflections: usize,
    pub e_bank_disputes: usize,
    pub m_bank_memories: usize,
    pub m_bank_recalls: usize,
}

#[derive(Debug, Clone)]
pub struct NativeVmReport {
    pub version: (u8, u8),
    pub dcb_sha256: String,
    pub instructions_executed: usize,
    pub halted_cleanly: bool,
    pub summary: VmBankSummary,
}

pub fn verify_and_run_dcb(blob: &[u8]) -> Result<NativeVmReport, String> {
    let decoded = decode_dcb(blob)?;
    let mut summary = VmBankSummary::default();
    let mut executed = 0usize;
    let mut halted = false;

    for (op, _const_idx) in decoded.instructions {
        executed += 1;
        match op {
            DclOpcode::OpRegSig => summary.e_bank_signals += 1,
            DclOpcode::OpNewClm => summary.e_bank_claims += 1,
            DclOpcode::OpSetAff => summary.a_bank_affects += 1,
            DclOpcode::OpVerClm => {
                if summary.e_bank_claims == 0 {
                    return Err("DCVM-RS Trap: OP_VER_CLM requires at least one Claim in E_BANK.".into());
                }
                summary.e_bank_verifications += 1;
            }
            DclOpcode::OpPropose => summary.g_bank_proposals += 1,
            DclOpcode::OpStgCmd => summary.g_bank_commands += 1,
            DclOpcode::OpIngMem => summary.m_bank_memories += 1,
            DclOpcode::OpRegRfx => summary.g_bank_reflexes += 1,
            DclOpcode::OpNewSbx => summary.g_bank_sandboxes += 1,
            DclOpcode::OpRegNod => summary.g_bank_nodes += 1,
            DclOpcode::OpAbstain => summary.e_bank_abstentions += 1,
            DclOpcode::OpUseMod => summary.g_bank_imports += 1,
            DclOpcode::OpRoute => summary.g_bank_routes += 1,
            DclOpcode::OpGuard => {
                if summary.e_bank_claims == 0 {
                    return Err("DCVM-RS Trap: OP_GUARD requires a Claim in E_BANK.".into());
                }
                summary.g_bank_guards += 1;
            }
            DclOpcode::OpRegAgt => summary.g_bank_agents += 1,
            DclOpcode::OpDelegate => {
                if summary.g_bank_agents == 0 || summary.e_bank_claims == 0 {
                    return Err("DCVM-RS Trap: OP_DELEGATE requires Agent in G_BANK and Claim in E_BANK.".into());
                }
                summary.g_bank_delegations += 1;
            }
            DclOpcode::OpDispute => {
                if summary.e_bank_claims < 2 {
                    return Err("DCVM-RS Trap: OP_DISPUTE requires at least 2 Claims in E_BANK.".into());
                }
                summary.e_bank_disputes += 1;
            }
            DclOpcode::OpRecall => summary.m_bank_recalls += 1,
            DclOpcode::OpPlan => {
                if summary.g_bank_proposals == 0 {
                    return Err("DCVM-RS Trap: OP_PLAN requires a Proposal in G_BANK.".into());
                }
                summary.g_bank_plans += 1;
            }
            DclOpcode::OpRevoke => summary.g_bank_revocations += 1,
            DclOpcode::OpReflect => {
                if summary.e_bank_claims == 0 {
                    return Err("DCVM-RS Trap: OP_REFLECT requires a Claim in E_BANK.".into());
                }
                summary.a_bank_affects += 1;
                summary.a_bank_reflections += 1;
            }
            DclOpcode::OpHalt => {
                halted = true;
                break;
            }
        }
    }

    if !halted {
        return Err("DCVM-RS Trap: .dcb instruction stream ended without OP_HALT.".into());
    }

    Ok(NativeVmReport {
        version: decoded.version,
        dcb_sha256: decoded.sha256_hex,
        instructions_executed: executed,
        halted_cleanly: halted,
        summary,
    })
}
