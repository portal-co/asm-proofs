mod types;
pub use types::*;

#[cfg(test)]
mod tests {
    use std::collections::BTreeSet;

    use serde_json::Value;

    use super::{
        Artifact, AssemblyClaim, AuditStatus, EvidenceClaim, EvidenceKind, Field, Hash32,
        approval_signature_bytes, canonical_bytes, digest_fields, parse_canonical,
    };

    fn vector() -> Value {
        serde_json::from_str(include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../scripts/test_vectors.json"
        )))
        .unwrap()
    }

    fn vector_fields(vector: &Value) -> (Vec<u8>, Vec<Field>) {
        let domain = hex::decode(vector["domain_hex"].as_str().unwrap()).unwrap();
        let fields = vector["fields"]
            .as_array()
            .unwrap()
            .iter()
            .map(|field| {
                Field::new(
                    field["tag"].as_u64().unwrap() as u16,
                    hex::decode(field["value_hex"].as_str().unwrap()).unwrap(),
                )
            })
            .collect();
        (domain, fields)
    }

    fn evidence() -> EvidenceClaim {
        EvidenceClaim {
            assembly_commitment: Hash32([1; 32]),
            statement_digest: Hash32([2; 32]),
            proof_digest: Hash32([3; 32]),
            image_digest: Hash32([4; 32]),
            model_digest: Hash32([5; 32]),
            kernel_name: "Lean".into(),
            kernel_rev: "eb6cafb7290e8bd5f2937522d8d804f58f02bafc".into(),
            kernel_digest: Hash32([6; 32]),
            theorem: "Example.meets".into(),
            kind: EvidenceKind::Total,
            axioms: BTreeSet::from([
                "Classical.choice".into(),
                "Quot.sound".into(),
                "propext".into(),
            ]),
            artifacts: vec![Artifact::new("proof.lean", Hash32([7; 32]), 123).unwrap()],
            verifier_measurement: "asm-proofs-test".into(),
            trusted_definitions: BTreeSet::from(["Example.meets".into()]),
            audit_status: AuditStatus::Accepted,
        }
    }

    fn assembly() -> AssemblyClaim {
        AssemblyClaim {
            isa: "aarch64".into(),
            model_repo: "https://example.invalid/model.git".into(),
            model_rev: "eb6cafb7290e8bd5f2937522d8d804f58f02bafc".into(),
            model_digest: Hash32([10; 32]),
            decoder_digest: Hash32([11; 32]),
            image_digest: Hash32([12; 32]),
            entry: 0x40000070,
            abi_digest: Hash32([13; 32]),
            contract_digest: Hash32([14; 32]),
            link_policy_digest: Hash32([15; 32]),
            runtime_policy_digest: Hash32([16; 32]),
        }
    }

    #[test]
    fn schema_version_is_v1() {
        assert_eq!(super::SCHEMA_VERSION, 1);
    }

    #[test]
    fn leaf_fixture_has_a_total_scalar_contract() {
        let fixture = include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../fixtures/aarch64/add.s"
        ));
        assert!(fixture.contains("#: fn add [a, b]"));
        assert!(fixture.contains("#:   out    x0: int(a + b)"));
        assert!(fixture.contains("#:   stack  0"));
        assert!(!fixture.contains("partial"));
    }

    #[test]
    fn canonical_vector_matches_python() {
        let vector = vector();
        let (domain, fields) = vector_fields(&vector);
        let canonical = canonical_bytes(&domain, &fields).unwrap();
        assert_eq!(hex::encode(&canonical), vector["canonical_hex"].as_str().unwrap());
        let digest = digest_fields(&domain, &fields).unwrap();
        assert_eq!(digest, Hash32::from_hex(vector["sha3_256"].as_str().unwrap()).unwrap());
        let (parsed_domain, parsed_fields) = parse_canonical(&canonical).unwrap();
        assert_eq!(parsed_domain, domain);
        assert_eq!(parsed_fields, fields);
    }

    #[test]
    fn decoder_rejects_out_of_order_fields_and_trailing_bytes() {
        let fields = vec![Field::new(2, b"b".to_vec()), Field::new(1, b"a".to_vec())];
        assert!(canonical_bytes(b"domain", &fields).is_err());
        let (domain, fields) = vector_fields(&vector());
        let mut canonical = canonical_bytes(&domain, &fields).unwrap();
        canonical.push(0);
        assert!(parse_canonical(&canonical).is_err());
    }

    #[test]
    fn approval_signature_domain_is_33_bytes() {
        let bytes = approval_signature_bytes(Hash32([1; 32]), Hash32([2; 32]));
        assert_eq!(u16::from_be_bytes([bytes[0], bytes[1]]), 33);
        assert_eq!(&bytes[2..35], b"asm-proofs.approval-signature.v1\0");
        assert_eq!(bytes.len(), 2 + 33 + 64);
    }

    #[test]
    fn default_policy_rejects_extra_axioms_and_review() {
        let valid = evidence();
        valid.validate_default_policy().unwrap();

        let mut extra_axiom = valid.clone();
        extra_axiom.axioms.insert("sorryAx".into());
        assert!(extra_axiom.validate_default_policy().is_err());

        let mut review = valid.clone();
        review.audit_status = AuditStatus::ReviewRequired;
        assert!(review.validate_default_policy().is_err());

        let mut no_trust = valid;
        no_trust.trusted_definitions.clear();
        assert!(no_trust.validate_default_policy().is_err());
    }

    #[test]
    fn assembly_commitment_changes_with_the_image() {
        let original = assembly();
        let mut changed = original.clone();
        changed.image_digest = Hash32([99; 32]);
        assert_ne!(original.commitment().unwrap(), changed.commitment().unwrap());
    }

    #[test]
    fn portable_bundle_matches_python() {
        #[derive(serde::Deserialize)]
        struct PortableBundle {
            schema_version: u32,
            assembly: AssemblyClaim,
            assembly_commitment: Hash32,
            evidence: EvidenceClaim,
            evidence_digest: Hash32,
        }

        let bundle: PortableBundle = serde_json::from_str(include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../evidence/portable/evidence.json"
        )))
        .unwrap();
        assert_eq!(bundle.schema_version, 1);
        assert_eq!(bundle.assembly.commitment().unwrap(), bundle.assembly_commitment);
        assert_eq!(bundle.evidence.digest().unwrap(), bundle.evidence_digest);
        assert_eq!(bundle.evidence.audit_status, AuditStatus::ReviewRequired);
        assert!(bundle.evidence.validate_default_policy().is_err());
        for artifact in &bundle.evidence.artifacts {
            artifact.validate().unwrap();
        }
    }
}
