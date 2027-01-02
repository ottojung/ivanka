use std::io;

pub(super) fn read(path: &str) -> io::Result<Vec<(String, Vec<u8>)>> {
    let data = std::fs::read(path)?;
    let mut out: Vec<(String, Vec<u8>)> = Vec::new();
    let mut name: Option<String> = None;
    let mut seq: Vec<u8> = Vec::new();
    for line in data.split(|&b| b == b'\n') {
        let line = line.strip_suffix(b"\r").unwrap_or(line);
        if line.is_empty() {
            continue;
        }
        if line[0] == b'>' {
            if let Some(previous) = name.take() {
                out.push((previous, std::mem::take(&mut seq)));
            }
            name = Some(String::from_utf8_lossy(&line[1..]).trim().to_string());
        } else {
            seq.extend_from_slice(line);
        }
    }
    if let Some(previous) = name {
        out.push((previous, seq));
    }
    Ok(out)
}

pub(super) fn write(path: &str, records: &[(String, Vec<u8>)]) -> io::Result<()> {
    let mut out: Vec<u8> = Vec::new();
    for (name, seq) in records {
        out.push(b'>');
        out.extend_from_slice(name.as_bytes());
        out.push(b'\n');
        out.extend_from_slice(seq);
        out.push(b'\n');
    }
    std::fs::write(path, out)
}
