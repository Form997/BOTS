//! Native Rust Stage-1 `.dcog` Parser & Static Governance Validator (DCL-G-01..DCL-G-18).

use std::collections::{HashMap, HashSet};

use crate::lexer::{tokenize, Token, TokenKind};

#[derive(Debug, Clone)]
pub struct ParsedUnitSummary {
    pub unit_name: String,
    pub version: String,
    pub statement_count: usize,
    pub symbol_count: usize,
}

fn classif_rank(c: &str) -> Option<u8> {
    match c {
        "public" => Some(0),
        "internal" => Some(1),
        "confidential" => Some(2),
        "restricted" => Some(3),
        _ => None,
    }
}

fn is_valid_epistemic(s: &str) -> bool {
    matches!(
        s,
        "observed" | "inferred" | "hypothesized" | "verified" | "disputed" | "superseded" | "revoked"
    )
}

fn is_valid_mem(c: &str) -> bool { matches!(c, "episodic" | "semantic" | "procedural" | "affective") }

fn is_valid_risk(r: &str) -> bool {
    matches!(r, "R0" | "R1" | "R2" | "R3" | "R4")
}

struct Parser {
    tokens: Vec<Token>,
    pos: usize,
    symbols: HashMap<String, &'static str>,
    signal_classif: HashMap<String, String>,
    claim_states: HashMap<String, String>,
    diagnostics: Vec<String>,
}

impl Parser {
    fn new(tokens: Vec<Token>) -> Self {
        Self {
            tokens,
            pos: 0,
            symbols: HashMap::new(),
            signal_classif: HashMap::new(),
            claim_states: HashMap::new(),
            diagnostics: Vec::new(),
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

    fn expect(&mut self, kind: TokenKind, val: Option<&str>) -> Result<Token, String> {
        let tok = self.peek().clone();
        if tok.kind != kind || val.map_or(false, |v| tok.value != v) {
            return Err(format!(
                "Parse error at {}:{}: expected {:?} {:?}, got {:?} '{}'",
                tok.line, tok.column, kind, val, tok.kind, tok.value
            ));
        }
        Ok(self.advance())
    }

    fn declare(&mut self, name: String, ty: &'static str, line: usize) {
        if self.symbols.contains_key(&name) {
            self.diagnostics.push(format!("[DCL-G-01 line {}] Duplicate symbol '{}'", line, name));
        } else {
            self.symbols.insert(name, ty);
        }
    }

    fn parse_ident_list(&mut self) -> Result<Vec<String>, String> {
        self.expect(TokenKind::LBracket, None)?;
        let mut items = Vec::new();
        if self.peek().kind != TokenKind::RBracket {
            items.push(self.expect(TokenKind::Ident, None)?.value);
            while self.peek().kind == TokenKind::Comma {
                self.advance();
                items.push(self.expect(TokenKind::Ident, None)?.value);
            }
        }
        self.expect(TokenKind::RBracket, None)?;
        Ok(items)
    }

    fn parse_string_list(&mut self) -> Result<Vec<String>, String> {
        self.expect(TokenKind::LBracket, None)?;
        let mut items = Vec::new();
        if self.peek().kind != TokenKind::RBracket {
            items.push(self.expect(TokenKind::StringLit, None)?.value);
            while self.peek().kind == TokenKind::Comma {
                self.advance();
                items.push(self.expect(TokenKind::StringLit, None)?.value);
            }
        }
        self.expect(TokenKind::RBracket, None)?;
        Ok(items)
    }

    fn parse_unit(&mut self) -> Result<ParsedUnitSummary, String> {
        self.expect(TokenKind::Ident, Some("unit"))?;
        let unit_name = self.expect(TokenKind::Ident, None)?.value;
        let version = self.expect(TokenKind::Version, None)?.value;
        self.expect(TokenKind::LBrace, None)?;

        let mut stmt_count = 0usize;
        while self.peek().kind != TokenKind::RBrace {
            if self.peek().kind == TokenKind::Eof {
                return Err("Unexpected EOF inside unit block.".into());
            }
            self.parse_statement()?;
            stmt_count += 1;
        }
        self.expect(TokenKind::RBrace, None)?;
        self.expect(TokenKind::Eof, None)?;

        if !self.diagnostics.is_empty() {
            return Err(format!(
                "DCL Governance Validation Failed: {}",
                self.diagnostics.join("; ")
            ));
        }

        Ok(ParsedUnitSummary {
            unit_name,
            version,
            statement_count: stmt_count,
            symbol_count: self.symbols.len(),
        })
    }

    fn parse_statement(&mut self) -> Result<(), String> {
        let kw = self.expect(TokenKind::Ident, None)?;
        let line = kw.line;
        match kw.value.as_str() {
            "signal" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Colon, None)?;
                let _modality = self.expect(TokenKind::Ident, None)?;
                self.expect(TokenKind::Ident, Some("from"))?;
                let _src = self.expect(TokenKind::StringLit, None)?;
                let cls = self.expect(TokenKind::Classif, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if classif_rank(&cls).is_none() {
                    self.diagnostics.push(format!("[DCL-G-02 line {}] Invalid classification '@{}'", line, cls));
                } else {
                    self.signal_classif.insert(name.clone(), cls);
                }
                self.declare(name, "Signal", line);
            }
            "claim" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Assign, None)?;
                let _prop = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("state"))?;
                let st = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("from"))?;
                let sources = self.parse_ident_list()?;
                self.expect(TokenKind::Ident, Some("conf"))?;
                if self.peek().kind == TokenKind::Ident && self.peek().value == "uncalibrated" {
                    self.advance();
                } else {
                    let n = self.expect(TokenKind::Number, None)?.value.parse::<f64>().unwrap_or(f64::NAN);
                    if !(0.0..=1.0).contains(&n) { self.diagnostics.push(format!("[DCL-G-02 line {}] Confidence out of range",line)); }
                }
                self.expect(TokenKind::Semicolon, None)?;
                if !is_valid_epistemic(&st) {
                    self.diagnostics.push(format!("[DCL-G-02 line {}] Unknown epistemic state '{}'", line, st));
                }
                if st == "verified" {
                    self.diagnostics.push(format!("[DCL-G-03 line {}] Claim '{}' cannot be declared directly as verified", line, name));
                }
                if sources.is_empty() { self.diagnostics.push(format!("[DCL-G-02 line {}] Claim needs source",line)); }
                for s in &sources {
                    match self.symbols.get(s) {
                        None => self.diagnostics.push(format!("[DCL-G-02 line {}] Undeclared source '{}'", line, s)),
                        Some(&ty) if ty != "Signal" && ty != "Claim" => {
                            self.diagnostics.push(format!("[DCL-G-04 line {}] Invalid claim source '{}' ({})", line, s, ty));
                        }
                        _ => {}
                    }
                }
                self.claim_states.insert(name.clone(), st);
                self.declare(name, "Claim", line);
            }
            "affect" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Assign, None)?;
                self.expect(TokenKind::LParen, None)?;
                let mut axes = HashSet::new();
                loop {
                    let axis = self.expect(TokenKind::Ident, None)?.value;
                    self.expect(TokenKind::Equals, None)?;
                    let val: f64 = self.expect(TokenKind::Number, None)?.value.parse().unwrap_or(99.0);
                    if !axes.insert(axis.clone()) { return Err("Duplicate affect axis.".into()); }
                    if !matches!(axis.as_str(), "V" | "R" | "I" | "N" | "S") {
                        self.diagnostics.push(format!("[DCL-G-07 line {}] Unknown affect axis '{}'", line, axis));
                    } else if (axis == "V" && !(-1.0..=1.0).contains(&val)) || (axis != "V" && !(0.0..=1.0).contains(&val)) {
                        self.diagnostics.push(format!("[DCL-G-07 line {}] Affect {}={} out of range", line, axis, val));
                    }
                    if self.peek().kind == TokenKind::Comma {
                        self.advance();
                    } else {
                        break;
                    }
                }
                self.expect(TokenKind::RParen, None)?;
                self.expect(TokenKind::Ident, Some("on"))?;
                let target = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if !self.symbols.contains_key(&target) {
                    self.diagnostics.push(format!("[DCL-G-02 line {}] Undeclared affect target '{}'", line, target));
                }
                self.declare(name, "Affect", line);
            }
            "verify" => {
                let clm = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("via"))?;
                let proc = self.expect(TokenKind::StringLit, None)?.value;
                if proc.trim().is_empty() { self.diagnostics.push(format!("[DCL-G-03 line {}] Verification requires a procedure",line)); }
                self.expect(TokenKind::Ident, Some("using"))?;
                let evs = self.parse_ident_list()?;
                self.expect(TokenKind::Semicolon, None)?;
                if self.symbols.get(&clm) != Some(&"Claim") {
                    self.diagnostics.push(format!("[DCL-G-02 line {}] verify target '{}' must be Claim", line, clm));
                }
                if let Some(state) = self.claim_states.get_mut(&clm) {
                    if !matches!(state.as_str(), "inferred" | "hypothesized" | "disputed") {
                        self.diagnostics.push(format!("[DCL-G-03 line {}] Invalid transition to verified",line));
                    } else { *state = "verified".into(); }
                }
                if evs.is_empty() { self.diagnostics.push(format!("[DCL-G-03 line {}] Verify needs evidence",line)); }
                for ev in &evs {
                    match self.symbols.get(ev) {
                        None => self.diagnostics.push(format!("[DCL-G-02 line {}] Undeclared evidence '{}'", line, ev)),
                        Some(&"Affect") => self.diagnostics.push(format!("[DCL-G-04 line {}] Affect '{}' cannot verify claim", line, ev)),
                        Some(&ty) if ty != "Signal" && ty != "Claim" => {
                            self.diagnostics.push(format!("[DCL-G-04 line {}] Invalid evidence '{}' ({})", line, ev, ty));
                        }
                        _ => {}
                    }
                }
            }
            "propose" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("outcome"))?;
                let _out = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("when"))?;
                let _when = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("risk"))?;
                let risk = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("evidence"))?;
                let evs = self.parse_ident_list()?;
                self.expect(TokenKind::Semicolon, None)?;
                if !is_valid_risk(&risk) {
                    self.diagnostics.push(format!("[DCL-G-02 line {}] Invalid risk '{}'", line, risk));
                }
                if evs.is_empty() { self.diagnostics.push(format!("[DCL-G-05 line {}] Proposal needs claim evidence",line)); }
                for ev in &evs {
                    if self.symbols.get(ev) != Some(&"Claim") {
                        self.diagnostics.push(format!("[DCL-G-05 line {}] Proposal evidence '{}' must be Claim", line, ev));
                    }
                }
                self.declare(name, "Proposal", line);
            }
            "command" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("cap"))?;
                let _cap = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("on"))?;
                let _tgt = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("risk"))?;
                let risk = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("approval"))?;
                let approval_none = if self.peek().kind == TokenKind::Ident && self.peek().value == "none" {
                    self.advance();
                    true
                } else {
                    self.expect(TokenKind::StringLit, None)?.value.trim().is_empty()
                };
                self.expect(TokenKind::Semicolon, None)?;
                if !is_valid_risk(&risk) { self.diagnostics.push(format!("[DCL-G-02 line {}] Invalid risk",line)); }
                if risk == "R3" && approval_none {
                    self.diagnostics.push(format!("[DCL-G-06 line {}] R3 command '{}' cannot use approval none", line, name));
                }
                self.declare(name, "Command", line);
            }
            "memory" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("class"))?;
                let mc = self.expect(TokenKind::Ident, None)?.value;
                if !is_valid_mem(&mc) { self.diagnostics.push(format!("[DCL-G-02 line {}] Invalid memory class",line)); }
                self.expect(TokenKind::Ident, Some("scope"))?;
                let _sc = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("important"))?;
                let imp = self.expect(TokenKind::Ident, None)?.value;
                if !matches!(imp.as_str(), "true" | "false") { return Err("Expected boolean literal.".into()); }
                self.expect(TokenKind::Assign, None)?;
                let _content = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Semicolon, None)?;
                self.declare(name, "Memory", line);
            }
            "reflex" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("on"))?;
                let _tr = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("limit"))?;
                let _lim = self.expect(TokenKind::Number, None)?;
                self.expect(TokenKind::Ident, Some("cap"))?;
                let cap = self.expect(TokenKind::StringLit, None)?.value;
                self.expect(TokenKind::Ident, Some("risk"))?;
                let risk = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if risk != "R4" || cap.starts_with("policy.") || cap.starts_with("privilege.") || cap.starts_with("audit.disable") || cap.starts_with("memory.delete") {
                    self.diagnostics.push(format!("[DCL-G-08 line {}] Invalid reflex '{}'", line, name));
                }
                self.declare(name, "Reflex", line);
            }
            "sandbox" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("branch"))?;
                let _br = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("cpu"))?;
                let cpu = self.expect(TokenKind::Number, None)?.value.parse::<f64>().unwrap_or(0.0);
                self.expect(TokenKind::Ident, Some("mem"))?;
                let mem = self.expect(TokenKind::Number, None)?.value.parse::<f64>().unwrap_or(0.0);
                self.expect(TokenKind::Ident, Some("net"))?;
                let net = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("release_gate"))?;
                let gate = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if !cpu.is_finite() || !mem.is_finite() || cpu <= 0.0 || mem <= 0.0 || gate != "manager" || !matches!(net.as_str(), "isolated" | "restricted") {
                    self.diagnostics.push(format!("[DCL-G-09 line {}] Invalid sandbox '{}'", line, name));
                }
                self.declare(name, "Sandbox", line);
            }
            "node" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("class"))?;
                let _nc = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("declare"))?;
                let decl: HashSet<String> = self.parse_string_list()?.into_iter().collect();
                self.expect(TokenKind::Ident, Some("grant"))?;
                let grant: HashSet<String> = self.parse_string_list()?.into_iter().collect();
                self.expect(TokenKind::Ident, Some("trust"))?;
                let tr = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if !grant.is_subset(&decl) || !matches!(tr.as_str(), "active" | "offline" | "quarantined" | "revoked") {
                    self.diagnostics.push(format!("[DCL-G-10 line {}] Node '{}' grant exceeds declare", line, name));
                }
                self.declare(name, "Node", line);
            }
            "abstain" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("when"))?;
                let _w = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("reason"))?;
                let _r = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Semicolon, None)?;
                self.declare(name, "Abstain", line);
            }
            "use" => {
                let _u = self.expect(TokenKind::Ident, None)?;
                self.expect(TokenKind::Ident, Some("as"))?;
                let alias = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                self.declare(alias, "UnitImport", line);
            }
            "route" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("from"))?;
                let src = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("to"))?;
                let _tgt = self.expect(TokenKind::StringLit, None)?;
                let cls = self.expect(TokenKind::Classif, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if !matches!(self.symbols.get(&src), Some(&"Signal") | Some(&"Claim")) || classif_rank(&cls).is_none() { self.diagnostics.push(format!("[DCL-G-11 line {}] Invalid route source or classification",line)); }
                if let (Some(src_cls), Some(dst_r)) = (self.signal_classif.get(&src), classif_rank(&cls)) {
                    if let Some(src_r) = classif_rank(src_cls) {
                        if dst_r < src_r {
                            self.diagnostics.push(format!("[DCL-G-11 line {}] Route '{}' downgrades @{} to @{}", line, name, src_cls, cls));
                        }
                    }
                }
                self.declare(name, "Route", line);
            }
            "guard" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("when"))?;
                let clm = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("is"))?;
                let st = self.expect(TokenKind::Ident, None)?.value;
                if !is_valid_epistemic(&st) { self.diagnostics.push(format!("[DCL-G-12 line {}] Invalid guard state",line)); }
                self.expect(TokenKind::Ident, Some("then"))?;
                let act = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if self.symbols.get(&clm) != Some(&"Claim") {
                    self.diagnostics.push(format!("[DCL-G-12 line {}] Guard '{}' condition must be Claim", line, name));
                }
                if !matches!(self.symbols.get(&act), Some(&"Proposal") | Some(&"Abstain")) {
                    self.diagnostics.push(format!("[DCL-G-12 line {}] Guard '{}' action must be Proposal or Abstain", line, name));
                }
                self.declare(name, "Guard", line);
            }
            "agent" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("role"))?;
                let _role = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("cap"))?;
                let caps = self.parse_string_list()?;
                self.expect(TokenKind::Ident, Some("budget"))?;
                let budget: f64 = self.expect(TokenKind::Number, None)?.value.parse().unwrap_or(0.0);
                self.expect(TokenKind::Ident, Some("sandbox"))?;
                let sbx = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if !budget.is_finite() || budget <= 0.0 || !matches!(sbx.as_str(), "isolated" | "restricted") {
                    self.diagnostics.push(format!("[DCL-G-13 line {}] Invalid agent '{}'", line, name));
                }
                for c in &caps {
                    if c.starts_with("policy.") || c.starts_with("privilege.") || c.starts_with("audit.disable") || c.starts_with("memory.delete") {
                        self.diagnostics.push(format!("[DCL-G-13 line {}] Agent '{}' forbidden cap '{}'", line, name, c));
                    }
                }
                self.declare(name, "Agent", line);
            }
            "delegate" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("to"))?;
                let agt = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("task"))?;
                let _task = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("evidence"))?;
                let evs = self.parse_ident_list()?;
                self.expect(TokenKind::Ident, Some("risk"))?;
                let risk = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if self.symbols.get(&agt) != Some(&"Agent") || !is_valid_risk(&risk) || risk == "R3" || evs.is_empty() {
                    self.diagnostics.push(format!("[DCL-G-14 line {}] Invalid delegate '{}'", line, name));
                }
                for ev in &evs {
                    if self.symbols.get(ev) != Some(&"Claim") {
                        self.diagnostics.push(format!("[DCL-G-14 line {}] Delegate evidence '{}' must be Claim", line, ev));
                    }
                }
                self.declare(name, "Delegation", line);
            }
            "dispute" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("between"))?;
                let pair = self.parse_ident_list()?;
                self.expect(TokenKind::Ident, Some("reason"))?;
                let _reason = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Semicolon, None)?;
                if pair.len() != 2 || pair[0] == pair[1] || self.symbols.get(&pair[0]) != Some(&"Claim") || self.symbols.get(&pair[1]) != Some(&"Claim") {
                    self.diagnostics.push(format!("[DCL-G-15 line {}] Invalid dispute '{}'", line, name));
                }
                for claim in &pair {
                    if let Some(state) = self.claim_states.get_mut(claim) {
                        if matches!(state.as_str(), "observed" | "inferred" | "hypothesized" | "verified") { *state = "disputed".into(); }
                    }
                }
                self.declare(name, "Dispute", line);
            }
            "recall" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("from"))?;
                let _scope = self.expect(TokenKind::StringLit, None)?;
                self.expect(TokenKind::Ident, Some("class"))?;
                let mc = self.expect(TokenKind::Ident, None)?.value;
                if !is_valid_mem(&mc) { self.diagnostics.push(format!("[DCL-G-02 line {}] Invalid memory class",line)); }
                self.expect(TokenKind::Semicolon, None)?;
                self.declare(name, "Recall", line);
            }
            "plan" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("goal"))?;
                let goal = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("steps"))?;
                let steps = self.parse_string_list()?;
                self.expect(TokenKind::Ident, Some("rollback"))?;
                let rb = self.expect(TokenKind::StringLit, None)?.value;
                self.expect(TokenKind::Ident, Some("risk"))?;
                let risk = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if self.symbols.get(&goal) != Some(&"Proposal") || steps.is_empty() || rb.trim().is_empty() || !is_valid_risk(&risk) {
                    self.diagnostics.push(format!("[DCL-G-16 line {}] Invalid plan '{}'", line, name));
                }
                self.declare(name, "Plan", line);
            }
            "revoke" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("target"))?;
                let tgt = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("reason"))?;
                let reason = self.expect(TokenKind::StringLit, None)?.value;
                self.expect(TokenKind::Ident, Some("authority"))?;
                let auth = self.expect(TokenKind::StringLit, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                let valid_tgt = matches!(self.symbols.get(&tgt), Some(&"Claim") | Some(&"Node"));
                let valid_auth = auth.starts_with("hd-dots:manager:") || auth.starts_with("hd-dots:service:");
                if !valid_tgt || reason.trim().is_empty() || !valid_auth {
                    self.diagnostics.push(format!("[DCL-G-17 line {}] Invalid revoke '{}'", line, name));
                }
                self.declare(name, "Revocation", line);
            }
            "reflect" => {
                let name = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("on"))?;
                let clm = self.expect(TokenKind::Ident, None)?.value;
                self.expect(TokenKind::Ident, Some("affect"))?;
                self.expect(TokenKind::LParen, None)?;
                let mut axes = HashSet::new();
                while self.peek().kind != TokenKind::RParen {
                    let k = self.expect(TokenKind::Ident, None)?.value;
                    self.expect(TokenKind::Equals, None)?;
                    let v: f64 = self.expect(TokenKind::Number, None)?.value.parse().unwrap_or(99.0);
                    if !axes.insert(k.clone()) { return Err("Duplicate affect axis.".into()); }
                    let ok = if k == "V" { (-1.0..=1.0).contains(&v) } else { (0.0..=1.0).contains(&v) };
                    if !ok || !matches!(k.as_str(), "V" | "R" | "I" | "N" | "S") {
                        self.diagnostics.push(format!("[DCL-G-18 line {}] Reflect component {}={} out of bounds", line, k, v));
                    }
                    if self.peek().kind == TokenKind::Comma {
                        self.advance();
                    } else { break; }
                }
                self.expect(TokenKind::RParen, None)?;
                self.expect(TokenKind::Ident, Some("summary"))?;
                let summary = self.expect(TokenKind::StringLit, None)?.value;
                self.expect(TokenKind::Semicolon, None)?;
                if self.symbols.get(&clm) != Some(&"Claim") || summary.trim().is_empty() {
                    self.diagnostics.push(format!("[DCL-G-18 line {}] Invalid reflect '{}'", line, name));
                }
                self.declare(name, "Affect", line);
            }
            other => return Err(format!("Unknown DCL keyword '{}' at line {}", other, line)),
        }
        Ok(())
    }
}

pub fn check_dcl_source(source: &str) -> Result<ParsedUnitSummary, String> {
    let tokens = tokenize(source)?;
    let mut parser = Parser::new(tokens);
    parser.parse_unit()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_rust_parser_validates_dcl_unit_and_rejects_governance_violations() {
        let valid = r#"
            unit rust_ok v0.3.0 {
                signal s1 : security from "hd-dots:node:n1" @confidential;
                route r1 from s1 to "hd-dots:unit:audit" @confidential;
                claim c1 := "obs" state observed from [s1] conf 0.9;
                propose p1 outcome "check" when "done" risk R1 evidence [c1];
                guard g1 when c1 is observed then p1;
            }
        "#;
        let summary = check_dcl_source(valid).expect("valid unit must pass");
        assert_eq!(summary.unit_name, "rust_ok");
        assert_eq!(summary.statement_count, 5);

        let bad_r3 = r#"
            unit bad_r3 v0.3.0 {
                command c1 cap "prod.drop" on "db" risk R3 approval none;
            }
        "#;
        let err = check_dcl_source(bad_r3).unwrap_err();
        assert!(err.contains("DCL-G-06"));
    }
}
