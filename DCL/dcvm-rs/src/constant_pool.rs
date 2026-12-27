//! Bounded, dependency-free reader for the DCLB/3.0 JSON operand pool.
//! Reconstructs DCL source solely for native parser/governance admission.
//! Never executes arbitrary source or grants capabilities.
use std::collections::BTreeMap;
use crate::dcb::DclOpcode;
use crate::lexer::{tokenize, TokenKind};
use crate::parser::check_dcl_source;

#[derive(Debug)]
pub(crate) enum Json {
    Null, Bool(bool), Num(f64), Str(String), Arr(Vec<Json>), Obj(BTreeMap<String, Json>),
}

struct Reader { chars: Vec<char>, i: usize }
impl Reader {
    fn next(&mut self) -> Option<char> {
        let c = self.chars.get(self.i).copied();
        if c.is_some() { self.i += 1; }
        c
    }
    fn peek(&self) -> Option<char> { self.chars.get(self.i).copied() }
    fn ws(&mut self) { while matches!(self.peek(), Some(' ' | '\n' | '\r' | '\t')) { self.i += 1; } }
    fn eat(&mut self, c: char) -> bool { self.ws(); if self.peek() == Some(c) { self.i += 1; true } else { false } }
    fn require(&mut self, c: char) -> Result<(), String> {
        if self.eat(c) { Ok(()) } else { Err(format!("Constant pool JSON expected '{}'.", c)) }
    }
    fn hex4(&mut self) -> Result<u32, String> {
        let mut n = 0;
        for _ in 0..4 {
            n = n * 16 + self.next().and_then(|c| c.to_digit(16)).ok_or("Invalid JSON Unicode escape.")?;
        }
        Ok(n)
    }
    fn string(&mut self) -> Result<String, String> {
        self.require('"')?;
        let mut out = String::new();
        loop {
            match self.next().ok_or("Unterminated JSON string.")? {
                '"' => return Ok(out),
                '\\' => match self.next().ok_or("Incomplete JSON escape.")? {
                    '"' => out.push('"'), '\\' => out.push('\\'), '/' => out.push('/'),
                    'b' => out.push('\u{8}'), 'f' => out.push('\u{c}'),
                    'n' => out.push('\n'), 'r' => out.push('\r'), 't' => out.push('\t'),
                    'u' => {
                        let mut n = self.hex4()?;
                        if (0xD800..=0xDBFF).contains(&n) {
                            if self.next() != Some('\\') || self.next() != Some('u') { return Err("Unpaired JSON surrogate.".into()); }
                            let lo = self.hex4()?;
                            if !(0xDC00..=0xDFFF).contains(&lo) { return Err("Unpaired JSON surrogate.".into()); }
                            n = 0x10000 + ((n - 0xD800) << 10) + (lo - 0xDC00);
                        }
                        out.push(char::from_u32(n).ok_or("Invalid JSON code point.")?);
                    }
                    _ => return Err("Invalid JSON escape.".into()),
                },
                c if c < ' ' => return Err("Unescaped JSON control character.".into()),
                c => out.push(c),
            }
        }
    }
    fn digits(&mut self) -> usize {
        let start = self.i;
        while self.peek().is_some_and(|c| c.is_ascii_digit()) { self.i += 1; }
        self.i - start
    }
    fn number(&mut self) -> Result<Json, String> {
        let start = self.i;
        if self.peek() == Some('-') { self.i += 1; }
        if self.peek() == Some('0') { self.i += 1; }
        else if self.digits() == 0 { return Err("Invalid JSON number.".into()); }
        if self.peek() == Some('.') {
            self.i += 1;
            if self.digits() == 0 { return Err("Invalid JSON fraction.".into()); }
        }
        if matches!(self.peek(), Some('e' | 'E')) {
            self.i += 1;
            if matches!(self.peek(), Some('+' | '-')) { self.i += 1; }
            if self.digits() == 0 { return Err("Invalid JSON exponent.".into()); }
        }
        let value = self.chars[start..self.i].iter().collect::<String>().parse::<f64>().map_err(|_| "Invalid JSON number.")?;
        if !value.is_finite() { return Err("Non-finite JSON number.".into()); }
        Ok(Json::Num(value))
    }
    fn literal(&mut self, word: &str, value: Json) -> Result<Json, String> {
        for c in word.chars() { if self.next() != Some(c) { return Err("Invalid JSON literal.".into()); } }
        Ok(value)
    }
    fn value(&mut self, depth: usize) -> Result<Json, String> {
        if depth > 8 { return Err("Constant pool JSON nesting exceeds limit.".into()); }
        self.ws();
        match self.peek() {
            Some('"') => Ok(Json::Str(self.string()?)),
            Some('[') => {
                self.i += 1; let mut v = Vec::new();
                if !self.eat(']') {
                    loop { v.push(self.value(depth + 1)?); if self.eat(']') { break; } self.require(',')?; }
                }
                Ok(Json::Arr(v))
            }
            Some('{') => {
                self.i += 1; let mut v = BTreeMap::new();
                if !self.eat('}') {
                    loop {
                        let k = self.string()?; self.require(':')?;
                        if v.insert(k, self.value(depth + 1)?).is_some() { return Err("Duplicate JSON member.".into()); }
                        if self.eat('}') { break; } self.require(',')?;
                    }
                }
                Ok(Json::Obj(v))
            }
            Some('t') => self.literal("true", Json::Bool(true)),
            Some('f') => self.literal("false", Json::Bool(false)),
            Some('n') => self.literal("null", Json::Null),
            Some('-' | '0'..='9') => self.number(),
            _ => Err("Invalid constant pool JSON value.".into()),
        }
    }
}

fn obj(value: Json) -> Result<BTreeMap<String, Json>, String> {
    if let Json::Obj(v) = value { Ok(v) } else { Err("Constant pool entry must be an object.".into()) }
}
fn string(value: Json) -> Result<String, String> {
    if let Json::Str(v) = value { Ok(v) } else { Err("Expected string operand.".into()) }
}
fn quote(s: &str) -> String {
    // DCL's own escaping rules, distinct from JSON escapes.
    format!("\"{}\"", s.replace('\\', "\\\\").replace('"', "\\\"").replace('\n', "\\n").replace('\t', "\\t"))
}
fn ident(s: String) -> Result<String, String> {
    let ts = tokenize(&s)?;
    if ts.len() == 2 && ts[0].kind == TokenKind::Ident && ts[0].value == s { Ok(s) } else { Err("Invalid DCL identifier operand.".into()) }
}
fn render(value: Json, kind: &str) -> Result<String, String> {
    match (kind, value) {
        ("i", Json::Str(s)) => ident(s),
        ("s", Json::Str(s)) => Ok(quote(&s)),
        ("n", Json::Num(n)) | ("c", Json::Num(n)) => Ok(n.to_string()),
        ("c", Json::Null) => Ok("uncalibrated".into()),
        ("a", Json::Null) => Ok("none".into()),
        ("a", Json::Str(s)) => Ok(quote(&s)),
        ("b", Json::Bool(b)) => Ok(b.to_string()),
        ("il" | "sl", Json::Arr(items)) => {
            let vals = items.into_iter().map(|v| render(v, if kind == "il" {"i"} else {"s"})).collect::<Result<Vec<_>,_>>()?;
            Ok(format!("[{}]", vals.join(",")))
        }
        ("af", Json::Obj(items)) => {
            let mut vals = Vec::new();
            for (key, val) in items { vals.push(format!("{}={}", ident(key)?, render(val,"n")?)); }
            Ok(format!("({})", vals.join(",")))
        }
        _ => Err(format!("Invalid DCL operand type: expected {}.", kind)),
    }
}
fn take(map: &mut BTreeMap<String, Json>, key: &str) -> Result<Json, String> {
    map.remove(key).ok_or_else(|| format!("Missing operand '{}'.", key))
}
fn statement(op: DclOpcode, mut args: BTreeMap<String, Json>) -> Result<String, String> {
    use DclOpcode::*;
    let template = match op {
        OpRegSig => "signal {name:i} : {modality:i} from {source_id:s} @{classification:i};",
        OpNewClm => "claim {name:i} := {proposition:s} state {epistemic_state:i} from {sources:il} conf {confidence:c};",
        OpSetAff => "affect {name:i} := {components:af} on {target:i};",
        OpVerClm => "verify {claim_name:i} via {procedure:s} using {evidence_names:il};",
        OpPropose => "propose {goal_name:i} outcome {outcome:s} when {when_condition:s} risk {risk_class:i} evidence {evidence_names:il};",
        OpStgCmd => "command {command_name:i} cap {capability:s} on {target:s} risk {risk_class:i} approval {approval_ref:a};",
        OpIngMem => "memory {name:i} class {memory_class:i} scope {scope:s} important {important:b} := {content:s};",
        OpRegRfx => "reflex {name:i} on {trigger:s} limit {limit:n} cap {capability:s} risk {risk_class:i};",
        OpNewSbx => "sandbox {name:i} branch {branch:s} cpu {cpu_limit:n} mem {mem_limit:n} net {net_policy:i} release_gate {release_gate:i};",
        OpRegNod => "node {name:i} class {node_class:s} declare {declared_caps:sl} grant {granted_caps:sl} trust {trust_status:i};",
        OpAbstain => "abstain {name:i} when {missing_evidence:s} reason {reason:s};",
        OpUseMod => "use {unit_name:i} as {alias:i};",
        OpRoute => "route {name:i} from {source_name:i} to {target_unit:s} @{classification:i};",
        OpGuard => "guard {name:i} when {claim_name:i} is {expected_state:i} then {action_name:i};",
        OpRegAgt => "agent {name:i} role {role:s} cap {capabilities:sl} budget {budget:n} sandbox {sandbox:i};",
        OpDelegate => "delegate {name:i} to {agent_name:i} task {task:s} evidence {evidence_names:il} risk {risk_class:i};",
        OpDispute => "dispute {name:i} between [{claim_a:i},{claim_b:i}] reason {reason:s};",
        OpRecall => "recall {name:i} from {scope:s} class {memory_class:i};",
        OpPlan => "plan {name:i} goal {goal_name:i} steps {steps:sl} rollback {rollback:s} risk {risk_class:i};",
        OpRevoke => "revoke {name:i} target {target_name:i} reason {reason:s} authority {authority:s};",
        OpReflect => "reflect {name:i} on {claim_name:i} affect {components:af} summary {summary:s};",
        OpHalt => return Err("Unexpected HALT operand.".into()),
    };
    let mut out = String::new(); let mut rest = template;
    while let Some((left, after)) = rest.split_once('{') {
        out.push_str(left);
        let (slot, next) = after.split_once('}').expect("static operand template");
        let (key, kind) = slot.split_once(':').expect("static operand type");
        out.push_str(&render(take(&mut args,key)?,kind)?);
        rest = next;
    }
    out.push_str(rest);
    if !args.is_empty() { return Err("Unexpected fields in DCL operand.".into()); }
    Ok(out)
}

pub(crate) fn validate_pool(text: &str, instructions: &[(DclOpcode, u16)]) -> Result<(String, Vec<String>), String> {
    let mut r = Reader { chars: text.chars().collect(), i: 0 };
    let values = match r.value(0)? { Json::Arr(v) => v, _ => return Err("Expected constant pool array.".into()) };
    r.ws();
    if r.peek().is_some() || values.len() != instructions.len() || values.is_empty() {
        return Err("Constant pool length or trailing JSON invalid.".into());
    }
    let mut iter = values.into_iter();
    let mut meta = obj(iter.next().ok_or("Missing metadata.")?)?;
    let name = ident(string(take(&mut meta, "unit_name")?)?)?;
    let version = string(take(&mut meta, "unit_version")?)?;
    let digest = string(take(&mut meta, "ir_digest")?)?;
    if !meta.is_empty() || version.split('.').count() != 3 || !version.split('.').all(|s| !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit()))
        || digest.len() != 64 || !digest.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
        return Err("Invalid DCL unit metadata.".into());
    }
    let mut source = format!("unit {} v{} {{\n", name, version);
    let mut imports = Vec::new();
    for ((op,_), value) in instructions.iter().zip(iter) {
        let args = obj(value)?;
        if *op == DclOpcode::OpUseMod {
            if let Some(Json::Str(unit)) = args.get("unit_name") { imports.push(unit.clone()); }
        }
        source.push_str(&statement(*op,args)?);
        source.push('\n');
    }
    source.push('}');
    check_dcl_source(&source)?;
    Ok((name, imports))
}
