/// Score what was written against the candidates it was chosen from.
pub(crate) fn after_write(standard: bool, out: &str, candidates: &[Vec<u8>], seqs: &[Vec<u8>]) {
    let Ok(text) = std::fs::read_to_string(out) else {
        return;
    };
    let mut emitted: Vec<Vec<u8>> = Vec::new();
    for line in text.lines() {
        if line.starts_with('>') {
            emitted.push(Vec::new());
        } else if let Some(last) = emitted.last_mut() {
            last.extend_from_slice(line.trim().as_bytes());
        }
    }
    let label = if standard { "standard" } else { "seeded" };
    super::report(label, &emitted, candidates, seqs);
}
