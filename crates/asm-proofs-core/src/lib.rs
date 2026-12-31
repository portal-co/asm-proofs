#[cfg(test)]
mod tests {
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
}
