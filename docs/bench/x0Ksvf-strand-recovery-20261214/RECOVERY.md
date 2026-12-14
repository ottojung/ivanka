# Recovery of the sealed strand v1 predeclaration

## What was requested

The delegated task names

    /workspace/8dGA3CI7EeUSQcrWoiYRfY-sold-x0Ksvf-strand-20261211/evidence/PREDECLARATION.md

with sha256

    9438052e00daf02ca4197b40ef2f67112996c76cff7005cd051a8e962a70aa53

and asks for it to be read and executed.

## What exists on this host

That path does not exist. The original evidence tree was removed from
`/workspace` after the December 11 handoff. Searches performed (all read-only):

- `find /workspace -name 'PREDECLARATION*' -type f` over 313 durable
  predeclaration files (including `/workspace/.janise-bin`): no file has the
  sealed hash.
- `grep -rl 9438052e /home/lubko/.local/state/antonina`: the hash appears only
  in the 8dGA agent transcript as a board-post text and as the value the agent
  wrote into `benchmarks/expanded/pcr_jackpot_umi_strand.py`.
- Board pages 1-4 (cached December 14 04:27 in
  `/workspace/.janise-bin/3e543f24de5245da/item/board/`, identical to the live
  board): the newest issue message is 2026-12-12T01:13Z; the strand
  preregistration at 2026-12-11T14:29Z quotes the same hash and summarizes the
  mechanism, but does not contain the full text.
- The sealed branch `work/x0Ksvf-strand-invariant-20261211` contains the
  implementation and the runner, not the predeclaration document.

## Recovery method

The Antonina agent transcript
`/home/lubko/.local/state/antonina/agents/8dGA3CI7EeUSQcrWoiYRfY-sold/output.log`
is a durable JSONL record of the agent's tool calls. It contains the exact
`write` call that created `evidence/PREDECLARATION.md`. Extracting that call's
`content` field reproduces the file byte for byte:

    sha256(RECOVERED-PREDECLARATION-v1.md)
      = 9438052e00daf02ca4197b40ef2f67112996c76cff7005cd051a8e962a70aa53

which equals the hash posted on the board at 2026-12-11T14:29Z, before any case
was generated or any arm ran. The recovered copy is stored here as
`PREDECLARATION-v1-recovered.md`; its provenance is this document and the
extraction script `scripts/recover_predeclaration.py`.

This is a recovery of a sealed artifact from a durable record, not a new
predeclaration. No content was edited, and the hash check is the authority.
