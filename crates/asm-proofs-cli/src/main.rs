use std::{env, error::Error, fs};

use asm_proofs_core::{
    ASSEMBLY_SCHEMA, AuditStatus, AssemblyClaim, EVIDENCE_SCHEMA, EvidenceClaim, Hash32,
    SCHEMA_VERSION,
};
use serde::Deserialize;
use serde_json::json;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Bundle {
    schema_version: u32,
    assembly: AssemblyClaim,
    assembly_commitment: Hash32,
    evidence: EvidenceClaim,
    evidence_digest: Hash32,
}

fn verify(bundle: &Bundle, require_auto_approval: bool) -> Result<bool, Box<dyn Error>> {
    if bundle.schema_version != SCHEMA_VERSION {
        return Err("unsupported bundle schema version".into());
    }
    if ASSEMBLY_SCHEMA != "asm-proofs.assembly.v1"
        || EVIDENCE_SCHEMA != "asm-proofs.evidence.v1"
    {
        return Err("unsupported claim schema".into());
    }
    if bundle.assembly.commitment()? != bundle.assembly_commitment {
        return Err("assembly commitment mismatch".into());
    }
    if bundle.evidence.digest()? != bundle.evidence_digest {
        return Err("evidence digest mismatch".into());
    }
    for artifact in &bundle.evidence.artifacts {
        artifact.validate()?;
    }

    let auto_approvable = match bundle.evidence.audit_status {
        AuditStatus::Accepted => {
            bundle.evidence.validate_default_policy()?;
            true
        }
        AuditStatus::ReviewRequired => false,
    };
    if require_auto_approval && !auto_approvable {
        return Err("bundle is not auto-approvable".into());
    }
    Ok(auto_approvable)
}

fn main() -> Result<(), Box<dyn Error>> {
    let arguments: Vec<String> = env::args().skip(1).collect();
    if arguments.len() < 2
        || arguments.len() > 3
        || arguments[0] != "verify"
        || (arguments.len() == 3 && arguments[2] != "--require-auto-approval")
    {
        return Err("usage: asm-proofs-cli verify BUNDLE [--require-auto-approval]".into());
    }
    let require_auto_approval = arguments.len() == 3;
    let bundle: Bundle = serde_json::from_slice(&fs::read(&arguments[1])?)?;
    let auto_approvable = verify(&bundle, require_auto_approval)?;
    let audit_status = serde_json::to_value(&bundle.evidence.audit_status)?;
    println!(
        "{}",
        json!({
            "assembly_commitment": bundle.assembly_commitment,
            "evidence_digest": bundle.evidence_digest,
            "audit_status": audit_status,
            "auto_approvable": auto_approvable,
        })
    );
    Ok(())
}
