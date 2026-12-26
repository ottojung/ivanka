use super::{anchors, graph, rc, span};
use std::collections::BTreeMap;
mod seeds;

pub(super) struct Candidate {
    pub(super) seq: Vec<u8>,
    pub(super) scaffolds: u16,
}

pub(super) fn generate(
    g: &graph::Graph,
    seqs: &[Vec<u8>],
    alt: usize,
    scaffolds: &[usize],
) -> Vec<Candidate> {
    let seeds = seeds::select(g, &seqs[0], &seqs[alt]); eprintln!("IVANKA_RG seeds={}", seeds.len());
    let mut out = BTreeMap::<Vec<u8>, Candidate>::new();
    for (i, depth) in seeds {
        let Some(path) = graph::extend(g, &seqs[alt][i..i + 31], depth) else { eprintln!("IVANKA_RG extend_failed i={i} depth={depth}");
            continue;
        };
        let reverse = rc(&path);
        for &s in scaffolds {
            // A scaffold that walks on past its own start is anchored on one
            // genome, its first span, so the duplicated stretch neither
            // blurs the anchors nor sets the share a path must cover.
            let scaffold = &seqs[s][..span::span(&seqs[s])];
            let words = anchors::unique(scaffold);
            for q in [&path, &reverse] {
                let Some(seq) = anchors::crop(q, scaffold, seqs[s].len(), &words) else { eprintln!("IVANKA_RG crop_failed s={s} q={}", q.len());
                    continue;
                };
                let rev = rc(&seq);
                let key = seq.clone().min(rev.clone());
                if seqs.iter().any(|v| v == &seq || v == &rev) {
                    continue;
                }
                out.entry(key)
                    .and_modify(|c| c.scaffolds |= 1 << s)
                    .or_insert(Candidate {
                        seq,
                        scaffolds: 1 << s,
                    });
                if out.len() > 32 { eprintln!("IVANKA_RG overflow");
                    return Vec::new();
                }
            }
        }
    }
    out.into_values().collect()
}
