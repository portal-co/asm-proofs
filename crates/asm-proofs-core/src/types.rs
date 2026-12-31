use std::collections::BTreeSet;
use std::fmt;

use base64::{Engine as _, engine::general_purpose::STANDARD as BASE64};
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use sha3::{Digest, Sha3_256};
use thiserror::Error;

pub const SCHEMA_VERSION: u32 = 1;
pub const ASSEMBLY_SCHEMA: &str = "asm-proofs.assembly.v1";
pub const EVIDENCE_SCHEMA: &str = "asm-proofs.evidence.v1";
pub const APPROVAL_SCHEMA: &str = "asm-proofs.compile-approval.v1";
pub const ASSEMBLY_DOMAIN: &[u8] = b"asm-proofs.assembly-commitment.v1\0";
pub const EVIDENCE_DOMAIN: &[u8] = b"asm-proofs.evidence.v1\0";
pub const APPROVAL_DOMAIN: &[u8] = b"asm-proofs.compile-approval.v1\0";
pub const APPROVAL_SIGNATURE_DOMAIN: &[u8] = b"asm-proofs.approval-signature.v1\0";
pub const STANDARD_AXIOMS: [&str; 3] = ["Classical.choice", "Quot.sound", "propext"];

#[derive(Debug, Error)]
pub enum ProofError {
    #[error("fields are not in strictly increasing tag order")]
    NonCanonicalFields,
    #[error("invalid canonical encoding: {0}")]
    InvalidEncoding(&'static str),
    #[error("invalid SHA3-256 hex digest")]
    InvalidHash,
    #[error("invalid full revision")]
    InvalidRevision,
    #[error("invalid artifact path")]
    InvalidArtifactPath,
    #[error("invalid artifact content")]
    InvalidArtifactContent,
    #[error("invalid claim: {0}")]
    InvalidClaim(&'static str),
    #[error("policy violation: {0}")]
    Policy(&'static str),
}

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct Hash32(pub [u8; 32]);

impl Hash32 {
    pub fn digest(bytes: &[u8]) -> Self {
        Self(Sha3_256::digest(bytes).into())
    }

    pub fn from_hex(text: &str) -> Result<Self, ProofError> {
        let bytes = hex::decode(text).map_err(|_| ProofError::InvalidHash)?;
        let bytes: [u8; 32] = bytes.try_into().map_err(|_| ProofError::InvalidHash)?;
        Ok(Self(bytes))
    }

    pub fn to_hex(self) -> String {
        hex::encode(self.0)
    }
}

impl fmt::Debug for Hash32 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.to_hex())
    }
}

impl Serialize for Hash32 {
    fn serialize<S>(&self, serializer: S) -> Result<S::Ok, S::Error>
    where
        S: Serializer,
    {
        serializer.serialize_str(&self.to_hex())
    }
}

impl<'de> Deserialize<'de> for Hash32 {
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        let text = String::deserialize(deserializer)?;
        Self::from_hex(&text).map_err(serde::de::Error::custom)
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Field {
    pub tag: u16,
    pub value: Vec<u8>,
}

impl Field {
    pub fn new(tag: u16, value: impl Into<Vec<u8>>) -> Self {
        Self {
            tag,
            value: value.into(),
        }
    }
}

pub fn string_field(tag: u16, value: &str) -> Field {
    Field::new(tag, value.as_bytes().to_vec())
}

pub fn hash_field(tag: u16, value: Hash32) -> Field {
    Field::new(tag, value.0.to_vec())
}

pub fn u64_field(tag: u16, value: u64) -> Field {
    Field::new(tag, value.to_be_bytes().to_vec())
}

pub fn canonical_bytes(domain: &[u8], fields: &[Field]) -> Result<Vec<u8>, ProofError> {
    let domain_len = u16::try_from(domain.len())
        .map_err(|_| ProofError::InvalidEncoding("domain is too long"))?;
    let field_count = u32::try_from(fields.len())
        .map_err(|_| ProofError::InvalidEncoding("too many fields"))?;
    if fields.windows(2).any(|pair| pair[0].tag >= pair[1].tag) {
        return Err(ProofError::NonCanonicalFields);
    }
    let mut output = Vec::new();
    output.extend_from_slice(&domain_len.to_be_bytes());
    output.extend_from_slice(domain);
    output.extend_from_slice(&field_count.to_be_bytes());
    for field in fields {
        let value_len = u32::try_from(field.value.len())
            .map_err(|_| ProofError::InvalidEncoding("field value is too long"))?;
        output.extend_from_slice(&field.tag.to_be_bytes());
        output.extend_from_slice(&value_len.to_be_bytes());
        output.extend_from_slice(&field.value);
    }
    Ok(output)
}

pub fn digest_fields(domain: &[u8], fields: &[Field]) -> Result<Hash32, ProofError> {
    Ok(Hash32::digest(&canonical_bytes(domain, fields)?))
}

struct Reader<'a> {
    bytes: &'a [u8],
    offset: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, length: usize) -> Result<&'a [u8], ProofError> {
        let end = self
            .offset
            .checked_add(length)
            .ok_or(ProofError::InvalidEncoding("length overflow"))?;
        if end > self.bytes.len() {
            return Err(ProofError::InvalidEncoding("truncated input"));
        }
        let value = &self.bytes[self.offset..end];
        self.offset = end;
        Ok(value)
    }

    fn u16(&mut self) -> Result<u16, ProofError> {
        Ok(u16::from_be_bytes(self.take(2)?.try_into().unwrap()))
    }

    fn u32(&mut self) -> Result<u32, ProofError> {
        Ok(u32::from_be_bytes(self.take(4)?.try_into().unwrap()))
    }
}

pub fn parse_canonical(bytes: &[u8]) -> Result<(Vec<u8>, Vec<Field>), ProofError> {
    let mut reader = Reader { bytes, offset: 0 };
    let domain_len = reader.u16()? as usize;
    let domain = reader.take(domain_len)?.to_vec();
    let count = reader.u32()? as usize;
    if count > bytes.len() / 6 {
        return Err(ProofError::InvalidEncoding("impossible field count"));
    }
    let mut fields = Vec::with_capacity(count);
    let mut previous = None;
    for _ in 0..count {
        let tag = reader.u16()?;
        if previous.is_some_and(|old| old >= tag) {
            return Err(ProofError::NonCanonicalFields);
        }
        let length = reader.u32()? as usize;
        let value = reader.take(length)?.to_vec();
        fields.push(Field { tag, value });
        previous = Some(tag);
    }
    if reader.offset != bytes.len() {
        return Err(ProofError::InvalidEncoding("trailing bytes"));
    }
    Ok((domain, fields))
}

fn valid_revision(revision: &str) -> bool {
    revision.len() == 40
        && revision
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn string_list(strings: &BTreeSet<String>) -> Result<Vec<u8>, ProofError> {
    let count = u32::try_from(strings.len())
        .map_err(|_| ProofError::InvalidEncoding("too many strings"))?;
    let mut output = count.to_be_bytes().to_vec();
    for string in strings {
        let length = u32::try_from(string.len())
            .map_err(|_| ProofError::InvalidEncoding("string is too long"))?;
        output.extend_from_slice(&length.to_be_bytes());
        output.extend_from_slice(string.as_bytes());
    }
    Ok(output)
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Artifact {
    pub path: String,
    pub digest: Hash32,
    pub size: u64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub content_b64: Option<String>,
}

impl Artifact {
    pub fn new(path: impl Into<String>, digest: Hash32, size: u64) -> Result<Self, ProofError> {
        let artifact = Self {
            path: path.into(),
            digest,
            size,
            content_b64: None,
        };
        artifact.validate()?;
        Ok(artifact)
    }

    pub fn validate(&self) -> Result<(), ProofError> {
        if self.path.is_empty()
            || self.path.starts_with('/')
            || self.path.contains('\\')
            || self.path.contains('\0')
            || self
                .path
                .split('/')
                .any(|component| component.is_empty() || component == "." || component == "..")
        {
            return Err(ProofError::InvalidArtifactPath);
        }
        if let Some(content) = &self.content_b64 {
            let decoded = BASE64
                .decode(content)
                .map_err(|_| ProofError::InvalidArtifactContent)?;
            if BASE64.encode(&decoded) != *content
                || decoded.len() as u64 != self.size
                || Hash32::digest(&decoded) != self.digest
            {
                return Err(ProofError::InvalidArtifactContent);
            }
        }
        Ok(())
    }
}

fn artifact_list(artifacts: &[Artifact]) -> Result<Vec<u8>, ProofError> {
    if artifacts.windows(2).any(|pair| pair[0].path >= pair[1].path) {
        return Err(ProofError::NonCanonicalFields);
    }
    let count = u32::try_from(artifacts.len())
        .map_err(|_| ProofError::InvalidEncoding("too many artifacts"))?;
    let mut output = count.to_be_bytes().to_vec();
    for artifact in artifacts {
        artifact.validate()?;
        let path_len = u32::try_from(artifact.path.len())
            .map_err(|_| ProofError::InvalidEncoding("artifact path is too long"))?;
        output.extend_from_slice(&path_len.to_be_bytes());
        output.extend_from_slice(artifact.path.as_bytes());
        output.extend_from_slice(&artifact.digest.0);
        output.extend_from_slice(&artifact.size.to_be_bytes());
    }
    Ok(output)
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AssemblyClaim {
    pub isa: String,
    pub model_repo: String,
    pub model_rev: String,
    pub model_digest: Hash32,
    pub decoder_digest: Hash32,
    pub image_digest: Hash32,
    pub entry: u64,
    pub abi_digest: Hash32,
    pub contract_digest: Hash32,
    pub link_policy_digest: Hash32,
    pub runtime_policy_digest: Hash32,
}

impl AssemblyClaim {
    pub fn commitment(&self) -> Result<Hash32, ProofError> {
        if self.isa.is_empty() || self.model_repo.is_empty() || !valid_revision(&self.model_rev) {
            return Err(ProofError::InvalidClaim("invalid assembly identity"));
        }
        digest_fields(
            ASSEMBLY_DOMAIN,
            &[
                string_field(1, ASSEMBLY_SCHEMA),
                string_field(2, &self.isa),
                string_field(3, &self.model_repo),
                string_field(4, &self.model_rev),
                hash_field(5, self.model_digest),
                hash_field(6, self.decoder_digest),
                hash_field(7, self.image_digest),
                u64_field(8, self.entry),
                hash_field(9, self.abi_digest),
                hash_field(10, self.contract_digest),
                hash_field(11, self.link_policy_digest),
                hash_field(12, self.runtime_policy_digest),
            ],
        )
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EvidenceKind {
    Total,
    Partial,
}

impl EvidenceKind {
    fn as_str(self) -> &'static str {
        match self {
            Self::Total => "total",
            Self::Partial => "partial",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum AuditStatus {
    Accepted,
    ReviewRequired,
}

impl AuditStatus {
    fn as_str(self) -> &'static str {
        match self {
            Self::Accepted => "accepted",
            Self::ReviewRequired => "review-required",
        }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct EvidenceClaim {
    pub assembly_commitment: Hash32,
    pub statement_digest: Hash32,
    pub proof_digest: Hash32,
    pub image_digest: Hash32,
    pub model_digest: Hash32,
    pub kernel_name: String,
    pub kernel_rev: String,
    pub kernel_digest: Hash32,
    pub theorem: String,
    pub kind: EvidenceKind,
    pub axioms: BTreeSet<String>,
    pub artifacts: Vec<Artifact>,
    pub verifier_measurement: String,
    pub trusted_definitions: BTreeSet<String>,
    pub audit_status: AuditStatus,
}

impl EvidenceClaim {
    pub fn digest(&self) -> Result<Hash32, ProofError> {
        self.validate_structure()?;
        digest_fields(
            EVIDENCE_DOMAIN,
            &[
                string_field(1, EVIDENCE_SCHEMA),
                hash_field(2, self.assembly_commitment),
                hash_field(3, self.statement_digest),
                hash_field(4, self.proof_digest),
                hash_field(5, self.image_digest),
                hash_field(6, self.model_digest),
                string_field(7, &self.kernel_name),
                string_field(8, &self.kernel_rev),
                hash_field(9, self.kernel_digest),
                string_field(10, &self.theorem),
                string_field(11, self.kind.as_str()),
                Field::new(12, string_list(&self.axioms)?),
                hash_field(13, Hash32::digest(&artifact_list(&self.artifacts)?)),
                string_field(14, &self.verifier_measurement),
                Field::new(15, string_list(&self.trusted_definitions)?),
                string_field(16, self.audit_status.as_str()),
            ],
        )
    }

    pub fn validate_structure(&self) -> Result<(), ProofError> {
        if self.kernel_name.is_empty()
            || self.theorem.is_empty()
            || self.verifier_measurement.is_empty()
            || !valid_revision(&self.kernel_rev)
        {
            return Err(ProofError::InvalidClaim("invalid evidence identity"));
        }
        artifact_list(&self.artifacts)?;
        Ok(())
    }

    pub fn validate_default_policy(&self) -> Result<(), ProofError> {
        self.validate_structure()?;
        if self.kind != EvidenceKind::Total {
            return Err(ProofError::Policy("partial evidence is not auto-approvable"));
        }
        let standard = BTreeSet::from(STANDARD_AXIOMS.map(str::to_owned));
        if self.axioms != standard {
            return Err(ProofError::Policy("non-standard axiom set"));
        }
        if self.audit_status != AuditStatus::Accepted {
            return Err(ProofError::Policy("audit review is required"));
        }
        if self.trusted_definitions.is_empty() {
            return Err(ProofError::Policy("trusted-definition allowlist is empty"));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CompileApprovalClaim {
    pub assembly_commitment: Hash32,
    pub module_set_digest: Hash32,
    pub target: String,
    pub backend_plan_digest: Hash32,
    pub assumptions_digest: Hash32,
    pub enclave_measurement: String,
    pub verifier_measurement: String,
    pub issued_at_unix: u64,
    pub expires_at_unix: u64,
    pub revocation_epoch: u64,
}

impl CompileApprovalClaim {
    pub fn digest(&self) -> Result<Hash32, ProofError> {
        if self.target.is_empty()
            || self.enclave_measurement.is_empty()
            || self.verifier_measurement.is_empty()
        {
            return Err(ProofError::InvalidClaim("invalid approval identity"));
        }
        digest_fields(
            APPROVAL_DOMAIN,
            &[
                string_field(1, APPROVAL_SCHEMA),
                hash_field(2, self.assembly_commitment),
                hash_field(3, self.module_set_digest),
                string_field(4, &self.target),
                hash_field(5, self.backend_plan_digest),
                hash_field(6, self.assumptions_digest),
                string_field(7, &self.enclave_measurement),
                string_field(8, &self.verifier_measurement),
                u64_field(9, self.issued_at_unix),
                u64_field(10, self.expires_at_unix),
                u64_field(11, self.revocation_epoch),
            ],
        )
    }

    pub fn validate_at(&self, now_unix: u64) -> Result<(), ProofError> {
        if self.issued_at_unix > now_unix {
            return Err(ProofError::Policy("approval is not yet valid"));
        }
        if now_unix >= self.expires_at_unix {
            return Err(ProofError::Policy("approval is expired"));
        }
        Ok(())
    }
}

pub fn approval_signature_bytes(
    approval_digest: Hash32,
    evidence_digest: Hash32,
) -> Vec<u8> {
    let domain_len = APPROVAL_SIGNATURE_DOMAIN.len() as u16;
    let mut output = Vec::with_capacity(2 + APPROVAL_SIGNATURE_DOMAIN.len() + 64);
    output.extend_from_slice(&domain_len.to_be_bytes());
    output.extend_from_slice(APPROVAL_SIGNATURE_DOMAIN);
    output.extend_from_slice(&approval_digest.0);
    output.extend_from_slice(&evidence_digest.0);
    output
}
