"""Targeted lock inputs (Intent 027, milestone 1): small cases built to kill
mutation-audit survivors that no generated or benchmark input catches.

Each case is named for the audit changes it catches (see README "How strong
the lock is"). generate(OUT) writes them as targeted-<name> folders.

Each case is a folder with R1.fastq.gz and R2.fastq.gz (gzip mtime 0, so the
files are byte-identical on every run with the same Python), plus args.txt
(extra command-line arguments, split on whitespace; SEEDS stands for the case's
seeds.fasta, AUDIT for a path where the SNV audit table is written) and seeds.fasta where the case needs them. The lock runs
    ivanka --reads1 R1.fastq.gz --reads2 R2.fastq.gz --output out.fa [args]
Pure-Python, standard library only; genomes are random sequences, reads are
error-free 2x150 pairs (insert mean 350, sd 50, unless noted).
"""
import gzip
import random
from pathlib import Path

def rc(s): return s.translate(str.maketrans('ACGTN', 'TGCAN'))[::-1]

def rand_seq(rng, n, gc=0.5):
    return ''.join(rng.choice('GC') if rng.random() < gc else rng.choice('AT') for _ in range(n))

def fragments(rng, haps, pairs, rlen=150, ins=(350, 50)):
    """Pairs drawn from haplotypes [(sequence, weight)], uniform start, random strand."""
    tot = sum(f for _, f in haps)
    out = []
    for _ in range(pairs):
        x = rng.random() * tot
        for g, f in haps:
            x -= f
            if x <= 0: break
        L = min(max(rlen, int(rng.gauss(*ins))), len(g))
        st = rng.randint(0, len(g) - L)
        frag = g[st:st + L]
        if rng.random() < 0.5: frag = rc(frag)
        out.append((frag[:rlen], rc(frag)[:rlen]))
    return out

def write(case, reads, h1=' 1:N:0:1', h2=' 2:N:0:1', args=None, seeds=None):
    case.mkdir(parents=True, exist_ok=True)
    for name, idx, h in (('R1', 0, h1), ('R2', 1, h2)):
        with open(case / f'{name}.fastq.gz', 'wb') as raw, \
                gzip.GzipFile(fileobj=raw, mode='wb', mtime=0) as gz:
            for n, pair in enumerate(reads):
                s = pair[idx]
                gz.write(f'@r{n}{h}\n{s}\n+\n{"I" * len(s)}\n'.encode())
    if args: (case / 'args.txt').write_text('\n'.join(args) + '\n')
    if seeds: (case / 'seeds.fasta').write_text(''.join(f'>s{i}\n{s}\n' for i, s in enumerate(seeds)))

CASES = {}
def case(f): CASES[f.__name__] = f; return f

def _plain():
    rng = random.Random(1); g = rand_seq(rng, 3000)
    return g, fragments(rng, [(g, 1)], 2000)

@case
def hdr_both1(d):
    """697: both mates' headers say mate 1 (the reference rejects the pair, the change accepts it)."""
    write(d, _plain()[1], h2=' 1:N:0:1')

@case
def shortread20(d):
    """776: one read cut to 20 nt (the change crashes)."""
    reads = list(_plain()[1]); reads[5] = (reads[5][0][:20], reads[5][1]); write(d, reads)

@case
def emptyread(d):
    """721: one empty FASTQ record (the change rejects the file)."""
    reads = list(_plain()[1]); reads[7] = ('', reads[7][1]); write(d, reads)

@case
def flaglast(d):
    """5228: --max-contigs given last, with no value (the change panics, exit 101 instead of 1)."""
    write(d, _plain()[1], args=['--max-contigs'])

@case
def seeds6x(d):
    """4926: six unrelated 1.5-kb genomes at about 25-fold, one 150-nt --seeds contig from each."""
    rng = random.Random(2)
    gs = [rand_seq(rng, 1500) for _ in range(6)]
    reads = []
    for g in gs: reads += fragments(rng, [(g, 1)], 125)
    rng.shuffle(reads)
    write(d, reads, args=['--seeds', 'SEEDS'], seeds=[g[600:750] for g in gs])

def _sorted(seed, lo, hi, gl=6000, n_first=80000, n_rest=3000):
    """The first 80,000 pairs (the ones read-backed depth looks at) come from g[lo:hi] only;
    3,000 more pairs cover the whole genome, so the whole genome is still assembled."""
    rng = random.Random(seed); g = rand_seq(rng, gl)
    return fragments(rng, [(g[lo:hi], 1)], n_first) + fragments(rng, [(g, 1)], n_rest)

@case
def sortL(d):
    """4880, 4886: left trim (contig in forward orientation, first 80k pairs from 3,000-6,000)."""
    write(d, _sorted(3, 3000, 6000))

@case
def sortR(d):
    """4880, 4886: first 80k pairs from 0-3,000 (contig comes out reverse-complemented)."""
    write(d, _sorted(3, 0, 3000))

@case
def sortL5(d):
    """4888: a right-end trim in contig coordinates (other genome, contig reverse-complemented)."""
    write(d, _sorted(5, 3000, 6000))

@case
def gap3(d):
    """4890: a left trim with a small extra island (first 80k pairs from 1,100-1,400 and 1,700-6,000, insert 250)."""
    rng = random.Random(3); g = rand_seq(rng, 6000)
    first = fragments(rng, [(g[1100:1400], 300), (g[1700:6000], 4300)], 80000, ins=(250, 30))
    write(d, first + fragments(rng, [(g, 1)], 3000))

@case
def island(d):
    """2306, 2296: two depth islands (first 80k pairs from 0-800 and 1,300-6,000); the island rule trims."""
    rng = random.Random(4); g = rand_seq(rng, 6000)
    first = fragments(rng, [(g[0:800], 800), (g[1300:6000], 4700)], 80000)
    write(d, first + fragments(rng, [(g, 1)], 3000))

def _two_islands(a, b, seed=3):
    rng = random.Random(seed); g = rand_seq(rng, 6000)
    first = fragments(rng, [(g[a[0]:a[1]], a[1] - a[0]), (g[b[0]:b[1]], b[1] - b[0])], 80000, ins=(250, 30))
    return first + fragments(rng, [(g, 1)], 3000)

@case
def isl2small(d):
    """2325, 3660: two 400-nt islands (fewer than 500 good positions each); also triggers a fusion split."""
    write(d, _two_islands((1000, 1400), (3000, 3400)))

@case
def islA530(d):
    """2299: an island of exactly 500 good positions (530-nt region) and a smaller one."""
    write(d, _two_islands((500, 1030), (3000, 3330)))

@case
def tie1028(d):
    """4881: first well-covered contig position exactly 1,024 (the contig starts 4 nt into the genome)."""
    g = rand_seq(random.Random(3), 6000)
    rest = fragments(random.Random(30), [(g, 1)], 3000)
    write(d, fragments(random.Random(31), [(g[1028:6000], 1)], 80000) + rest)

@case
def gap2(d):
    """3660 and other fusion-split survivors: first 80k pairs from 1,500-3,000 and 3,300-6,000 (fusion split fires)."""
    rng = random.Random(3); g = rand_seq(rng, 6000)
    first = fragments(rng, [(g[1500:3000], 1500), (g[3300:6000], 2700)], 80000)
    write(d, first + fragments(rng, [(g, 1)], 3000))

@case
def tandem160(d):
    """134: 2.5 kb + 18 copies of a 160-nt unit + 2.5 kb; the reference writes no contig (path rejected at 25,000 nt)."""
    rng = random.Random(180); unit = rand_seq(rng, 160)
    g = rand_seq(rng, 2500) + unit * 18 + rand_seq(rng, 2500)
    write(d, fragments(rng, [(g, 1)], 4000))

@case
def tandem224(d):
    """134: 2.5 kb + 13 copies of a 224-nt unit + 2.5 kb; same behaviour as tandem160."""
    rng = random.Random(244); unit = rand_seq(rng, 224)
    g = rand_seq(rng, 2500) + unit * 13 + rand_seq(rng, 2500)
    write(d, fragments(rng, [(g, 1)], 4000))



def generate(out):
    """Write every targeted case under OUT as targeted-<name>; return the folder names."""
    from benchmarks.output_lock import targeted_b, targeted_c, targeted_d, targeted_e, targeted_f, targeted_g
    out = Path(out)
    rounds = (targeted_b, targeted_c, targeted_d, targeted_e, targeted_f, targeted_g)
    builds = list(CASES.items()) + [(n, m.CASES[n]) for m in rounds for n in m.LOCKED]
    names = []
    for name, build in builds:
        build(out / f"targeted-{name}")
        names.append(f"targeted-{name}")
    return names
