# PEHaplo adapter-image design (pinned Python 2.7 + legacy toolchain)

Owner: agent-LMtTZlRL7SHLrK2jxJniBq-saddle
Issue: lOL3vqAAfepDN53KggHDNO-guest
Status: **design only. No image was built, imported, tagged or run.**
The license decision in `PEHAPLO_LICENSE_OPTIONS.md` must be recorded first.

## 1. Scope

One dedicated, tool-only MiCall adapter image for PEHaplo at
`chjiao/PEHaplo@eeb564329ed7f5b5b99d1b79a81d7962fc13eeca`
(tree `753539336b05743e51a5a4bd718deb7988edb0b6`) with Python 2.7 and
the exact legacy tools the pinned pipeline invokes: `karect`, `sga`,
`gt` (Readjoiner), `bowtie2`, `samtools`, plus `Apsp` and `networkx 1.11`.

It follows Intent 016: a dedicated `ottojung/MiCall` branch
`bench/assembler-pehaplo`, one tool profile, one dedicated image, sharing
only the frozen downstream MiCall base. It does not modify common MiCall.

## 2. Base image

Primary (Debian 10 buster, glibc 2.28, Python 2.7.16 from apt):

```
FROM docker.io/library/debian:buster-slim@sha256:bb3dc79fddbca7e8903248ab916bb775c96ec61014b3d02b4f06043b604726dc
# index digest above; linux/amd64 manifest sha256:32220ea48be72979c9f0810d69f3de9145c9584c2ee966c6ec26edbcf4640c0b
```

Alternative (not primary): `docker.io/library/python:2.7-slim`
index `sha256:6c1ffdff...`, amd64 `sha256:b68d40df...`; it hides the
Debian package set inside the image and was not chosen.

Digest evidence: `evidence/pehaplo/base-image-digests.txt`.

## 3. Apt pinning

All .deb versions and SHA256s come from the buster `Packages` index at
`snapshot.debian.org/archive/debian/20240311T000000Z` (full table:
`evidence/pehaplo/debian-packages.tsv`). The Dockerfile must:

```
RUN set -eux; \
    echo 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/20240311T000000Z buster main' \
      > /etc/apt/sources.list; \
    apt-get -o Acquire::Check-Valid-Until=false update; \
    apt-get install -y --no-install-recommends \
      build-essential=12.6 autoconf=2.69-11 automake=1:1.16.1-4 libtool=2.4.6-9 \
      m4=1.4.18-2 perl=5.28.1-6+deb10u1 pkg-config=0.29-6 make=4.2.1-1.2 \
      python2.7=2.7.16-2+deb10u1 python2.7-dev=2.7.16-2+deb10u1 \
      zlib1g-dev=1:1.2.11.dfsg-1+deb10u1 libbz2-dev=1.0.6-9.2~deb10u1 \
      liblzma-dev=5.2.4-1+deb10u1 libncurses5-dev=6.1+20181013-2+deb10u2 \
      libcurl4-openssl-dev=7.64.0-4+deb10u2 libssl-dev=1.1.1n-0+deb10u3 \
      libsparsehash-dev=2.0.2-1 libbamtools-dev=2.5.1+dfsg-3 libdeflate-dev=1.2-1 \
      libgomp1=8.3.0-6 \
      ca-certificates=20200601~deb10u2 curl=7.64.0-4+deb10u2 wget=1.20.1-1.1 \
      git=1:2.20.1-2+deb10u3; \
    rm -rf /var/lib/apt/lists/*
```

If the buster Release signature cannot be verified with the archive keyring
inside the base, the build must fail rather than use `[trusted=yes]`; the
keyring must be pinned by hash instead. No `buster-updates` or
`buster-security` suite is used: every selected version was read from the
single pinned `buster main` index.

## 4. Source pins

`git clone` each repository, `git checkout <commit>`, then assert the tree:
`test "$(git rev-parse HEAD^{tree})" = <tree>` before building. Full table:
`evidence/pehaplo/pins.tsv`; live `ls-remote` evidence:
`evidence/live-pins.txt`.

| role | repository | pin | tree |
|---|---|---|---|
| PEHaplo | chjiao/PEHaplo | `eeb56432...` | `75353933...` |
| karect | aminallam/karect | `ba3ad54e...` (v1.0) | `53e751ed...` |
| sga | jts/sga | `0944b3f1...` (v0.10.15) | `71128fc7...` |
| genometools | genometools/genometools | `5f13cb8c...` (v1.6.7) | `ce85ee8f...` |
| bowtie2 | BenLangmead/bowtie2 | `0c6a1c75...` (v2.5.5) | `24033233...` |
| samtools | samtools/samtools | `7162950d...` (1.25) | `ff0b8277...` |
| htslib | samtools/htslib | `20b9f2a8...` (1.25) | `84beff5d...` |
| Apsp | chjiao/Apsp | `38893756...` (V0) | `459ecd50...` |
| networkx | PyPI sdist 1.11 | sha256 `0d0e70e1...` | - |

## 5. Build steps

Each step is a separate layer and must fail loudly.

```
# karect (GPL-2.0)
RUN cd /src/karect && make -j"$(nproc)" && install -m0755 karect /usr/local/bin/karect

# sga (GPL-3.0); needs sparsehash + bamtools from /usr
RUN cd /src/sga && ./autogen.sh \
 && ./configure --prefix=/usr/local --with-sparsehash=/usr --with-bamtools=/usr \
 && make -j"$(nproc)" && make install

# genometools / gt + readjoiner (ISC core)
RUN cd /src/genometools && make -j"$(nproc)" cairo=no && make install cairo=no

# bowtie2 (GPL-3.0)
RUN cd /src/bowtie2 && make -j"$(nproc)" \
 && install -m0755 bowtie2 bowtie2-build bowtie2-inspect bowtie2-align-s bowtie2-align-l /usr/local/bin/

# htslib + samtools (MIT)
RUN cd /src/htslib && autoheader && autoconf \
 && ./configure --prefix=/usr/local && make -j"$(nproc)" && make install
RUN cd /src/samtools && autoheader && autoconf \
 && PKG_CONFIG_PATH=/usr/local/lib/pkgconfig ./configure --prefix=/usr/local --with-htslib=system \
 && make -j"$(nproc)" && make install

# Apsp (UNLICENSED - see the options document)
RUN cd /src/Apsp && make -j"$(nproc)" && install -m0755 Apsp /usr/local/bin/Apsp

# networkx 1.11 (BSD-3-Clause)
RUN cd /src && curl -fsSLO https://files.pythonhosted.org/packages/source/n/networkx/networkx-1.11.tar.gz \
 && echo "0d0e70e10dfb47601cbb3425a00e03e2a2e97477be6f80638fef91d54dd1e4b8  networkx-1.11.tar.gz" | sha256sum -c - \
 && tar xf networkx-1.11.tar.gz && cd networkx-1.11 && python2.7 setup.py install

# PEHaplo source only (no test data, no .pyc)
RUN git clone https://github.com/chjiao/PEHaplo.git /opt/pehaplo \
 && cd /opt/pehaplo && git checkout eeb56432... \
 && test "$(git rev-parse HEAD^{tree})" = 75353933... \
 && rm -rf .git processed_test_data raw_test_data lib/*.pyc
RUN ln -s /usr/bin/python2.7 /usr/local/bin/python
```

Notes:

- `python` must resolve to Python 2.7: the pinned pipeline calls
  `python tools/...` and `python apsp_overlap_clique.py`.
- Do not install the bundled test data: it contains viral sequences and is
  not allowed in a reference-blind benchmark image.
- Do not ship the bundled `.pyc` files; they are compiled artifacts with no
  corresponding source notice and would be regenerated at run time.
- Do not delete `/src` from the final image if the image may be distributed:
  GPL-2.0 (karect), GPL-3.0 (sga, bowtie2) and the PEHaplo grant require
  corresponding source and license texts. Keep the exact pinned sources and
  license files, or ship a written offer that satisfies the final license
  decision. This is a size/compliance tradeoff for the owner.
- `gt readjoiner` is the `gt` binary; `readjoiner` is a subcommand, not a
  separate package.
- SGA v0.10.15 is from 2015 and may not compile with gcc 8.3. If it fails,
  the exact error must be preserved and any minimal source patch must be
  pinned by diff hash and recorded; no silent patch. This is the largest
  build risk in the design.

## 6. Post-build verification (must be part of the Dockerfile or its attested build receipt)

```
python --version            # Python 2.7.16
python -c "import networkx; print(networkx.__version__)"   # 1.11
gt --version                # 1.6.7
sga --version               # 0.10.15
bowtie2 --version           # 2.5.5
samtools --version          # 1.25
karect                      # usage text (no version flag)
Apsp                        # usage text
python -m py_compile /opt/pehaplo/pehaplo.py /opt/pehaplo/apsp_overlap_clique.py
test ! -e /opt/pehaplo/raw_test_data && test ! -e /opt/pehaplo/lib/__init__.pyc
```

Binary hashes to attest (two-pass bootstrap, same pattern as the PenguiN
admission): `karect`, `sga`, `gt`, `bowtie2`, `bowtie2-align-s`,
`bowtie2-align-l`, `samtools`, `Apsp`, `python2.7` and the networkx package
files. Pass A builds with sentinel values and hashes the installed binaries;
pass B rebuilds with the exact hashes as build args and fails on any
mismatch. Exact binary hashes are intentionally not predeclared: they depend
on the pinned compiler and libc in the base image. The predeclared values are
the source tree hashes, the .deb SHA256s, the base digest and the networkx
sdist hash.

## 7. MiCall adapter design

Branch `bench/assembler-pehaplo` on `ottojung/MiCall`, based on the frozen
common baseline `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`. The exact adapter
file set is the same six-file shape as the deployed PenguiN adapter
`8e7c55a3` (verified by GitHub compare API):

| file | change |
|---|---|
| `Containerfile.assembler-bench` | add; PEHaplo image recipe and tool-profile labels |
| `assembler-bench/README.md` | add; exact PEHaplo command, parameters, zero-contig contract |
| `micall/core/benchmark_assembler.py` | add; PEHaplo dispatch and output collection |
| `micall/core/denovo.py` | modify; invoke PEHaplo in the de novo path |
| `micall/tests/test_benchmark_assembler.py` | add; adapter unit tests |
| `micall/tests/test_denovo.py` | modify; PEHaplo invocation tests |

Command contract:

```
cd <fresh scratch dir>
python /opt/pehaplo/pehaplo.py -f1 <R1.fastq> -f2 <R2.fastq> \
  -l <overlap_len> -l1 <overlap_stage1> -r <read_len> -F <fragment_len> \
  -std <fragment_std> -n <dup_n> -correct no
```

All scientific parameters are adapter-config values, recorded verbatim in
the adapter README and the pilot receipt; none are invented here. The
adapter must pass no reference, truth, panel or HXB2 input. `-correct no`
keeps the de novo path free of bowtie2/samtools alignment correction; those
tools are still installed because the pinned pipeline documents and can run
that optional path.

Output contract:

- On exit 0: `Contigs.fa` must exist; copy it byte-for-byte as the assembler
  FASTA. An empty `Contigs.fa` is a legitimate zero-contig success (the
  pinned `apsp_overlap_clique.py` opens it with mode `'w'` unconditionally).
- On nonzero exit: fail closed; do not publish a partial `Contigs.fa`.
- Preserve `Contigs_clipped.fa` and `PEG_nodes_sequences.fa` as diagnostics
  if produced; do not substitute them for `Contigs.fa`.
- Header rewriting, if any, must be deterministic and documented; the
  default is no rewriting.
- No `fq2fa` conversion is needed: the pinned `-f1/-f2` help accepts FASTQ,
  and karect consumes FASTQ. If the adapter converts, it must be a
  read-derived, reference-free conversion and the conversion command must be
  recorded.

## 8. Risks and unknowns

1. **License (blocking):** PEHaplo bare GPL and Apsp unlicensed. No build
   before an owner decision.
2. **SGA v0.10.15 on gcc 8.3:** may need a pinned minimal patch.
3. **Python 2.7 EOL:** no security updates; the image must be isolated
   (`--network=none` at run time) and never expose a service.
4. **Karect build:** old C++ code; may need `-std=c++11` or similar. Any flag
   must be recorded.
5. **Disk:** the raw test data is 142 MB and must never be copied; the build
   context stays source-only.
6. **Runtime:** PEHaplo is a multi-stage legacy pipeline; wall/memory behavior
   on the 464-case synthetic cohort is unmeasured. The ordinary 2,400 s /
   4,000,000,000 B policy applies until a pilot measures otherwise.

## 9. What is not done

No clone of the MiCall fork for an adapter branch, no Dockerfile committed,
no image build/import/tag, no container, no pilot, no registry/receipt/token,
no frozen-MiCall edit, no PEHaplo test-data copy. All ten PX arms remain
NONQUALIFYING.
