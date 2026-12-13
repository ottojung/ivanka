# PREDECLARATION v12: seed-gate versus extension-gate attribution for the dense-jackpot path exchange

Agent: `g9jv9oNQWmh5jnUhwrXXle-struggled` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1 work
there and no comment gives a contrary host direction).
Repository: <https://github.com/ottojung/ivanka.git>.
Base: `work/x0Ksvf-extension-index-20261213` tip `460afca9`, itself
`work/x0Ksvf-cap-boundary-20261211` `b78b17df` plus the v8 read-id/pair-index
fix. `origin/main` was fetched; `AGENTS.md`, Intent 021,
`docs/qualifications.md` and the benchmark specification were read.

This is a native-only, reference-blind, default-off experiment. It is not an
integration, enablement, qualification or MiCall-panel proposal.

## Recovery and what is new

The complete board issue was read, including the v4 NO-GO terminal handoff
(PREDECLARATION-v4 sha256
`a8b868891c871342a0be3ce02fc267f9b72308cd17216d437716a14ce1bdccc9`,
branch `work/x0Ksvf-cap-boundary-20261211` at `b78b17df`). The durable
Dec 12-13 continuation was reconciled from its hash-verified bundles, not
repeated:

- v4: B1 PASS, B2 FAIL (jackpot-dense mean -112.40; 15/16 exactly 0.00; seed
  1082 -1798.47), B3 PASS (core separates 32/64/96/128, NOT 16), B4 PASS,
  B5 FAIL (width +5.95, saturated).
- On seed 1082 the caps 64/96/128/1024 are byte-identical, the per-molecule
  pair maximum is 57, and OFF/ON64 have identical truth 31-mer content with
  full read support. The delta is a repeat-mediated contig-origin/duplication
  exchange, i.e. a representation effect of the linear alignment score.
- v8 corrected the extension read-id/pair-index defect: the fix removes 1082
  (+1688.00) and improves independent-dense 12/12, but regresses fresh dense
  jackpot (12/12 negative, mean -424.36, seed 8195 -4826.51) and was NO-GO.

What no prior experiment separated: the two coordinate gates were always
built together. Whether the dense harm comes from the **seed** gate, the
**extension** gate, both, or their interaction is therefore unmeasured, and
the 1082 removal cannot be attributed to one gate. This predeclaration
measures exactly that factorization at the corrected index.

## Question

On fresh dense-jackpot cases, which component of the molecule-aware rule
causes the path exchange: seed-coordinate admissibility, extension-coordinate
admissibility, both, or their interaction? Does the same component explain
the consumed seed-1082 control? Is the effect content loss or contig
representation?

## Named mechanisms and predictions

`D_a` is the mean canonical `score_panel` delta of arm `a` against `off` over
the 16 fresh dense-jackpot seeds.

- **M-seed**: the seed gate is the active ingredient. Prediction `D_us <= -50`
  and `D_ue > -50`.
- **M-ext**: the extension gate is the active ingredient. Prediction
  `D_ue <= -50` and `D_us > -50`.
- **M-both**: each gate alone is harmful. Prediction `D_us <= -50` and
  `D_ue <= -50`.
- **M-interaction**: neither alone is harmful but together they are.
  Prediction `D_us > -50`, `D_ue > -50`, `D_use <= -50`.
- **M-unreproduced**: the both-gates effect does not reproduce at 16 seeds.
  Prediction `D_use > -50`.

The `u` arm (molecule support arithmetic without either coordinate gate)
separates the arithmetic from the coordinate gates.

## Arms (compile-time features, no runtime switch)

| arm | cargo features |
|---|---|
| `off` | none |
| `u` | `umi-molecule-experiment` |
| `us` | `umi-molecule-experiment,umi-seed-coordinate-gate` |
| `ue` | `umi-molecule-experiment,umi-extension-coordinate-gate` |
| `use` | `umi-multimolecule-strand-experiment` (implies both gates) |

The refactoring only makes the existing gates independently selectable:
`umi-multimolecule-strand-experiment` still enables both, so every cap sweep
and the v8 behaviour keep their exact feature meaning.

## Cases (fresh, unclaimed)

- Dense jackpot: pool `jackpot`, 520 molecules, 20000 pairs, seeds
  **6000-6015** (16), arms `off,u,us,ue,use`.
- Independent dense: pool `independent`, 520 molecules, 520 pairs, seeds
  **6016-6027** (12), same arms.
- Clonal: pool `jackpot`, 1 molecule, 20000 pairs, seeds 6028-6029, arms
  `off,use`.
- No-UMI identity: ordinary `pcr_jackpot`, 2000 pairs, seed 6030, all arms.
- Consumed control: dense jackpot 520/20000 seed 1082, all arms (diagnostic
  only, never in the GO rule).

Seed exclusion basis: the durable x0Ksvf records claim 900-1103 (v1-v4),
1104-1151, 1116-1211, 1400-1407, 2048-2055, 3000-3017, 8192-8216, 920-935
and 992-1039. A search of every durable x0Ksvf predeclaration and report for
the 6000-6030 range found no claim. No v1-v4 panel is rerun or retuned.

## Metric

Canonical single-truth `score_panel` from
`benchmarks/raw_multitruth_alignment.py` (pinned), applied post hoc after
every output is sealed. Secondary, origin-invariant: read-supported truth
31-mer union recovery (`truth31_union_recovery`) from
`benchmarks/expanded/pcr_jackpot_umi_molecule.py::canonical_kmers`.
`delta = arm score - off score` on the same case. Per-molecule pair counts are
recorded post hoc from the evaluation-only labels; labels never enter
assembly or scoring.

## GO/NO-GO rule (binding)

GO (mechanism resolved) requires all of:

- **G1 integrity**: every declared arm exits 0; records are unique with no
  retry; `SEAL.sha256` verifies; the no-UMI case is byte-identical across all
  five arms.
- **G2 reproduction**: `D_use <= -50`.
- **G3 attribution**: exactly one of M-seed, M-ext, M-both, M-interaction
  applies under the thresholds above.
- **G4 independent benefit**: on the independent panel `D_use >= +50` with at
  least 8/12 seeds positive.

NO-GO with named reasons otherwise (`G1-*`, `G2-unreproduced`,
`G3-ambiguous`, `G4-independent-benefit`). A mean effect smaller than 50 score
units is never called attributed. Sixteen paired dense seeds are declared
adequate for the both-gates reproduction (v8 observed 12/12 negative at mean
-424); the single-gate contrasts are reported with their full per-seed table
and exact means, and the 50-unit call threshold is fixed before any arm.

Secondary classifiers, reported but not part of GO:

- **Content**: if mean `truth31_union_recovery(use) >= mean(off) - 0.005`,
  the dense effect is `representation`; if it is below by more than 0.02 it is
  `content-loss`; otherwise `mixed`.
- **1082 control**: which UMI arm(s) restore the consumed -1798.47 delta. The
  smallest gate set whose arm is within 100 score units of `off` names the
  gate; if every UMI arm is close to `off`, the effect is cap/arithmetic
  independent; if none is, the control is not explained by these gates.

## Sealing order

1. Build all five binaries from the same tip and hash them.
2. Generate the declared cases and verify every case digest.
3. Seal this predeclaration (hash, commit, push; board post attempted).
4. Run arms only with an empty environment and
   `--reads1 R1 --reads2 R2 --output OUT`, `RLIMIT_AS` 4e9, `RLIMIT_CPU`
   2400, wall 900 s, no retries, no seed/truth/label/reference argument.
5. Seal every output by sha256 and verify `SEAL.sha256`.
6. Only then open hidden truth and score.

## Pins

Base tip `460afca9` on `work/x0Ksvf-extension-index-20261213`.

Source files (sha256, relative to the tip):

| file | sha256 |
|---|---|
| AGENTS.md | `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d` |
| docs/intents/021-alignment-ram-qualification.md | `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747` |
| Cargo.toml | `c1d95cf90659e48b119ce1ab7155becb7a7af47f8a1075eaa85b20a29655d016` |
| benchmarks/expanded/synthetic.py | `4e1b380b1442164052213f93b9bc7b5cdb8c7792a412a5b3857434249bcae919` |
| benchmarks/expanded/pcr_jackpot_umi_molecule.py | `c557560a644eb62468edaf3875bc7d9a096696ca1e46bae67e036a70621e1590` |
| benchmarks/raw_multitruth_alignment.py | `59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973` |
| src/assembler/reads/load/seed_counts.rs | `b2975425a9d19eb1fb813e0a38c79ea24355235b36d033ca1f40d63123f673b4` |
| src/assembler/reads/load/seed_counts/molcount.rs | `7a6bed5680a0a192f82374a042767839201300493d5aea2d65f2852e61f861c0` |
| src/assembler/reads/load/seed_counts/strand.rs | `e4be41624f8728caae6463b5ca2af3ee68429c97a723c625a82b54564ae0d5a7` |
| src/assembler/reads/load/seed_counts/strand/support.rs | `5e4afc2843b7d6d64e4f6c75e1cea19b69583519f54b9ca58e037c301350a6b4` |
| src/assembler/reads/load/seed_counts/strand/insert.rs | `558ba7d1aed9b1cca50bdaa3522c97824cfbd2b86b963eda4e2422266d5a9e36` |
| src/assembler/reads/load/seed_counts/strand/position.rs | `ffdc249dfee24283d954e6d3cf672d329cb7781cc9d68034452ba533c25109af` |
| src/assembler/extension_helpers/choose/molecule.rs | `03ef406f62b06b7bbb6282863432e224200d967be8524aae4b2e4a33dcfe97dd` |
| src/assembler/extension_helpers/choose/molecule/admissible.rs | `1133ceb15042d9e9adafff32eda594950785e3c2a10304cf1d4b70b3c2bd413f` |
| src/assembler/reads/types/support.rs | `2742298c610fbae10f805792bbc61a513e448b0cb68aa79682a2ec0b9a7749f1` |
| src/assembler/reads/overhang/view.rs | `dd26b912d1bd03a7145c97b996c20546852b562bf120bb59a6829f9786a38965` |

Binaries (sha256):

| arm | sha256 |
|---|---|
| off | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| u | `29217796e3cd1957bea31b38f264ba114cd90924f2d294638d2f760247be6626` |
| us | `954c11fcea653914678ba7a05ca81a0b1e68813930f03981e50a5e37e4619099` |
| ue | `0a7f3694a1d2fe0a5881bc70fa6b3aa8dd3b0b168abd4fc1f3c57b974cdabe12` |
| use | `2d2a195d9f1f976e12a53ec76505189da2f6dafa952ac3225eb404211b426aa3` |

Case set aggregate over
`(case, manifest sha256, R1 sha256, R2 sha256, truth sha256)` in sorted case
order: `05074edff36ced0bf22f756480f1111754f1d56b662880d44866a8bc84ba15dd`.
`case-manifests.json` sha256:
`61e2075c512ac90052ea0ca44ae72b9f0d24efa4535dcadd3adc47af89d1dc0e`.

Harness and pins (sha256):

| file | sha256 |
|---|---|
| scripts/gate_harness.py | `57e314a82d3ae9b4cf6e4d363ff8571d6df061ccf08e9143f37ae86713b2e507` |
| scripts/gate_run.py | `4774d190af851e96afd41bcd85d42d3fcd1fd2232ba143ba1b8962a3f5ba1fd9` |
| pins.json | `7758eb62ecd4c3d1c9f54e657e093b59e6e47b3e37a335989648057c0296d3f1` |

Per-case pins (`case  manifest  R1  R2  truth`):

```
clonal/pcr_jackpot-jackpot-m1-s6028	7827b3210ae1629cca1a0c0d00489c05e03b00c60849c957624db26e8987bd8e	8278c36a38998c1f9206a76f985fc67be9b38e3e672613d1f4bf13eb20fb438a	b9a758e43aef5435acf48321dfa4f2fda18ca901c0ed758b759c055a17de34b8	102db167e84e1f3f0a12d9d65d6c25554018d6b0980f98c8c7d38b8f22d71186
clonal/pcr_jackpot-jackpot-m1-s6029	90c2a7ba7937ad31c3de0b7252ebd225d371b343c202f96d23d6794a7bfdc568	e9ec6b37b57ecc6c1c758f39c66d5c54f054da8b2f8cd450fa9d656b27b38b72	c18d9246562d329d45f0231473b26b8d3972b989ded5797d566cbbe82f2be7c2	f8bfeb73b0fe60763046a1e167cc31904387bf98893fda5bef3fb2df379414de
control1082/pcr_jackpot-jackpot-m520-s1082	9d435b5e34975f245f30634ffc7ea9bd68236c3650198d75de48ac74c473e411	7e29e0cfd945b95f8a131011a394dc00a78d1d295369377360b2a3cc473f51c6	f937c3ad1620bfbfb95544d75bd3cc45c9dd8571ad98395f6bb661f5af08def8	3c02ee0371d2accc4cb5513362d41a7bba8505888604866cbe1195fb3fbad51e
dense/pcr_jackpot-jackpot-m520-s6000	6ca573938e711aa0428baaa8926b477b4964396fc8511aa407955126ed52caa8	e50747585bca8d6223efea6015cd37ad746f7dfe29353fa7d0a29c9422fdb035	c5771ab277e3360f8ceed30e74ca27c023a6d458e01635f328905e8c8051d2de	1e45b1ac5a9cec2cd4314fcee4ca569dbd311de3a89b0db917ed24539b180a3d
dense/pcr_jackpot-jackpot-m520-s6001	46f16295a3b214c847f03c2bc0a16a0ed13cca0abd30f00dd9dc43f408265e25	d163eff67831a373a7c8ee7961470324ff889384e3bd4a6a83e7a15b87ea8bf9	c194e16238d593273b89f7e7ae0661d5617e6635b707911b8e74e57d099cafb2	70381184471c847968c33c59dfe473162f9ea4258c7a5ad1958c9aeb10b2e3a5
dense/pcr_jackpot-jackpot-m520-s6002	0606d97c80fd77ba001427be3eee057d99a9bb9e073795db34b4db9121250c32	ec115dde837ee4ae29300683ac591e4ee9fcfad7826522f4115b8113dc242f30	daa7f327b72a23b62cac908f2e0dffdfbc38a47e685c508558ea2d256b5335ba	145fb8c5f50db053fe139ee0c0b8b4ff886276548f29d160047fdc5da56ab9e7
dense/pcr_jackpot-jackpot-m520-s6003	235bf0d559777d7d2008f5a7af0c8b07d1f8e9dbcd5beebb1f9dbea86d3c2843	b531e1179ba3947d54b12593d858e3fc284a1264cc3cea8356440eb7e8782f5d	b2bc020eac8b629d127bc1cc31575df1d7b1a7cb4781ddfea7db046eb3aaa081	330f77aa64b23190ce53ce37e30f8acc2ec01eabba4c9a83d1b22d366812a185
dense/pcr_jackpot-jackpot-m520-s6004	39dc5c79ec2e2d6c79eb8c4889eb82b458c74ac192bd2e6ef29189ab1d5f7d86	ac475df18d33802e2f7579c35dad64fbfeede12d2bcde3a62630c62a321da21f	991f3191e46fca2c18c955aa0b3785a4fb5964b34a160f20dbdefba6c58833b8	9315836c0043230f6acbcd0c0697ddff2bbc4627c82d992ecf0f825fefd47de9
dense/pcr_jackpot-jackpot-m520-s6005	b920cad110a201cb9531f74b43950acb4d16bc554f121577a7375361d69b883d	b57f603ecbe9e2ec579a733e516b045b6531f187ae425cb9ce21e10ef2c0b389	f8cbed40946a3590dbe03c7dda78bbb0e6e0c167d14eab79abc76e88def013ba	b48acb55186ee9071d60561bde36ed7f7c39a716b697de4f37a0261598fd857d
dense/pcr_jackpot-jackpot-m520-s6006	af82046199585f09a49fcbc312be1d8f417c6da183716d1a09c930227c6e3ccf	4a2e16ec2b6be2c7ce6e6086dd81e5de7987fdcddb8c8b250134249a8182284c	165674cd4faec1a4303feba81e9fe7b1b1919e48923e42c3fddda1037bdd2faf	27efbb60f2ccd9bacf1a2c0ce0ffb34ca449d822aa8398c2d2a5f95ed2840b11
dense/pcr_jackpot-jackpot-m520-s6007	77a3f28238cdc879f9cb99eb2786a21b9fe939bcb5bdf6687fc4818bffe444a9	5f693a0c1bc39ef0dba0e1be90e5a965bf1064f377703ff42c7062b11af2ee57	ed679e2afbf5042074a369fc526425ab39c9c76b253466ad35d71ecc8be079b2	6309cfd2f3e150b58bd864efb5fa842ea13c097ec00f44f72396c83b7740329e
dense/pcr_jackpot-jackpot-m520-s6008	0c4c77c857978b39a4ab57ed7ee8862d1753e3c89bf51658fdc11ea9ada833f3	b26e5fdb4196143f298aed77b10568fc9f108f5d73b04f5200a2adf9ab295154	34b4b93934ab71e409afa1b7a198962882191b43a8a50519a1b3381657249f20	aecec1aecbfe947710d7dca883756bbd34692556d83c1140d3462c0e0a942ca6
dense/pcr_jackpot-jackpot-m520-s6009	7fb03706eea9262f5380a8b6b3f3a422a15ce08a40d4ba39eceb5144d012a60e	f705df4ecad25551d25b83bb29d56f0c4b5274d18ee80e56078d5df748a91466	bc1f78826de3b46d04ea86f3a05fae03a519d2bccfd1930f44999e6c33d9275b	2443caf1db9f4a8270af5400436c61dd844f3f389beb8f4ab629c6fcac21917b
dense/pcr_jackpot-jackpot-m520-s6010	24434062933a8e0124d6a722402d90b45983100b02c5e3273cb21723c099e316	749480414a3719d382c5e2af11ea321c2392709f11baa9dffd304d4c3aeba9ae	e4250d0aeb980ade1926e6bd4091bbde260b8ed8da0954f663db9a63cbcd3232	174d4f847ec4505e605aa1f9fc092dbf9b218bb13c4f9276a08cdda6bb5173ff
dense/pcr_jackpot-jackpot-m520-s6011	0195df1e216ba13792b07ad80ff3d3726814374675dffa056543a70bef17fbe8	98095d82cfcbb5d9ad4b6009b953ff4783e731ad07a412f566c41ba604a53c62	8a883f48347ca74cabb8288186b50e1ea4b1394757c638161b480c4abae0cfb3	d6cdca326d0ee5bc49bd05fb80403851a809d0d54667935bbaaf49d9558529b6
dense/pcr_jackpot-jackpot-m520-s6012	88c76a4b4681aff0a4fba44ed6464cc5d581e5ebae4da03bac2c7ce824f92483	04129706d01fc529c697e1003dc00d4eaec716620e0c34c63404e7d53e784886	7e165e7388288778fc9e2ef0867536454d2a952499084172ae1e145e826b350f	6745bd723d00d69ea835d946c9a00544c39fd66d9afb709ba891aa1820c0104a
dense/pcr_jackpot-jackpot-m520-s6013	368c89a75cb5f77073a80646984338338e1ada638eaab16789f85b2918b2ab67	756c2e44cbb1d4127ba51bbd31fae6be37fcaf67fd1e3dae2f70a196c647d4a1	340d3a10d9ebf23acf2e42b0f44accd34f64161086132f8346e63ae7ccb56833	4a78418bf1b3bd50decb132e3f158fa49bc0d8c9815ffd661d026316a3097b86
dense/pcr_jackpot-jackpot-m520-s6014	e00f1a4490fb1221c7db167e6dcc3f1227ec2aae86078f4fde45ca60c6e13814	26f335c85b5ca6e38da9d3224165309be0cb14e656a2a5fdfb987d2ab41c0eef	645a4575a9bcd2010fb03644735ace5894e0c2d4ad0a9e81f7a4c7925da16700	7ae9538f960d91fb247edc03adcab05fe7027ae6e3f50dff7875aa08155149ed
dense/pcr_jackpot-jackpot-m520-s6015	3ec9d01740778089a9efb817f1d728cb2b54fbbb12de3a695bd6ca5f417412bb	a2e8cb96fdfa927e51e28686831db6899b77eff79cd77094bbbb3e5f3c80d15e	92787fbefbf7b8d66058a83093964227819fe01de8aa1efa2ef325e309d995b3	765127e101e8c4aaf0572a7f3496604a70ac55a43463b2f07f8d626b382cdbbc
independent/pcr_jackpot-independent-m520-s6016	125033e244b65c0fbd7f7219816aaae592ada7deded0eb1dbc649987efe9e985	cceea1c820bca7ff8dbb519709d94e52f3742ed550dcb21496be5aa8417b88ed	aa3f9d17615fd38fa882a317f0cd518f186edb32e503f679526d4dc149452cdc	20487c360c9648f8ea0ccf5b87d0e878ae9327c52b441c11f63bb270ed8ce18d
independent/pcr_jackpot-independent-m520-s6017	8ba3d3aee5be77f52c43b35cc4491e8e6c547997e2fe07df8e219dee7600ded9	08b5ae3ce19b78e58e84ea5b0d4fb1de16aa160d88397af686767bebd06a7258	5dd912e3763382948c5620053d586954770a4ef0bcc6ea92f5f2c7e5b479d078	b18608e883e1d09d072f5d267bb90cf4ed6fd65a11cb639cd6735616616baa72
independent/pcr_jackpot-independent-m520-s6018	9fdf92f42cee4dffa773612f4c3d62193e84e80e128af69722d126979b452ab2	4f3b1e5a4f8ce47bc158bb5b6b86e68ee1b787322725274412094ee3c40171bd	3984c0763de6e66c583e84b3c43d9a5b8e4b7e0b8b01c2ee70b1c8dd02405f20	87c362d850342d9da84a3a353993dd162c5de3398177d8d6c2cf523b1d79b041
independent/pcr_jackpot-independent-m520-s6019	efc5cb3aa5cb4f8c7b6be4ce6c91af1596162653d147240f1caa328e230d4ab7	f6b07fe777e3e39fded9158ef38cb4a3d2965d50344eac4113fc055d6b185180	cffdee84fe4464a70562d800ca6b3d5b88094a6152dbd827e44b918a02ccc3ed	ea52bcf9fb87681328597b9344c842d0684fdcb31e742c35dd16eb1189e913da
independent/pcr_jackpot-independent-m520-s6020	a82ba3871768bf81c8f93baf8779be38d02fd3f8bc1f1f20140132b8fb02487f	cf741bc2bcc24c63c4d411f24e67838a211a634c5d8b7f50d4e7773a96fa53a4	b95e52f70fe41268d9969a140aefb127cdd16fb061e4a2f841a011b1fa56d166	91190369f4b3a68abec4feaa03c956411458ee9d7220f6eac24d37ca06932f39
independent/pcr_jackpot-independent-m520-s6021	2abd84acdf4471f8e631d46146e46d9f867c8a44bb37f01a2eeab98e40a7c69e	ca427f787c8c6ed9301c225f5c52dd0951c8c3d326a0e2252613e42a021b48d7	69b5469e24010f9a27e4e3890a6f43928e18c4415370a4c2581dcfd3c8e9645e	e8bfd8bed61a518ca140dff1b2a7673948963728ca8f8e9991f9defd530e235d
independent/pcr_jackpot-independent-m520-s6022	f067be7382285946be02071b3440b43d13f8b96345384a1b6397a3af9fe43b96	d5669da5b9486a6ab7134786dc283c7d7f0d8a7056fcfb91367f972a86729220	2139d939c2c31e59a13872ebaf1c641368628d1f035c0ac1315d7c60e4308de7	3afb4ebbc24360467cd9e12e20566853af1935a4e398d995afbde8c6aed01ab1
independent/pcr_jackpot-independent-m520-s6023	52867b3e0ce12f3664d761ba628c2f4357fd12ac8c5eb43f91b5e012b1c9db82	58f80bd1bf9f140088c2aa677203481d6a1a6bbe0d6e93267ad03a91e85b3840	2b172fcf99887ff98a8f519de6832975c216cdd0362bbf9b351c64a5b345cb6c	43b3179c8b7c5344e9446f204deb05b1bf8ae30a160d7400057e2cf996451b11
independent/pcr_jackpot-independent-m520-s6024	7d3bc526def21d7066660f5adb768c60fb7f1e42fe50d34b6340da8daaddfc45	b6340a4af2f37d4820263c173cafb5ac76f15c245dcf783e4ca2dd1bb31b47a4	5ec2b0341131ca737bfae5e61b22a628658e2cf6d52c1101b978e080f577fa20	8bd3f4c0e08024d1857b49715a70735895aea5c89639ead817a7fa42c3cad733
independent/pcr_jackpot-independent-m520-s6025	e76c751703f605f2ada64de7e17155a6f6140b001cb84df70dcf5894d07e3456	ece17e8de40ee540c34dfa664ce164d850f452cfea8fa79de0526a9a5b72fa40	c29a362754c11865008850ec8cfe0a0c835262df6fa3b4a86cca0e9b2e4220ce	f56d63c13d0f435ad93199946fa27d608cab593f239fad4a9ee18b1dd886911f
independent/pcr_jackpot-independent-m520-s6026	4adbd5f9fd9e565c066ba4870f8ed4dcd10c72cc016ee208954f300f0def7a4c	02b20b4d134b96883a3b39c1d51b8291dd22f160a2450b97d54a8903c6c260b6	0d528d07a8a54e58adcaa391815046926d6844a1066033f19a67b2e1d7b5d72c	227095d44f2ee1bb29dc69cfa08b535dbd8b88ed8747f6782a4c3a0fee8c52b7
independent/pcr_jackpot-independent-m520-s6027	0891bc882548239d112e886446e94c2895f338c34dee8ad7fa7cd6249131b762	0ef148dde2f4178b1986cbf7d39ea4b6b4c8e1bdb8f710cbb4343a2a76a462d9	563df8aba065721c0b5dc34ce18280834ee1fb402f32cdb0a4411cfc330cd50e	10339f7034758ca34e9766961733474ae2bb77dba00a9ac99fbe58d9d522acbd
noumi/pcr_jackpot-s6030	bcf56a464be6fc4403e3f841d52fd973da369ba3a4817d0ced209e5e4d285595	8255c3ce46c85c480fb71acff1d59bac7cdb274daff05c879a415a9ecaeeb69f	a5c5b30906d408b1b59a605648fcd6250ce5b7510e1e124902531395e381064e	5e48f212273b319319a1d7750580455a697732adf52c1d4a960cebfc1ba76392
```

## Non-claims

Native-only synthetic evidence on fixed HXB2-derived truth. No MiCall,
container, physical data, qualification, promotion, Ψ, publication or
default-enablement claim. The feature stays default-off. The consumed v4
panel is not retuned and the 655-arm matrix is not rerun.
