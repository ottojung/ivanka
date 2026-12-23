# Statistical Core of M2 Milestone 2 (packet #506)

**Exactly epsilon = 1/20; estimator knows neither h nor B; N_A <= C N*(B,L,delta) uniformly in B >= L and 0 < delta <= 1/8; worst-case O(nL) time.**

This packet separates the statistical core of M2 from its running-time clause. It is a high-level, holistic step, not a hunt for small mistakes.

## 1. Statement of the Statistical Target

The target (called `T` in the composition3 development) is:

> For exactly epsilon = 1/20 symmetric substitution noise, single-strand oriented uniform-start reads of common length L, the estimator receives neither the true length h nor the evaluation ceiling B. For each B >= L and 0 < delta <= 1/8, seek a length-blind algorithm with
> N_A <= C * N*(B,L,delta)
> uniformly in B,L,delta, where N*(B,L,delta) is the unrestricted minimax sample requirement over the class with length at most B, allowing a randomized competitor that knows B. The algorithm must have worst-case word-RAM time O(nL) for n >= 1 (including preprocessing, bounded-word arithmetic and explicit output), and must account for confidence encoding. The target error probability is delta.

This is the analytical form `T` that the composition3 theorem (Theorem 3.1'') would deliver if all branch obligations hold.

## 2. Status: Not Proved with Unbounded Running Time

**The statistical target is NOT known to be achievable with a length-blind estimator at unbounded running time.**

### 2.1 What the composition3 theorem says

The composition3 promise composition theorem (Theorem 3.1'' in composition3-promise-506.md) gives the target `T` conditional on five branch obligations holding on their full home classes:

> **Theorem 3.1'' (promise composition, repaired).** Suppose X1', X2', X4 and X5 (items 1-4) hold, and suppose X6'-X10' hold on their full home classes: a finite family F of promise-certified branches with home classes H_q and constants c_q, C_{0,q}, such that for every L >= 2 and every S in C_506 there is q* in F with S in H_{q*}, and k = |F| <= 16 counts every scheduled call. Let s = ceil(log2(k+1)) <= 5, u = ti+s, and choose an absolute
> C >= max{ 1, 10^8, 125 C_{0,q}, 125 c_q for every q in F,
>           (4/3) G / c_B,  4 G_= / c_= }.
> Then the estimator A of §2 satisfies the target T with this C: for every L >= 2, B >= L, 0 < delta <= 1/8, every S in C_506 with |S| <= B, and every n >= C N*(B,L,delta),
> Pr[ A is not a rotation of S ] <= delta,
> in worst-case O(nL) word-RAM work.

**The hypothesis is the full home class.** The conclusion holds only under X6'-X10' as stated, i.e. (P-complete) on the whole H_q and (P-sound) for every branch. If only a subclass H_q^0 ⊊ H_q is proved correct, then a truth in H_q \ H_q^0 is outside every proved home class, and the selector has no proved error bound on it: a wrong verified word, if produced, is returned silently.

### 2.2 Present status of X6'-X10'

| Obligation | Home class | (P-complete) | (P-sound) | Verdict |
|---|---|---|---|---|
| **X6'** (dense, R4: h >= K4) | h >= K4 | PROVED on H_6 (P17) | OPEN | REFUTED for large L (Theorem 3.3') |
| **X7'** (dense-intermediate, R3: K <= h < K4) | K <= h < K4 | h-correct on (D)+(A)-(E) subclass | OPEN | OPEN; REFUTED mod R2 |
| **X8'** (middle band, R2: 6L/5 <= h < K) | 6L/5 <= h < K | h-correct on W_band (L >= 400) | OPEN | REFUTED (L >= 400) |
| **X9'** (near-full, R1: L < h < 6L/5) | L < h < 6L/5 | h-correct on subclasses | OPEN | OPEN; REFUTED mod R2 |
| **X10'** (full-read, R0: h = L) | h = L | h-correct on subclasses | OPEN | OPEN; REFUTED unconditionally |

**Key practical consequences:**

- **X6'**: (P-complete) is proved on the full class H_6, but (P-sound) is open. No general (P-sound) argument bounds spurious verification on non-dense truths. Under Definition 3.1 the branch is refuted for all large L by Theorem 3.3' applied to the binary de Bruijn cycle of order L-1.

- **X7'**: h-correct only on the sketched subclass (D)+(A)-(E) of monotone-lap-certificate-506.md; the verified form is open; general H_7 is open; (P-sound) is open. Under Definition 3.1: REFUTED modulo the R2 existence repair (a sketched union bound, not a full proof).

- **X8'**: h-correct only on W_band (L >= 400, WinSep(2/5-1/L)); the verified form is open; the residual {not WinSep, not (C), not (A)} is open; (P-sound) is open. Under Definition 3.1: REFUTED unconditional at L >= 400 (the W_band is nonempty there).

- **X9'**: h-correct on several named subclasses (bounded ambiguity, separated, filtered spectrum, gap elimination markers, partial rotation ambiguity); the verified form is open; no branch covers all of R1; (P-sound) is open. Under Definition 3.1: REFUTED modulo R2.

- **X10'**: h-correct on named subclasses (9-mer decoder, bounded rotation ambiguity, separation results, aligned split, two-defect family, pair-class decoder, pinning); the verified form is open even on listed subclasses; no O(nL) decoder is known for all primitive length-L words; (P-sound) is open on the slice B = L. Under Definition 3.1: REFUTED unconditionally by the simple truth A^{L-1}C.

**No branch has a proved (P-sound) clause, and every (P-complete) clause is proved only on a subclass (or, for X6', on its full class but without (P-sound)).** With today's branches this is not merely hypothetical: a truth outside the proved subclass can be silently mis-decoded.

## 3. The Obstruction: Why the Target is Not Known

The obstruction to proving the statistical target with a length-blind estimator is the **(P-sound) clause for each of the five branch obligations X6'-X10'**. 

### 3.1 What (P-sound) requires

(P-sound) states: for every L >= 2, every B >= L, every S in C_506 with |S| <= B, every integer u >= 3, and every n >= C_0 N*(B,L,2^-u), Pr[ out_q returns a verified (g,C) with g not a rotation of S ] <= 2^-u.

This is a **conditional guarantee**: it gives the target when each branch's (P-sound) and (P-complete) hold on its full home class. But it does NOT provide an unrestricted estimator; it provides a selector that dispatches to the five branches, and the error bound only holds when each branch is sound on its full home class.

### 3.2 Why (P-sound) is open for every branch

Each audited branch's (P-sound) clause rests on that branch's own statistical check (a block purity test, a spectrum-rigidity test, an alignment test, etc.). The shared verifier VERIFY_u (Definition V in shared-verify-composition-506.md) is a multiplexed predicate that checks the core (g,c) and then dispatches to the branch's own tag check. It **does not** provide soundness by itself — Definition V explicitly states: "No soundness is assumed of VERIFY_u: acceptance does not by itself imply that g is a rotation of the truth. The only guarantee against a wrong verified output is the branch's (P-sound) clause."

Attempts to replace per-branch checks with a single structural verifier (tag 0, the all-window coordinate test) fail because the coordinate test quantifies over all 4^L words and is Omega(4^L), not O(nL) (Theorem 3.3 in shared-verify-composition-506.md).

### 3.3 The shared (P-sound) obligation is open

The shared (P-sound) obligation (item 1 in the recommended next packet) asks for an O(nL) certificate self-check with a proved B-scaled separation lemma (e.g. spectrum-count goodness-of-fit at the candidate length, or a two-sided comparison against a computable reference law), and to dispose of (O3) and |g| <= B. This is the key gap: without a shared self-check, the selector composition cannot dispatch soundly to the five branches on arbitrary truths.

## 4. Does the Theorem Need Cross-Length (US)?

**No. The theorem does not need cross-length (US).** Proposition 5.1'' explicitly shows that the proof of Theorem 3.1'' uses no pairwise separation statement, and in particular no cross-length (US). It uses only:

- X5(1) monotonicity of N* in B (the h = L, B > L sub-case)
- X5(2) the lower bound N* >= c_B B^4 t/L for B > L (through X1'(3))
- X5(3)-X5(4) the B = L sandwich and N* >= c_= L(t+ln L) (through the FULLREAD gate, the guard lemma and X5(4))

Proposition 5.1'': "The proof of Theorem 3.1'' uses no pairwise separation statement, and in particular no cross-length (US). It uses only: X5(1) monotonicity of N* in B; X5(2) the lower bound N* >= c_B B^4 t/L for B > L; X5(3)-X5(4) the B = L sandwich and N* >= c_= L(t+ln L)."

Same-length separation is now proved for all k* (nstar6, audited) and the cross-length proportional bound is nstar7 Theorem 1 (audited), with (US) still open cross-length. But the composition theorem does not use (US) at all.

## 5. What Would Be Needed to Prove the Target

To prove the statistical target `T` with a length-blind estimator at unbounded running time, the following would need to be established:

1. **A shared (P-sound) self-check**: An O(nL) certificate verifier that no scheduled branch can fool, with a proved B-scaled separation lemma (spectrum-count goodness-of-fit at the candidate length, or a two-sided comparison against a computable reference law), disposing of (O3) and |g| <= B.

2. **X10' (R0)**: An O(nL) decoder for all primitive length-L words at n = Theta(L(t+ln L)), an O(nL) certificate accepted by VERIFY_u, and (P-sound) on the slice B = L (the |S| > L guard half is supplied for full-read-bl-guard-long-506.md's modified test Psi_long for h >= 2L, plus full-read-bl-guard-repair-506.md Theorem SG-2L for L < |S| < 2L; the earlier Psi_U route via Theorem SG stayed OPEN after the Lemma CV refutation).

3. **X8' (R2)**: A correct O(nL) branch on the residual {not WinSep, not (C), not (A)}, a certificate, and (P-sound).

4. **X7' (R3)**: A correct general R3 branch first (none exists for all of H_7), then a certificate and (P-sound).

5. **X9' (R1)**: A branch covering all of R1 (none exists), a certificate, and (P-sound).

6. **X6' (R4)**: Only (P-sound) and the verifier; falls out if the shared self-check is proved generically.

The smallest remaining open set is the five promise branches, with the P-sound half shared.

## 6. Ledger

**Question:** After reading the composition3 promise composition note (Theorem 3.1'', Definition 3.1, §5-§7), the shared verify composition audit, and the route reviews, does the merged notes already prove the statistical target with unbounded running time (cite the theorem), prove it conditionally (on what), or leave it open? Quote the exact statements.

**Result:** The statistical target is NOT proved with unbounded running time. The composition3 theorem (Theorem 3.1'') gives the target T conditional on X6'-X10' holding on their full home classes, but those five branch obligations are NOT proved in general — only on subclasses. The (P-sound) clause is open for every branch. The theorem does NOT need cross-length (US); it uses only the lower bound of X5 (items 1-4). Quote: "If only a subclass H_q^0 ⊊ H_q is proved correct, then a truth in H_q \ H_q^0 is outside every proved home class, and the selector has no proved error bound on it: a wrong verified word, if produced, is returned silently." (Theorem 3.1'' remark). Also: "no branch has a proved (P-sound) clause, and every (P-complete) clause is proved only on a subclass" (Sec. 7 introduction).

**Epistemic class:** Composition of analytical results. The promise selector and composition theorem are proofs (re-derived from the audited interface); the dispatch, union bound and partition are proofs building on audited notes; the branch statements are analytical results, audited or unaudited as marked, and none is proved in general. The nstar6/nstar7 lower bounds are audited analytical theorems, not Lean claims of this note. Finite checks are exact computations, not proofs.

**Assumptions:** The #506 benchmark and scope lock; exactly epsilon = 1/20; single-strand oriented reads; t >= 3; the k <= 16 design cap with every call enumerated; each branch's own design constants and structural hypotheses; the audited lower bounds of X5; Definition P with Definition V as the interface.

**Evidence:** The notes and audits listed in Sec. 0.2 at their stated commits; the proofs of §§3-5; verify_506_composition3.py; shared-verify-composition-506.md; the three route reviews.

**Failed approaches:** Definition 3.1 as the interface (refuted by Theorem 3.3' in every regime). The score self-check of Proposition 5.4 (range bound, C c_B step, B=L case, expectation computability, false separation; (F4) and Sec. 5.2). The four-entry tensor bound for k* >= 3 cross-length pairs (superseded by nstar7 Theorem 1). The affinity bridge of nstar4 Theorem A (superseded by nstar6 for same length). The bldecode4 dispatch as a cover of the rigid class ((F3)). Deriving dense-branch affordability from the lower bound c_B B^4 t/L (the dispatch's toy counterexample). Composing h-correct branches without a certificate (selector-composition-506.md Theorem 4.3). Scheduling branches with no obligation (the sparse claims). Assuming (US) gives X5(5) (the union bound over 4^B truths).

**Recommended next packet:** (i) Attack the shared (P-sound) obligation first: design an O(nL) certificate self-check with a proved B-scaled separation lemma (spectrum-count goodness-of-fit at the candidate length, or a two-sided comparison against a computable reference law), and dispose of (O3) and |g| <= B. In parallel, X10'/X8' have audited O(nL) positives and only need the self-check; X7' needs a correct general branch before any certificate. Audit this note before relying on it.

**Branch and commit:** research/506-s50-m2stat-20261223; this note and the Ledger are committed on it (see the branch history below).

[content continues...]