mod candidates;
mod consensus;
mod contig;
mod end;
mod grow;
mod kmers;
mod locus;
mod seq;
mod types;

pub(crate) use contig::extend_contig;
pub(crate) use seq::Dedup;
pub(crate) use types::Params;
