//! Native Rust Stage-1 `.dcog` -> `.dcb` (DCLB/3.0) Compiler (zero external crates).
//! Validates `.dcog` via `parser::check_dcl_source` and emits sealed `DCLB/3.0` bytecode.

use crate::dcb::{DclOpcode, DCB_MAGIC, MAX_DCB_BYTES};
use crate::lexer::{tokenize, Token, TokenKind};
use crate::parser::check_dcl_source;
use crate::sha256::{hex_encode, sha256};

fn json_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\t' => out.push_str("\\t"),
            ch if ch < ' ' => out.push_str(&format!("\\u{:04x}", ch as u32)),
            other => out.push(other),
        }
    }
    out.push('"');
    out
}

fn json_number(s: &str) -> Result<String, String> {
    let n: f64 = s.parse().map_err(|_| "Invalid DCL number.")?;
    if !n.is_finite() { return Err("Non-finite DCL number.".into()); }
    Ok(n.to_string())
}

fn json_str_array(items: &[String]) -> String {
    let parts: Vec<String> = items.iter().map(|s| json_escape(s)).collect();
    format!("[{}]", parts.join(","))
}

struct Emitter {
    tokens: Vec<Token>,
    pos: usize,
    constants_json: Vec<String>,
    opcodes: Vec<(DclOpcode, u16)>,
}

impl Emitter {
    fn new(tokens: Vec<Token>) -> Self {
        Self {
            tokens,
            pos: 0,
            constants_json: Vec::new(),
            opcodes: Vec::new(),
        }
    }

    fn peek(&self) -> &Token {
        &self.tokens[self.pos]
    }

    fn advance(&mut self) -> Token {
        let tok = self.tokens[self.pos].clone();
        self.pos += 1;
        tok
    }

    fn parse_list(&mut self) -> Vec<String> {
        self.advance(); // '['
        let mut items = Vec::new();
        while self.peek().kind != TokenKind::RBracket {
            items.push(self.advance().value);
            if self.peek().kind == TokenKind::Comma {
                self.advance();
            }
        }
        self.advance(); // ']'
        items
    }

    fn push_op(&mut self, op: DclOpcode, json_obj: String) {
        let idx = self.constants_json.len() as u16;
        self.constants_json.push(json_obj);
        self.opcodes.push((op, idx));
    }

    fn emit_unit(&mut self) -> Result<Vec<u8>, String> {
        self.advance(); // unit
        let unit_name = self.advance().value;
        let version = self.advance().value;
        self.advance(); // '{'

        // Reserve constant #0 for unit metadata.
        self.constants_json.push(String::new());

        while self.peek().kind != TokenKind::RBrace && self.peek().kind != TokenKind::Eof {
            let kw = self.advance().value;
            match kw.as_str() {
                "signal" => {
                    let name = self.advance().value;
                    self.advance(); // ':'
                    let modality = self.advance().value;
                    self.advance(); // 'from'
                    let source_id = self.advance().value;
                    let cls = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpRegSig,
                        format!(
                            "{{\"classification\":{},\"modality\":{},\"name\":{},\"source_id\":{}}}",
                            json_escape(&cls),
                            json_escape(&modality),
                            json_escape(&name),
                            json_escape(&source_id)
                        ),
                    );
                }
                "claim" => {
                    let name = self.advance().value;
                    self.advance(); // ':='
                    let prop = self.advance().value;
                    self.advance(); // 'state'
                    let state = self.advance().value;
                    self.advance(); // 'from'
                    let sources = self.parse_list();
                    self.advance(); // 'conf'
                    let conf_tok = self.advance();
                    let conf_json = if conf_tok.value == "uncalibrated" {
                        "null".to_string()
                    } else {
                        json_number(&conf_tok.value)?
                    };
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpNewClm,
                        format!(
                            "{{\"confidence\":{},\"epistemic_state\":{},\"name\":{},\"proposition\":{},\"sources\":{}}}",
                            conf_json,
                            json_escape(&state),
                            json_escape(&name),
                            json_escape(&prop),
                            json_str_array(&sources)
                        ),
                    );
                }
                "affect" => {
                    let name = self.advance().value;
                    self.advance(); // ':='
                    self.advance(); // '('
                    let mut pairs: Vec<(String, String)> = Vec::new();
                    while self.peek().kind != TokenKind::RParen {
                        let axis = self.advance().value;
                        self.advance(); // '='
                        let val = json_number(&self.advance().value)?;
                        pairs.push((axis, val));
                        if self.peek().kind == TokenKind::Comma {
                            self.advance();
                        }
                    }
                    self.advance(); // ')'
                    self.advance(); // 'on'
                    let target = self.advance().value;
                    self.advance(); // ';'
                    pairs.sort_by(|a, b| a.0.cmp(&b.0));
                    let comp_str = pairs
                        .iter()
                        .map(|(k, v)| format!("{}:{}", json_escape(k), v))
                        .collect::<Vec<_>>()
                        .join(",");
                    self.push_op(
                        DclOpcode::OpSetAff,
                        format!(
                            "{{\"components\":{{{}}},\"name\":{},\"target\":{}}}",
                            comp_str,
                            json_escape(&name),
                            json_escape(&target)
                        ),
                    );
                }
                "verify" => {
                    let clm = self.advance().value;
                    self.advance(); // 'via'
                    let proc = self.advance().value;
                    self.advance(); // 'using'
                    let evs = self.parse_list();
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpVerClm,
                        format!(
                            "{{\"claim_name\":{},\"evidence_names\":{},\"procedure\":{}}}",
                            json_escape(&clm),
                            json_str_array(&evs),
                            json_escape(&proc)
                        ),
                    );
                }
                "propose" => {
                    let name = self.advance().value;
                    self.advance(); // 'outcome'
                    let out = self.advance().value;
                    self.advance(); // 'when'
                    let when = self.advance().value;
                    self.advance(); // 'risk'
                    let risk = self.advance().value;
                    self.advance(); // 'evidence'
                    let evs = self.parse_list();
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpPropose,
                        format!(
                            "{{\"evidence_names\":{},\"goal_name\":{},\"outcome\":{},\"risk_class\":{},\"when_condition\":{}}}",
                            json_str_array(&evs),
                            json_escape(&name),
                            json_escape(&out),
                            json_escape(&risk),
                            json_escape(&when)
                        ),
                    );
                }
                "command" => {
                    let name = self.advance().value;
                    self.advance(); // 'cap'
                    let cap = self.advance().value;
                    self.advance(); // 'on'
                    let tgt = self.advance().value;
                    self.advance(); // 'risk'
                    let risk = self.advance().value;
                    self.advance(); // 'approval'
                    let app_tok = self.advance();
                    let app_json = if app_tok.kind == TokenKind::Ident && app_tok.value == "none" {
                        "null".to_string()
                    } else {
                        json_escape(&app_tok.value)
                    };
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpStgCmd,
                        format!(
                            "{{\"approval_ref\":{},\"capability\":{},\"command_name\":{},\"risk_class\":{},\"target\":{}}}",
                            app_json,
                            json_escape(&cap),
                            json_escape(&name),
                            json_escape(&risk),
                            json_escape(&tgt)
                        ),
                    );
                }
                "memory" => {
                    let name = self.advance().value;
                    self.advance(); // 'class'
                    let mc = self.advance().value;
                    self.advance(); // 'scope'
                    let sc = self.advance().value;
                    self.advance(); // 'important'
                    let imp = self.advance().value;
                    self.advance(); // ':='
                    let content = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpIngMem,
                        format!(
                            "{{\"content\":{},\"important\":{},\"memory_class\":{},\"name\":{},\"scope\":{}}}",
                            json_escape(&content),
                            imp,
                            json_escape(&mc),
                            json_escape(&name),
                            json_escape(&sc)
                        ),
                    );
                }
                "reflex" => {
                    let name = self.advance().value;
                    self.advance(); // 'on'
                    let tr = self.advance().value;
                    self.advance(); // 'limit'
                    let lim = json_number(&self.advance().value)?;
                    self.advance(); // 'cap'
                    let cap = self.advance().value;
                    self.advance(); // 'risk'
                    let risk = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpRegRfx,
                        format!(
                            "{{\"capability\":{},\"limit\":{},\"name\":{},\"risk_class\":{},\"trigger\":{}}}",
                            json_escape(&cap),
                            lim,
                            json_escape(&name),
                            json_escape(&risk),
                            json_escape(&tr)
                        ),
                    );
                }
                "sandbox" => {
                    let name = self.advance().value;
                    self.advance(); // 'branch'
                    let br = self.advance().value;
                    self.advance(); // 'cpu'
                    let cpu = json_number(&self.advance().value)?;
                    self.advance(); // 'mem'
                    let mem = json_number(&self.advance().value)?;
                    self.advance(); // 'net'
                    let net = self.advance().value;
                    self.advance(); // 'release_gate'
                    let gate = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpNewSbx,
                        format!(
                            "{{\"branch\":{},\"cpu_limit\":{},\"mem_limit\":{},\"name\":{},\"net_policy\":{},\"release_gate\":{}}}",
                            json_escape(&br),
                            cpu,
                            mem,
                            json_escape(&name),
                            json_escape(&net),
                            json_escape(&gate)
                        ),
                    );
                }
                "node" => {
                    let name = self.advance().value;
                    self.advance(); // 'class'
                    let nc = self.advance().value;
                    self.advance(); // 'declare'
                    let decl = self.parse_list();
                    self.advance(); // 'grant'
                    let grant = self.parse_list();
                    self.advance(); // 'trust'
                    let tr = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpRegNod,
                        format!(
                            "{{\"declared_caps\":{},\"granted_caps\":{},\"name\":{},\"node_class\":{},\"trust_status\":{}}}",
                            json_str_array(&decl),
                            json_str_array(&grant),
                            json_escape(&name),
                            json_escape(&nc),
                            json_escape(&tr)
                        ),
                    );
                }
                "abstain" => {
                    let name = self.advance().value;
                    self.advance(); // 'when'
                    let w = self.advance().value;
                    self.advance(); // 'reason'
                    let r = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpAbstain,
                        format!(
                            "{{\"missing_evidence\":{},\"name\":{},\"reason\":{}}}",
                            json_escape(&w),
                            json_escape(&name),
                            json_escape(&r)
                        ),
                    );
                }
                "use" => {
                    let u = self.advance().value;
                    self.advance(); // 'as'
                    let alias = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpUseMod,
                        format!(
                            "{{\"alias\":{},\"unit_name\":{}}}",
                            json_escape(&alias),
                            json_escape(&u)
                        ),
                    );
                }
                "route" => {
                    let name = self.advance().value;
                    self.advance(); // 'from'
                    let src = self.advance().value;
                    self.advance(); // 'to'
                    let tgt = self.advance().value;
                    let cls = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpRoute,
                        format!(
                            "{{\"classification\":{},\"name\":{},\"source_name\":{},\"target_unit\":{}}}",
                            json_escape(&cls),
                            json_escape(&name),
                            json_escape(&src),
                            json_escape(&tgt)
                        ),
                    );
                }
                "guard" => {
                    let name = self.advance().value;
                    self.advance(); // 'when'
                    let clm = self.advance().value;
                    self.advance(); // 'is'
                    let st = self.advance().value;
                    self.advance(); // 'then'
                    let act = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpGuard,
                        format!(
                            "{{\"action_name\":{},\"claim_name\":{},\"expected_state\":{},\"name\":{}}}",
                            json_escape(&act),
                            json_escape(&clm),
                            json_escape(&st),
                            json_escape(&name)
                        ),
                    );
                }
                "agent" => {
                    let name = self.advance().value;
                    self.advance(); // 'role'
                    let role = self.advance().value;
                    self.advance(); // 'cap'
                    let caps = self.parse_list();
                    self.advance(); // 'budget'
                    let budget = json_number(&self.advance().value)?;
                    self.advance(); // 'sandbox'
                    let sbx = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpRegAgt,
                        format!(
                            "{{\"budget\":{},\"capabilities\":{},\"name\":{},\"role\":{},\"sandbox\":{}}}",
                            budget,
                            json_str_array(&caps),
                            json_escape(&name),
                            json_escape(&role),
                            json_escape(&sbx)
                        ),
                    );
                }
                "delegate" => {
                    let name = self.advance().value;
                    self.advance(); // 'to'
                    let agt = self.advance().value;
                    self.advance(); // 'task'
                    let task = self.advance().value;
                    self.advance(); // 'evidence'
                    let evs = self.parse_list();
                    self.advance(); // 'risk'
                    let risk = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpDelegate,
                        format!(
                            "{{\"agent_name\":{},\"evidence_names\":{},\"name\":{},\"risk_class\":{},\"task\":{}}}",
                            json_escape(&agt),
                            json_str_array(&evs),
                            json_escape(&name),
                            json_escape(&risk),
                            json_escape(&task)
                        ),
                    );
                }
                "dispute" => {
                    let name = self.advance().value;
                    self.advance(); // 'between'
                    let pair = self.parse_list();
                    self.advance(); // 'reason'
                    let reason = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpDispute,
                        format!(
                            "{{\"claim_a\":{},\"claim_b\":{},\"name\":{},\"reason\":{}}}",
                            json_escape(&pair[0]),
                            json_escape(&pair[1]),
                            json_escape(&name),
                            json_escape(&reason)
                        ),
                    );
                }
                "recall" => {
                    let name = self.advance().value;
                    self.advance(); // 'from'
                    let sc = self.advance().value;
                    self.advance(); // 'class'
                    let mc = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpRecall,
                        format!(
                            "{{\"memory_class\":{},\"name\":{},\"scope\":{}}}",
                            json_escape(&mc),
                            json_escape(&name),
                            json_escape(&sc)
                        ),
                    );
                }
                "plan" => {
                    let name = self.advance().value;
                    self.advance(); // 'goal'
                    let goal = self.advance().value;
                    self.advance(); // 'steps'
                    let steps = self.parse_list();
                    self.advance(); // 'rollback'
                    let rb = self.advance().value;
                    self.advance(); // 'risk'
                    let risk = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpPlan,
                        format!(
                            "{{\"goal_name\":{},\"name\":{},\"risk_class\":{},\"rollback\":{},\"steps\":{}}}",
                            json_escape(&goal),
                            json_escape(&name),
                            json_escape(&risk),
                            json_escape(&rb),
                            json_str_array(&steps)
                        ),
                    );
                }
                "revoke" => {
                    let name = self.advance().value;
                    self.advance(); // 'target'
                    let tgt = self.advance().value;
                    self.advance(); // 'reason'
                    let reason = self.advance().value;
                    self.advance(); // 'authority'
                    let auth = self.advance().value;
                    self.advance(); // ';'
                    self.push_op(
                        DclOpcode::OpRevoke,
                        format!(
                            "{{\"authority\":{},\"name\":{},\"reason\":{},\"target_name\":{}}}",
                            json_escape(&auth),
                            json_escape(&name),
                            json_escape(&reason),
                            json_escape(&tgt)
                        ),
                    );
                }
                "reflect" => {
                    let name = self.advance().value;
                    self.advance(); // 'on'
                    let clm = self.advance().value;
                    self.advance(); // 'affect'
                    self.advance(); // '('
                    let mut pairs: Vec<(String, String)> = Vec::new();
                    while self.peek().kind != TokenKind::RParen {
                        let k = self.advance().value;
                        self.advance(); // '='
                        let v = json_number(&self.advance().value)?;
                        pairs.push((k, v));
                        if self.peek().kind == TokenKind::Comma {
                            self.advance();
                        }
                    }
                    self.advance(); // ')'
                    self.advance(); // 'summary'
                    let summary = self.advance().value;
                    self.advance(); // ';'
                    pairs.sort_by(|a, b| a.0.cmp(&b.0));
                    let comps: Vec<String> = pairs.iter().map(|(k, v)| format!("{}:{}", json_escape(k), v)).collect();
                    self.push_op(
                        DclOpcode::OpReflect,
                        format!(
                            "{{\"claim_name\":{},\"components\":{{{}}},\"name\":{},\"summary\":{}}}",
                            json_escape(&clm),
                            comps.join(","),
                            json_escape(&name),
                            json_escape(&summary)
                        ),
                    );
                }
                other => return Err(format!("Compiler cannot lower unknown statement '{}'", other)),
            }
        }

        // Append OP_HALT referencing metadata #0.
        self.opcodes.push((DclOpcode::OpHalt, 0));

        // Compute deterministic digest of lowered constants for metadata #0.
        let inner = self.constants_json[1..].join(",");
        let ir_digest = hex_encode(&sha256(inner.as_bytes()));
        self.constants_json[0] = format!(
            "{{\"ir_digest\":{},\"unit_name\":{},\"unit_version\":{}}}",
            json_escape(&ir_digest),
            json_escape(&unit_name),
            json_escape(&version)
        );

        let const_pool = format!("[{}]", self.constants_json.join(","));
        let const_bytes = const_pool.as_bytes();

        let mut code_bytes = Vec::with_capacity(self.opcodes.len() * 3);
        for &(op, idx) in &self.opcodes {
            code_bytes.push(op as u8);
            code_bytes.extend_from_slice(&idx.to_be_bytes());
        }

        let mut body = Vec::new();
        body.extend_from_slice(DCB_MAGIC);
        body.push(3);
        body.push(0);
        body.extend_from_slice(&(const_bytes.len() as u32).to_be_bytes());
        body.extend_from_slice(const_bytes);
        body.extend_from_slice(&(code_bytes.len() as u32).to_be_bytes());
        body.extend_from_slice(&code_bytes);

        if body.len() + 32 > MAX_DCB_BYTES { return Err("Bytecode exceeds the development profile size limit.".into()); }
        let digest = sha256(&body);
        body.extend_from_slice(&digest);
        Ok(body)
    }
}

pub fn compile_dcog_to_dcb(source: &str) -> Result<Vec<u8>, String> {
    // 1. Run full static type & governance validation (DCL-G-01..12).
    let summary = check_dcl_source(source)?;
    if summary.statement_count > 65535 { return Err("Too many DCL statements.".into()); }
    // 2. Emit sealed DCLB/3.0 bytecode.
    let tokens = tokenize(source)?;
    let mut emitter = Emitter::new(tokens);
    let blob = emitter.emit_unit()?;
    crate::dcb::decode_dcb(&blob)?;
    Ok(blob)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::vm::verify_and_run_dcb;

    #[test]
    fn test_native_rust_compile_and_run_dcog() {
        let src = r#"
            unit native_demo v0.3.0 {
                signal s1 : telemetry from "hd-dots:node:n1" @internal;
                claim c1 := "Temp 88C" state observed from [s1] conf 0.9;
                affect a1 := (V=-0.5, R=0.8, I=0.9, N=0.3, S=0.7) on c1;
                propose p1 outcome "Cool" when "Temp < 70C" risk R1 evidence [c1];
                guard g1 when c1 is observed then p1;
            }
        "#;
        let dcb = compile_dcog_to_dcb(src).expect("native Rust compile must succeed");
        let rep = verify_and_run_dcb(&dcb).expect("native Rust VM must execute compiled .dcb");
        assert!(rep.halted_cleanly);
        assert_eq!(rep.summary.e_bank_claims, 1);
        assert_eq!(rep.summary.a_bank_affects, 1);
        assert_eq!(rep.summary.g_bank_guards, 1);
    }
}
