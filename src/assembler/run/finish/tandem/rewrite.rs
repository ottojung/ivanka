use super::{detect, fasta, pair};

/// Split tandem duplicates in the FASTA at `path`; return its contig count.
pub(super) fn tandem(path: &str, written: usize) -> std::io::Result<usize> {
    if !cfg!(feature = "tandem-homolog-split-experiment") {
        return Ok(written);
    }
    let records = fasta::read(path)?;
    let mut out: Vec<(String, Vec<u8>, bool)> = Vec::new();
    let mut pairs: Vec<(usize, usize, usize)> = Vec::new();
    for (id, seq) in records {
        let Some(t) = detect::find(&seq) else {
            out.push((id, seq, false));
            continue;
        };
        let (len, first_end, second_start) = (seq.len(), t.first_end, t.second_start);
        eprintln!(
            "IVANKA_TANDEM_SPLIT {id} len={len} first_end={first_end} second_start={second_start}"
        );
        let first = out.len();
        out.push((id.clone(), seq[..t.first_end].to_vec(), true));
        out.push((id + "_tandem", seq[t.second_start..].to_vec(), true));
        pairs.push((first, first + 1, t.first_end - t.second_start));
    }
    if pairs.is_empty() {
        return Ok(written);
    }
    pair::reconcile(&mut out, &pairs);
    fasta::write(path, &out)
}
