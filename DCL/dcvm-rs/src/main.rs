use std::env;
use std::fs;
use std::process;

use dcvm_rs::bundle::boot_dcogm_bundle;
use dcvm_rs::compiler::compile_dcog_to_dcb;
use dcvm_rs::dcb::disassemble_dcb;
use dcvm_rs::lexer::tokenize;
use dcvm_rs::parser::check_dcl_source;
use dcvm_rs::vm::verify_and_run_dcb;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        eprintln!("Usage: dcvm-rs <compile|disasm|verify|lex|check|boot> <path> [-o <out.dcb>]");
        process::exit(2);
    }

    let cmd = args[1].as_str();
    let path = &args[2];
    if cmd == "boot" {
        let bundle = match fs::read(path) {
            Ok(b) => b,
            Err(e) => {
                eprintln!("Failed to read '{}': {}", path, e);
                process::exit(1);
            }
        };
        match boot_dcogm_bundle(&bundle) {
            Ok(rep) => {
                println!(
                    "DCVM-RS BOOT OK v{}.{} units={} total_ops={} sha256={}...",
                    rep.version.0,
                    rep.version.1,
                    rep.unit_count,
                    rep.total_instructions,
                    &rep.bundle_sha256[..16]
                );
                return;
            }
            Err(e) => {
                eprintln!("Boot error: {}", e);
                process::exit(1);
            }
        }
    }
    if cmd == "compile" {
        if args.len() < 5 || args[3] != "-o" {
            eprintln!("Usage: dcvm-rs compile <in.dcog> -o <out.dcb>");
            process::exit(2);
        }
        let out_path = &args[4];
        let src = match fs::read_to_string(path) {
            Ok(s) => s,
            Err(e) => {
                eprintln!("Failed to read '{}': {}", path, e);
                process::exit(1);
            }
        };
        match compile_dcog_to_dcb(&src) {
            Ok(dcb) => {
                if let Err(e) = fs::write(out_path, &dcb) {
                    eprintln!("Failed to write '{}': {}", out_path, e);
                    process::exit(1);
                }
                println!("DCVM-RS COMPILE OK {} -> {} ({} bytes)", path, out_path, dcb.len());
                return;
            }
            Err(e) => {
                eprintln!("Compile error: {}", e);
                process::exit(1);
            }
        }
    }
    if cmd == "lex" || cmd == "check" {
        let src = match fs::read_to_string(path) {
            Ok(s) => s,
            Err(e) => {
                eprintln!("Failed to read '{}': {}", path, e);
                process::exit(1);
            }
        };
        if cmd == "lex" {
            match tokenize(&src) {
                Ok(toks) => {
                    println!("DCVM-RS LEX OK file={} tokens={}", path, toks.len());
                    return;
                }
                Err(e) => {
                    eprintln!("Lex error: {}", e);
                    process::exit(1);
                }
            }
        }
        match check_dcl_source(&src) {
            Ok(sum) => {
                println!(
                    "DCVM-RS CHECK OK unit={} v{} stmts={} symbols={}",
                    sum.unit_name, sum.version, sum.statement_count, sum.symbol_count
                );
                return;
            }
            Err(e) => {
                eprintln!("Check error: {}", e);
                process::exit(1);
            }
        }
    }
    let blob = match fs::read(path) {
        Ok(b) => b,
        Err(e) => {
            eprintln!("Failed to read '{}': {}", path, e);
            process::exit(1);
        }
    };

    match cmd {
        "disasm" => match disassemble_dcb(&blob) {
            Ok(lines) => {
                for line in lines {
                    println!("{}", line);
                }
            }
            Err(e) => {
                eprintln!("Disasm error: {}", e);
                process::exit(1);
            }
        },
        "verify" => match verify_and_run_dcb(&blob) {
            Ok(rep) => {
                println!(
                    "DCVM-RS OK v{}.{} ops={} claims={} affects={} guards={} memories={} sha256={}...",
                    rep.version.0,
                    rep.version.1,
                    rep.instructions_executed,
                    rep.summary.e_bank_claims,
                    rep.summary.a_bank_affects,
                    rep.summary.g_bank_guards,
                    rep.summary.m_bank_memories,
                    &rep.dcb_sha256[..16]
                );
            }
            Err(e) => {
                eprintln!("Verify error: {}", e);
                process::exit(1);
            }
        },
        other => {
            eprintln!("Unknown subcommand '{}'. Use 'disasm' or 'verify'.", other);
            process::exit(2);
        }
    }
}
