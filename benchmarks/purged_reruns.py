"""Count founder-sanctioned reruns of purged frozen-rival successes.

Founder decision 2026-12-17T18:44:15Z ("Rerun them", see AGENTS.md "Counted
rerun of a purged success"): frozen-rival arms whose published success lost
its whole local evidence root to the 2026-12-14 disk purge ran once more under
an ivanka.p1.sanctioned-rerun-purged-success.v1 authorization. For exactly the
pinned arms below, the rerun (published as a later attempt of the same version
and input) counts in place of the published primary success, whatever its
outcome, so every counted metric of the arm comes from one run.

The kept-root rerun ("Rerun the 12", 19:27:14Z) and the failed-arm rerun
("Rerun them", 20:47:14Z) count the same way. A failed-arm pin names
replaced_outcome "failure"; without it the replaced primary must be a success.

The founder's single rerun of candidate 6796a50's H017 ("Rerun both",
2026-12-18T15:58:49Z) counts the same way, with replaced_outcome "failure".

Every pin must match exactly; any drift fails closed instead of guessing.
"""

# (version identity, cohort, canonical alias) -> pins
COUNTED_PURGED_RERUNS = {
    # Intent 025 (2026-12-19): three arms whose earlier grants ended in harness faults ran once
    # more under ivanka.p1.sanctioned-rerun-procedure-025.v1 (abyss H051 and H165, megahit
    # H029), as published in snapshot ac52611e. Each newer run counts in place of the
    # published primary; the abyss reruns ended at the 4 GB cap, an assembler failure.
    # abyss H051
    ('4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206', "synthetic", 'H051-e1a3a3a18bd84f22'): {
        "replaced_evidence_sha256": '18d93cb24e79816a21705c269edf74111a53355d887e5f469291f53ce5426f2f',
        "replaced_outcome": 'failure',
        # Intent 025 rule 4: this run's folder was lost; its rerun70 run on Dec 29, which
        # again ended at the 4 GB cap, counts instead, as published in snapshot d88a8720.
        "counted_evidence_sha256": "06e84faf51f098847691caa7e5b5deed616a2324621757ba96410850d42f416c",
        "counted_outcome": 'failure',
        "input_sha256": 'e1a3a3a18bd84f22fb6ef8e9f70a91ce5d13b8dd73ebbf563b5db7c2738f911e',
    },
    # abyss H165
    ('4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206', "synthetic", 'H165-37aa0fa3d394b739'): {
        "replaced_evidence_sha256": '3be0c2f7923f793138aaf9455bc3f65dc298da8468f45c243e1c9c93da421fe3',
        "replaced_outcome": 'failure',
        # Intent 025 rule 4: this run's folder was lost; its rerun70 run on Dec 29, which
        # again ended at the 4 GB cap, counts instead, as published in snapshot d88a8720.
        "counted_evidence_sha256": "5b57f75905f22f1684d4cc57e2943839e43d87d4903c2ec75648f56ba7829fe9",
        "counted_outcome": 'failure',
        "input_sha256": '37aa0fa3d394b739432f67358a745796261e34d85eaa831188b6c093ca80bd7b',
    },
    # megahit H029
    ('905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46', "synthetic", 'H029-660e4f9913aadd3c'): {
        "replaced_evidence_sha256": '23943b62946b5c0183e080112ac1e0d05332b503f0c82d63096854a79102e968',
        "replaced_outcome": 'failure',
        # The intent 025 rerun's folder was later lost; its rerun70 run counts instead.
        "counted_evidence_sha256": "2b6276570c0eb17950de05173c7de0c70a0f5db710a80e49705b56ed33216132",
        "counted_outcome": 'success',
        "input_sha256": '660e4f9913aadd3c4fe556423f0854e5804653efc9a52b3c59ec3ee81438c3d0',
    },
    # Intent 025 (2026-12-19): four arms whose earlier grants ended in harness faults ran once
    # more under ivanka.p1.sanctioned-rerun-procedure-025.v1 (H304, H333, H382, H181), and the
    # "Count caps, rerun rest" rerun of H294 published after the earlier pins. Each newer run
    # counts in place of the published primary, as published in snapshot c90d175a. H382's
    # earlier counted rerun was a sealed watchdog failure, a harness fault under intent 025.
    # iva H304
    ('16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9', "synthetic", 'H304-43c4c14547c1237c'): {
        "replaced_evidence_sha256": '2f02486458cfa0e2ef67e577c2386bc36196c5c52f3c6375b7498f46e13e7dea',
        "replaced_outcome": 'failure',
        # Intent 025 rule 4: this rerun's folder was lost too; its rerun70 run on
        # Dec 29 counts instead, as published in snapshot cbc1299d.
        "counted_evidence_sha256": "2e599e586c37d228119ee154ad4831bfb1cef5a818c132a0c05e779cd0bbebab",
        "counted_outcome": 'success',
        "input_sha256": '43c4c14547c1237c0f5e52bfb0c5fbc5d42f647ec73c03ae0aa013fefa7b274d',
    },
    # spades H333
    ('a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64', "synthetic", 'H333-173c31d6321a2fbb'): {
        "replaced_evidence_sha256": '309cea342d4e33d88be5131c68175aed6bcdf1fd37a65d5d27a0e69b5a5d4f7e',
        "replaced_outcome": 'failure',
        # Intent 025 rule 4: this rerun's folder was lost too; its rerun70 run on
        # Dec 29 counts instead, as published in snapshot cbc1299d.
        "counted_evidence_sha256": "cb487dcc84d05808cfa0444dc97b96c3d8174666c7cfdee34cc71ef93b986693",
        "counted_outcome": 'success',
        "input_sha256": '173c31d6321a2fbb68178c90b51b8712f7212a48164956769b9eb0c143d6919c',
    },
    # spades H382
    ('a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64', "synthetic", 'H382-14ece8c99385f89b'): {
        "replaced_evidence_sha256": 'f20f15bf5765d569b80752a38223ae47d0b56264a5d5623fbb00a30dd2c66035',
        "replaced_outcome": 'success',
        # Intent 025 rule 4: this rerun's folder was lost too; its rerun70 run on
        # Dec 29 counts instead, as published in snapshot cbc1299d.
        "counted_evidence_sha256": "0e0e5999aa75b5e70e374d819a6839d6bbd8d7783fea51c4f15ac78b71a50c43",
        "counted_outcome": 'success',
        "input_sha256": '14ece8c99385f89bd959c879cb04288796826295f76dce41b20ace2942ab368d',
    },
    # haploflow H181
    ('a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250', "synthetic", 'H181-b5fa1dcc06a421e4'): {
        "replaced_evidence_sha256": 'b78c4c4316b9ce31ad539e266d7f4a1c5bcab96df9d446c976f4c4821eb6002b',
        "replaced_outcome": 'success',
        # Intent 025 rule 4: this rerun's folder was lost too; its rerun70 run on
        # Dec 29 counts instead, as published in snapshot cbc1299d.
        "counted_evidence_sha256": "24f71ce1fe7ad3060bd054b12c8c13555baed3e8889629970a6c59b0e865bddd",
        "counted_outcome": 'success',
        "input_sha256": 'b5fa1dcc06a421e4b07f2162cdc23785bdafac6e7eeba501445fcb8f6697ab85',
    },
    # haploflow H294
    ('a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250', "synthetic", 'H294-a64260e638646e6a'): {
        "replaced_evidence_sha256": '92eeed25a4a481be2fe200f5fe4c409e2589c37e87ee186b1276cac66a0d9bb8',
        "replaced_outcome": 'success',
        "counted_evidence_sha256": '3387983c5242aa1dfe81feef50575cc0f74194c3046eed9c3695e3eafa1526ae',
        "counted_outcome": 'success',
        "input_sha256": 'a64260e638646e6a86016ae7fde40350877c80466875c590fa8f9e6f888ce603',
    },
    # 2026-12-18 "Count caps, rerun rest" (19:10:41Z): the 15 harness-failed or interrupted
    # frozen-rival arms on replacement inputs that ran once more and reached a terminal, as
    # published in snapshot f3872e2d. That rerun counts in place of the published primary.
    # abyss H182
    ('4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206', "synthetic", 'H182-7bb4c127e03bb6d6'): {
        "replaced_evidence_sha256": 'b4f9e991166ad9abf43c7ae15f5a125b749232ed3e0de99a455c13c96dff0f98',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": 'd760ff3cf145ebf364ef2dc31eae5bc9818889315adc5dc32555e84e4b2c29c9',
        "counted_outcome": 'failure',
        "input_sha256": '7bb4c127e03bb6d66009d757b7d7378c01333831b4366053fb82b728a1e548f1',
    },
    # abyss H229
    ('4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206', "synthetic", 'H229-93010cd4b54f66bc'): {
        "replaced_evidence_sha256": 'd7c895741844e3f9e21274e24fe896338edf7ad7db7f4f9df676d977578cee72',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": '5d799d3b0356df6fba85c2dd05967ba64b64bddae9acce8385613616967b860a',
        "counted_outcome": 'success',
        "input_sha256": '93010cd4b54f66bc2394730acf2b3b81b521af055de1bcbcf3ff295970bd5209',
    },
    # abyss H380
    ('4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206', "synthetic", 'H380-f014e4b6b7a04831'): {
        "replaced_evidence_sha256": '620d5b0ea8a36f08a0efe96a7b4abe3339b7b6e953bc46b4c9198708435b2dcc',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": 'c282c2a4a67d8b80c51ebedbc91ccb6499d55cf5b4e138852153963f94f5a5d6',
        "counted_outcome": 'success',
        "input_sha256": 'f014e4b6b7a0483198a56c13d6aa9532adbba7db023d50767d197de924cb9064',
    },
    # haploflow H173
    ('a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250', "synthetic", 'H173-a4214bb8961f4ea3'): {
        "replaced_evidence_sha256": 'bfaa425fc825e3f13d3bb3ea78fabca122d81a3fd68972685badaff414bb827f',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": '94faa8e8f7527a34f6b06e5afd2844bd7fc3e9eb290967cdd2cff94b43211438',
        "counted_outcome": 'success',
        "input_sha256": 'a4214bb8961f4ea33f5ee741bcc9ada1760fb79eaab979ca18b0f782064cbeaa',
    },
    # haploflow H183
    ('a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250', "synthetic", 'H183-862a2b2278014cb5'): {
        "replaced_evidence_sha256": 'cedb9253f9060c169a89326cf4cf1ff307c466817c07ac3cf7b5c1a2e8e5b64d',
        "replaced_outcome": 'success',
        "counted_evidence_sha256": '7fa174cd658440eb41b9db0e1ee8680cfe7b299f6f10455275d2db4d8b069788',
        "counted_outcome": 'success',
        "input_sha256": '862a2b2278014cb554f50be2079c86c69429915b3c02b354dd39c3f75dbb1003',
    },
    # iva H180
    ('16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9', "synthetic", 'H180-07dcf363e39c0f6e'): {
        "replaced_evidence_sha256": '39b5ac2f6a7543d87dc3498503eb4bcfc027848a2ecb8ea146abcfb7c1105532',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": 'b755fa8175130dfb64e043732dc237607846fb4ed601e9d9d2da2fba04dfeb18',
        "counted_outcome": 'success',
        "input_sha256": '07dcf363e39c0f6ee6c45de4865b473db72d82463ff7abefa8406bc866b25a9e',
    },
    # iva H182
    ('16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9', "synthetic", 'H182-7bb4c127e03bb6d6'): {
        "replaced_evidence_sha256": 'f5467218a986dd17ee322781391174d5f5008b8b1f6b0468b732481cce3f58d9',
        "replaced_outcome": 'failure',
        # Intent 025: the Dec 18 run was a SIGKILL with no OOM kill (a harness
        # fault, main 36e5a29a); its reissue (rerun12, grant 3) counts.
        # Intent 025 rule 4: this rerun's folder was lost too; its rerun70 run on
        # Dec 29 counts instead, as published in snapshot cbc1299d.
        "counted_evidence_sha256": "58c67875ab61e367f3c2a67d614561a69df7f4e1b3b933989e39edfa69bcf54e",
        "counted_outcome": 'success',
        "input_sha256": '7bb4c127e03bb6d66009d757b7d7378c01333831b4366053fb82b728a1e548f1',
    },
    # iva H321 (intent 025 reissue of a harness fault, rerun12, grant 2)
    ('16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9', "synthetic", 'H321-56a2980cea8c3a75'): {
        "replaced_evidence_sha256": '4311163eda11ec6415a1f422745be0d8b3440415df19faf4517d3641c8eb8a08',
        "replaced_outcome": 'failure',
        # Intent 025 rule 4: this rerun's folder was lost too; its rerun70 run on
        # Dec 29 counts instead, as published in snapshot cbc1299d.
        "counted_evidence_sha256": "1d1709ca22ed220952f869dcbb141145c30d125555bbfd8abbb8ab4128afb14c",
        "counted_outcome": 'success',
        "input_sha256": '56a2980cea8c3a756b9c7bd124c608f476a89fabfdd568010ffb5dfcc4be9a9d',
    },
    # iva H325
    ('16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9', "synthetic", 'H325-72e6030200ae7f76'): {
        "replaced_evidence_sha256": '2997507c10c7a176812d2affe7d713ada1627221681986c5d2d51d3eafdd2bf4',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": '4c790b2ef16c9bdf643400f35429739cc7cae6710523c80b8cd3eae272d32c6c',
        "counted_outcome": 'success',
        "input_sha256": '72e6030200ae7f762fcef995c61e4a78dcbd5df96830b37abfc632854a75e24b',
    },
    # megahit H095
    ('905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46', "synthetic", 'H095-078a9092e1c1e7d2'): {
        "replaced_evidence_sha256": '39d7416d77d6d0d123b359e88f530fb294070228863b22bec60dddbb41d87000',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": 'd455dc6b64b09b0beebf54535b83d0c78a827353075799f4cbcd46a529156150',
        "counted_outcome": 'success',
        "input_sha256": '078a9092e1c1e7d27b2b210cfc4b09652f8868ae4e4529c2dcdc364a5339e1eb',
    },
    # megahit H174
    ('905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46', "synthetic", 'H174-bd63ca32e1d0c30c'): {
        "replaced_evidence_sha256": '5d8f7b0970ca4923b3684e1d1f80523f5a9b708fae54c1d41c25937b3caf41b5',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": 'f81d69e1fad7e13432654eb17dcf913b944e3ee73430e814626daad3d94bb99f',
        "counted_outcome": 'success',
        "input_sha256": 'bd63ca32e1d0c30c00b04e28a9bc243b9b4b075668608baebd9bfc4dfb96f77c',
    },
    # spades H108
    ('a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64', "synthetic", 'H108-40a6bdfffbd3240e'): {
        "replaced_evidence_sha256": '9dd8825624d6d4598e207d31391a6e9d864fe9e4e94edc4c70811f25c6aeed26',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": 'fccefbde5acad1b05accf33d673b6e7e0296ec8225c6ca0e23de64b128f85470',
        "counted_outcome": 'success',
        "input_sha256": '40a6bdfffbd3240e7fded03d96d025c7594c74cc18518400b4838231666e3dc8',
    },
    # spades H133
    ('a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64', "synthetic", 'H133-267d9bb963273b93'): {
        "replaced_evidence_sha256": 'fedd4c30ae1dbff7758c54ccdb08b296970b55665a2045a25291184e2e711469',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": '52e9dfad9bdf821a13009e6afb215feb1b0543e5cefcc5e1e3c5697dea4508e3',
        "counted_outcome": 'success',
        "input_sha256": '267d9bb963273b93b0e7b2b7557c6e7ae1aa3a4a831dd7aa3c60521f350fc321',
    },
    # spades H164
    ('a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64', "synthetic", 'H164-edf43ca20978078d'): {
        "replaced_evidence_sha256": '99dc0b389d650ee353c43583fe60188d9edb6ad2d026323b082e822235726049',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": '10f0bfe474fd49530f23649720b6b73af4faa28e41f3fa9ad61f8bc777a2f141',
        "counted_outcome": 'success',
        "input_sha256": 'edf43ca20978078dfe4e858dff5e2b41fb9b29e2f36abeedfa546c530b07df93',
    },
    # spades H181
    ('a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64', "synthetic", 'H181-b5fa1dcc06a421e4'): {
        "replaced_evidence_sha256": '31d76ff90096e6f2d7ad3b7c9b7c96cadef82df75b06b5307c07fc0f9ae8ae86',
        "replaced_outcome": 'failure',
        "counted_evidence_sha256": '9effe83e216f4e7d49712709c469d6aa37c411a776d6acef31719b635f8daa57',
        "counted_outcome": 'success',
        "input_sha256": 'b5fa1dcc06a421e4b07f2162cdc23785bdafac6e7eeba501445fcb8f6697ab85',
    },
    # velvet H173
    ('89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c', "synthetic", 'H173-a4214bb8961f4ea3'): {
        "replaced_evidence_sha256": '3b3640b60fb09a23d81b05ac80c6338ededcd9ef6da0a9782cad3f613f6e2772',
        "replaced_outcome": 'failure',
        # Intent 025: the earlier count was a harness fault; the 4th grant (rerun12) counts.
        "counted_evidence_sha256": '14c36e3a96c4e653616653270ceeffd03e893b6b49357d204fe3cc7242109b1c',
        "counted_outcome": 'success',
        "input_sha256": 'a4214bb8961f4ea33f5ee741bcc9ada1760fb79eaab979ca18b0f782064cbeaa',
    },
    # 2026-12-17 "Rerun them" (18:44:15Z, purged successes), "Rerun the 12" (19:27:14Z, kept roots)
    # and "Rerun them" (20:47:14Z, failed arms): the 261 frozen-rival reruns on intent 024
    # replacement inputs that reached a terminal, as published in snapshot d9f83819.
    # abyss H018
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H018-068085b2a16943a0"): {
        "replaced_evidence_sha256": "09170d84d7f35ba37274f31b702133561ad7557c21ba61f3e68cad26acce31f2",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "1d5c644da3498949b438194d838f5516d1ca41fc2b27c5a178ecf2a5c83878da",
        "counted_outcome": "success",
        "input_sha256": "068085b2a16943a0eaa52c369c18cafd41448749726df447c11789d5038de426",
    },
    # abyss H020
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H020-cb6356615f9eb5aa"): {
        "replaced_evidence_sha256": "a85f00138f4439a0dcb21790746b14fe86cdb3a5665412eb0908d0adcd32335c",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "b1d18eb113e8e921c2ebf288427781bd61fefc1dd02b26e023b4bc6087e57fc7",
        "counted_outcome": "success",
        "input_sha256": "cb6356615f9eb5aaa8f2321f59948a817f533b0e04a7c2382eebba373a642df7",
    },
    # abyss H021
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H021-f10411b36c2d3365"): {
        "replaced_evidence_sha256": "5adabf8d9cedcfa082eecbd3e73facf7f44f3b5f96db5d73639310cad789c3cf",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "1bcf567ecd95508b458456b012357713f9161fe2e42ceb10376ff6b330d7ef25",
        "counted_outcome": "success",
        "input_sha256": "f10411b36c2d3365c144a3c23771fb9ab901e010b46cb57c510d045aac7cf90a",
    },
    # abyss H022
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H022-b6db267b85ed3f0d"): {
        "replaced_evidence_sha256": "8d433b6c93f0e8dde03da2d20247a107b027e597b7ef3dfdb96ab41bc4ba0169",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "94bd86b31a98f8397bff377134aabe1dbc672296c51ebf3222f659d0c716ff6d",
        "counted_outcome": "failure",
        "input_sha256": "b6db267b85ed3f0dde015241ed2ace51beab86e0f286e7be5d39abd6fc1d65cd",
    },
    # abyss H023
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H023-c47fffaa9c83af1b"): {
        "replaced_evidence_sha256": "c38cb05d0210c1c039296f096bd064410235ed70ed8907ae860c5c67520ce50c",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "0b9ab7fb6b650ea156dc3c65492daf4601ade6674801e0dfcb8106f52d1aee54",
        "counted_outcome": "success",
        "input_sha256": "c47fffaa9c83af1be1e33e1780b09a9fef245340ef2fdf50644bcc7c447858e6",
    },
    # abyss H024
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H024-2653ce1bb6f5ed4d"): {
        "replaced_evidence_sha256": "f07691a12c808c01bacb5afc37afe4881faa94628034c575a5a809470cec90df",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "3b68f9f455e198db27d270369d70a7696112932b8ecc83154806bda0e23963ba",
        "counted_outcome": "success",
        "input_sha256": "2653ce1bb6f5ed4d4989db978996b761bb50b44719498aa8be93ddb7a553f97b",
    },
    # abyss H026
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H026-3d078fe68d8289c3"): {
        "replaced_evidence_sha256": "e9e48d3183c308ceba411da03be4abed1154874efa134da81112adf1f75fa41c",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "0d00f57f09c703bc88dc981650541e101e9df29aa276cdd292a6c8b4970bae38",
        "counted_outcome": "success",
        "input_sha256": "3d078fe68d8289c35548f693e6f4a0483684b01681e7c5ba6a94c41bc24ec13e",
    },
    # abyss H028
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H028-b8b750f323c21560"): {
        "replaced_evidence_sha256": "d6ce31956a7a5bd051059a17b9e8fc11ceae816f8a72dc0991d09a4e915b94f1",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "250b8c97efce8c2e46da6b6d1521e53d75e291eebaa2404f37b5612b846e1d20",
        "counted_outcome": "success",
        "input_sha256": "b8b750f323c21560b71adbcc1a37c8879580830dd315bf3d129c3ffa2385a257",
    },
    # abyss H029
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H029-660e4f9913aadd3c"): {
        "replaced_evidence_sha256": "8fd292aec683026ee450fa3631899e8ce78446ce92e52348751c0b3663b8603b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a716e6fea042b31c7a808235f703f771775706e828637b56fb0d841e508220a7",
        "counted_outcome": "success",
        "input_sha256": "660e4f9913aadd3c4fe556423f0854e5804653efc9a52b3c59ec3ee81438c3d0",
    },
    # abyss H030
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H030-9524c3621123c696"): {
        "replaced_evidence_sha256": "95252f65c7905399514cb56d9194ce3484ebe6c8abb1132fe4264c5af5ecf64b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5cc823795d6e9947bb9bd800d72ec58768cc5319cd0b0c2a25fdd2df06d6f207",
        "counted_outcome": "success",
        "input_sha256": "9524c3621123c69609a91602053708840c854d8cfe7cc2463fbd9522ecac81c1",
    },
    # abyss H031
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H031-3176333e5a1ba11c"): {
        "replaced_evidence_sha256": "62ee2d77eb74278fb1c26189d2924f551f0e679c8985ae03e9cc6f56c0479e63",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1ee6266782026a756fa18c18c9bf199b7aa2155cd592be2cb06e1c716debabc7",
        "counted_outcome": "success",
        "input_sha256": "3176333e5a1ba11c050c41bc10ce7b5ae6b2e2c4d9cf3f03966b19ceff33dfeb",
    },
    # abyss H032
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H032-6bd51d8c93952f3b"): {
        "replaced_evidence_sha256": "f37357c2811d053fe111e98188f5da8bcd5bccfd67ed3fb645d9f7c328abcd44",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "12d4adfb4a81fd1f7ad7afa1c29df0550327c27e23920fb913b2f85515732732",
        "counted_outcome": "success",
        "input_sha256": "6bd51d8c93952f3bedcf19968d31cb7e620a698df4cfaa18e5ef83fbf5430d81",
    },
    # abyss H052
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H052-385c8053996135bc"): {
        "replaced_evidence_sha256": "fe5a7e1d54065a8496f2574e42021c76804ca10b3aae6d502f556e32b1b5a18f",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "d40426789347bb6ce4dc867f858015f2b2bf017c654bfd5fbd99996ac0d55b0a",
        "counted_outcome": "failure",
        "input_sha256": "385c8053996135bc861e4cfbcc732ee6d9c4fd2a90e0c9602cec54e5dc2b2521",
    },
    # abyss H056
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H056-f7801f8b88f113b0"): {
        "replaced_evidence_sha256": "6ff55fb8aadcaf0f44dc705d1563178f38e5de582f9428a8060d599427c4178d",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "a44988bfd1d82b267435e6710264602e9fd8210d6e33e89ea367ddcae58521c4",
        "counted_outcome": "failure",
        "input_sha256": "f7801f8b88f113b01bb91ec1559cefee9f7cad5b5f36e42cdc5af20bbdd963b4",
    },
    # abyss H058
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H058-9046b0c8e3652901"): {
        "replaced_evidence_sha256": "c78e04b87c7f69e83ed172b3b68942c2e855de32dc66e41aac2cf8483249d8fe",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "70be53bfe110f1cf3c1813efd49dfff762287db89408fbd38f88813578124286",
        "counted_outcome": "failure",
        "input_sha256": "9046b0c8e3652901d692d321de922ecbb56e369493fd22e3111d9d7c0f9144e6",
    },
    # abyss H059
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H059-e2ff78ada22ebd1d"): {
        "replaced_evidence_sha256": "8ffd44f362f5d5449ddd8a6d1cdce2498a013f9567a92240cd3bc4a0e69b0f70",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "a717e8a9c1294c7832f1cb53817e69b4607d5b324938dfcdae6d41c9ef67086e",
        "counted_outcome": "failure",
        "input_sha256": "e2ff78ada22ebd1d921d725049419e1cd7e2a15db7a72cecc38b5a4761ead92f",
    },
    # abyss H061
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H061-44d1c0d0fbf1cc1f"): {
        "replaced_evidence_sha256": "6fb6fdb9907be93fd4eabc7b53f88b4db5afeef404a1d683e29cd6268ebfb18b",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "563311666051e852f71a494d7d44adda509e224bda50a85704f8271caffb701c",
        "counted_outcome": "failure",
        "input_sha256": "44d1c0d0fbf1cc1ffaff0912b2c222ad86f95fba1ce9f0ba73a725a77b5f2c17",
    },
    # abyss H081
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H081-f13a7cc96dd8a850"): {
        "replaced_evidence_sha256": "609e0715a0966adc744234e803a6eb0d6e786511663ed1edf897277c3460f075",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "c49cd311016b751238dbb0d30ae73fbb1ebebba7723080aa072e257c9b301a48",
        "counted_outcome": "success",
        "input_sha256": "f13a7cc96dd8a85012c285242f1b1a7c67dc67069bc721055bc6bb1a9fd189b8",
    },
    # abyss H083
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H083-d81c80d9d4d4d80c"): {
        "replaced_evidence_sha256": "2120033afdbc4328455d52480d825cb8fbc863fb7e94442ee40deb3b91fab075",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "41cfa0b2cc65632ba9f46c93999b98c3e6fcf976ccfa926b6f6f65079c3cd47d",
        "counted_outcome": "success",
        "input_sha256": "d81c80d9d4d4d80c6dd940902928c48c6d58581891edb20beef7f94e7b1ffdfe",
    },
    # abyss H085
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H085-70e088e59c573974"): {
        "replaced_evidence_sha256": "6a01241decf5315850808d2b413e285d5ca6486fa569a846270ccc6e5ca3b191",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "5dabe686a3f6b3e1065637310cd584899b3e5d7969430b53ffa986a120077b0e",
        "counted_outcome": "success",
        "input_sha256": "70e088e59c573974bb4fce57bd6c27d19309d3df3839ddcbec4b1685269f9c7f",
    },
    # abyss H086
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H086-1a27c4498b9db9d2"): {
        "replaced_evidence_sha256": "6e832693383282b8bf6591f21dc64afeebd001fb91e1f2ef784cdf75c9e12d99",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c6bb2666345c9b1a447f0386cc5228cbedbf045685262cb9667abde5e1c3a461",
        "counted_outcome": "success",
        "input_sha256": "1a27c4498b9db9d2cca6e3d2a4422134f91c982e73de353941545d9941c8735a",
    },
    # abyss H087
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H087-118b1d72aa858f5f"): {
        "replaced_evidence_sha256": "a9a8617c9e0cceb56b2ea9e580ca350605c056ff0d9bbfea05e0ef08c0c7e51f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "7695f17b12eae30432c754cf824e24e5ce92e251cb0ec52b9535d7e0eca5759c",
        "counted_outcome": "success",
        "input_sha256": "118b1d72aa858f5f7f3921a953eb3b56ab77ce033c0390dc6a9c8b1a5d2f902e",
    },
    # abyss H088
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H088-cd0f6f27c23ef45c"): {
        "replaced_evidence_sha256": "69ae3aee41ec877361de3d4f4e34e6bead3bb5b2e4986c0b599c6428e46bcdb7",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b390c6614905e609f5fb906c7a1deffd5a2277d3be0c06f6f35e34dd50bdbefe",
        "counted_outcome": "success",
        "input_sha256": "cd0f6f27c23ef45c1a499a9a5533079aecad91ad5f784b89c657ed4930afa967",
    },
    # abyss H089
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H089-6294a5027dae9ac4"): {
        "replaced_evidence_sha256": "f9e1ccc0485872127bf262f0668a567779df380adde21d2fd7b4b12c62ad7e4e",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "2a7b58be940ef734ff929026f8ea02104e216014c91d1dbd7f30cc8215b368e8",
        "counted_outcome": "success",
        "input_sha256": "6294a5027dae9ac415fcbdd6e1d51ac7c5bab177eb90e5e4ec8fc8ae5b89e9da",
    },
    # abyss H093
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H093-a196e848ab19ee98"): {
        "replaced_evidence_sha256": "9e9819fdc4651b40b643195bd57dd99cde6020a14786ae372f07297d8438fb07",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "780a4ef5484cd980e5a2a9f8c71d97cde8d6ddfbf510e1a0aa91bbf0b4296f01",
        "counted_outcome": "success",
        "input_sha256": "a196e848ab19ee9879b3f65f2c7fa37811e3cc614721cf40282095c3b30ef7ad",
    },
    # abyss H094
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H094-78fbba64b5232412"): {
        "replaced_evidence_sha256": "aecd4ff68f3a5bb0b3f78985a06a50119c5b8749b6632e341cd4abcc41357477",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "37ea9e3ddf28f85c895edf532cad9c202dc3df1f56d57907cb101442b7c66b62",
        "counted_outcome": "success",
        "input_sha256": "78fbba64b523241297618fc15b06dbd5e773b83bfebfbe7f7c2abea8262614f0",
    },
    # abyss H095
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H095-078a9092e1c1e7d2"): {
        "replaced_evidence_sha256": "e3a8d5a3d0877eb3fe937de420c37336e3ea8219328ba4d671a167e92488ceee",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "c8d25d31688c96b46fc210bdba3bef18737de36d50fef617bb16d6aa26c61dae",
        "counted_outcome": "success",
        "input_sha256": "078a9092e1c1e7d27b2b210cfc4b09652f8868ae4e4529c2dcdc364a5339e1eb",
    },
    # abyss H096
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H096-4a67c42ccf9029fa"): {
        "replaced_evidence_sha256": "234019e1cc1e237a4029a92a55d7c6959ed388fdfd7d8eea288a2727f9c15d76",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "e375acbde6b23d2016901ae9058827981b371a05de9a2b3e247ec5b7211f0a7d",
        "counted_outcome": "success",
        "input_sha256": "4a67c42ccf9029fa26a4304fc9b2de74713cd37b2abf240f2218a76df5869c52",
    },
    # abyss H163
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H163-0a0455e5f24bc38f"): {
        "replaced_evidence_sha256": "170f8b85a960f799be14d99307a803a4f80d4ef90e3e11cfbca06dabb1462a56",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "bbed98182e9aa92e24f1ca603ee641f2becbb5bdbca939996c32cba9a3a1e65a",
        "counted_outcome": "failure",
        "input_sha256": "0a0455e5f24bc38fbe0aaeff8765f7c247f95a325b14a05f04fbca8014e1d01f",
    },
    # abyss H166
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H166-34d3fb0e151a9660"): {
        "replaced_evidence_sha256": "4906f9909f5dee59ba3d64c1fafb67d3b672e10645cba9835b8e35abb988a174",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "4340f1bc78d67c6c2bca765f77efae94fa9c0e3abc492ac5365305f87c27541e",
        "counted_outcome": "failure",
        "input_sha256": "34d3fb0e151a9660f0810f6d98afe4c254411b084313a4cf7da758f41e097d67",
    },
    # abyss H167
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H167-2a94437c10da7ba6"): {
        "replaced_evidence_sha256": "35b0e99755ade737e2af88e4144c25b7dc6b1f4de3d57ee8422e5bad9591b132",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "25e0c1f0803a3a789925488892dd0f73992301055e333f260e0454c9f1afd1b0",
        "counted_outcome": "failure",
        "input_sha256": "2a94437c10da7ba60616cd5dffeecf2a0c5023f858b91a5f6fc7b0d1a2008d4c",
    },
    # abyss H169
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H169-7084616c61ff177c"): {
        "replaced_evidence_sha256": "29abc64f36669c05f00f44d5416a848bc9cc7addcc741c4999940b54289d3187",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "d01c6b6f00155c8c5685356b4b261415fb2efedd0648753970e33c76fdbe58db",
        "counted_outcome": "failure",
        "input_sha256": "7084616c61ff177c8d62264adb0c2caa4c8c36121e83bc6fe17e6d08aec8400f",
    },
    # abyss H170
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H170-d0b00f5111ab1efd"): {
        "replaced_evidence_sha256": "5b6c65248424b52c61c4b1ebe0e430f9a235f223399a20a0bc9a959de73affb3",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "424118fc9d3917532c1fec6e5f4669c0d1a9e8f54922cfd666d828b8de809205",
        "counted_outcome": "failure",
        "input_sha256": "d0b00f5111ab1efd3109ab96004ea8d30613b287a54b2c97610d32ae252c71e1",
    },
    # abyss H177
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H177-edd8ff7c8a54fc03"): {
        "replaced_evidence_sha256": "716fd578cb9cc5468bd8d2562afad319e5d830cd75da9ae5478b48ed3036d9eb",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "502cd199bcf864b8e66c9b93d5699f31db43c2dae40e9d28c20cf7f603d2a6e3",
        "counted_outcome": "failure",
        "input_sha256": "edd8ff7c8a54fc036c9c949b4f7093fcd1f39d61db48068a0bd4d7bb1a67762c",
    },
    # abyss H178
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H178-38901bebef53efff"): {
        "replaced_evidence_sha256": "9ee025ca74c9e43338c1ade79297c4fb1baefd9673c2008c74ca6ed4b7f5ac78",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "7b4390931695477730f9a0cc87b63d94a3276e0c55894cbd61351b67edb4503f",
        "counted_outcome": "failure",
        "input_sha256": "38901bebef53efff65918178a0010ae888534d8e169443c03a0f92cac964cb94",
    },
    # abyss H183
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H183-862a2b2278014cb5"): {
        "replaced_evidence_sha256": "cdee6353624049d5138d2d1c80b80e99970280ba0f3b2ae5be3cb114ad3e5927",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "1f54f745dc42043f85f055d7fb208e20e034e98e20d334df2020b558bacb3c86",
        "counted_outcome": "failure",
        "input_sha256": "862a2b2278014cb554f50be2079c86c69429915b3c02b354dd39c3f75dbb1003",
    },
    # abyss H184
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H184-4e5da537ee16253e"): {
        "replaced_evidence_sha256": "b7072ea4ebcece57f7ed9f87d00ee18987e39ffc933af1ded0a340a8b3386bab",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "89044f1d3faf21084ec7abd4f38cd91f409cec49607241ca23eba19a5aecd8ab",
        "counted_outcome": "failure",
        "input_sha256": "4e5da537ee16253ecfb48d691432190509b142fed3a9fd608ca7d75833531ff4",
    },
    # abyss H289
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H289-c97b41a8266f230d"): {
        "replaced_evidence_sha256": "18c04c4bda9186a8b24c01fb2e60b233ecbde90810217f3418201bd12335aa88",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4ded26b50455015d2f6c59e19f177171e65563399b553d32dec74db35a967ab9",
        "counted_outcome": "success",
        "input_sha256": "c97b41a8266f230dc2a130125d1ad8d870ffcd85d20d668c274204327c230300",
    },
    # abyss H290
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H290-13caf3fd74fd96ab"): {
        "replaced_evidence_sha256": "958f74caa0a13369c1075e18a273cb4f7fd2ef07e7dbc082ab4b9c18294bb51f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "dfa782be802b0a3c6a15ebdce0bd9346d084b76538a666fd828aa79e9d165a7b",
        "counted_outcome": "success",
        "input_sha256": "13caf3fd74fd96ab11c89d7a7a42f6ecd32b683522e12ba5c8b1ab704534e5c8",
    },
    # abyss H291
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H291-eddfd60d2c5c57e9"): {
        "replaced_evidence_sha256": "d66523d38728c73efd50b12c672d855804dbda068aeeac917b3bf05a35643b2e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "eac390badb9ff13f7431ce036012c803e6f18c511b683dc37364a0e5dc8daf54",
        "counted_outcome": "success",
        "input_sha256": "eddfd60d2c5c57e92f5af17663b6a3ef7e9ee9837393349838ff2e73686e4aa8",
    },
    # abyss H292
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H292-657bbe8a8955052f"): {
        "replaced_evidence_sha256": "293199c2ffe5f313b3ec8084e6bdce4a2082c2fb969e5e202df5f3ebb8688a9b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "282c01e263eac93a5df2f3f3d3b5da504a051a6424fe864fed28fb76fe7aba18",
        "counted_outcome": "success",
        "input_sha256": "657bbe8a8955052f03b40e86f3cf126728e04365eaabf12817917fecfe58a144",
    },
    # abyss H297
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H297-533eda437a5a8962"): {
        "replaced_evidence_sha256": "bca41c2ed0c9497b160a542489b10b21363afd4e08d8936a172d3d3d17b2dd3e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "8cec9aad62eb2f7ce67058caae66d443548662d2bda0d1f8809059f75c789967",
        "counted_outcome": "success",
        "input_sha256": "533eda437a5a8962c8e8296fb61c2d4374ca35773e70231eb8aa09222283a9f4",
    },
    # abyss H298
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H298-b389fd5e75895a84"): {
        "replaced_evidence_sha256": "675cf45965d09fa7f348f573bdfdc4dcf305a677bed5b5f614d70317b1d0ba41",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5f8114791c186398db1333740358710efc716203d2b08c682cbbeb6d40e885fc",
        "counted_outcome": "success",
        "input_sha256": "b389fd5e75895a8470463c43a0934b541c16a8bdda86bb8ae576a946c606cb45",
    },
    # abyss H299
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H299-8335cea644ccb240"): {
        "replaced_evidence_sha256": "2bf165e881fdcbcb743314a07731086fa19b71a83552d62332ca5a9e26e4c063",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "247ad1faace16778c3cd47209031fa87feb5bd4c16ea35c876119d7afd2ffa65",
        "counted_outcome": "success",
        "input_sha256": "8335cea644ccb240d5c6a4e4ce4f8f6e48070775c07123e2da5150702b6c6802",
    },
    # abyss H300
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H300-b11001336a72308f"): {
        "replaced_evidence_sha256": "f029752cf70b8c28a9f46974f3a42901008c91b765ef6a1dd1adfeb6c69567ad",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "d77316ba2e76b3ea39262bdf9acdc87c4bd8a082926ea1ca2356f0b56124e4ec",
        "counted_outcome": "success",
        "input_sha256": "b11001336a72308f23e07a3eceb5bfeeeefe3732dd4aa92915f028e53433e2af",
    },
    # abyss H383
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H383-4cc5c1e1380686e4"): {
        "replaced_evidence_sha256": "b048fd9fa840536a30f87445153060521bbc56860d266d09ec104c7e0d28aa3c",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "55b5d87e1ef0ab860c4104dcde2ca6ca3b51655d6fc46e270fb7150403fbbe8f",
        "counted_outcome": "success",
        "input_sha256": "4cc5c1e1380686e45619d9ad9a7a5567a50f4f1e96897e21edaa7ce79e0c8984",
    },
    # abyss H430
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H430-9164a70c032bcba5"): {
        "replaced_evidence_sha256": "7199add65c9a29dba709817c0bb4608028a18fd51e665b4b4503ba8593eb7c9c",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "02f84879e2810f49844a8c63039f6ecdf8af9ac522eb33bae0360a16ac9dab03",
        "counted_outcome": "success",
        "input_sha256": "9164a70c032bcba5cd699d760504fb203c2a850c681309604a2fc70498d329d6",
    },
    # haploflow H017
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H017-513f04851723011c"): {
        "replaced_evidence_sha256": "c32e7e025b4f6ade31c18996c6cc46b9e36ae1c0cc83f92dc952619dfc750b10",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "2cf2edc4535e0a67d0fd969a7fe1150bcf81d29ca08dbc797e5167a7eeb2d88a",
        "counted_outcome": "success",
        "input_sha256": "513f04851723011c69d6c564e026fc07129135081363b7177fe63e6b0a728362",
    },
    # haploflow H018
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H018-068085b2a16943a0"): {
        "replaced_evidence_sha256": "272d6b5a8ec1494f4122f1a50efca78f2750d213bdb5ab996d70680d6b8ea85e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "588688a9dc1bedb7cc9b99d272ac747c773725e8c245b387235c98755935b6bd",
        "counted_outcome": "success",
        "input_sha256": "068085b2a16943a0eaa52c369c18cafd41448749726df447c11789d5038de426",
    },
    # haploflow H019
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H019-698f9fa5dd216b85"): {
        "replaced_evidence_sha256": "da6719dcca9abb08994baaf42ac014ac9b6560f321ec448df58bef70f565c623",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "78c162d9d38a0476cab9b9753e9cb39b54381660176e15d5324971071bb5be44",
        "counted_outcome": "success",
        "input_sha256": "698f9fa5dd216b8515adb49d53df5bf1c28b7dab9df3a0b1c64cb59122a11ef5",
    },
    # haploflow H020
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H020-cb6356615f9eb5aa"): {
        "replaced_evidence_sha256": "6ad6c93e677c2bbb8241fd77bd8b47b033bc7a57b4bf04ea80d24b317cee659a",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a8fce995041ec8e3af6510c6c3f1f1d3b69db48a1d145e0ed6d6b69ecf92becf",
        "counted_outcome": "success",
        "input_sha256": "cb6356615f9eb5aaa8f2321f59948a817f533b0e04a7c2382eebba373a642df7",
    },
    # haploflow H025
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H025-0357ca4ed85c80db"): {
        "replaced_evidence_sha256": "7a7480088d7c6ae315eccba17d6d16cf52df8ffd2d3c545a66454ceece8eda22",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "73a8fda4047c225b73c15815b98e6b6fd6c172e54b165729d243713679a4591e",
        "counted_outcome": "success",
        "input_sha256": "0357ca4ed85c80dbb1403e90e437a1183609fb79c864b93fd359d9b81d36e36e",
    },
    # haploflow H026
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H026-3d078fe68d8289c3"): {
        "replaced_evidence_sha256": "acdfe7f6ad832225564b695f2dabfd67c513cb43bf04ac225553e2338da668dc",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "101b9e393730417df32fee97ff23aa00d9ff7f4260aaab44086be3fa8fdf6ed1",
        "counted_outcome": "success",
        "input_sha256": "3d078fe68d8289c35548f693e6f4a0483684b01681e7c5ba6a94c41bc24ec13e",
    },
    # haploflow H027
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H027-26da6fe1cd10dc0c"): {
        "replaced_evidence_sha256": "e327784900153aa6cb7e06c86137f55999af04d3fc4c63f0dc640417e224d66e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "3b2393743128d4e307fdf4562f602054d8b4b34c06b8346dc433107dc657778e",
        "counted_outcome": "success",
        "input_sha256": "26da6fe1cd10dc0cdee97bbf214b37ceb812a01498a64fb558ec135cc9c43666",
    },
    # haploflow H028
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H028-b8b750f323c21560"): {
        "replaced_evidence_sha256": "d09527dccb5d5745215a5cc3d6a8639b6145400c0395bdd38291d0112ddb42fc",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c922c17926ebb8278a0b32147ce34cdc041f6c08b6d1e90a75093716ed5c6f71",
        "counted_outcome": "success",
        "input_sha256": "b8b750f323c21560b71adbcc1a37c8879580830dd315bf3d129c3ffa2385a257",
    },
    # haploflow H081
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H081-f13a7cc96dd8a850"): {
        "replaced_evidence_sha256": "dc69754239794fd4182908d04e9a8f176c9266ce6de49fdb01dfb33179f1ef57",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "28eb06ab95fa9273710b32ed1d40d543b8af7ae7ffd783c962e16cebdb55b508",
        "counted_outcome": "success",
        "input_sha256": "f13a7cc96dd8a85012c285242f1b1a7c67dc67069bc721055bc6bb1a9fd189b8",
    },
    # haploflow H082
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H082-9f15281d16534c8c"): {
        "replaced_evidence_sha256": "9873e1ee4f71497404c0e2b4614680c8e027143f9ddcdc07b0fe08084b591c4b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c04499b737a77a8eec3bb7e5ba51b64cf7363d4c181eec4b7023d95032103d1b",
        "counted_outcome": "success",
        "input_sha256": "9f15281d16534c8c4d96a8d0f8cd021ead8b24173225ddf4e755938afe077521",
    },
    # haploflow H083
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H083-d81c80d9d4d4d80c"): {
        "replaced_evidence_sha256": "74c2275815f185e87d277109b319e5aa639acde06e798fb277850ca8bcf853ba",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "106672d0b4203c9d8627f2b59939e7bdb03b81bf055270331b03a1bcc37d8a07",
        "counted_outcome": "success",
        "input_sha256": "d81c80d9d4d4d80c6dd940902928c48c6d58581891edb20beef7f94e7b1ffdfe",
    },
    # haploflow H084
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H084-5fb697512e5fbf15"): {
        "replaced_evidence_sha256": "991f45d2ee56e5d07c35fe699264fe3132d97302e3378b06532b495032cecc15",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e20fac7375ea838b838f51a7a4a738d0f7838b8f5424d950b5e2e4cfb9115006",
        "counted_outcome": "success",
        "input_sha256": "5fb697512e5fbf1564261689e2322b2b68d1829663a144771534da7ce755d3b2",
    },
    # haploflow H089
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H089-6294a5027dae9ac4"): {
        "replaced_evidence_sha256": "0d9c86bbddd0bb98fafb032871f2a64d4a9592b9dfa85a4faab86c1ee0ab46fc",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b524124eb8ca38dbfb7de7740e4deccbbddaa1a81df093f7be150352ae5a4c0a",
        "counted_outcome": "success",
        "input_sha256": "6294a5027dae9ac415fcbdd6e1d51ac7c5bab177eb90e5e4ec8fc8ae5b89e9da",
    },
    # haploflow H090
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H090-140439c8c9ff628f"): {
        "replaced_evidence_sha256": "68baa21ed24a0512b1761068440c25768eb131df4785577c0520d7075e460a7f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "04ca124823d8acaa6732a2317a23741f7a5eeb92d07f3c1f65f99f9f62222039",
        "counted_outcome": "success",
        "input_sha256": "140439c8c9ff628f82a2e87dc2f7b2d848c2fe6dc2a53f4a46c67ce29e0f7914",
    },
    # haploflow H091
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H091-54cce25c42a9932d"): {
        "replaced_evidence_sha256": "aacbb41445b8e0c0dae013c64aab0abb065b4944bf8efaaab539e750b2ed4f1a",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a5672cf6a9f0e4a4bf843c4a56706ddda6b0479a96f7a65a7d63523e04dbab97",
        "counted_outcome": "success",
        "input_sha256": "54cce25c42a9932d62b8c1af8a354dc9e6580e8a5ee1630b8294b8459401594b",
    },
    # haploflow H092
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H092-2f84648b8b9bf6a0"): {
        "replaced_evidence_sha256": "efeca0a239cb9384361c72c4aade10a755c6d394264b7d4488666a044ae9cbe6",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "8717e2bdabc564467614d955332e7bc3b79c5a0c8d94e82a320993e9ccfb319a",
        "counted_outcome": "success",
        "input_sha256": "2f84648b8b9bf6a0df941710bf1a5895b5ab691e67de71070907b104d62cb9fa",
    },
    # haploflow H161
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H161-74da9b96fd383825"): {
        "replaced_evidence_sha256": "721b6c6f8c79740a8bb1628cbfa4063b98d884e584a52fa01d78d5e5f2dc70ea",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a5373c5bb855366d792a714c8154f3bafdbbb3c73c6e571152251081befecfa1",
        "counted_outcome": "success",
        "input_sha256": "74da9b96fd3838259db8096f837d2bf22319aad9681a92abeb2a94f0aef40da4",
    },
    # haploflow H162
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H162-f8ed46c84be2b1c2"): {
        "replaced_evidence_sha256": "e88b2e78d0bb46c5b5974d28702a9ff6d32b35db6a9366e1f1e5aab6a56f398e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "0f0371a151ed2e48b5eee12da8f6e90b52768071c41504be70b93d40a907dfcf",
        "counted_outcome": "success",
        "input_sha256": "f8ed46c84be2b1c231f0aca7048f1412ecce9f1d58c131161bff60e3b5dad52c",
    },
    # haploflow H166
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H166-34d3fb0e151a9660"): {
        "replaced_evidence_sha256": "c2132b332b4d7e9cca22083cfcaac58b3450ec17f8fb947f8c1b753851b4f70e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "26eb87fc45399befe3f61c714f60a21a3c333530381e62a8b6fcc7d5b0d8245b",
        "counted_outcome": "success",
        "input_sha256": "34d3fb0e151a9660f0810f6d98afe4c254411b084313a4cf7da758f41e097d67",
    },
    # haploflow H167
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H167-2a94437c10da7ba6"): {
        "replaced_evidence_sha256": "4c2e301f7c373dc01a09c45fbfa524328cca7e2d7c09824662350d202198d5fc",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b16858844b4451370515da98154d5f2f6c83c67b22149d14d1a703f8e47c71d4",
        "counted_outcome": "success",
        "input_sha256": "2a94437c10da7ba60616cd5dffeecf2a0c5023f858b91a5f6fc7b0d1a2008d4c",
    },
    # haploflow H169
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H169-7084616c61ff177c"): {
        "replaced_evidence_sha256": "6664ae4981dae94e8d0d43efdd1f37bb34233d0a0b32811f01a70073d3fc6e39",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c6da9fdbaf4e17d8204a30f1639350c4936bf007b759bce01baa2f319fb14caf",
        "counted_outcome": "success",
        "input_sha256": "7084616c61ff177c8d62264adb0c2caa4c8c36121e83bc6fe17e6d08aec8400f",
    },
    # haploflow H170
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H170-d0b00f5111ab1efd"): {
        "replaced_evidence_sha256": "4f1ecfaf32fab8a430e96f2baac2988f397395092dcbc0e286d1d47f82b39c86",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "45337136b5ca9c292ae4c7382617e81cc1baff6aee3783c3de0dfee3bf35af2e",
        "counted_outcome": "success",
        "input_sha256": "d0b00f5111ab1efd3109ab96004ea8d30613b287a54b2c97610d32ae252c71e1",
    },
    # haploflow H171
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H171-240019145e8048ba"): {
        "replaced_evidence_sha256": "b57aa122b1d124ef3c0c6a46ae7bc97084eb6545b9fe3bddb6e22910acbac54b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "940c99b6aaeeee707b59835e97319215c9ddb2403459b9e87a51d063a6f81de3",
        "counted_outcome": "success",
        "input_sha256": "240019145e8048ba5905d9241c126368f1940638fa55859f5ef69ec4ff493375",
    },
    # haploflow H172
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H172-a7d978c3d991cc62"): {
        "replaced_evidence_sha256": "aaa1b51eabd2f19189dcec127b0b61f0dae930795e58d7701c06d70069a9c714",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "3148e71f0f3e8eef90f5b17bf1940475bf2e97da48783cd01c21b4789ab47971",
        "counted_outcome": "success",
        "input_sha256": "a7d978c3d991cc623182c75eb1ebe6f910e754ff8a94511114390986f9f5944b",
    },
    # haploflow H174
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H174-bd63ca32e1d0c30c"): {
        "replaced_evidence_sha256": "0f9db8f174dc0c72ab8b77769e1525d5c1cf03e49e2af6d9dfd91c1df78960f7",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "6f7fbc42db3f71e6be4d4676169cc27038b083a3854e09ee1158cbccf669bbb2",
        "counted_outcome": "success",
        "input_sha256": "bd63ca32e1d0c30c00b04e28a9bc243b9b4b075668608baebd9bfc4dfb96f77c",
    },
    # haploflow H178
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H178-38901bebef53efff"): {
        "replaced_evidence_sha256": "5429a639e4b71701944879c8319e17e697a3840f7950b88286572cdba549ede5",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "bce428123d89b7965e6881e03bb468f9caae3f2b12a78ea3dc361cbe7b99cd5d",
        "counted_outcome": "success",
        "input_sha256": "38901bebef53efff65918178a0010ae888534d8e169443c03a0f92cac964cb94",
    },
    # haploflow H179
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H179-b07a21740731f4b0"): {
        "replaced_evidence_sha256": "203fa52b81042605892ead0a2ba88c7c00b418784c402959aa39ef0f67ab7253",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c38d56c08580daa96125740b9357a9eeeb6a173d3de7617aea2ba84a8b2ef350",
        "counted_outcome": "success",
        "input_sha256": "b07a21740731f4b0236190fd0335bd200e7d3b7e787debde3c98154c4d74e573",
    },
    # haploflow H180
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H180-07dcf363e39c0f6e"): {
        "replaced_evidence_sha256": "e74938ad7f65354129e40a56ce229e76a8f1cf50fd6ce1428739076bb631d72e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "857e887058fc32d33ebb0ae45809c3bd99626be525cb7aeed429e4f4d2d9bab1",
        "counted_outcome": "success",
        "input_sha256": "07dcf363e39c0f6ee6c45de4865b473db72d82463ff7abefa8406bc866b25a9e",
    },
    # haploflow H182
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H182-7bb4c127e03bb6d6"): {
        "replaced_evidence_sha256": "eadb306659c0d859617c6b5a77120de400865a79839cb4ce44529936c2a2f8f1",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "d1826e37d5aea3d0052a8b9c9dd1d53d8755bf6d32fd9db4b8dc0eb4d02ba543",
        "counted_outcome": "success",
        "input_sha256": "7bb4c127e03bb6d66009d757b7d7378c01333831b4366053fb82b728a1e548f1",
    },
    # haploflow H184
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H184-4e5da537ee16253e"): {
        "replaced_evidence_sha256": "86f90d6826d4b6062445757cef464f31458b2bcfb93da2a38c9bcd6d4e36c2c4",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "fc88b7e2f937aacb1cd346f5e85086568cc210049627336f8ee66cdfcef86407",
        "counted_outcome": "success",
        "input_sha256": "4e5da537ee16253ecfb48d691432190509b142fed3a9fd608ca7d75833531ff4",
    },
    # haploflow H185
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H185-bb95fdaf778d7480"): {
        "replaced_evidence_sha256": "0db2ffa57c54d65cc1ea9068f651fd52ec2409de55a34b244f2b33f596c26b79",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "9566c825312554ced6706ab6e58964ca631144e1b1c67d72720905e41816650a",
        "counted_outcome": "success",
        "input_sha256": "bb95fdaf778d74808b83633f687145675d92af7cc83559fea5bd7b030471e966",
    },
    # haploflow H187
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H187-31dbfbb1b68e05b4"): {
        "replaced_evidence_sha256": "5ca0b320bc47dbd7e00d42526115d57aae3845fa21badeaed444cf633890b3f1",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "89f7635448bfd5f3a25f586be489231f95cfa1d8c0bf6d4c6152b88b7af633ee",
        "counted_outcome": "success",
        "input_sha256": "31dbfbb1b68e05b43548010ca986a3fe87a72c50b8b7dea93bcfb9489cd72d69",
    },
    # haploflow H188
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H188-814bf8cb520baf17"): {
        "replaced_evidence_sha256": "120a38c45f847a12bfd77277a2a16eb0f00e6873b7d390366010d41fb61d9786",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4152d76148daa275dbc3618836e6ae3301e29c46b4ce7b1ff217bc7c2aec7f44",
        "counted_outcome": "success",
        "input_sha256": "814bf8cb520baf176e242f9635de758700cf3e02b3ec2d108e7a343beef27b75",
    },
    # haploflow H189
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H189-be95462a957b797a"): {
        "replaced_evidence_sha256": "5f6859630cfa6a8266815e39b5d0c5573d73a3141c894f19fbf76b6c594019f9",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "16ff86793b591e0b954e82352c7f58cec0a31eb2e8c7317c916a6c47dcdfb541",
        "counted_outcome": "success",
        "input_sha256": "be95462a957b797adc37174b56ecd8750afbf075e76cbf90b580013b8bbcab2a",
    },
    # haploflow H190
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H190-a862cacdb665cd19"): {
        "replaced_evidence_sha256": "17898fe8ab2dc19ad333629eb70b0313037e65c0c3f1751bcdf0c65e807f15cd",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "8ef7831054bfd03de77e34ee39111da9fab6065a21f16e4302be59ddc2e7ac5b",
        "counted_outcome": "success",
        "input_sha256": "a862cacdb665cd19921f05ea3a5ae4a99447ecf97fb1c68b08b93c4dff7a3786",
    },
    # haploflow H293
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H293-8ec44625803a8e7c"): {
        "replaced_evidence_sha256": "14090bac815983afc6a64e028d0adaa5535bcbe5078084f6aa1c7e7db825b798",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5f1a949ff7853e801344cae8dd2e05a6f696c21cb97bceecc85abe4861fbfd30",
        "counted_outcome": "success",
        "input_sha256": "8ec44625803a8e7cd9a7666424b2e6cdd4566afa687a3bc59359e61cc144ffea",
    },
    # haploflow H295
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H295-a537ad7cae474450"): {
        "replaced_evidence_sha256": "de1951448590255700ffcd3865e5f80f44eda6505d04905af01ee3bef892e450",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "76493ed17f5a7ec1679ab9937756a5c011b5afbdbffee335189baa6ef5510bfd",
        "counted_outcome": "success",
        "input_sha256": "a537ad7cae474450c18b807b09da63cd5b675693033f7b71247f6cc9233fb631",
    },
    # haploflow H296
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H296-9c5518a8940131c5"): {
        "replaced_evidence_sha256": "6a32ce2c1b9b39da6069e4cdd62704347048c5611a2e8e30170bbfe18d56dd87",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "01e5080f5a396e9084498d592feeb14fd62996af5124fe40b6696800f4bf1877",
        "counted_outcome": "success",
        "input_sha256": "9c5518a8940131c5caa61a92795ced99886aa452f52fce56968f1587721e4015",
    },
    # haploflow H301
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H301-5e6ce6e383df7249"): {
        "replaced_evidence_sha256": "7889f650e026a833522b60839f73561338da435654d777e027347b6642ea7fe6",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c9787ffc937d41fbcd9e84d814ac9b51273163b4d283e84232b5a7db4146cec5",
        "counted_outcome": "success",
        "input_sha256": "5e6ce6e383df72494db67b66b3ea1a8825bac628dc33571fa6f2b3b0361fba98",
    },
    # haploflow H302
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H302-66f53d8d0669b551"): {
        "replaced_evidence_sha256": "bc4207fa4746e3ade3372b6dce1290bb23c8d7b7dcbd3cf757f3c0aa5ea18202",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "0daeafad1da6fec8a175f56cfbb44d4c0b4cf05941a3705bf857b402080a82a5",
        "counted_outcome": "success",
        "input_sha256": "66f53d8d0669b5512e249262f06740b25cda5e541978e96aa3c928ec4b131e19",
    },
    # haploflow H303
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H303-3a173e7118a70d63"): {
        "replaced_evidence_sha256": "b43ba217d194e8b53595922e564a3e51cec48e1d57cdf654c14078a5f6b10cf8",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "04f2bfac5b092c93840fadb1348cebebe966ecd9ccfab65b3b9ac6297c52b253",
        "counted_outcome": "success",
        "input_sha256": "3a173e7118a70d636c8b559991d478025c5ba07ac43643eabc7cc80e6c1d0e18",
    },
    # haploflow H304
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H304-43c4c14547c1237c"): {
        "replaced_evidence_sha256": "d90c298a695d203c47f2eb8a841741b7a93a014d0cc0f17ff8716fbcbb228655",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c3e91f97e7e9ea0c097ed959abf1892aa6eacdea5f8b33ab453aa02b681a92d6",
        "counted_outcome": "success",
        "input_sha256": "43c4c14547c1237c0f5e52bfb0c5fbc5d42f647ec73c03ae0aa013fefa7b274d",
    },
    # haploflow H379
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H379-e1247ca05adb7a48"): {
        "replaced_evidence_sha256": "7bfc4e48d779fa138b61228c2076308372cc3e37bd764ece0d3f9b7e1d5a2750",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "861807af54e3dd0e4cf97acdaf78dcd8a00fba81d2fc9a0577447a0105d08e37",
        "counted_outcome": "success",
        "input_sha256": "e1247ca05adb7a4813a56a1eaef285fcfea6d1ce7f8ba4bce29acbd98fe874d2",
    },
    # iva H021
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H021-f10411b36c2d3365"): {
        "replaced_evidence_sha256": "37fe7c391317f1eca9d71e05ba5add3b22fa93797c3943e241a6b3983d73e7c0",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "2d546b4e14517d8086599e04a3a0d657cf32fc4b1770fe9ff3d84748f27aea59",
        "counted_outcome": "success",
        "input_sha256": "f10411b36c2d3365c144a3c23771fb9ab901e010b46cb57c510d045aac7cf90a",
    },
    # iva H022
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H022-b6db267b85ed3f0d"): {
        "replaced_evidence_sha256": "477103327b12654b8fbfff65e188b965c08acd7a4036015999099ce6920351a0",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "7b24800151725379d0c49b4289fc9a825c341489abfc091e58398f7d5e382267",
        "counted_outcome": "success",
        "input_sha256": "b6db267b85ed3f0dde015241ed2ace51beab86e0f286e7be5d39abd6fc1d65cd",
    },
    # iva H023
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H023-c47fffaa9c83af1b"): {
        "replaced_evidence_sha256": "5a5329f2432b6939cbb28c3c38b72080db01381d787a689e60b5b798d4ab25b7",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "007df70d1c9448ae00d6ca64bc636712c551747564815979fb39ea5789bde107",
        "counted_outcome": "success",
        "input_sha256": "c47fffaa9c83af1be1e33e1780b09a9fef245340ef2fdf50644bcc7c447858e6",
    },
    # iva H024
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H024-2653ce1bb6f5ed4d"): {
        "replaced_evidence_sha256": "9451070d42316d8b660942475376a6a053605d87d9a6ece6ff3aca5dd1b770c9",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "d7ae90d24118b997529ea40d57c799265b18e17b4e15bd3c3a0fa81ee8e053f2",
        "counted_outcome": "success",
        "input_sha256": "2653ce1bb6f5ed4d4989db978996b761bb50b44719498aa8be93ddb7a553f97b",
    },
    # iva H028
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H028-b8b750f323c21560"): {
        "replaced_evidence_sha256": "27da7a85906f5e4263cb856a7e1d3c7fc0a32fb3cc585f804ab22a6fbbf3a950",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "e8a7ef31253bd13e2dc2e5c00de171a76f821e1d075786005948efef4c16f0d4",
        "counted_outcome": "success",
        "input_sha256": "b8b750f323c21560b71adbcc1a37c8879580830dd315bf3d129c3ffa2385a257",
    },
    # iva H029
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H029-660e4f9913aadd3c"): {
        "replaced_evidence_sha256": "d760f3fc7cf4b7e460ee097d767f6cb1190f470298b90c8175085b7248ee17c3",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "6f606effd1a894027eb6a9d1b7659f3745a0af4445fb4d872494fada5c80cb64",
        "counted_outcome": "success",
        "input_sha256": "660e4f9913aadd3c4fe556423f0854e5804653efc9a52b3c59ec3ee81438c3d0",
    },
    # iva H030
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H030-9524c3621123c696"): {
        "replaced_evidence_sha256": "cdfd2fcb80e0d6541e075d93698ecf7c123ee3a07633d613389bc3259c105fcf",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "3012bca2af96aeec774e49859fb8b78158c19ffab9c802ccde839897453c9499",
        "counted_outcome": "success",
        "input_sha256": "9524c3621123c69609a91602053708840c854d8cfe7cc2463fbd9522ecac81c1",
    },
    # iva H031
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H031-3176333e5a1ba11c"): {
        "replaced_evidence_sha256": "ce82eaeca7240435be1b5a291503f9c5a3b0d9f05d419f05d53d2f4fe8ce352b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "640ffedcf57b4753fdf3053d4ef289d4de94459a4a0f27ad255ff68a88df46de",
        "counted_outcome": "success",
        "input_sha256": "3176333e5a1ba11c050c41bc10ce7b5ae6b2e2c4d9cf3f03966b19ceff33dfeb",
    },
    # iva H032
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H032-6bd51d8c93952f3b"): {
        "replaced_evidence_sha256": "eadecab9e621f65530ebf569a65e1cc5463e37ae5e0d51697e51936a9b8fd7fa",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "df9bfd86efb0e7b18df03209c650cfc99c0d9b014f05907d40aaae16b263f03c",
        "counted_outcome": "success",
        "input_sha256": "6bd51d8c93952f3bedcf19968d31cb7e620a698df4cfaa18e5ef83fbf5430d81",
    },
    # iva H052
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H052-385c8053996135bc"): {
        "replaced_evidence_sha256": "e320d9a7b8dfa8d4e1d8351cc5eafa13bc9a96240e946570321e76ca1880a1fe",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "cb48779a32d96a4c2c8968c386ea44a6731193c2861c9c495072ade0c7289db0",
        "counted_outcome": "success",
        "input_sha256": "385c8053996135bc861e4cfbcc732ee6d9c4fd2a90e0c9602cec54e5dc2b2521",
    },
    # iva H056
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H056-f7801f8b88f113b0"): {
        "replaced_evidence_sha256": "415cb7fdafae4d244d3078ec31e8f90f0a439fcf85fb2741cc1f35312489776c",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "a21c236d412832286c46fe3b2db2d1b61f10b78b56f4a5da49d3d5b88a63a127",
        "counted_outcome": "success",
        "input_sha256": "f7801f8b88f113b01bb91ec1559cefee9f7cad5b5f36e42cdc5af20bbdd963b4",
    },
    # iva H083
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H083-d81c80d9d4d4d80c"): {
        "replaced_evidence_sha256": "7275ef2ce133dd80377ae0b9daabd1e04c7f776ed22c3cffa01f9f3447be920d",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "d4e2d6b3c073f997eb5844698ccdf2bba7c8a52223bd3cb009e1bfe06710517a",
        "counted_outcome": "success",
        "input_sha256": "d81c80d9d4d4d80c6dd940902928c48c6d58581891edb20beef7f94e7b1ffdfe",
    },
    # iva H085
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H085-70e088e59c573974"): {
        "replaced_evidence_sha256": "c14b2b8082642bc08a4f6b4b76cc263fdd3c7d8e644ef452f3476b81b6e3f7be",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "9ba398de7c9046a7b4598309a288fe217b209ab1b00ec965db32cbc3366b3dbe",
        "counted_outcome": "success",
        "input_sha256": "70e088e59c573974bb4fce57bd6c27d19309d3df3839ddcbec4b1685269f9c7f",
    },
    # iva H086
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H086-1a27c4498b9db9d2"): {
        "replaced_evidence_sha256": "fb5ccece2a5aa1c9b07f7a9bfe787d03be10aab770d13669c281546dead2a719",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "09691a64dce1af045ce4b9ef280ba63c33712e379b8019850dc532e5ddbd1c33",
        "counted_outcome": "success",
        "input_sha256": "1a27c4498b9db9d2cca6e3d2a4422134f91c982e73de353941545d9941c8735a",
    },
    # iva H087
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H087-118b1d72aa858f5f"): {
        "replaced_evidence_sha256": "80de9cc08c15b2c3be27829d96c4cac534da73416b9bc1ecaa62768d8f16db91",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "0419de5edca25fe40fc3a51add3366e35b9953b4b20fe830c76d6dfa548fa115",
        "counted_outcome": "success",
        "input_sha256": "118b1d72aa858f5f7f3921a953eb3b56ab77ce033c0390dc6a9c8b1a5d2f902e",
    },
    # iva H088
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H088-cd0f6f27c23ef45c"): {
        "replaced_evidence_sha256": "f104ee29d5300f0606b09450dc630e8bbba92084bee7868c487cacf86b27d055",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "8af1391dfcf87b716da07990e55529ff9f98256ad2b300f387a86d553ead271a",
        "counted_outcome": "success",
        "input_sha256": "cd0f6f27c23ef45c1a499a9a5533079aecad91ad5f784b89c657ed4930afa967",
    },
    # iva H091
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H091-54cce25c42a9932d"): {
        "replaced_evidence_sha256": "c4cf80ec768468099649bb0ef2e4503bf387642c81ca28b7a8b19986e27a68da",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "e1d80cf3392af4d49513f4bc72396fbcc9e9d9f8171cb45219416932433a74e7",
        "counted_outcome": "success",
        "input_sha256": "54cce25c42a9932d62b8c1af8a354dc9e6580e8a5ee1630b8294b8459401594b",
    },
    # iva H092
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H092-2f84648b8b9bf6a0"): {
        "replaced_evidence_sha256": "e7e6b99cde0112f76004055aef55e1574af97873c6e1be41085d987447ff994f",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "2bc9c6d01fa9d59a0cb087eeddaa0eaeb0c211c657619ff32d93baa003812be9",
        "counted_outcome": "success",
        "input_sha256": "2f84648b8b9bf6a0df941710bf1a5895b5ab691e67de71070907b104d62cb9fa",
    },
    # iva H093
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H093-a196e848ab19ee98"): {
        "replaced_evidence_sha256": "487c56f9a98aff2a82d2a253cd279f6992ce32c3901195f070e6fdb62ea980d2",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "9b602b176d00d3b726fffbee8a39c1cd45598c6b176f5376bf6e9f1b0da068e2",
        "counted_outcome": "success",
        "input_sha256": "a196e848ab19ee9879b3f65f2c7fa37811e3cc614721cf40282095c3b30ef7ad",
    },
    # iva H094
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H094-78fbba64b5232412"): {
        "replaced_evidence_sha256": "aa227e2e77ac6eff467f570c98907ae28aa9527fd6b3e79871657860fdc1a198",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "fffcc2c045d7e8cb8248468d41dc751e05395b99e92ec45a32198004eaf48f39",
        "counted_outcome": "success",
        "input_sha256": "78fbba64b523241297618fc15b06dbd5e773b83bfebfbe7f7c2abea8262614f0",
    },
    # iva H095
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H095-078a9092e1c1e7d2"): {
        "replaced_evidence_sha256": "7c8515a3e7c95e6f1e03fb7d087ee9fbbba9e6f7f844dbd41237129f4023049d",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "f636d130a0e41a85509368c4d1206643498cc647a9eb22dd81b179bd20fff20c",
        "counted_outcome": "success",
        "input_sha256": "078a9092e1c1e7d27b2b210cfc4b09652f8868ae4e4529c2dcdc364a5339e1eb",
    },
    # iva H096
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H096-4a67c42ccf9029fa"): {
        "replaced_evidence_sha256": "254138cacd7da8cb5b5b50c7b30da80c48a44b5382eff2351139957cf86e4fde",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "774dc0a529972d835183dfee990f3cc65ab12235d61330764ad2a0e90c5ca669",
        "counted_outcome": "success",
        "input_sha256": "4a67c42ccf9029fa26a4304fc9b2de74713cd37b2abf240f2218a76df5869c52",
    },
    # iva H163
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H163-0a0455e5f24bc38f"): {
        "replaced_evidence_sha256": "fc01192358bd019b283ccbf0335e68ea58ed4b9edbc9ce69b5ecdf105d6a07ca",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "369e021fdb3fe73bbd616fbc75703ecad88bba81c1eb2d93992ceb092694984d",
        "counted_outcome": "success",
        "input_sha256": "0a0455e5f24bc38fbe0aaeff8765f7c247f95a325b14a05f04fbca8014e1d01f",
    },
    # iva H166
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H166-34d3fb0e151a9660"): {
        "replaced_evidence_sha256": "b5abf3ada07a245dad668a31f7fd2cae2de6c9805350053f3e9085b1b24fdc92",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "379fb2d819f1f012d22c29860e896efc723951acafe82d73b76ccde58831308b",
        "counted_outcome": "success",
        "input_sha256": "34d3fb0e151a9660f0810f6d98afe4c254411b084313a4cf7da758f41e097d67",
    },
    # iva H167
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H167-2a94437c10da7ba6"): {
        "replaced_evidence_sha256": "3163a402882cd7c3e952f714609548e5c65812d17fe6d66c78e2de1fe2eab92c",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "bd9c9cd6f56f737e422d76a8f2c4d02d0ec807052e665fe45a21922cd7edfd47",
        "counted_outcome": "success",
        "input_sha256": "2a94437c10da7ba60616cd5dffeecf2a0c5023f858b91a5f6fc7b0d1a2008d4c",
    },
    # iva H169
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H169-7084616c61ff177c"): {
        "replaced_evidence_sha256": "aa56889f9227c2d78efc6f8a17f74ed203b101b0827bf8f0f90d8d4b37bde151",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "c498fde796d8c8691342750cdd4c2dd758b2626db67b005bd8ab89bcf4efc017",
        "counted_outcome": "success",
        "input_sha256": "7084616c61ff177c8d62264adb0c2caa4c8c36121e83bc6fe17e6d08aec8400f",
    },
    # iva H170
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H170-d0b00f5111ab1efd"): {
        "replaced_evidence_sha256": "977c3258e3f37f1caa326ca191cdb62dd3f7fe82f10f7b75689ec5322f100ba9",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "044f83d259860c037dcd7d8b6a6e6ba2f6d3b2a9b0bf355aeff42b2be0bd4744",
        "counted_outcome": "success",
        "input_sha256": "d0b00f5111ab1efd3109ab96004ea8d30613b287a54b2c97610d32ae252c71e1",
    },
    # iva H177
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H177-edd8ff7c8a54fc03"): {
        "replaced_evidence_sha256": "876a41ef4af753b8337306c41925bcbae5ff95fe682d6cc223a068b5e4bb7f65",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "600f330d2afa57c781302917d21d797656c46799f9d51abea6c4750bc06435bb",
        "counted_outcome": "success",
        "input_sha256": "edd8ff7c8a54fc036c9c949b4f7093fcd1f39d61db48068a0bd4d7bb1a67762c",
    },
    # iva H178
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H178-38901bebef53efff"): {
        "replaced_evidence_sha256": "c184debdaac1b761a7cb4008ee3baa526d05c7cbfd27d9b4746fe4bb9510be0f",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "be968fb38f9f9cd1212f90da21a9495c50473c079688fbf1907c8f3d11ed32e0",
        "counted_outcome": "success",
        "input_sha256": "38901bebef53efff65918178a0010ae888534d8e169443c03a0f92cac964cb94",
    },
    # iva H183
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H183-862a2b2278014cb5"): {
        "replaced_evidence_sha256": "3480041851147f67fdf8f976c557554c4d778bccafc44140fbb0be3db602b387",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "bb973b72a6737499e52b86b75bb71c0a7c24dd81c192f0a022c9559d4c84949a",
        "counted_outcome": "success",
        "input_sha256": "862a2b2278014cb554f50be2079c86c69429915b3c02b354dd39c3f75dbb1003",
    },
    # iva H184
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H184-4e5da537ee16253e"): {
        "replaced_evidence_sha256": "3678d2dad40ca94070a6f4fbf02be9897cc9eb7c0e8f60d1f2020747f958324b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "9796e9fe0cdbbb1540d309160078fd8de26ccb411c988a0e2080a91ea1cc92ce",
        "counted_outcome": "success",
        "input_sha256": "4e5da537ee16253ecfb48d691432190509b142fed3a9fd608ca7d75833531ff4",
    },
    # iva H192
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H192-3a18a747201e5dce"): {
        "replaced_evidence_sha256": "099331d9b29c419c741cb833ad3e2dbd3ba676d4f04b29e064a7262b37326be9",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "fc76d5a450dd453c32157eb87ff2e08db0428d4a743682b99631edd35ab2802a",
        "counted_outcome": "success",
        "input_sha256": "3a18a747201e5dce028534d51c174fa2b0e04dc482fcaa88955a306487708c89",
    },
    # iva H289
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H289-c97b41a8266f230d"): {
        "replaced_evidence_sha256": "61338cfdd88d7a3da19b9e8fda09b1cdc6edfae24cb9604edba639cb07d69388",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "82197de13e4d81915e0229db882f442d18922a6f7b1bb19be4f009d9321e6a94",
        "counted_outcome": "success",
        "input_sha256": "c97b41a8266f230dc2a130125d1ad8d870ffcd85d20d668c274204327c230300",
    },
    # iva H290
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H290-13caf3fd74fd96ab"): {
        "replaced_evidence_sha256": "c6371033e7f5774ef73545b782f33688b01e751d4689d5085e74fbba779e59b5",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "d6739a22d373798aefa346cb656ebdb62b59569e7823ad4a681a54629327e1b2",
        "counted_outcome": "success",
        "input_sha256": "13caf3fd74fd96ab11c89d7a7a42f6ecd32b683522e12ba5c8b1ab704534e5c8",
    },
    # iva H291
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H291-eddfd60d2c5c57e9"): {
        "replaced_evidence_sha256": "c7a6d854464bb83c81780d2b5be3c52becb0a68cbfd0190ed2024c2c878ff9a3",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1b827a0dcdeb8729e0d0cb75b68bc1c116afd7a10ef23e723ca8f0663718c608",
        "counted_outcome": "success",
        "input_sha256": "eddfd60d2c5c57e92f5af17663b6a3ef7e9ee9837393349838ff2e73686e4aa8",
    },
    # iva H292
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H292-657bbe8a8955052f"): {
        "replaced_evidence_sha256": "9515cb48db4108fadd77bcb3fd67c61d4e9780d8a6cf8fc7bc4929de1436ca0b",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "29a2b65867326d86d1864752b343ac80de96807df83a5405b38326580927879e",
        "counted_outcome": "success",
        "input_sha256": "657bbe8a8955052f03b40e86f3cf126728e04365eaabf12817917fecfe58a144",
    },
    # iva H295
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H295-a537ad7cae474450"): {
        "replaced_evidence_sha256": "fb1c6627c70f61ab5707758c84ee25e0abb9325850fd990a77388c7f8428751a",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "65480995bf9c53e6c6f14b0946df185546f8bd8a2b948b9933eff9c69a5d5b44",
        "counted_outcome": "success",
        "input_sha256": "a537ad7cae474450c18b807b09da63cd5b675693033f7b71247f6cc9233fb631",
    },
    # iva H297
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H297-533eda437a5a8962"): {
        "replaced_evidence_sha256": "acb8bf5ca873192937d2a1dc379112e51123cceda970d023b619fdb09b666cd3",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "11ccd2c20d85b058ee84ed44f566eef93d821d0c7af7b9c06eb9e24eba65d66b",
        "counted_outcome": "success",
        "input_sha256": "533eda437a5a8962c8e8296fb61c2d4374ca35773e70231eb8aa09222283a9f4",
    },
    # iva H298
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H298-b389fd5e75895a84"): {
        "replaced_evidence_sha256": "f06aab6bb2ac496a5066a1c7d14b1965d7de819212853def7f02532f7c357d22",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "030d8c907b0d463d659eb7c858699e321ff280d03600560041b74f307ae2ca3e",
        "counted_outcome": "success",
        "input_sha256": "b389fd5e75895a8470463c43a0934b541c16a8bdda86bb8ae576a946c606cb45",
    },
    # megahit H017
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H017-513f04851723011c"): {
        "replaced_evidence_sha256": "6b98df1649fcf6619d413ca4f7cd039f5b9ae0af5da3622cf562c21a87c47dfa",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "bd9d055262b686341469576d14058c0b067969457401434029548a63936ba622",
        "counted_outcome": "success",
        "input_sha256": "513f04851723011c69d6c564e026fc07129135081363b7177fe63e6b0a728362",
    },
    # megahit H018
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H018-068085b2a16943a0"): {
        "replaced_evidence_sha256": "62af488b030ddb69d7616dfe466b5de029be0c93b3fac592f3c596f7c39421f8",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "d94401309a89a716a8dc79d617dfd9603e636e5d765d3640125230c3088f46ed",
        "counted_outcome": "success",
        "input_sha256": "068085b2a16943a0eaa52c369c18cafd41448749726df447c11789d5038de426",
    },
    # megahit H019
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H019-698f9fa5dd216b85"): {
        "replaced_evidence_sha256": "2c53c5211805ec338cb32ec7051afc60ddc13d4d564d29326338eca59e708e1e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c9e29c7a0b95a674caee80f107f06bcfa016fa5841666665779a5766a6cede05",
        "counted_outcome": "success",
        "input_sha256": "698f9fa5dd216b8515adb49d53df5bf1c28b7dab9df3a0b1c64cb59122a11ef5",
    },
    # megahit H020
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H020-cb6356615f9eb5aa"): {
        "replaced_evidence_sha256": "ae9b1380f67bce3ec011fa61e29f8b607c31d684bed31b3f4211eff7e9d27693",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "34ce861442ef4e8a91362e8e0cacb02cb00345f4ae994702095f32b77d69f373",
        "counted_outcome": "success",
        "input_sha256": "cb6356615f9eb5aaa8f2321f59948a817f533b0e04a7c2382eebba373a642df7",
    },
    # megahit H025
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H025-0357ca4ed85c80db"): {
        "replaced_evidence_sha256": "6a7d9c65a39b1150f63e4aaf5d1f3371a34aa6f1cfb2bf15218eff87e8318e88",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b0dafa89467db19e03432e73942a5954aea1feb8361a19bc5347434a31afb674",
        "counted_outcome": "success",
        "input_sha256": "0357ca4ed85c80dbb1403e90e437a1183609fb79c864b93fd359d9b81d36e36e",
    },
    # megahit H026
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H026-3d078fe68d8289c3"): {
        "replaced_evidence_sha256": "0a7d6311006e081706289bb5caf910fe716038bf7b3da14c55530605e39ca523",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e13dc186173297e02c750d5feb936182b0d87822bd59a810dc07a11a9aa8d507",
        "counted_outcome": "success",
        "input_sha256": "3d078fe68d8289c35548f693e6f4a0483684b01681e7c5ba6a94c41bc24ec13e",
    },
    # megahit H027
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H027-26da6fe1cd10dc0c"): {
        "replaced_evidence_sha256": "b1dd0951813bb0713ec5dd3b8553b4b6f0913dcfa34317d2f30fe500dc79698a",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "79da4021f9f2b900a7b34caf6477c795d9ffa07699f9344fd5cb24b0f7b995d6",
        "counted_outcome": "success",
        "input_sha256": "26da6fe1cd10dc0cdee97bbf214b37ceb812a01498a64fb558ec135cc9c43666",
    },
    # megahit H028
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H028-b8b750f323c21560"): {
        "replaced_evidence_sha256": "706286f93c26d0bb3154ff07dcbd9e222b7fa6eb019e951b158357be69d23f43",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5086ae52a881946a874fd0e8b8f8d3d4f1a7ac1a271c56ad6ae60659c9b47958",
        "counted_outcome": "success",
        "input_sha256": "b8b750f323c21560b71adbcc1a37c8879580830dd315bf3d129c3ffa2385a257",
    },
    # megahit H051
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H051-e1a3a3a18bd84f22"): {
        "replaced_evidence_sha256": "c04d3dafb6c1c34153e48808b28d51093d4621cf4d75ac69d206e869d4b7c633",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "9b4af6f8ecda7b5f85cab66260eb36f0e6ffa1285c58ae772fc678c0b77c30ef",
        "counted_outcome": "success",
        "input_sha256": "e1a3a3a18bd84f22fb6ef8e9f70a91ce5d13b8dd73ebbf563b5db7c2738f911e",
    },
    # megahit H052
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H052-385c8053996135bc"): {
        "replaced_evidence_sha256": "9ba018f5fc17ba4edaf27e749cc9c5668f86cef8e0efcda7d675cbcd40acb689",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "63d09d22df1d9dfba6616b48fe0f073fac1ad85405713e0ee656c22b0bc58da2",
        "counted_outcome": "success",
        "input_sha256": "385c8053996135bc861e4cfbcc732ee6d9c4fd2a90e0c9602cec54e5dc2b2521",
    },
    # megahit H081
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H081-f13a7cc96dd8a850"): {
        "replaced_evidence_sha256": "f6930013b886093f8b9df48efe04658c6c85e36f78424fa0f4eda537ae58744a",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a11b3700043cffc9d2dbdd204c1c1acc77a67c0b1024f4d679ce2f3882e01a92",
        "counted_outcome": "success",
        "input_sha256": "f13a7cc96dd8a85012c285242f1b1a7c67dc67069bc721055bc6bb1a9fd189b8",
    },
    # megahit H082
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H082-9f15281d16534c8c"): {
        "replaced_evidence_sha256": "6eca45fe51a7dbfc6ca7f3ca0ad96f11cfc84d4566f96678cb681d3da02d60ae",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "d1dbc6f14e22523ced6c7d1339953ac36436eee5e9074cd49c15b8c05c5b20bc",
        "counted_outcome": "success",
        "input_sha256": "9f15281d16534c8c4d96a8d0f8cd021ead8b24173225ddf4e755938afe077521",
    },
    # megahit H083
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H083-d81c80d9d4d4d80c"): {
        "replaced_evidence_sha256": "9cb0e3349e5b334f8668a5a461c64ac8da344c7f4083a995b2b0ae2733e72a9e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "08c14408073ba5be826bcb11ca0ca8ad9c99a97728a5d3e6248a80717c62cec4",
        "counted_outcome": "success",
        "input_sha256": "d81c80d9d4d4d80c6dd940902928c48c6d58581891edb20beef7f94e7b1ffdfe",
    },
    # megahit H084
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H084-5fb697512e5fbf15"): {
        "replaced_evidence_sha256": "556161dda14d3bdc741870e26fc8a38a486c5ea9cf234eedf1356bfddb4b8cb5",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "2ad3e34db14b95e778905cefa37021b2685b09d4cd66f92f40d97b4fa566fbc8",
        "counted_outcome": "success",
        "input_sha256": "5fb697512e5fbf1564261689e2322b2b68d1829663a144771534da7ce755d3b2",
    },
    # megahit H089
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H089-6294a5027dae9ac4"): {
        "replaced_evidence_sha256": "6356f6e81b33b4a78cf6dd4d9a40f5ca4929b60b823377cad2d88324aeccaacb",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "82a2560d37f3190cc3c1a8d15383259b4a546676f77f6d6bbdb1a8e9b58b4026",
        "counted_outcome": "success",
        "input_sha256": "6294a5027dae9ac415fcbdd6e1d51ac7c5bab177eb90e5e4ec8fc8ae5b89e9da",
    },
    # megahit H090
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H090-140439c8c9ff628f"): {
        "replaced_evidence_sha256": "f3588bb56bf1956e7de646666d8fa870dbeea5f95653e50b003515355515049e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a15cd64478a8d6ba00c18c90e0908814ba7648884d712e9ea199cebb79a82e7d",
        "counted_outcome": "success",
        "input_sha256": "140439c8c9ff628f82a2e87dc2f7b2d848c2fe6dc2a53f4a46c67ce29e0f7914",
    },
    # megahit H091
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H091-54cce25c42a9932d"): {
        "replaced_evidence_sha256": "d11cc7e8db80f0a153bf42663e6edbc177fd3ea7100e41f23c90980c7bfda043",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "305a22719da8aee420a57172defa4be0ac573a2333e9c1a9256061cee006360d",
        "counted_outcome": "success",
        "input_sha256": "54cce25c42a9932d62b8c1af8a354dc9e6580e8a5ee1630b8294b8459401594b",
    },
    # megahit H092
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H092-2f84648b8b9bf6a0"): {
        "replaced_evidence_sha256": "d76addef19131f9b31e51f7307607dc4b653a170e7f57b6ea90729e8c663ed9f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e86cb446a9ef1136e6cc4a5b8c1677e1e4f04f53da4b5c438317b01f2d383111",
        "counted_outcome": "success",
        "input_sha256": "2f84648b8b9bf6a0df941710bf1a5895b5ab691e67de71070907b104d62cb9fa",
    },
    # megahit H161
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H161-74da9b96fd383825"): {
        "replaced_evidence_sha256": "a556bccd15fdf001ae4116f19026f1987dc74b717be249a376b9f3c96a7c0a48",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "6779c6c9216891379881479dcdb0c4568978c552092414ca26c177c5ccd2e82e",
        "counted_outcome": "success",
        "input_sha256": "74da9b96fd3838259db8096f837d2bf22319aad9681a92abeb2a94f0aef40da4",
    },
    # megahit H162
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H162-f8ed46c84be2b1c2"): {
        "replaced_evidence_sha256": "d78d3f7bc2500c84ce0c8f6505146e76fc6ad552ee982b30e1b866c20c6b1854",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4736beb0ff8f58ccdf8812b9e76399b8defbb02adf5b7b6ed9c039cf1b633b41",
        "counted_outcome": "success",
        "input_sha256": "f8ed46c84be2b1c231f0aca7048f1412ecce9f1d58c131161bff60e3b5dad52c",
    },
    # megahit H184
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H184-4e5da537ee16253e"): {
        "replaced_evidence_sha256": "79328f381ac3c6b8c6165f9d1301b1fb10ea1ba0703cb6edbcfec050faf3cbe0",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b4c7c6f974841149706077c1d5306451daac25abc804cbbf9d756ab777667a9f",
        "counted_outcome": "success",
        "input_sha256": "4e5da537ee16253ecfb48d691432190509b142fed3a9fd608ca7d75833531ff4",
    },
    # megahit H189
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H189-be95462a957b797a"): {
        "replaced_evidence_sha256": "73c339a2e3c51e763060ed1690471cfb3153196d9489475a6057e25478ba2059",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c1ab46b76cd8e3f20ae1e4ccf38c0c68da2dd50e2c159188c716f59faad27a86",
        "counted_outcome": "success",
        "input_sha256": "be95462a957b797adc37174b56ecd8750afbf075e76cbf90b580013b8bbcab2a",
    },
    # megahit H190
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H190-a862cacdb665cd19"): {
        "replaced_evidence_sha256": "fbcb0711d7fb6d0b1640570de0cee14f79350e05a84371b1242ed2fcd121fc87",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "8e6f147f54185f258c7555367c7b235d4c83cf04827d5276c2ffd4a72f93335e",
        "counted_outcome": "success",
        "input_sha256": "a862cacdb665cd19921f05ea3a5ae4a99447ecf97fb1c68b08b93c4dff7a3786",
    },
    # megahit H293
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H293-8ec44625803a8e7c"): {
        "replaced_evidence_sha256": "d25717527d718d83433fba4beaae781cdc87cde05b5cbbe8dc2299bc80265e1b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "953a8a5d14b9466a729894fbd1738416afb2ea8ef646da5db538f322f8f7a041",
        "counted_outcome": "success",
        "input_sha256": "8ec44625803a8e7cd9a7666424b2e6cdd4566afa687a3bc59359e61cc144ffea",
    },
    # megahit H294
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H294-a64260e638646e6a"): {
        "replaced_evidence_sha256": "9bba649bdc87f5d40527b45c44c892d701fe45ff6db800f92b2f315f17fac134",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "37273e9a7db374158a3ec6226347af99dc4b7dd0c7a4a6cd23ae47dd9cb47993",
        "counted_outcome": "success",
        "input_sha256": "a64260e638646e6a86016ae7fde40350877c80466875c590fa8f9e6f888ce603",
    },
    # megahit H295
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H295-a537ad7cae474450"): {
        "replaced_evidence_sha256": "37bfea1f0fd6afefbc3404c634d9dceeba2b81b54a78b726dab8ea7c4adacfa2",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "ec14c353ab004286fbc70a365630b2647b64ebb3e98841f471f301887605951e",
        "counted_outcome": "success",
        "input_sha256": "a537ad7cae474450c18b807b09da63cd5b675693033f7b71247f6cc9233fb631",
    },
    # megahit H296
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H296-9c5518a8940131c5"): {
        "replaced_evidence_sha256": "6cdf8b280b871b53d55b00c8fa85fc6ab09f3018ba3cb12cd25336c52410d2e9",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "be19731ac89cf9dede11e248b84a30f457aa9c226928b7b5a967fa2f4a31bf80",
        "counted_outcome": "success",
        "input_sha256": "9c5518a8940131c5caa61a92795ced99886aa452f52fce56968f1587721e4015",
    },
    # megahit H383
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H383-4cc5c1e1380686e4"): {
        "replaced_evidence_sha256": "c19467ff9e49bc0eb7bb89b350eeb40bb6d633f9649acb296018c5eef88be499",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "235928b67a55a8f04141cc5c21da084545a018f33c018219b8b491ac5d339edf",
        "counted_outcome": "success",
        "input_sha256": "4cc5c1e1380686e45619d9ad9a7a5567a50f4f1e96897e21edaa7ce79e0c8984",
    },
    # megahit H384
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H384-c2111f51d26d1c1b"): {
        "replaced_evidence_sha256": "0957977ab2324ab9c99bf333961f9796211934de174962e66181801a2cf91acc",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "d9b69a9aa5fac01d8034fc29cea8a80de52e3a9876710190558fd1e852f8d93c",
        "counted_outcome": "success",
        "input_sha256": "c2111f51d26d1c1b68a106994e8463b7cd38326b98758dfeb83fa45ab0d866a8",
    },
    # spades H017
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H017-513f04851723011c"): {
        "replaced_evidence_sha256": "cf56f7b2d0cfb3b36550433679d281ecb2e5a7135b9a36e688f92024db1c88ce",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "96ccc24c2a2624496a8c58b719570eac85bd2db70eafbd3b014191d66de43428",
        "counted_outcome": "success",
        "input_sha256": "513f04851723011c69d6c564e026fc07129135081363b7177fe63e6b0a728362",
    },
    # spades H018
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H018-068085b2a16943a0"): {
        "replaced_evidence_sha256": "28ec0e4ae9a411c42b87d78289a65f483fb8d467d59dc169609b6462e15b0174",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "aedff5464115d91b9250ce62010b65550198df572790ab40aa946e979d1216f4",
        "counted_outcome": "success",
        "input_sha256": "068085b2a16943a0eaa52c369c18cafd41448749726df447c11789d5038de426",
    },
    # spades H019
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H019-698f9fa5dd216b85"): {
        "replaced_evidence_sha256": "3a9ce2231d35ae04e95ac660904c93c5126ea2e9b4784639d83a17e8ad94d797",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1301120e3d8acafa7c1e948de14428564f661d36677cea325e716fad125b38d0",
        "counted_outcome": "success",
        "input_sha256": "698f9fa5dd216b8515adb49d53df5bf1c28b7dab9df3a0b1c64cb59122a11ef5",
    },
    # spades H020
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H020-cb6356615f9eb5aa"): {
        "replaced_evidence_sha256": "33c3a6b2a4643c52d370c938c36e9ae15ed5bb75ae0254d5490ba805ece6dcaa",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "566c454ea1e71546d1fba595ad8833440e9e94caba8d77c1689e3062ff23154d",
        "counted_outcome": "success",
        "input_sha256": "cb6356615f9eb5aaa8f2321f59948a817f533b0e04a7c2382eebba373a642df7",
    },
    # spades H021
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H021-f10411b36c2d3365"): {
        "replaced_evidence_sha256": "6f183bd7450da93e25592c758e01a61c1073128c0d1c8566a09a96729ca26174",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4a85c74f309c88eac99560afef17fec54c7624daa3b2504b07fe0e2f9f6372f6",
        "counted_outcome": "success",
        "input_sha256": "f10411b36c2d3365c144a3c23771fb9ab901e010b46cb57c510d045aac7cf90a",
    },
    # spades H022
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H022-b6db267b85ed3f0d"): {
        "replaced_evidence_sha256": "b9143a7ce3ac72a7969c19687718ed29ab1a3f6c37008e9ed9bade1188fe4ea4",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a27bd133f61dfca5a5b0e6cf9cb065feb4d148e5b77c772193bd9609b8b44857",
        "counted_outcome": "success",
        "input_sha256": "b6db267b85ed3f0dde015241ed2ace51beab86e0f286e7be5d39abd6fc1d65cd",
    },
    # spades H023
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H023-c47fffaa9c83af1b"): {
        "replaced_evidence_sha256": "89176a7357190eb653fc448ae002cc73365eabae6b23e7e9346ee2de088c5404",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "3e3297f0968893d358b73790d7aad2b5e0f3c4c850bae94c21e8122e4864114e",
        "counted_outcome": "success",
        "input_sha256": "c47fffaa9c83af1be1e33e1780b09a9fef245340ef2fdf50644bcc7c447858e6",
    },
    # spades H024
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H024-2653ce1bb6f5ed4d"): {
        "replaced_evidence_sha256": "2a912f2616b01bdac44313c33b71e8ad0bcfa4babfba9dda441e05b982a615fc",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1a328202ee902cce263f30e41d71514eb73c7e316c247fd9c115a02f1f2a65c1",
        "counted_outcome": "success",
        "input_sha256": "2653ce1bb6f5ed4d4989db978996b761bb50b44719498aa8be93ddb7a553f97b",
    },
    # spades H025
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H025-0357ca4ed85c80db"): {
        "replaced_evidence_sha256": "388e76346730f7f0472f12fb58de4337c39684575a87fbb0995f649b59387449",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "423dcfd4679c3a6fa3747374364b8bfa69eedc32759d8f0e470d7d490ced36b2",
        "counted_outcome": "success",
        "input_sha256": "0357ca4ed85c80dbb1403e90e437a1183609fb79c864b93fd359d9b81d36e36e",
    },
    # spades H026
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H026-3d078fe68d8289c3"): {
        "replaced_evidence_sha256": "1d7f7c62bcd4a84b4d8d6cdd533fa17894773ff6d45ca1fa7536a1e8fdb9ce82",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c14aa1a8ca9996d2bffd562f6d3d6272a1f6b23a251a1ea702ca69ca1ab16e23",
        "counted_outcome": "success",
        "input_sha256": "3d078fe68d8289c35548f693e6f4a0483684b01681e7c5ba6a94c41bc24ec13e",
    },
    # spades H027
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H027-26da6fe1cd10dc0c"): {
        "replaced_evidence_sha256": "fbe0c12275b4b39dd6fbe5834eab7e8975aa280d2472efd935f3130f4e635ddc",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "24a8b33cb8a119f5b65e94f245ee9378e0311412a2e7165f11ab4601603e5d70",
        "counted_outcome": "success",
        "input_sha256": "26da6fe1cd10dc0cdee97bbf214b37ceb812a01498a64fb558ec135cc9c43666",
    },
    # spades H028
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H028-b8b750f323c21560"): {
        "replaced_evidence_sha256": "1b592dcf38c55229124b8a243182068deab8c72cc1921274faff4d94a8d51be3",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "d3ad3d7de79d5991b0866b34f2721d8a6cb174d6c20723c07d3e41cd296b6ed3",
        "counted_outcome": "success",
        "input_sha256": "b8b750f323c21560b71adbcc1a37c8879580830dd315bf3d129c3ffa2385a257",
    },
    # spades H029
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H029-660e4f9913aadd3c"): {
        "replaced_evidence_sha256": "63df5fd0c67e00e7c1f2931b5c2d13abfc31067c0c683c01be9b1d0e0de746b0",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e486c7ba14ed61f563cff8dc03367493adb62b5373da806f5c6a53b2e508d87b",
        "counted_outcome": "success",
        "input_sha256": "660e4f9913aadd3c4fe556423f0854e5804653efc9a52b3c59ec3ee81438c3d0",
    },
    # spades H030
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H030-9524c3621123c696"): {
        "replaced_evidence_sha256": "c989857092008f7222bb61f0cb1102c75911861905d684ec1634fd3c097411d3",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c7ae038ffd7308b1c79c83da3281b6d16ca8c97b0cc30132fb8f038cc8fdb431",
        "counted_outcome": "success",
        "input_sha256": "9524c3621123c69609a91602053708840c854d8cfe7cc2463fbd9522ecac81c1",
    },
    # spades H031
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H031-3176333e5a1ba11c"): {
        "replaced_evidence_sha256": "d190382b64cc1eb51a0f1989820cbb619d0ea16e7c4e6b111d4f010941982fbd",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1d8d801b5d133f574db9f4ca32bf06c8aa23c6cc9e32780db066574e90706f2c",
        "counted_outcome": "success",
        "input_sha256": "3176333e5a1ba11c050c41bc10ce7b5ae6b2e2c4d9cf3f03966b19ceff33dfeb",
    },
    # spades H032
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H032-6bd51d8c93952f3b"): {
        "replaced_evidence_sha256": "0f5c556940332dea8189d75a3e87937bded3a309397c48cd3d9ca6ba6abde0f8",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b2bc6993dd4a18cdb8953c42f9d5257667cf8f4a0d0a8c6a3752438e594a225f",
        "counted_outcome": "success",
        "input_sha256": "6bd51d8c93952f3bedcf19968d31cb7e620a698df4cfaa18e5ef83fbf5430d81",
    },
    # spades H058
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H058-9046b0c8e3652901"): {
        "replaced_evidence_sha256": "cce32ae47166e46c2cd6536cf078cbecc49872fbf3227fe941873d92bbef9ce6",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "e8561b35667334fe31aafbcf9ad77180735075c71d2aa8d46930b8008023de2d",
        "counted_outcome": "success",
        "input_sha256": "9046b0c8e3652901d692d321de922ecbb56e369493fd22e3111d9d7c0f9144e6",
    },
    # spades H081
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H081-f13a7cc96dd8a850"): {
        "replaced_evidence_sha256": "a009981a23a18f36942e04ea82996ae9d2c1e8922fda687fe92283b76d4aaa81",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "f55d8f9a9eda45b19215df91d8e95b1fa56afbcd0fba6322a99c25702c37fdbb",
        "counted_outcome": "success",
        "input_sha256": "f13a7cc96dd8a85012c285242f1b1a7c67dc67069bc721055bc6bb1a9fd189b8",
    },
    # spades H082
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H082-9f15281d16534c8c"): {
        "replaced_evidence_sha256": "60c40f4190531ced24a676e49e583875ff211f7985e6795ef88929128398afd3",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "8af66bb6083f96eefb18518c93040c1f257320c4d8bce3ca7f0eaafff81c4016",
        "counted_outcome": "success",
        "input_sha256": "9f15281d16534c8c4d96a8d0f8cd021ead8b24173225ddf4e755938afe077521",
    },
    # spades H083
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H083-d81c80d9d4d4d80c"): {
        "replaced_evidence_sha256": "98010cd95828ae4f61491546d34ec4c2b7d95e9c822861408eeea6dba87440f1",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b856dea58764072cc4ac6e4bdd667df8fe5606c6559473bd0bf76a9990337811",
        "counted_outcome": "success",
        "input_sha256": "d81c80d9d4d4d80c6dd940902928c48c6d58581891edb20beef7f94e7b1ffdfe",
    },
    # spades H084
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H084-5fb697512e5fbf15"): {
        "replaced_evidence_sha256": "aad58233611109b86e67d21b8980c2e43842ed0b5adb7781aae59330341efff1",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "2356cba5be0e59d39338f893e296e65c756af2828a3a1d971ee1b19f4d56db5d",
        "counted_outcome": "success",
        "input_sha256": "5fb697512e5fbf1564261689e2322b2b68d1829663a144771534da7ce755d3b2",
    },
    # spades H085
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H085-70e088e59c573974"): {
        "replaced_evidence_sha256": "ef74162d1ddd33ac00e51d48cf76bc3649a4d2f305aa24f0340fa0252c518222",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "ce3c7870666da68785dd98429b6595ae4b76f64a65b387020fc7122e9aa7308d",
        "counted_outcome": "success",
        "input_sha256": "70e088e59c573974bb4fce57bd6c27d19309d3df3839ddcbec4b1685269f9c7f",
    },
    # spades H086
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H086-1a27c4498b9db9d2"): {
        "replaced_evidence_sha256": "fb59aa001715832246dcb15aa5f000fc3ac482782de28206accfde8213bc18dc",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1c82f31cd7393aa1ac24e5f1e7fdb627aa4eb223e4114d569b0d6f5cd81f3af4",
        "counted_outcome": "success",
        "input_sha256": "1a27c4498b9db9d2cca6e3d2a4422134f91c982e73de353941545d9941c8735a",
    },
    # spades H087
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H087-118b1d72aa858f5f"): {
        "replaced_evidence_sha256": "a8b68f131a0676108ee1dddde3ad63723c0099216d511607f57d2b81517bc9a0",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "da05d1ded5a9b94ea4e28a7296f4c6af8e7f26d70a397d817b0e39eab17e9a06",
        "counted_outcome": "success",
        "input_sha256": "118b1d72aa858f5f7f3921a953eb3b56ab77ce033c0390dc6a9c8b1a5d2f902e",
    },
    # spades H088
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H088-cd0f6f27c23ef45c"): {
        "replaced_evidence_sha256": "f220116c5cddcf132c61010f3b67fef76ab3a5bd9f719a73e7cfae2139d283de",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b9cd41dfea85f1e0d1c9230a9fe90eace76cb89e2ca513e997ed1b9ec6e8c2db",
        "counted_outcome": "success",
        "input_sha256": "cd0f6f27c23ef45c1a499a9a5533079aecad91ad5f784b89c657ed4930afa967",
    },
    # spades H089
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H089-6294a5027dae9ac4"): {
        "replaced_evidence_sha256": "7cbcef886ea49d234779f96d8bbb5eb5ea4f19db2b2c59c0c0f84b2e9df22963",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "0bdbbf252e8057b96483a44e2dd518260b093b26e2e5a82fdc6d624f608a455f",
        "counted_outcome": "success",
        "input_sha256": "6294a5027dae9ac415fcbdd6e1d51ac7c5bab177eb90e5e4ec8fc8ae5b89e9da",
    },
    # spades H090
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H090-140439c8c9ff628f"): {
        "replaced_evidence_sha256": "74edf3868393d79fd7316b55baeb4aafd17d50bfc1d0854203ff410d98533880",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "043eb2c1f6b1e8acb81bb841b7915ac78d8b45c890edc28fce6e1755023f0532",
        "counted_outcome": "success",
        "input_sha256": "140439c8c9ff628f82a2e87dc2f7b2d848c2fe6dc2a53f4a46c67ce29e0f7914",
    },
    # spades H091
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H091-54cce25c42a9932d"): {
        "replaced_evidence_sha256": "f34bfed2f5901504f07c68e45c47ddcd330ed308857b3e46e46254ef458df79f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "6399561f90c44f386b2ee24b0ba8cd4c63b21b9f4c6564291062c669215ad113",
        "counted_outcome": "success",
        "input_sha256": "54cce25c42a9932d62b8c1af8a354dc9e6580e8a5ee1630b8294b8459401594b",
    },
    # spades H092
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H092-2f84648b8b9bf6a0"): {
        "replaced_evidence_sha256": "c8c433a7342f8751ca79c94eae1e99710174f020a4151cf25d13fe5d4002fc70",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "d44d6fc83e3729dd36c3f7dbdc456ad47397bb1bd119d69b20b28da29a38950a",
        "counted_outcome": "success",
        "input_sha256": "2f84648b8b9bf6a0df941710bf1a5895b5ab691e67de71070907b104d62cb9fa",
    },
    # spades H093
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H093-a196e848ab19ee98"): {
        "replaced_evidence_sha256": "11c46d872063cc641f216af60d6810e25d7ea8fd83d0aad64eaea5a9d0eb346f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "d089155966907d29f012b5ca46b3e2be4809839db5e4ab53d267e6bec87e7d0c",
        "counted_outcome": "success",
        "input_sha256": "a196e848ab19ee9879b3f65f2c7fa37811e3cc614721cf40282095c3b30ef7ad",
    },
    # spades H094
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H094-78fbba64b5232412"): {
        "replaced_evidence_sha256": "bd31ea38d199d66494dc5f2dcd1868d9a5e143805c46b6c91720dd997c174f8d",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "291a4721885dc032227cf4428d21ea711eb55b37a89d8479a0471835f950f89b",
        "counted_outcome": "success",
        "input_sha256": "78fbba64b523241297618fc15b06dbd5e773b83bfebfbe7f7c2abea8262614f0",
    },
    # spades H095
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H095-078a9092e1c1e7d2"): {
        "replaced_evidence_sha256": "9b673dc90039eb6ba89fdb0fc0080e9a87be97a1df9428cba667726abe63065b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "8b990ea1cfb1dfd9837b9941219ca9d22cbd168ecc5ceca36e9c4afdf791c9fe",
        "counted_outcome": "success",
        "input_sha256": "078a9092e1c1e7d27b2b210cfc4b09652f8868ae4e4529c2dcdc364a5339e1eb",
    },
    # spades H096
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H096-4a67c42ccf9029fa"): {
        "replaced_evidence_sha256": "3932b2c24b47c4879828ab7772365448433eb7c01c4c3e5b25ae8caca3d65186",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "f5ca4be98947776ce9a9eab086c2026f08a20b834e21f0b2f3cbc67609174735",
        "counted_outcome": "success",
        "input_sha256": "4a67c42ccf9029fa26a4304fc9b2de74713cd37b2abf240f2218a76df5869c52",
    },
    # spades H161
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H161-74da9b96fd383825"): {
        "replaced_evidence_sha256": "a03969925f5762efd65fdf3c47448163dbde5b86ef10274ac90d56a53f43f3fb",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1d0cf8cb37d26f574f1543764821ce8ca869a2a29af5cb9d4b405ea58c9718f9",
        "counted_outcome": "success",
        "input_sha256": "74da9b96fd3838259db8096f837d2bf22319aad9681a92abeb2a94f0aef40da4",
    },
    # spades H163
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H163-0a0455e5f24bc38f"): {
        "replaced_evidence_sha256": "59b8356329a6e0b85d64e6bef9df6b32b8e6d8cd1d03b05d1129f5d512ac0f9b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "6583f9cc7b7cbb21d08b78eb4c6188f27f4c7204b744d067ff3af9f1ce2d12bb",
        "counted_outcome": "success",
        "input_sha256": "0a0455e5f24bc38fbe0aaeff8765f7c247f95a325b14a05f04fbca8014e1d01f",
    },
    # spades H166
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H166-34d3fb0e151a9660"): {
        "replaced_evidence_sha256": "0d37c9dee3929e0a1d70d422f0a34c2da6763b452a626e88a90c8058b1681f25",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "7712bce30eff5298ef1ebd4a417d555741fa39826e6429ec52309f6ae5cfdb56",
        "counted_outcome": "success",
        "input_sha256": "34d3fb0e151a9660f0810f6d98afe4c254411b084313a4cf7da758f41e097d67",
    },
    # spades H167
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H167-2a94437c10da7ba6"): {
        "replaced_evidence_sha256": "aef23d225a66bf3dbadd3f6786bf9ff7fc3e598e6d7106e34ea054439aedb8d9",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "9444e474ba2e352fa246473bf00da7cdaf957e8f4de63f99b90e88e8b66401b9",
        "counted_outcome": "success",
        "input_sha256": "2a94437c10da7ba60616cd5dffeecf2a0c5023f858b91a5f6fc7b0d1a2008d4c",
    },
    # spades H169
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H169-7084616c61ff177c"): {
        "replaced_evidence_sha256": "495138a3a364b0f53565781b7d068d56824be02a466bdcc850746191282227a4",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e0bc910cf37fefa7196383fe76025cc6fc603340d0f0d0fd062dfe31067b487b",
        "counted_outcome": "success",
        "input_sha256": "7084616c61ff177c8d62264adb0c2caa4c8c36121e83bc6fe17e6d08aec8400f",
    },
    # spades H170
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H170-d0b00f5111ab1efd"): {
        "replaced_evidence_sha256": "f2fed4df9d71733af345ebe4cf7508338839bba86ea377c47dcb44fa18e4341b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "581eeedab83bc8d896704bd38e4f3c81f608cb0459308bd228aaebb96d4dfb03",
        "counted_outcome": "success",
        "input_sha256": "d0b00f5111ab1efd3109ab96004ea8d30613b287a54b2c97610d32ae252c71e1",
    },
    # spades H175
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H175-c3ea0c86d53d5155"): {
        "replaced_evidence_sha256": "0221588fe7c40683c9a17c0aa1c2e651160d3a261d3aae42f5453c0e3ddcfe6c",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "444aa21d9dac378d5fbec643993254859df86af80bfba71e77158b5f1ec59b8a",
        "counted_outcome": "success",
        "input_sha256": "c3ea0c86d53d5155e5b549ae3804c3125097c9562ce4670c3f06b7ebbf76af06",
    },
    # spades H177
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H177-edd8ff7c8a54fc03"): {
        "replaced_evidence_sha256": "a43507be4d43652da30adf29d9d8cf96612e3d3ac5752aa073cbc937a18a0f57",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "36d92f4b607b0d2ce363a4812f7e754b5424b079b9411214209a47e042af4924",
        "counted_outcome": "success",
        "input_sha256": "edd8ff7c8a54fc036c9c949b4f7093fcd1f39d61db48068a0bd4d7bb1a67762c",
    },
    # spades H183
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H183-862a2b2278014cb5"): {
        "replaced_evidence_sha256": "f9810bf140279a9d0368db60c1dd4abe89104611130461f225497a9bd1821c68",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5de51ae0983470a1e4bd59f2bd0e9fcbe44f334a657da84681020f74a5a8b90e",
        "counted_outcome": "success",
        "input_sha256": "862a2b2278014cb554f50be2079c86c69429915b3c02b354dd39c3f75dbb1003",
    },
    # spades H184
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H184-4e5da537ee16253e"): {
        "replaced_evidence_sha256": "ed2c00cc4286d68e4289dc0b1b74728ce2fcb812a31f4ed362b4638559df7f30",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5b4ef0d935070fb9f4aa46ac5207da9bc4fdf8b591df30b3fb224e405e34a0ec",
        "counted_outcome": "success",
        "input_sha256": "4e5da537ee16253ecfb48d691432190509b142fed3a9fd608ca7d75833531ff4",
    },
    # spades H189
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H189-be95462a957b797a"): {
        "replaced_evidence_sha256": "438e487ab3b54e30a22f0babefd1140fc2d85f16de7f4be78a7c607f88592934",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c2809c4479c80fa4e470b02ee6f8b842c70a77f231b8801252ae8f6e2d37bf70",
        "counted_outcome": "success",
        "input_sha256": "be95462a957b797adc37174b56ecd8750afbf075e76cbf90b580013b8bbcab2a",
    },
    # spades H190
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H190-a862cacdb665cd19"): {
        "replaced_evidence_sha256": "a3a2feec8209a42f1571efd325350dd4c39d64409207ff86d8bbddb23af33b2f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5e0652c15b8c1cead8d62ed750514e0237b80a5dedfbf5897ee16cf35fa69322",
        "counted_outcome": "success",
        "input_sha256": "a862cacdb665cd19921f05ea3a5ae4a99447ecf97fb1c68b08b93c4dff7a3786",
    },
    # spades H192
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H192-3a18a747201e5dce"): {
        "replaced_evidence_sha256": "a33a0febea023ac21833ee01a240235418808be90437508e207b12e14c9d219a",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "73ade21395ebdca6819a78ca18234897eb484db7bdff352ce01d0aefbf11f651",
        "counted_outcome": "success",
        "input_sha256": "3a18a747201e5dce028534d51c174fa2b0e04dc482fcaa88955a306487708c89",
    },
    # spades H289
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H289-c97b41a8266f230d"): {
        "replaced_evidence_sha256": "503ea0e0edb7ac5d30e65d58e3677fc9170297664ff357f21ce549b4fba0d9c8",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e4b5742bcbc8e167dd503db66f25c5c35f19729aec2d664ebcce06508acb82bd",
        "counted_outcome": "success",
        "input_sha256": "c97b41a8266f230dc2a130125d1ad8d870ffcd85d20d668c274204327c230300",
    },
    # spades H290
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H290-13caf3fd74fd96ab"): {
        "replaced_evidence_sha256": "6e015a57bddfed5956d83ba5fb6435cb6c58488fc32af8887667e7fe6aacf065",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "f8fc5801c169d689c76575f0c755e22c3cad5e634c34dcd4bfcd4a74eb0ec10e",
        "counted_outcome": "success",
        "input_sha256": "13caf3fd74fd96ab11c89d7a7a42f6ecd32b683522e12ba5c8b1ab704534e5c8",
    },
    # spades H291
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H291-eddfd60d2c5c57e9"): {
        "replaced_evidence_sha256": "8b4c64c1ea0738754bf932df407f3eab730286a7839f9681bd6abe9b9e000d92",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "ad0fef35be7ae7176190fcebc3b132dd8f533f8bdb95b28bde82fbc91a719c11",
        "counted_outcome": "success",
        "input_sha256": "eddfd60d2c5c57e92f5af17663b6a3ef7e9ee9837393349838ff2e73686e4aa8",
    },
    # spades H292
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H292-657bbe8a8955052f"): {
        "replaced_evidence_sha256": "8b3723c47e16ef1ad2334a936482693880f68d15a4e29c4dcddde95a739059de",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "77dec283be349ea746a3be92879e19d0cb5c794066568faa694e442f3d1338ac",
        "counted_outcome": "success",
        "input_sha256": "657bbe8a8955052f03b40e86f3cf126728e04365eaabf12817917fecfe58a144",
    },
    # spades H293
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H293-8ec44625803a8e7c"): {
        "replaced_evidence_sha256": "2b315a1042ea2e10da1ef66303ebdd35fffaaa688c53d2131d6b69c093a5f276",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "ee0924752f7f36c1c4949e448828147c443a06465935e16c805e2428e21c1597",
        "counted_outcome": "success",
        "input_sha256": "8ec44625803a8e7cd9a7666424b2e6cdd4566afa687a3bc59359e61cc144ffea",
    },
    # spades H294
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H294-a64260e638646e6a"): {
        "replaced_evidence_sha256": "617b3551a6cf6d91b4d8f08b156e011b6c65c93eadd9e6ba2053f80d69f9e6a5",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "636f3cf6d89ca23bcd887dc0723ebc838d6ef53ce220688356635ccd2f3ceb33",
        "counted_outcome": "success",
        "input_sha256": "a64260e638646e6a86016ae7fde40350877c80466875c590fa8f9e6f888ce603",
    },
    # spades H295
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H295-a537ad7cae474450"): {
        "replaced_evidence_sha256": "67df8b70b319386e9467ff68715789d2014f5383fb09e266f15571f9b3c65671",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a1282ae93d7c8d8bb563a09f3e3076c281608802ca8877fcea6788e74ec607f9",
        "counted_outcome": "success",
        "input_sha256": "a537ad7cae474450c18b807b09da63cd5b675693033f7b71247f6cc9233fb631",
    },
    # spades H296
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H296-9c5518a8940131c5"): {
        "replaced_evidence_sha256": "7962edd77bbb4f51bce00a3ede93880449354ae0d8d13b00634e3f9f8b72d730",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e40fe039f65884e504ca59722e833ec34278d56df706e20cabeb8aaf14f8d5c0",
        "counted_outcome": "success",
        "input_sha256": "9c5518a8940131c5caa61a92795ced99886aa452f52fce56968f1587721e4015",
    },
    # spades H297
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H297-533eda437a5a8962"): {
        "replaced_evidence_sha256": "3bd91daaea6766a90c7f3e332552945006d5b2b61daece8e75d71cafe1593970",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "2f81448f0dd52e42ffca2693ea29ffaa8dc06a55c3dad48de9a9543aa07ba98b",
        "counted_outcome": "success",
        "input_sha256": "533eda437a5a8962c8e8296fb61c2d4374ca35773e70231eb8aa09222283a9f4",
    },
    # spades H298
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H298-b389fd5e75895a84"): {
        "replaced_evidence_sha256": "ad24d4d3ecf2a0d53368a61c29a2c7e2e0c55623e9698c746dbfc5d5f12dd0cf",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5fbcf0a43649aecf3e395d73810825053c59486ca7429d0f96fcb37d01ef7941",
        "counted_outcome": "success",
        "input_sha256": "b389fd5e75895a8470463c43a0934b541c16a8bdda86bb8ae576a946c606cb45",
    },
    # spades H299
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H299-8335cea644ccb240"): {
        "replaced_evidence_sha256": "40ab430ef1a38b0926169cf239bfded163ae8f444c92145117825fe8ec52217f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "cd968a1713d689b32f675a01927f46909d986c9615c906e19c0fdb5fc70c463e",
        "counted_outcome": "success",
        "input_sha256": "8335cea644ccb240d5c6a4e4ce4f8f6e48070775c07123e2da5150702b6c6802",
    },
    # spades H300
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H300-b11001336a72308f"): {
        "replaced_evidence_sha256": "e6239f505e71b0f5e2dd70e2b22c4008c4e8b00435d574032fe05d5a84d89346",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4e1126d6c79ff11bf05ef09a1969b84069f76b2071af4f850360b68fca7c18fb",
        "counted_outcome": "success",
        "input_sha256": "b11001336a72308f23e07a3eceb5bfeeeefe3732dd4aa92915f028e53433e2af",
    },
    # spades H301
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H301-5e6ce6e383df7249"): {
        "replaced_evidence_sha256": "5ed7b4edfd22366fbca1d402418476b965cc0cf86211982be46dd1392313a0c2",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5deb57fac97bae1485e3539c7e709d2a1c1d42d62f4a05a27ee2fed8e10f2ffb",
        "counted_outcome": "success",
        "input_sha256": "5e6ce6e383df72494db67b66b3ea1a8825bac628dc33571fa6f2b3b0361fba98",
    },
    # spades H302
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H302-66f53d8d0669b551"): {
        "replaced_evidence_sha256": "da2743706f76c492251b1f577bad9bd03886043d0e2f38dc3f571f94f24769b6",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "2d422c1689b0fe8a7ab4c3494a943cd293c3de35ef97c6d3d41c1b8a4377a20d",
        "counted_outcome": "success",
        "input_sha256": "66f53d8d0669b5512e249262f06740b25cda5e541978e96aa3c928ec4b131e19",
    },
    # spades H303
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H303-3a173e7118a70d63"): {
        "replaced_evidence_sha256": "cddbaccbb2d666232d43277246beb4b1140ac9e8ec8103fad2145f2e999a000b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "3fc7146bbffdc0d29251e24c638ebd4d1a85844d3a3f6a6bc913164f688fa406",
        "counted_outcome": "success",
        "input_sha256": "3a173e7118a70d636c8b559991d478025c5ba07ac43643eabc7cc80e6c1d0e18",
    },
    # spades H304
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H304-43c4c14547c1237c"): {
        "replaced_evidence_sha256": "b1ef3700d7523ca3ce09953f9513fe07e0a72826fc9436bfdcd691e1047b870c",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "2bd2099c9f7e609ac51b3510aad30edfe77b4a8a587743e69deecae8d464bfb8",
        "counted_outcome": "success",
        "input_sha256": "43c4c14547c1237c0f5e52bfb0c5fbc5d42f647ec73c03ae0aa013fefa7b274d",
    },
    # spades H369
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H369-e0b7a034edc2826b"): {
        "replaced_evidence_sha256": "26aeb72bf84d02a6cce0c7d2f7b0ea604b4f500fa9a0a21601ea8c4d94c5cd20",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "023a19dac5f0bde925fad453d004dead662dc68955fc4cf48bbdb33790471d35",
        "counted_outcome": "success",
        "input_sha256": "e0b7a034edc2826bb0a21702ae7dfb0d37d3d2c1698bf31663dfcd1660ff3861",
    },
    # spades H370
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H370-b4db064b5d87f287"): {
        "replaced_evidence_sha256": "c9d0fc918877f3b540cdb484edc7febdee42aff6de918f03d15d6d1b6ca199a8",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4f56a1f5d4db64e5c43f9020b96484e3b99ad61e5b2f4d4755251543919ea257",
        "counted_outcome": "success",
        "input_sha256": "b4db064b5d87f28720fa08682c87eab0129e101f97c165ca1aa3cac2e495aa93",
    },
    # spades H371
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H371-7817b67ac8f9777e"): {
        "replaced_evidence_sha256": "a99a0c22112a0ddf185f0de69464746fa89cd5df8b475be160118f9b1167fc19",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "56366d667624ab903e0d6cff29836a473ad76d0a63253570433b58d3238e38fa",
        "counted_outcome": "success",
        "input_sha256": "7817b67ac8f9777eac561d17d8df48db5b187119471258602622e9a4b2018320",
    },
    # spades H372
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H372-61e23795c189afb2"): {
        "replaced_evidence_sha256": "54809d748d16ee98df19cba4e172c62a429933fc9f5ace0ac40cb2db19fba463",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "3e3254fcccda69b0906988cf54bf150cd47988a12d0bca6910180695dea1fa95",
        "counted_outcome": "success",
        "input_sha256": "61e23795c189afb2989862a4890e0ac4b57afa0513ab8fe76aa92361a0f914e1",
    },
    # spades H373
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H373-564c09cdc994d050"): {
        "replaced_evidence_sha256": "d69f5f9f45bfa5b22762dd3672aa6614d75dfc65267848cac046f200d9636b7b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "7b60e8ffafbb3af322abcef2aa26ff777e7c186a9bdc7420c3ffed63ac35a8b0",
        "counted_outcome": "success",
        "input_sha256": "564c09cdc994d050687aedfc96a9235259194e9a011901a833c22e0164b66998",
    },
    # spades H374
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H374-4d2d0ac359df0843"): {
        "replaced_evidence_sha256": "15a65ee2b6cf0fb7a0ec2493667a48bcccec1c8bf0c018cb4bbcbfd02cde4da7",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "84ece6a8ab7afdef55160863490cd9c44c908d42703eda1990104a5ab52f1ff6",
        "counted_outcome": "success",
        "input_sha256": "4d2d0ac359df0843e1d6ebf2a3e21b36742c9ef2fc9118ba5d9d98fb1b82f5a9",
    },
    # spades H375
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H375-97c1cb12a3863aae"): {
        "replaced_evidence_sha256": "a280cc164eaad3b9d2fd7cdc0ea73696a52341f412910d0c49455e3523b86582",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "f4746e590d513571959a387422fe05aa94862e8bf4900fafe419086303af7529",
        "counted_outcome": "success",
        "input_sha256": "97c1cb12a3863aaef7b92a9d4bd6cc0b5aa6f6143662a566661769ba67c17247",
    },
    # spades H376
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H376-a606a8e763185951"): {
        "replaced_evidence_sha256": "6cee80d041383a54d19986f85878505167b69ece3322d9f8a75512746cd12d92",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "2c85bfacf19678a496cff2d0cf8229ce6e1ba24534d892dd7eafdce0da409e54",
        "counted_outcome": "success",
        "input_sha256": "a606a8e763185951837284e4d2c268faa69d53f0ad43e8d70809b98d8757ad7d",
    },
    # spades H377
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H377-0f9ffe578c09b5a1"): {
        "replaced_evidence_sha256": "3df94c3c32b15dc075e7820a6c66ff17122ec605ebe82135361c161d8b4dac3c",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a16918bb0f4907d7dcbd12573f220913b38bc0bea894ae3a64592af6df61fdc0",
        "counted_outcome": "success",
        "input_sha256": "0f9ffe578c09b5a1224aec1a5007c890ce2cc376caa1b450958a9ba5981a6545",
    },
    # spades H379
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H379-e1247ca05adb7a48"): {
        "replaced_evidence_sha256": "b3e3b737109fd64109cc8612c79dd553fcb0ab2930dc668b02b67436872ad328",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5537e84701c6fce5fdb974374449ad9106c60ccccb4f1c4ead727eaaca46c35d",
        "counted_outcome": "success",
        "input_sha256": "e1247ca05adb7a4813a56a1eaef285fcfea6d1ce7f8ba4bce29acbd98fe874d2",
    },
    # spades H380
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H380-f014e4b6b7a04831"): {
        "replaced_evidence_sha256": "f1eb52fd2778d0801ae2452cd117960a43095d082f6fa050d0cca04e375550ef",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1dfe1eb22e25887317b051ea2ab644254034090641bfa796d7ea413eaad5f835",
        "counted_outcome": "success",
        "input_sha256": "f014e4b6b7a0483198a56c13d6aa9532adbba7db023d50767d197de924cb9064",
    },
    # spades H381
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H381-c6e1c232aa35adf2"): {
        "replaced_evidence_sha256": "dd94c474e0c4e164120001f6b16b0cd31aeb4c75efa43aa8e71bc4149c1a7bbc",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "3dfc1d0606a4927e5a8dc4e0c5927112ae028eca2a8892154bdda0cc81b44eda",
        "counted_outcome": "success",
        "input_sha256": "c6e1c232aa35adf20d61bffada5257175570bcab0207b99f6b524a461d68d275",
    },
    # spades H383
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H383-4cc5c1e1380686e4"): {
        "replaced_evidence_sha256": "6389ace095b83d0b3b158ded24d70e28b2504ff7b4463d52abb64c6f9ffb4654",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "274bc815c1a68522f658bed075d4e34c69832d37529cb419d54ee13230b18baa",
        "counted_outcome": "success",
        "input_sha256": "4cc5c1e1380686e45619d9ad9a7a5567a50f4f1e96897e21edaa7ce79e0c8984",
    },
    # spades H384
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H384-c2111f51d26d1c1b"): {
        "replaced_evidence_sha256": "51eec6fda2e9fd8b386547d784bb3484f5c44ebc53fd442c698c180708f2748b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "13b70837958de5864d8e6fea0b0ae75b00b292ebc007dc8c524bc37db11f3409",
        "counted_outcome": "success",
        "input_sha256": "c2111f51d26d1c1b68a106994e8463b7cd38326b98758dfeb83fa45ab0d866a8",
    },
    # velvet H017
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H017-513f04851723011c"): {
        "replaced_evidence_sha256": "6af5eabb4cccbd9b46acbd0cbdde9161c76ed54b4d3040f7df401e794b094920",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "27947d85f17adaf375e16927e326f8b946983f15f7d2c08c749bc7f0b37daf1d",
        "counted_outcome": "success",
        "input_sha256": "513f04851723011c69d6c564e026fc07129135081363b7177fe63e6b0a728362",
    },
    # velvet H018
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H018-068085b2a16943a0"): {
        "replaced_evidence_sha256": "67ee6341866227afbef6d4ea38b0c5f9e68885e03c24a4d80d1eeb8b43b4a5d0",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "f5324cb345335cb6bce9fb4498bbe09b369a076f367652235dfbf7ca490fccb2",
        "counted_outcome": "success",
        "input_sha256": "068085b2a16943a0eaa52c369c18cafd41448749726df447c11789d5038de426",
    },
    # velvet H019
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H019-698f9fa5dd216b85"): {
        "replaced_evidence_sha256": "3d45f9abd97c95db95683c12612f5ee67b0e8b60dd7d5f4aff2147bafb19c661",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1416892c8005dbb8eaab294f4b240c3980654a1a4dfc8d822bfc893af040d76c",
        "counted_outcome": "success",
        "input_sha256": "698f9fa5dd216b8515adb49d53df5bf1c28b7dab9df3a0b1c64cb59122a11ef5",
    },
    # velvet H020
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H020-cb6356615f9eb5aa"): {
        "replaced_evidence_sha256": "d080b6db294abc0b69c2f31eb12606ab72c3ba9c351934149121a45cd638d2ff",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "23bf7fc61ef541922c1cda007a1168ccff12b07ee7bd1edc21feba67432c260e",
        "counted_outcome": "success",
        "input_sha256": "cb6356615f9eb5aaa8f2321f59948a817f533b0e04a7c2382eebba373a642df7",
    },
    # velvet H025
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H025-0357ca4ed85c80db"): {
        "replaced_evidence_sha256": "dbc2cb9a9f8c8c3f2f707b74f332091296341916b3f4eff44ca960dbf918f0fc",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "15b42bdb92ec1c294cb9f74bcd7ab13fa7d74b16dc2f5c886496ba896fd2e80a",
        "counted_outcome": "success",
        "input_sha256": "0357ca4ed85c80dbb1403e90e437a1183609fb79c864b93fd359d9b81d36e36e",
    },
    # velvet H026
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H026-3d078fe68d8289c3"): {
        "replaced_evidence_sha256": "1b64a2ff514212883d130322021e34fd9ed7e5b56dc8f5d23fcad0c7339d7fb4",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "2d91d9d6269abfd00ac06c18f3a57e0ce793104691a4990149c5f7fec884f219",
        "counted_outcome": "success",
        "input_sha256": "3d078fe68d8289c35548f693e6f4a0483684b01681e7c5ba6a94c41bc24ec13e",
    },
    # velvet H027
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H027-26da6fe1cd10dc0c"): {
        "replaced_evidence_sha256": "b5cdd154b3720869a686606c99de1c5d5eedf44ff8cb8d7b0699872351c9570f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5a45f2f79e5633a4d6861f079e9d528f82614b051e6c3751ffb43ab6a2cc0fec",
        "counted_outcome": "success",
        "input_sha256": "26da6fe1cd10dc0cdee97bbf214b37ceb812a01498a64fb558ec135cc9c43666",
    },
    # velvet H028
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H028-b8b750f323c21560"): {
        "replaced_evidence_sha256": "297a2a37b9d35e5a3fa931785ef05f9654e2badc7b2b25f13542c26b61e9ba87",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e41c722db447e4c1b22dd934cb41d1aba5c49a9010464255c978627fe89d6f35",
        "counted_outcome": "success",
        "input_sha256": "b8b750f323c21560b71adbcc1a37c8879580830dd315bf3d129c3ffa2385a257",
    },
    # velvet H030
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H030-9524c3621123c696"): {
        "replaced_evidence_sha256": "ac12554ae1cfcf92b73d964a9829dee105636103bfdd2cadb2aaf07ef185fba5",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "94c679ee45f8baceaca183a836a06e9c8e16a8ed62e686f85de45110595025fc",
        "counted_outcome": "success",
        "input_sha256": "9524c3621123c69609a91602053708840c854d8cfe7cc2463fbd9522ecac81c1",
    },
    # velvet H052
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H052-385c8053996135bc"): {
        "replaced_evidence_sha256": "dd15eab3c1201e8035887b1ec65ee0da00c84da2dd92c7c7b83ca719a0f7b06a",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "8cca9258d6a7ee277024908ab4f07b32a9116c1a94f8884988f79ce37acf75fb",
        "counted_outcome": "success",
        "input_sha256": "385c8053996135bc861e4cfbcc732ee6d9c4fd2a90e0c9602cec54e5dc2b2521",
    },
    # velvet H081
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H081-f13a7cc96dd8a850"): {
        "replaced_evidence_sha256": "8a82b432e3f76dfdd26a509aeca0ec89c42b03ed70e294f0c84cf42fcfb0cad0",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "7e4796504324d154353f3c47bc600b7896f41579d8aa49c71ec0a7d59a630b7b",
        "counted_outcome": "success",
        "input_sha256": "f13a7cc96dd8a85012c285242f1b1a7c67dc67069bc721055bc6bb1a9fd189b8",
    },
    # velvet H082
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H082-9f15281d16534c8c"): {
        "replaced_evidence_sha256": "5d6056df6d963a32078af567bb6f5ae65bfb129adb93721dbf7b86dbb1f02917",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "9ab32bf72f42cd26f69fa783d5f6275f36b508d1484b45d2802c3b13f5540dad",
        "counted_outcome": "success",
        "input_sha256": "9f15281d16534c8c4d96a8d0f8cd021ead8b24173225ddf4e755938afe077521",
    },
    # velvet H083
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H083-d81c80d9d4d4d80c"): {
        "replaced_evidence_sha256": "b1966b9efcc20c28622804424f2fec662b28c7c644ba6267b11b7803fe512d61",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4233407cf0599f01291913616be57b44dbeb64a3057836c73fc90aa1f607fcde",
        "counted_outcome": "success",
        "input_sha256": "d81c80d9d4d4d80c6dd940902928c48c6d58581891edb20beef7f94e7b1ffdfe",
    },
    # velvet H084
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H084-5fb697512e5fbf15"): {
        "replaced_evidence_sha256": "ae59cb9728a9447ba6e1e5ee772ae2684848e60052b8790a269aade3a2013673",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "765da4107e27ec1662ca8a4a882e87b0555477784f98c6354eb08480ceeeafcc",
        "counted_outcome": "success",
        "input_sha256": "5fb697512e5fbf1564261689e2322b2b68d1829663a144771534da7ce755d3b2",
    },
    # velvet H089
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H089-6294a5027dae9ac4"): {
        "replaced_evidence_sha256": "2052428229c5fcb2691ab472a13f2598a7d56518af6fb7f8812a4a82504cfe7d",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b507f6ac259cda979ec6efc9ffb58598e40a1f44db9a2e36274e90b43f973fd1",
        "counted_outcome": "success",
        "input_sha256": "6294a5027dae9ac415fcbdd6e1d51ac7c5bab177eb90e5e4ec8fc8ae5b89e9da",
    },
    # velvet H090
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H090-140439c8c9ff628f"): {
        "replaced_evidence_sha256": "96eaf8c061787ab549c26c2f9474d1f4c80bf2f316067e6ed4e77cf966649714",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "2f6de2637538976d25cb6afff7822177dab929acee19e4a63ff6d77e4c6db761",
        "counted_outcome": "success",
        "input_sha256": "140439c8c9ff628f82a2e87dc2f7b2d848c2fe6dc2a53f4a46c67ce29e0f7914",
    },
    # velvet H091
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H091-54cce25c42a9932d"): {
        "replaced_evidence_sha256": "57909e28b9ee2ab97a6d167e65e89713374b7a39ab3a53412e8a4b72e3df7d0c",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4e630be90394419bb0c7c611b3f0ffc6353d912c29e251fc4b409713f41aed80",
        "counted_outcome": "success",
        "input_sha256": "54cce25c42a9932d62b8c1af8a354dc9e6580e8a5ee1630b8294b8459401594b",
    },
    # velvet H092
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H092-2f84648b8b9bf6a0"): {
        "replaced_evidence_sha256": "c1fba5bd60079233c635533679590b4412373f68f1f1f6c2f32cc102d2b539d2",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "29cf7be57ed00440b576d989527290744a7a5b0a1c259ddaad5e476a25d0f339",
        "counted_outcome": "success",
        "input_sha256": "2f84648b8b9bf6a0df941710bf1a5895b5ab691e67de71070907b104d62cb9fa",
    },
    # velvet H161 (its 2026-12-17 rerun 4f7d950c failed in the harness; "Count caps, rerun rest"
    # ran it once more, and that run counts)
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H161-74da9b96fd383825"): {
        "replaced_evidence_sha256": "3f384f319a2dbbba5e201416eb5ba3a437ccaa7f39cf92b5c665fdc6b2632ce4",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "2b3dc9b48e7876d62e5758aa2d1cf6c0d62841ac0c549350abf0327f95f9b214",
        "counted_outcome": "success",
        "input_sha256": "74da9b96fd3838259db8096f837d2bf22319aad9681a92abeb2a94f0aef40da4",
    },
    # velvet H162
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H162-f8ed46c84be2b1c2"): {
        "replaced_evidence_sha256": "46c3ab7241b7b07e51afe7cd7944eddbda78c190d8b5953974e5f067eac25a6c",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a60ebe04e2c07f1302de4f9f9b4c3f0b258786d8a985e6751f0bfbdb027f01e0",
        "counted_outcome": "success",
        "input_sha256": "f8ed46c84be2b1c231f0aca7048f1412ecce9f1d58c131161bff60e3b5dad52c",
    },
    # velvet H189
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H189-be95462a957b797a"): {
        "replaced_evidence_sha256": "1147e8c6e8c8ea0233b73a8fb8d1a907344c79b7eaa5601a5b5639b8343d89fc",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "25ad9adde491a1e0db25f92f306d9609d2a326686f81c5a3674c81ab12430e8f",
        "counted_outcome": "success",
        "input_sha256": "be95462a957b797adc37174b56ecd8750afbf075e76cbf90b580013b8bbcab2a",
    },
    # velvet H190
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H190-a862cacdb665cd19"): {
        "replaced_evidence_sha256": "a0d1c971ee39add126d4de70bb04201f43a824e6e1dd14415cfc39a1c30a0721",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "74f11c326ffa3577c9d53185c57a0893f94d10e7c18235ff4c1d9d8ac6ea2dd3",
        "counted_outcome": "success",
        "input_sha256": "a862cacdb665cd19921f05ea3a5ae4a99447ecf97fb1c68b08b93c4dff7a3786",
    },
    # velvet H293
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H293-8ec44625803a8e7c"): {
        "replaced_evidence_sha256": "0e7a6bc5936f7642dc90fa010217794e8961e4a24302bd5d1d2edd64296a29c8",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "95183208567dafcbc21484af9c774ec4ff7808a55340353281adba09f8e839a5",
        "counted_outcome": "success",
        "input_sha256": "8ec44625803a8e7cd9a7666424b2e6cdd4566afa687a3bc59359e61cc144ffea",
    },
    # velvet H294
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H294-a64260e638646e6a"): {
        "replaced_evidence_sha256": "dc6b849ccd4dfbdb3e648fc54f7c7731ca301f8ca10f0a81a50586bd24243d81",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "8b8515fe4823ebe04b6352f2ef392d5ed1e40e311a1edbeaee73992a23f241ec",
        "counted_outcome": "success",
        "input_sha256": "a64260e638646e6a86016ae7fde40350877c80466875c590fa8f9e6f888ce603",
    },
    # velvet H295
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H295-a537ad7cae474450"): {
        "replaced_evidence_sha256": "ecad87ddb2ae457f460418cb675b335c229f42103b372cae69616632b754c358",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e0a69e3c1ab1e075e04c5f71b62779271b3273e1220d83dc102f9955b989e309",
        "counted_outcome": "success",
        "input_sha256": "a537ad7cae474450c18b807b09da63cd5b675693033f7b71247f6cc9233fb631",
    },
    # velvet H296
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H296-9c5518a8940131c5"): {
        "replaced_evidence_sha256": "da6362ec66aa7081dfed09ae7ac5a45cdce18cfd2e40674a729c70e35c6e5171",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1cb9dcf4bb431f7beb4002e2dbe2422ff8a0ecf46ccb35f9403c02b1f0e6f5fe",
        "counted_outcome": "success",
        "input_sha256": "9c5518a8940131c5caa61a92795ced99886aa452f52fce56968f1587721e4015",
    },
    # 2026-12-18T15:58:49Z "Rerun both": 6796a50 H017 (intent 024 replacement input).
    ("5dd0d562e66863b35f5ab3580ee5e44ee265e845f58f743504b37211906e1daa", "synthetic", "H017-513f04851723011c"): {
        "replaced_evidence_sha256": "9e3942f14750da24b721dee05d8f7dc1bec36481e41801a4aa7d70013ffa2f83",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "fe7359d1d96f7d5966c1195cbf71cd200e11f1fcf6e8f3e52f53b6476173ff9e",
        "counted_outcome": "success",
        "input_sha256": "513f04851723011c69d6c564e026fc07129135081363b7177fe63e6b0a728362",
    },
    # Intent 025 (rule 4, lost evidence): 42 frozen-rival arms on replacement inputs whose run
    # folders were gone, so their read metrics could not be recomputed, ran once more
    # (rerun70). Each rerun counts in place of the published primary, as published in
    # snapshot 0d1fcb52. A 43rd, megahit H029, updates its earlier pin above. The other
    # finished arms of rerun70 are not published yet.
    # abyss H019
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H019-698f9fa5dd216b85"): {
        "replaced_evidence_sha256": "cc5ff0af963223a3acbbfc49d5c889017e5c3a697256c1e3b9a6c52a032ec5d6",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "92bf4d09c82821c44c1dffcd4b8ce89930a39001a2011622416bf0efda40a182",
        "counted_outcome": "success",
        "input_sha256": "698f9fa5dd216b8515adb49d53df5bf1c28b7dab9df3a0b1c64cb59122a11ef5",
    },
    # abyss H025
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H025-0357ca4ed85c80db"): {
        "replaced_evidence_sha256": "982d23100e2d2c6f1fe47114108e00e0c1466d06e74f6451d35c2191a639e26c",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "78bc9d3a71efdadc8fb2a6ec530eba6fefd5ba81d7f67458379201cf7a0a57d5",
        "counted_outcome": "success",
        "input_sha256": "0357ca4ed85c80dbb1403e90e437a1183609fb79c864b93fd359d9b81d36e36e",
    },
    # abyss H027
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H027-26da6fe1cd10dc0c"): {
        "replaced_evidence_sha256": "bdb26835fee138bd4eec40440c6e61a39c0e45ed98bafb0e9076870d1c359b15",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "bcd9ec5ad12c124084b1598593eb4edf49cc7622370bd4987a9f498468a866ff",
        "counted_outcome": "success",
        "input_sha256": "26da6fe1cd10dc0cdee97bbf214b37ceb812a01498a64fb558ec135cc9c43666",
    },
    # abyss H078
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H078-2a3d18d2f78df890"): {
        "replaced_evidence_sha256": "0623c2e2c1e494c6c74dfa3be7d4c9b4c918a0571f70ac8c0af942d24c45df71",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "ad8db2e2f1254b2b39b9a1f1c13e2271aa784a0a770f63e19b5e8244dda4e945",
        "counted_outcome": "success",
        "input_sha256": "2a3d18d2f78df890c6f55641292886796ca78038fc4b3ca8ff39a7f161c2e12d",
    },
    # abyss H091
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H091-54cce25c42a9932d"): {
        "replaced_evidence_sha256": "0d4d0ea61ff5fb65910bbbb067b3c1d2b46a17435caf6a7000ecb0e9776432af",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4c01ab5ef4c81fb47c8e140bdbb22c6025eb41a7a4258db23ae7409947cdeacd",
        "counted_outcome": "success",
        "input_sha256": "54cce25c42a9932d62b8c1af8a354dc9e6580e8a5ee1630b8294b8459401594b",
    },
    # haploflow H021
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H021-f10411b36c2d3365"): {
        "replaced_evidence_sha256": "75ec5e0a6bad6fb39a46b28f665c50d59cf5eb185913dc887321f303279cab99",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "06805459e73d3ee1b763dd2cbbeec0fd7c3b349e0dc03942935579aa6d0fb1fe",
        "counted_outcome": "success",
        "input_sha256": "f10411b36c2d3365c144a3c23771fb9ab901e010b46cb57c510d045aac7cf90a",
    },
    # haploflow H022
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H022-b6db267b85ed3f0d"): {
        "replaced_evidence_sha256": "2b11d1351ef7f38530393cf63b18358ce98817a459e9f1d384a4432f632a3fa1",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "d9c62f09e83a5010331f2abd3ab58b4fea7faf5394dc26d5f46ae4c9112c6086",
        "counted_outcome": "success",
        "input_sha256": "b6db267b85ed3f0dde015241ed2ace51beab86e0f286e7be5d39abd6fc1d65cd",
    },
    # haploflow H024
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H024-2653ce1bb6f5ed4d"): {
        "replaced_evidence_sha256": "f804ecca109e6cf82c94a8ac086620f1e73da370f8493863c545f94d800178a4",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "d4725fa4eb2f0bcc16b217248820c6a1630d922eb3dac00397fcb97a239d6364",
        "counted_outcome": "success",
        "input_sha256": "2653ce1bb6f5ed4d4989db978996b761bb50b44719498aa8be93ddb7a553f97b",
    },
    # haploflow H029
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H029-660e4f9913aadd3c"): {
        "replaced_evidence_sha256": "0c5942302cda0eb6cff2da923c9683556955922ecabe0310f7bba972c2dc487e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c822e61023cfd3a1bd64a3a3bcb9f098506078e2127bcdbf74fb4e98f3118d5b",
        "counted_outcome": "success",
        "input_sha256": "660e4f9913aadd3c4fe556423f0854e5804653efc9a52b3c59ec3ee81438c3d0",
    },
    # haploflow H031
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H031-3176333e5a1ba11c"): {
        "replaced_evidence_sha256": "e746afe582dd1e5bb9e888e804a9b282d1abb4a349f401006ede0fd0334080f8",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b64bdb921caac43cc0a019439a07af5bbb94170f653aae2c5c016113f3851ffd",
        "counted_outcome": "success",
        "input_sha256": "3176333e5a1ba11c050c41bc10ce7b5ae6b2e2c4d9cf3f03966b19ceff33dfeb",
    },
    # haploflow H032
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H032-6bd51d8c93952f3b"): {
        "replaced_evidence_sha256": "c8881da28ae7d67532c5f10a4675a670cd8d020de17d1f667b4e3d3be8f2c771",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1042c4a328f329b1c5eb4d5595dd31c5937946a5acd54dd16aad7fbca764c4a3",
        "counted_outcome": "success",
        "input_sha256": "6bd51d8c93952f3bedcf19968d31cb7e620a698df4cfaa18e5ef83fbf5430d81",
    },
    # haploflow H056
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H056-f7801f8b88f113b0"): {
        "replaced_evidence_sha256": "d7aa0101f5aee6e87c9b3719ed7f76917ad7e11946f2ebf70f3c95960a95cf8f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "bbb52d791bfbf2f84719ff02b4687ef24e54031c0df5a7858e408a42da14b8f3",
        "counted_outcome": "success",
        "input_sha256": "f7801f8b88f113b01bb91ec1559cefee9f7cad5b5f36e42cdc5af20bbdd963b4",
    },
    # haploflow H060
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H060-58a08d9562f5e64d"): {
        "replaced_evidence_sha256": "1035bcf09ec96ad0b7218ae82364029f1bb25bd1e2453a9d57e8f75fda953b03",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "6eea622e932985697d4c919d853492f5ca52cbb809238ab40c6d7637a516046f",
        "counted_outcome": "success",
        "input_sha256": "58a08d9562f5e64d003e74cf84a901131d94961cf9adc8ba751cd00cace28d8f",
    },
    # haploflow H164
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H164-edf43ca20978078d"): {
        "replaced_evidence_sha256": "5b212a5257ec1da1f6d910ea4ec0bfb0c0fa3a65d865428cdac30cecc9f0004d",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "bf4f404514e555f5f0ed6eb18095437410f328a40ef2d3536a3919811b8f3125",
        "counted_outcome": "success",
        "input_sha256": "edf43ca20978078dfe4e858dff5e2b41fb9b29e2f36abeedfa546c530b07df93",
    },
    # haploflow H289
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H289-c97b41a8266f230d"): {
        "replaced_evidence_sha256": "77043f096f0683793cb5be80401e3d87f1ee8940c713e862290ac7e3666272fe",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "02128b5812cb206b6e046281597e906365804e18937fc402306214d1ae76da4e",
        "counted_outcome": "success",
        "input_sha256": "c97b41a8266f230dc2a130125d1ad8d870ffcd85d20d668c274204327c230300",
    },
    # haploflow H291
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H291-eddfd60d2c5c57e9"): {
        "replaced_evidence_sha256": "2bbfdb96709d35f6b0e3599ab60f2a29988e750fb4bda10512563e5b04e168c7",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "58424b318d7ac133061ea77de3c933bba80a892cb0e01c3d798c5d11a7cc90c9",
        "counted_outcome": "success",
        "input_sha256": "eddfd60d2c5c57e92f5af17663b6a3ef7e9ee9837393349838ff2e73686e4aa8",
    },
    # haploflow H292
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H292-657bbe8a8955052f"): {
        "replaced_evidence_sha256": "9bb86b378ed7021db30216d46e4ed0f2eb60a3b96753257b31fcaec06748a451",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "666742e154c83e19982f69b5e5364b65fb155c45d31c81f516db79251f9b7729",
        "counted_outcome": "success",
        "input_sha256": "657bbe8a8955052f03b40e86f3cf126728e04365eaabf12817917fecfe58a144",
    },
    # haploflow H298
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H298-b389fd5e75895a84"): {
        "replaced_evidence_sha256": "97e20b7bf0b36a2436dfe9e16e2ee93dcfa5fcd1ee96783416e4c109407d030a",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4ecf6b61a579a90cab1acce4376eac1229dd1e7a669af5f2bed225ebfb96a5de",
        "counted_outcome": "success",
        "input_sha256": "b389fd5e75895a8470463c43a0934b541c16a8bdda86bb8ae576a946c606cb45",
    },
    # haploflow H299
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H299-8335cea644ccb240"): {
        "replaced_evidence_sha256": "879ec3bf2ff3e950b5dc787fd94c923fdfd65c9a80ee21649880cdb1975cd786",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a847d5431e44d4202ada7ece8257036471c1908a51710fc505df6be0334e64a4",
        "counted_outcome": "success",
        "input_sha256": "8335cea644ccb240d5c6a4e4ce4f8f6e48070775c07123e2da5150702b6c6802",
    },
    # haploflow H300
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H300-b11001336a72308f"): {
        "replaced_evidence_sha256": "906822952e284332fa8c674e2c2701be7212cc2c56cef9fb81a55ca65d1bc1d5",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "9402c5c8c49d89a722ee501499731fc519af0d0f4e4bc1dc3aaf272596b8701e",
        "counted_outcome": "success",
        "input_sha256": "b11001336a72308f23e07a3eceb5bfeeeefe3732dd4aa92915f028e53433e2af",
    },
    # haploflow H371
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H371-7817b67ac8f9777e"): {
        "replaced_evidence_sha256": "2e6ee41dcf82aa557397717cb4e2d538e0fc35734f00b55b52f80a775da1be71",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "91ebaf23657a1529c4eaad6fafa086f8617f6b6eb5d4f9665b770ccb88943cc1",
        "counted_outcome": "success",
        "input_sha256": "7817b67ac8f9777eac561d17d8df48db5b187119471258602622e9a4b2018320",
    },
    # haploflow H374
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H374-4d2d0ac359df0843"): {
        "replaced_evidence_sha256": "445f1282a7f214d5f4eb74c790ef3cb9837377131dcc00d1f8e8c3d9ac53b0b8",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "dc1a749fd519d5088f9174719fc4722f4e9a2f90020c4ae6ea080154693a87bf",
        "counted_outcome": "success",
        "input_sha256": "4d2d0ac359df0843e1d6ebf2a3e21b36742c9ef2fc9118ba5d9d98fb1b82f5a9",
    },
    # haploflow H377
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H377-0f9ffe578c09b5a1"): {
        "replaced_evidence_sha256": "b1b3580220c803cfab42a03f8cd0ee4bbec7a725cbf143193489781c3b900cb0",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5226d6107b4057e0a3c66db1907a94ab538fa2f8d8d7bca0c3f230b5aa7ee804",
        "counted_outcome": "success",
        "input_sha256": "0f9ffe578c09b5a1224aec1a5007c890ce2cc376caa1b450958a9ba5981a6545",
    },
    # haploflow H378
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H378-80621defac9c3543"): {
        "replaced_evidence_sha256": "cbab5bdfcb006a03acce6e87698485c2413a83297ab3136ef5592b36e7a24184",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "acdb5aa8c83d0cbeb60a282851fd8fc6d791c53d3a293ff79495737e631ab614",
        "counted_outcome": "success",
        "input_sha256": "80621defac9c354331ca6333dbbe3557343ca8606566736af02d1698cab5e084",
    },
    # haploflow H381
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H381-c6e1c232aa35adf2"): {
        "replaced_evidence_sha256": "5569622fb6cefd76e811e82997a6e7ebd649c32a0d2261ffcb33258afe302305",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "496ed6b50d80f6153ec9fdd8e5b39a1244a8409ff35caba59610139178b63a02",
        "counted_outcome": "success",
        "input_sha256": "c6e1c232aa35adf20d61bffada5257175570bcab0207b99f6b524a461d68d275",
    },
    # haploflow H383
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H383-4cc5c1e1380686e4"): {
        "replaced_evidence_sha256": "24746bc11bc96b3eb33a27a4c1cb33d220acf964ab6f895529b8ab2b009e2f30",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a25eefca18cb79a316f97b999462fb83b06d23d21be7876b176856e4ab354b34",
        "counted_outcome": "success",
        "input_sha256": "4cc5c1e1380686e45619d9ad9a7a5567a50f4f1e96897e21edaa7ce79e0c8984",
    },
    # haploflow H384
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H384-c2111f51d26d1c1b"): {
        "replaced_evidence_sha256": "aaf39850c6dd5e889b2213a9d46e476eaf9f5e6f616ceddddda10c09feacc934",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "f6064f2e36b1121c8e46a2002b9898adeced3b52d5e26f2dc05b4676f1181397",
        "counted_outcome": "success",
        "input_sha256": "c2111f51d26d1c1b68a106994e8463b7cd38326b98758dfeb83fa45ab0d866a8",
    },
    # iva H051
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H051-e1a3a3a18bd84f22"): {
        "replaced_evidence_sha256": "6bbfb0cd4e2ad569833182ae70754732d4de833506f0892103f86d990823ad6d",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "58b8bc8b39bafe5d9ebdeb9cf6692122b4eb538bb4f9f511f323ba73282a4a81",
        "counted_outcome": "success",
        "input_sha256": "e1a3a3a18bd84f22fb6ef8e9f70a91ce5d13b8dd73ebbf563b5db7c2738f911e",
    },
    # iva H078
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H078-2a3d18d2f78df890"): {
        "replaced_evidence_sha256": "5915972dd39c9a79afd0add819b778cdbef70bd3d7fe285a7ce5ef808b30241d",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "bbeedf9cda4f3f459e40c9037b550453d34b3e3059af44e51c22189bd666518b",
        "counted_outcome": "success",
        "input_sha256": "2a3d18d2f78df890c6f55641292886796ca78038fc4b3ca8ff39a7f161c2e12d",
    },
    # iva H132
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H132-e0f5ff39581ec363"): {
        "replaced_evidence_sha256": "619f429e6c4afb42a31d010452b688fc88495140806653bcfa18d91b5daad907",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "bfcb4b269da12fcfc3f757a99055c46e2bbf89031b42e5fc991c817c8d4043e8",
        "counted_outcome": "success",
        "input_sha256": "e0f5ff39581ec36343612639d7bb5302ef6436c2304a6d49415d05d72c02a2c1",
    },
    # iva H139
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H139-bd93fdef0dcc6204"): {
        "replaced_evidence_sha256": "4ce4c11d48957d2765b9f866959ed527ba488d758608f3f7fcca7c8ab7b6f8bd",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e3f2e5c1346145ea7e7b6f5b3619b4e59b6ed2984cdffc7f116adae8edfd02e0",
        "counted_outcome": "success",
        "input_sha256": "bd93fdef0dcc620419df241ff2e633df08ea34676c5e0baf89bb1746f8dd4803",
    },
    # iva H299
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H299-8335cea644ccb240"): {
        "replaced_evidence_sha256": "963b67a90fadadeb7998616542623cea1efee59fca4c5410628bafdab3049b73",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "817f32ee345f4cc9abca75b48451e923ef50ddf8b043a2ba2b5589e4f51ce1b7",
        "counted_outcome": "success",
        "input_sha256": "8335cea644ccb240d5c6a4e4ce4f8f6e48070775c07123e2da5150702b6c6802",
    },
    # iva H383
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H383-4cc5c1e1380686e4"): {
        "replaced_evidence_sha256": "e525f58553be9ee92aa9c8492984e1635c17b9a63723475743748f985a2562a4",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e3db979637efb1831fe5346f85ba62432f287e819650e61fca43657053c06b9b",
        "counted_outcome": "success",
        "input_sha256": "4cc5c1e1380686e45619d9ad9a7a5567a50f4f1e96897e21edaa7ce79e0c8984",
    },
    # iva H418
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H418-78a33cf4af6840e4"): {
        "replaced_evidence_sha256": "6777e4f72cb0a8d1ad838f7e05457f76957ec435f8d8ecffc4ab618c6a442c90",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "5304cf2cb6960af02d80d28ea5e7b6d842850f65d5b102e6c07b45dd48e075d2",
        "counted_outcome": "success",
        "input_sha256": "78a33cf4af6840e40e344222140ee25c1b8b717a425f2df2099da1dbf1f89d6e",
    },
    # iva H430
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H430-9164a70c032bcba5"): {
        "replaced_evidence_sha256": "5d21fc7edcec948ac386c6e262a93d706dafba4e03331e7926bf7471dad8b834",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b1a31305edbcf035ecd9a7121b5547bbc1797395c4242363f2ada81915fd087e",
        "counted_outcome": "success",
        "input_sha256": "9164a70c032bcba5cd699d760504fb203c2a850c681309604a2fc70498d329d6",
    },
    # megahit H021
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H021-f10411b36c2d3365"): {
        "replaced_evidence_sha256": "87d3527cc535bec6b17ebbdceaa3b9b1d54b654c50420346261a9b4135b76a85",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "fd8de62d836626527ad5d45a8a1ed797c6ddb1f2c18230c1a54f0d3611e370f5",
        "counted_outcome": "success",
        "input_sha256": "f10411b36c2d3365c144a3c23771fb9ab901e010b46cb57c510d045aac7cf90a",
    },
    # megahit H022
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H022-b6db267b85ed3f0d"): {
        "replaced_evidence_sha256": "04d344227a9ffde1a00455c6f252f974fbfac058a226cd8fd35e7caabc378e0a",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1b3cb3478728050fbc9f5e376ce96e26162178bda02572684826714b19ba9008",
        "counted_outcome": "success",
        "input_sha256": "b6db267b85ed3f0dde015241ed2ace51beab86e0f286e7be5d39abd6fc1d65cd",
    },
    # megahit H023
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H023-c47fffaa9c83af1b"): {
        "replaced_evidence_sha256": "9b4e65f74a609ae6bbf716ede2e481458f75c216042ae79a9e930f235af8e41d",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "b9601f1b8a0d68a7ffc844ae917d1727cf80cb9beb51adb7a65967d1bae1ea4a",
        "counted_outcome": "success",
        "input_sha256": "c47fffaa9c83af1be1e33e1780b09a9fef245340ef2fdf50644bcc7c447858e6",
    },
    # megahit H030
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H030-9524c3621123c696"): {
        "replaced_evidence_sha256": "4aeb32787066df111e42047700e8dea6185bea75aa1766db731d03cac52d1ace",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "921139c2743740257d2ccf1182a5cc605118a008508bde94195319e009f98120",
        "counted_outcome": "success",
        "input_sha256": "9524c3621123c69609a91602053708840c854d8cfe7cc2463fbd9522ecac81c1",
    },
    # megahit H031
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H031-3176333e5a1ba11c"): {
        "replaced_evidence_sha256": "330b78c2359fa552bb94807a1470787db474d00f460af8a795f45a77e0210982",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "02d0d61dd3d33df35ab747551d2ba42c7a73fac754b82f8eafd9291897bca9e4",
        "counted_outcome": "success",
        "input_sha256": "3176333e5a1ba11c050c41bc10ce7b5ae6b2e2c4d9cf3f03966b19ceff33dfeb",
    },
    # megahit H032
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H032-6bd51d8c93952f3b"): {
        "replaced_evidence_sha256": "bcc0714d744a4d422e8eb1177f6ec85c8b199e3e361c25a682bdf5537fe1eb4f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "271bc9079512641c46603f852a672980a491ecea75d6c529d01bf5b9f5868e6e",
        "counted_outcome": "success",
        "input_sha256": "6bd51d8c93952f3bedcf19968d31cb7e620a698df4cfaa18e5ef83fbf5430d81",
    },
    # megahit H058
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H058-9046b0c8e3652901"): {
        "replaced_evidence_sha256": "7941cc7ddeb54a92cce5acb9101590c713f4d5deb010a34424a49109ed6192ad",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e06b3bd7062394ac2980c52bc3ece71cdf44a563555c6e2d4cc4e305c7e5ffe9",
        "counted_outcome": "success",
        "input_sha256": "9046b0c8e3652901d692d321de922ecbb56e369493fd22e3111d9d7c0f9144e6",
    },
    # Intent 025 (rule 4, lost evidence): 24 more rerun70 arms, published in snapshot
    # b1a5b782. Each rerun counts in place of the published primary. Seven of them are
    # arms with two published replacement inputs; each rerun's pin names the input it ran.
    # megahit H056
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H056-f7801f8b88f113b0"): {
        "replaced_evidence_sha256": "e7e4fa42ad440f62f6722f0415c3406e2d40acec2bbaa25f16e1cc018e93964f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "93b81c77866bacc8dcbdd185d03e698c1f28fbebecee8e2230a928d20c8fd997",
        "counted_outcome": "success",
        "input_sha256": "f7801f8b88f113b01bb91ec1559cefee9f7cad5b5f36e42cdc5af20bbdd963b4",
    },
    # megahit H060
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H060-58a08d9562f5e64d"): {
        "replaced_evidence_sha256": "736492debeb861776ab75961122b8888a8c80f04892e9c932e2ac0d74ffb9d17",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "f3180d875d68fc98dff11a648eee71ea4cbf1a161f6b5d27cb07bcc7a94ba2b9",
        "counted_outcome": "success",
        "input_sha256": "58a08d9562f5e64d003e74cf84a901131d94961cf9adc8ba751cd00cace28d8f",
    },
    # megahit H192
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H192-3a18a747201e5dce"): {
        "replaced_evidence_sha256": "11c36dc74900c4b7938d07e61c69b1aa791873e6251cbf63bcf911d99f223741",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "70b0338940a0ada52da45be87c01c59c07d3fc066d22ff7112ad1c5909f8c1b3",
        "counted_outcome": "success",
        "input_sha256": "3a18a747201e5dce028534d51c174fa2b0e04dc482fcaa88955a306487708c89",
    },
    # megahit H289
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H289-c97b41a8266f230d"): {
        "replaced_evidence_sha256": "5bbd95f4233f978e1e85a711c16da691c3384c40eeb88d09444ef572b2e9f774",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "56f06741ef25ee9ae474d47ab59230ee97ed3c7a2adfeaa05c225953400f5daf",
        "counted_outcome": "success",
        "input_sha256": "c97b41a8266f230dc2a130125d1ad8d870ffcd85d20d668c274204327c230300",
    },
    # megahit H291
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H291-eddfd60d2c5c57e9"): {
        "replaced_evidence_sha256": "f6a9ef345fc8addcb589727dc44ddf2668a93b5b7a8c418b47aae00f6d9750c9",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "37d63ad356ecca0bd2339c2b6d8d4e564be05e5d07c9a9ee033711740bec06f4",
        "counted_outcome": "success",
        "input_sha256": "eddfd60d2c5c57e92f5af17663b6a3ef7e9ee9837393349838ff2e73686e4aa8",
    },
    # megahit H378
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H378-80621defac9c3543"): {
        "replaced_evidence_sha256": "4534150bb391ed5888c8481bccd5bca82ff7d280dd25d860ff5f556e2bac0930",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "282eaeee4d441f782d6e8af0c88ccb75fd8c18e2955ad8d1aaf227ca7423eb3d",
        "counted_outcome": "success",
        "input_sha256": "80621defac9c354331ca6333dbbe3557343ca8606566736af02d1698cab5e084",
    },
    # megahit H381
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H381-c6e1c232aa35adf2"): {
        "replaced_evidence_sha256": "0d00b47da3a4cead8873e96c4b01344933110e771e4ef204e4200f5fef01a6fa",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "c2574cc9235f59c2d596407cb1feae384414c6224b4c4f1a3d03b4f5df4dd89a",
        "counted_outcome": "success",
        "input_sha256": "c6e1c232aa35adf20d61bffada5257175570bcab0207b99f6b524a461d68d275",
    },
    # spades H051
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H051-e1a3a3a18bd84f22"): {
        "replaced_evidence_sha256": "8b36d33d82510f4350ca84fd08bfb5935ce2e59d88b35f830c7b558e3faab992",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "99672f0ae94123a9b63f87253d5e654a9de46b491699905cf7138f7e14f01807",
        "counted_outcome": "success",
        "input_sha256": "e1a3a3a18bd84f22fb6ef8e9f70a91ce5d13b8dd73ebbf563b5db7c2738f911e",
    },
    # spades H060
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H060-58a08d9562f5e64d"): {
        "replaced_evidence_sha256": "c43fd93c42bd29867738cb33878d0b30176e2b2e8fdaab3f5f5701af4cbe02d9",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4062e3316ea721a2b1380ea95e840f8aad6f7f9cc3e7f0bc47bcd129718d1706",
        "counted_outcome": "success",
        "input_sha256": "58a08d9562f5e64d003e74cf84a901131d94961cf9adc8ba751cd00cace28d8f",
    },
    # spades H162
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H162-f8ed46c84be2b1c2"): {
        "replaced_evidence_sha256": "d99e8234b68f5be957d525cc40f9fabd12cb919576ba26a419c3893ae3b6e8f7",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "ae4778995c47feeb8cbaf65efd71e1c47663f7621f0be6a53ee1082495e2cdb8",
        "counted_outcome": "success",
        "input_sha256": "f8ed46c84be2b1c231f0aca7048f1412ecce9f1d58c131161bff60e3b5dad52c",
    },
    # spades H178
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H178-38901bebef53efff"): {
        "replaced_evidence_sha256": "f3a3e519e8258d4a79b1347c4ca707a49677f6543139404206bf52c526a796f9",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "ee065916f72b6bd1faf29bdadc4b94fd80592af68be0ae1b3b1d2ba6994eb0cd",
        "counted_outcome": "success",
        "input_sha256": "38901bebef53efff65918178a0010ae888534d8e169443c03a0f92cac964cb94",
    },
    # spades H321
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H321-56a2980cea8c3a75"): {
        "replaced_evidence_sha256": "d463c4f7ed456ad6c5a0e13e3fdcfe3d1792b42da042601c025c4ba014f6b78e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "168ffe36447a0afd2d355cec62c31c7a89e16898dbd83ba295ebea9d4c41c656",
        "counted_outcome": "success",
        "input_sha256": "56a2980cea8c3a756b9c7bd124c608f476a89fabfdd568010ffb5dfcc4be9a9d",
    },
    # velvet H024
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H024-2653ce1bb6f5ed4d"): {
        "replaced_evidence_sha256": "9ace11ed7ac5223470118303cfa737d150168c9a39684242c69723d598552bd9",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "9c1d17258bbd4f3f97f8faef1a8da7d5262e03292929a307b08fbdc3f52c33a5",
        "counted_outcome": "success",
        "input_sha256": "2653ce1bb6f5ed4d4989db978996b761bb50b44719498aa8be93ddb7a553f97b",
    },
    # velvet H051: its rerun stopped at the wall-time limit with 113 s of processor time and
    # 817 s held up by the disk under a 2,398 s limit. Under intent 025's starved-run rule
    # (2026-12-29T17:21Z "Adopt the rule") that is a harness fault, which counts for nothing
    # (rule 3); the arm's lost success was reissued under rule 4. Until that reissue was
    # published, this pin named the published primary on both sides so it kept counting
    # (the starved rerun's own readback publishes it as a case).
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H051-e1a3a3a18bd84f22"): {
        "replaced_evidence_sha256": "c5e95375cee148928c11900dbbdadc877a28ba8b00e7448d34f5507f74018de4",
        "replaced_outcome": "success",
        # Intent 025 rule 4: the published success's folder was lost; its rerun70 run on
        # Dec 29 (no longer starved) counts instead, as published in snapshot d88a8720.
        "counted_evidence_sha256": "7d3316efaae3270c4567d6aa0e54a83ef5148a8126a84a8aab3b65ceb573fa37",
        "counted_outcome": "success",
        "input_sha256": "e1a3a3a18bd84f22fb6ef8e9f70a91ce5d13b8dd73ebbf563b5db7c2738f911e",
    },
    # velvet H078
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H078-2a3d18d2f78df890"): {
        "replaced_evidence_sha256": "ee2599fafe250a10c650a4ad92f715a1571118518546ae7b9ad114ca25c9ae70",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "16ba27d8e31f8c8939a123fd0c5170564d9e1922dc0e1c168bdcd34f2f18c364",
        "counted_outcome": "success",
        "input_sha256": "2a3d18d2f78df890c6f55641292886796ca78038fc4b3ca8ff39a7f161c2e12d",
    },
    # velvet H168
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H168-c58caaa769398f4a"): {
        "replaced_evidence_sha256": "54dc14e6812e5739bb884bf2adc94386bb8fa3b8ca9f5b614ac867458ae07043",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "1407435dd430520177c9d1c6f02e4d65e78ae4346587479dcd40d47a8c939876",
        "counted_outcome": "success",
        "input_sha256": "c58caaa769398f4a449a8220241c2cc3eea71ed623dc1befd5a3096c091d1af0",
    },
    # velvet H378
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H378-80621defac9c3543"): {
        "replaced_evidence_sha256": "1512f23844525d2ce57f525c6417cca7d0a62c45112e344bd3f1caec598c651b",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "30129f40602fe01086c1d8ea8793c7a06a52b3216bde751a467931fac9be86aa",
        "counted_outcome": "success",
        "input_sha256": "80621defac9c354331ca6333dbbe3557343ca8606566736af02d1698cab5e084",
    },
    # haploflow H165
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H165-37aa0fa3d394b739"): {
        "replaced_evidence_sha256": "5cfbed342f56350c3489997a7f60e54e6d80baf5bb5abd8424073bd034197a68",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "e4bf67db9b7ad2005f408e2d119d0e8c9e02759a7e2a12b1226cf4a0f436bee0",
        "counted_outcome": "success",
        "input_sha256": "37aa0fa3d394b739432f67358a745796261e34d85eaa831188b6c093ca80bd7b",
    },
    # haploflow H168
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H168-c58caaa769398f4a"): {
        "replaced_evidence_sha256": "97f05546acf13e2c16a189b6862569284877af3371fa4b5e1c64cfdd9c1bfe6e",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "aecddc12502592002dc55b37bcadefc19d3a360624d4f8a362987323919c11a5",
        "counted_outcome": "success",
        "input_sha256": "c58caaa769398f4a449a8220241c2cc3eea71ed623dc1befd5a3096c091d1af0",
    },
    # haploflow H175
    ("a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250", "synthetic", "H175-c3ea0c86d53d5155"): {
        "replaced_evidence_sha256": "e9670639a8cc594bc9e7aa90e9f11bf60edfb2c1c9aee162550096aa64bd8ccf",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "58b69f3a4a0665fff56bf6de306543949eb7d4d11dc13965a2c6d12b92ef5b34",
        "counted_outcome": "success",
        "input_sha256": "c3ea0c86d53d5155e5b549ae3804c3125097c9562ce4670c3f06b7ebbf76af06",
    },
    # iva H168
    ("16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9", "synthetic", "H168-c58caaa769398f4a"): {
        "replaced_evidence_sha256": "0c639d796ff717a03c73fb93f7fd2affb9005e48e16942d41bcacd00a11dd3c0",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "a600729371cf3b8ef08dff37346c29fef52a6b559194780878e14cc1f23bc8ec",
        "counted_outcome": "success",
        "input_sha256": "c58caaa769398f4a449a8220241c2cc3eea71ed623dc1befd5a3096c091d1af0",
    },
    # megahit H168
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H168-c58caaa769398f4a"): {
        "replaced_evidence_sha256": "cea3addec1772f5e4b3d51de2967de125d8379840531638aa4fc089ae8db976a",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "7634a8b015307afc1b31d3543ea78a44f67010b1673081668fddae2237bc96c1",
        "counted_outcome": "success",
        "input_sha256": "c58caaa769398f4a449a8220241c2cc3eea71ed623dc1befd5a3096c091d1af0",
    },
    # spades H165
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H165-37aa0fa3d394b739"): {
        "replaced_evidence_sha256": "3da14ea7a21c042402f04936b346ae49883dfb39a2a44c16c74b839a46c28318",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "4d7f7c20275bd3fa5cd95885e1aacae4014e87d3577591dc0a1b87839a035739",
        "counted_outcome": "success",
        "input_sha256": "37aa0fa3d394b739432f67358a745796261e34d85eaa831188b6c093ca80bd7b",
    },
    # velvet H165
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H165-37aa0fa3d394b739"): {
        "replaced_evidence_sha256": "fd5f24f89b4b52fdfb9b7881bc8b91eecc55b5de7bb5609fcccd67e87f2564c0",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "896d901c3a5d41186f307b99302c509e69af8d31e93e67c7c2e7993acffdcfae",
        "counted_outcome": "success",
        "input_sha256": "37aa0fa3d394b739432f67358a745796261e34d85eaa831188b6c093ca80bd7b",
    },
    # Intent 025 (rule 4, then rule 3): two more rerun70 arms whose evidence was lost, each
    # reissued after its first rerun ended in a harness fault (spades H191, megahit H177), as
    # published in snapshot cbc1299d. Each rerun counts in place of the published primary.
    # spades H191
    ("a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64", "synthetic", "H191-e6a2d1b9ce163209"): {
        "replaced_evidence_sha256": "dc6553e5d1b46ca53cc011998ca4253d1b738b2808029673aaf441e0ee28e905",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "f6a657a4925ed91b3aa087519b2b48b5ca5565c12f35a3f82f3cd3264c56c9aa",
        "counted_outcome": "success",
        "input_sha256": "e6a2d1b9ce163209d48cc8e9f9b8bc9c72b6823153898eb6631e3cce815579d3",
    },
    # megahit H177
    ("905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46", "synthetic", "H177-edd8ff7c8a54fc03"): {
        "replaced_evidence_sha256": "4b534bcd777c57e3aa3c6a0623e930c36af896d67d1ca73cbc45f948a98f459f",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "476bf8dd074bc0e9e71b3dce25e1da0e39be9a30c51cf10d2189c715a044b22f",
        "counted_outcome": "success",
        "input_sha256": "edd8ff7c8a54fc036c9c949b4f7093fcd1f39d61db48068a0bd4d7bb1a67762c",
    },
    # Intent 025 rule 4 (lost evidence): rerun70 arms whose counted failure's folder was lost,
    # rerun on Dec 29 and published in snapshot d88a8720. Each ended at the 4 GB cap again,
    # an assembler failure, and counts in place of the published primary.
    # abyss H168
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H168-c58caaa769398f4a"): {
        "replaced_evidence_sha256": "9f86aa0f4e42fc03c0addd9a62da58fb6524d269b7e384dbc37c49107d83ac6f",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "8acbb6b78ab8f6585cc14c9d3e66fd1c55fce6dd3678b02579585de6b5163cd7",
        "counted_outcome": "failure",
        "input_sha256": "c58caaa769398f4a449a8220241c2cc3eea71ed623dc1befd5a3096c091d1af0",
    },
    # abyss H192
    ("4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206", "synthetic", "H192-3a18a747201e5dce"): {
        "replaced_evidence_sha256": "2f72aa03844ff15de4eed05b58835d82d6bb7e98f224c7ac8ebad2d81c652386",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "0d4b8ce57f8697aa4c09c71bdbb510910d0080ea969fc0317e1bbc48356843f0",
        "counted_outcome": "failure",
        "input_sha256": "3a18a747201e5dce028534d51c174fa2b0e04dc482fcaa88955a306487708c89",
    },
}


# Intent 025 rule 5 (founder decision 2026-12-29T18:19:12Z, "Only that assembler"):
# an arm whose five grants left it with no counted outcome is left out on that
# sample, the same for Ivanka and every rival. Its counted evidence below (lost,
# so no required metric can be computed from it) is dropped from the version's
# counted cases; the other assemblers are still compared there, and P5 records the
# arm as infrastructure_unavailable, citing every grant.
# (version identity, cohort, canonical alias) -> pins
UNAVAILABLE_ARMS = {
    # velvet H173: two successes whose roots were purged (the counted one is rerun12's),
    # then three grants stopped at start by the run guard's watchdog (harness faults).
    ("89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c", "synthetic", "H173-a4214bb8961f4ea3"): {
        "dropped_evidence_sha256": "14c36e3a96c4e653616653270ceeffd03e893b6b49357d204fe3cc7242109b1c",
        "input_sha256": "a4214bb8961f4ea33f5ee741bcc9ada1760fb79eaab979ca18b0f782064cbeaa",
        "grants": (
            "03c988d4060c8c5b5814166836ae40593f377735f5f0268c0dbff678d4312f2f",
            "5627a58702fff354b0a8f446390aa70e501692b693ef00156eecf72c879972fa",
            "5a46cfd134d2a79170fbddf3ad873392d28f659060bfd61869991609df920232",
            "87f773aa762a9b1f954fb93bb2126529950dda05513c09747e5fe53310d276c2",
            "a23e1d7c72096764f7f888cff6f0ecffabd77b3a58ff26f7b3780e8443bfad01",
        ),
    },
}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _published_evidence(version):
    """Every evidence digest the version publishes, as a case or later attempt."""
    return {row.get("evidence_sha256")
            for group in ("cases", "other_attempts")
            for row in version.get(group, [])}


def _is_pinned(row, evidence, outcome, variant):
    return (row.get("evidence_sha256") == evidence
            and row.get("outcome") == outcome
            and row.get("input_sha256") == variant
            and row.get("input_variant") == variant)


def counted_cases(version, decisions=None, unavailable=None):
    """The version's primary cases with every pinned rerun swapped in.

    A pin can name a rerun published after this version was signed. When the
    version has neither side of the pin, or still has the published primary
    without the rerun, the pin does not apply and the primary is kept, so a
    same-snapshot refresh does not fail on pins added later. Evidence that is
    present but inconsistent still fails closed.
    """
    decisions = COUNTED_PURGED_RERUNS if decisions is None else decisions
    cases = list(version.get("cases", []))
    identity = version.get("identity")
    published = _published_evidence(version)
    for (key_identity, cohort, alias), pins in decisions.items():
        if key_identity != identity:
            continue
        variant = pins["input_sha256"]
        counted = pins["counted_evidence_sha256"]
        replaced = pins["replaced_evidence_sha256"]
        where = [i for i, c in enumerate(cases)
                 if c.get("cohort") == cohort and c.get("canonical_alias") == alias]
        if not where:
            _require(counted not in published and replaced not in published,
                     f"counted rerun {alias}: published case missing")
            continue  # this signed version predates the pin
        _require(len(where) == 1, f"counted rerun {alias}: published case missing")
        current = cases[where[0]]
        if counted == replaced:
            # The later published attempts were harness faults (intent 025
            # rule 3): the published primary keeps counting, unswapped.
            _require(_is_pinned(current, counted, pins["counted_outcome"], variant)
                     and pins.get("replaced_outcome", "success") == pins["counted_outcome"],
                     f"counted rerun {alias}: published case changed")
            continue
        if not _is_pinned(current, replaced, pins.get("replaced_outcome", "success"),
                          variant):
            # A version that already carries the counted outcome as its primary
            # has this pin applied; any other value is drift.
            _require(_is_pinned(current, counted, pins["counted_outcome"], variant),
                     f"counted rerun {alias}: published case changed")
            continue
        later = [a for a in version.get("other_attempts", [])
                 if a.get("evidence_sha256") == counted]
        if not later:
            _require(counted not in {c.get("evidence_sha256") for c in cases},
                     f"counted rerun {alias}: rerun missing")
            continue  # the version was signed before the rerun was published
        _require(len(later) == 1, f"counted rerun {alias}: rerun missing")
        later = later[0]
        _require(later.get("cohort") == cohort and later.get("canonical_alias") == alias
                 and later.get("outcome") in ("success", "failure")
                 and later.get("outcome") == pins["counted_outcome"]
                 and later.get("input_sha256") == variant
                 and later.get("input_variant") == variant,
                 f"counted rerun {alias}: rerun is not the pinned attempt")
        cases[where[0]] = later
    return _without_unavailable(version, cases, unavailable)


def _without_unavailable(version, cases, unavailable=None):
    """Drop each pinned arm that has no counted outcome (intent 025 rule 5).

    A version that does not publish the dropped evidence predates the pin and
    keeps its cases; one whose counted case for the alias is other evidence
    has drifted and fails closed.
    """
    unavailable = UNAVAILABLE_ARMS if unavailable is None else unavailable
    identity = version.get("identity")
    for (key_identity, cohort, alias), pins in unavailable.items():
        if key_identity != identity:
            continue
        where = [i for i, c in enumerate(cases)
                 if c.get("cohort") == cohort and c.get("canonical_alias") == alias]
        if pins["dropped_evidence_sha256"] not in _published_evidence(version):
            _require(not where, f"unavailable arm {alias}: published case changed")
            continue
        _require(len(where) == 1, f"unavailable arm {alias}: counted case missing")
        current = cases[where[0]]
        _require(current.get("evidence_sha256") == pins["dropped_evidence_sha256"]
                 and current.get("input_sha256") == pins["input_sha256"]
                 and current.get("input_variant") == pins["input_sha256"],
                 f"unavailable arm {alias}: counted case changed")
        del cases[where[0]]
    return cases
