use std::fs;
use std::io::{self, BufWriter, Write};

/// Records of the FASTA Ivanka itself wrote: the first header word and the
/// sequence.
pub(in super::super) fn read(path: &str) -> io::Result<Vec<(String, Vec<u8>)>> {
    let text = fs::read(path)?;
    let mut records: Vec<(String, Vec<u8>)> = Vec::new();
    for line in text.split(|&b| b == b'\n') {
        if let Some(header) = line.strip_prefix(b">") {
            let id = header.split(|&b| b == b' ').next().unwrap_or_default();
            records.push((String::from_utf8_lossy(id).into_owned(), Vec::new()));
        } else if let Some((_, seq)) = records.last_mut() {
            seq.extend_from_slice(line.trim_ascii());
        }
    }
    Ok(records)
}

/// Write the records in Ivanka's ordinary FASTA layout.
pub(in super::super) fn write(
    path: &str,
    records: &[(String, Vec<u8>, bool)],
) -> io::Result<usize> {
    let mut output = BufWriter::new(fs::File::create(path)?);
    for (id, seq, _) in records {
        writeln!(output, ">{id} len={}", seq.len())?;
        for chunk in seq.chunks(80) {
            output.write_all(chunk)?;
            output.write_all(b"\n")?;
        }
    }
    output.flush()?;
    Ok(records.len())
}
