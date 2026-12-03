//! Native Rust Stage-1 Lexer for `.dcog` source files (zero external crates).

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TokenKind {
    Ident,
    StringLit,
    Number,
    Version,
    Classif,
    LBrace,
    RBrace,
    LBracket,
    RBracket,
    LParen,
    RParen,
    Colon,
    Assign, // :=
    Equals, // =
    Comma,
    Semicolon,
    Eof,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Token {
    pub kind: TokenKind,
    pub value: String,
    pub line: usize,
    pub column: usize,
}

pub fn tokenize(source: &str) -> Result<Vec<Token>, String> {
    let chars: Vec<char> = source.chars().collect();
    let n = chars.len();
    let mut i = 0usize;
    let mut line = 1usize;
    let mut col = 1usize;
    let mut tokens = Vec::new();

    let advance = |i: &mut usize, line: &mut usize, col: &mut usize, count: usize| {
        for _ in 0..count {
            if chars[*i] == '\n' {
                *line += 1;
                *col = 1;
            } else {
                *col += 1;
            }
            *i += 1;
        }
    };

    while i < n {
        let ch = chars[i];
        if matches!(ch, ' ' | '\t' | '\r' | '\n') {
            advance(&mut i, &mut line, &mut col, 1);
            continue;
        }
        if ch == '#' {
            while i < n && chars[i] != '\n' {
                advance(&mut i, &mut line, &mut col, 1);
            }
            continue;
        }

        let (start_line, start_col) = (line, col);

        if ch == ':' && i + 1 < n && chars[i + 1] == '=' {
            tokens.push(Token {
                kind: TokenKind::Assign,
                value: ":=".into(),
                line: start_line,
                column: start_col,
            });
            advance(&mut i, &mut line, &mut col, 2);
            continue;
        }

        let single = match ch {
            '{' => Some(TokenKind::LBrace),
            '}' => Some(TokenKind::RBrace),
            '[' => Some(TokenKind::LBracket),
            ']' => Some(TokenKind::RBracket),
            '(' => Some(TokenKind::LParen),
            ')' => Some(TokenKind::RParen),
            ':' => Some(TokenKind::Colon),
            '=' => Some(TokenKind::Equals),
            ',' => Some(TokenKind::Comma),
            ';' => Some(TokenKind::Semicolon),
            _ => None,
        };
        if let Some(kind) = single {
            tokens.push(Token {
                kind,
                value: ch.to_string(),
                line: start_line,
                column: start_col,
            });
            advance(&mut i, &mut line, &mut col, 1);
            continue;
        }

        if ch == '@' {
            advance(&mut i, &mut line, &mut col, 1);
            let mut buf = String::new();
            while i < n && (chars[i].is_alphanumeric() || chars[i] == '_') {
                buf.push(chars[i]);
                advance(&mut i, &mut line, &mut col, 1);
            }
            if buf.is_empty() {
                return Err(format!("Lex error at {}:{}: expected classification after '@'", start_line, start_col));
            }
            tokens.push(Token {
                kind: TokenKind::Classif,
                value: buf,
                line: start_line,
                column: start_col,
            });
            continue;
        }

        if ch == '"' {
            advance(&mut i, &mut line, &mut col, 1);
            let mut buf = String::new();
            while i < n && chars[i] != '"' {
                if chars[i] == '\\' && i + 1 < n {
                    advance(&mut i, &mut line, &mut col, 1);
                    let esc = match chars[i] {
                        '"' => '"',
                        '\\' => '\\',
                        'n' => '\n',
                        't' => '\t',
                        other => other,
                    };
                    buf.push(esc);
                    advance(&mut i, &mut line, &mut col, 1);
                } else if chars[i] == '\n' {
                    return Err(format!("Lex error at {}:{}: unterminated string", start_line, start_col));
                } else {
                    buf.push(chars[i]);
                    advance(&mut i, &mut line, &mut col, 1);
                }
            }
            if i >= n {
                return Err(format!("Lex error at {}:{}: unterminated string", start_line, start_col));
            }
            advance(&mut i, &mut line, &mut col, 1);
            tokens.push(Token {
                kind: TokenKind::StringLit,
                value: buf,
                line: start_line,
                column: start_col,
            });
            continue;
        }

        if ch.is_ascii_digit() || (ch == '-' && i + 1 < n && chars[i + 1].is_ascii_digit()) {
            let mut buf = String::new();
            if ch == '-' {
                buf.push(ch);
                advance(&mut i, &mut line, &mut col, 1);
            }
            let mut dot_seen = false;
            while i < n && (chars[i].is_ascii_digit() || (chars[i] == '.' && !dot_seen)) {
                if chars[i] == '.' {
                    dot_seen = true;
                }
                buf.push(chars[i]);
                advance(&mut i, &mut line, &mut col, 1);
            }
            tokens.push(Token {
                kind: TokenKind::Number,
                value: buf,
                line: start_line,
                column: start_col,
            });
            continue;
        }

        if ch == 'v' && i + 1 < n && chars[i + 1].is_ascii_digit() {
            let mut look = i + 1;
            while look < n && (chars[look].is_ascii_digit() || chars[look] == '.') {
                look += 1;
            }
            if !(look < n && (chars[look].is_alphabetic() || chars[look] == '_' || chars[look] == '-')) {
                advance(&mut i, &mut line, &mut col, 1);
                let mut buf = String::new();
                while i < n && (chars[i].is_ascii_digit() || chars[i] == '.') {
                    buf.push(chars[i]);
                    advance(&mut i, &mut line, &mut col, 1);
                }
                tokens.push(Token {
                    kind: TokenKind::Version,
                    value: buf,
                    line: start_line,
                    column: start_col,
                });
                continue;
            }
        }

        if ch.is_alphabetic() || ch == '_' {
            let mut buf = String::new();
            while i < n && (chars[i].is_alphanumeric() || chars[i] == '_' || chars[i] == '-') {
                buf.push(chars[i]);
                advance(&mut i, &mut line, &mut col, 1);
            }
            tokens.push(Token {
                kind: TokenKind::Ident,
                value: buf,
                line: start_line,
                column: start_col,
            });
            continue;
        }

        return Err(format!("Lex error at {}:{}: unexpected char '{}'", start_line, start_col, ch));
    }

    tokens.push(Token {
        kind: TokenKind::Eof,
        value: String::new(),
        line,
        column: col,
    });
    Ok(tokens)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_rust_lexer_tokenizes_dcl_unit() {
        let src = r#"
            # comment
            unit demo v0.3.0 {
                signal s1 : telemetry from "hd-dots:node:n1" @internal;
                claim c1 := "ok" state observed from [s1] conf 0.9;
            }
        "#;
        let toks = tokenize(src).expect("should tokenize");
        assert_eq!(toks[0].kind, TokenKind::Ident);
        assert_eq!(toks[0].value, "unit");
        assert_eq!(toks[2].kind, TokenKind::Version);
        assert_eq!(toks[2].value, "0.3.0");
        assert!(toks.iter().any(|t| t.kind == TokenKind::Classif && t.value == "internal"));
        assert!(toks.iter().any(|t| t.kind == TokenKind::Assign));
        assert_eq!(toks.last().unwrap().kind, TokenKind::Eof);
    }
}
