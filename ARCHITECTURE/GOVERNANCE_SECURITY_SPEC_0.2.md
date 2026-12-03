# HAI ĐẤT DOTS — Governance & Security Specification (`GOVERNANCE_SECURITY_SPEC_0.2`)

- **Version:** `0.2.0`
- **Status:** `SPECIFIED` + `IMPLEMENTED` (Development / Local-First Edge reference; production KMS/HSM & asymmetric Ed25519/X.509 remain tracked under `ODR-004/005/006/007`)
- **Depends On:** `FOUNDATION_SPEC_0.1.md`, `SECURITY/THREAT_MODEL_0.1.md`, `PNS_SPEC_0.1.md`, `DCL 3.0.0`
- **DCL Reference Module:** `SECURITY/governance_security_0_2.dcog`

---

## 1. Security Controls Implemented in `0.2`

1. **Manager MFA (`TotpMfaProvider` — RFC 6238 TOTP):**
   - 6-digit time-based one-time passwords (30s window, ±1 window drift tolerance) with per-window **replay protection** so an OTP cannot be reused.
   - Required for high-risk `R3` command approvals and certificate revocations.
2. **Node PKI & Certificate Revocation List (`InternalPkiAuthority`):**
   - Issues signed `NodeCertificate` records with canonical `subject_id`, validity window (`issued_at` → `expires_at`), and authenticated signature.
   - Supports instant revocation (`revoke_certificate`) into a persistent CRL; revoked or expired certificates fail verification immediately.
3. **Artifact Signing & Integrity Verification (`ArtifactSigner`):**
   - Seals `.dcb`, `.dcogm`, and snapshot blobs with `artifact_sha256`, `signer_id`, `signed_at`, and cryptographic MAC signature.
   - Any 1-byte tampering of the artifact or signature is rejected fail-closed.
4. **MFA-Gated Approval Board (`GovernedApprovalBoard`):**
   - Stages commands with a payload SHA-256 binding hash.
   - `R3` approval requires a valid Manager ID **and** valid TOTP MFA code.
   - Mutating a command payload after approval invalidates the approval binding (`CNS-AC-06`).
5. **Honest Production Boundary:**
   - This `0.2` reference implementation uses zero-dependency stdlib primitives (HMAC-SHA256 / RFC 6238 TOTP) for reproducible local/edge verification. Hardware-backed KMS/HSM asymmetric X.509/Ed25519 keys remain gated on `ODR-005/006/007` before production deployment.
