//! The committed lock: input digests, then one line per locked run.
use std::path::Path;

const HEADER: &str = "\
# Ivanka output lock. Generated; see tests/output_lock/README.md.
# input<TAB>case<TAB>file<TAB>sha256
# run<TAB>case<TAB>variant<TAB>exit code<TAB>output=sha256[,output=sha256]
";

fn path() -> std::path::PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/output_lock/manifest.tsv")
}

pub fn check(actual: &[String], outputs: &Path) {
    if std::env::var_os("IVANKA_OUTPUT_LOCK_UPDATE").is_some() {
        let body: String = actual.iter().map(|l| format!("{l}\n")).collect();
        std::fs::write(path(), format!("{HEADER}{body}")).unwrap();
        return;
    }
    let text = std::fs::read_to_string(path()).unwrap();
    let expected: Vec<&str> = text.lines().filter(|l| !l.starts_with('#')).collect();
    let changed_inputs: Vec<&String> = actual
        .iter()
        .filter(|l| l.starts_with("input\t") && !expected.contains(&l.as_str()))
        .collect();
    assert!(
        changed_inputs.is_empty(),
        "the corpus generator changed, so the lock no longer tests the same inputs: {changed_inputs:#?}"
    );
    let missing: Vec<&&str> = expected
        .iter()
        .filter(|l| !actual.iter().any(|a| a == **l))
        .collect();
    let changed: Vec<&String> = actual
        .iter()
        .filter(|l| !expected.contains(&l.as_str()))
        .collect();
    assert!(
        missing.is_empty() && changed.is_empty(),
        "assembler output changed on {} locked runs (outputs kept in {}).\n\
         Expected:\n{}\nActual:\n{}\n\
         If the change is intended, rerun with IVANKA_OUTPUT_LOCK_UPDATE=1 and commit the manifest.",
        changed.len().max(missing.len()),
        outputs.display(),
        missing.iter().map(|l| format!("  {l}\n")).collect::<String>(),
        changed.iter().map(|l| format!("  {l}\n")).collect::<String>(),
    );
}
