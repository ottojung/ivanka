"""Exact frozen image contracts for recovering assembler-only CSV prefixes.

MiCall run_denovo concatenates native FASTA before merged-read FASTA;
fasta_to_csv iterates those records in order, only changing orientation.
The collator adds a sample column without changing row order.
The denovo log count is emitted from the original native FASTA. All listed
image adapters were checked at their exact source commits (see the audit
document). Unknown images never authorize a truncated CSV.
"""
CONTRACT_SHA256 = "774518047ac2402feefc97755842d24b225c50910909d0286ed1fd19bce1e8c7"
IMAGE_SOURCE = {
    "4041a048297a9101fc15652c9523a21be09f4a0bd10b674ed9dbfd53b7f5b206": "b0690315dfc43e2321a7a0c830e9b6646624bb13",  # abyss
    "a8c1a501c92d40df93b8ecd0e1800c8586624b0d4f7412c02d9cc3fd32f9c250": "cea9e4a7db05181ffce75f537d39bc34be1c4f67",  # haploflow
    "16afbb25642dae3ce9e09eeaf22ddc3c41ecf02f71fadef910494ef564d39fd9": "ec5568c10fb37064e7d404e4d11d531944db1114",  # iva
    "da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad": "8511b5da2e85f76a2d13d2a4c311c78d915f2fa4",  # ivanka
    "905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46": "1d60e1ee08010a9dab23917dd108618a09dfb921",  # megahit
    "a0e7e98d143499fad423c2430aec061871015ee644b7d93d9cd0e29dc84c6c64": "43ba321f42cb1bfa80a1ba73da16ff94cfede6ce",  # spades
    "89ab32ea07c367d8823237c4e5d0b4801e55ba80cd24fa608f97c087514e051c": "a12258a112f0c25ff5d153586a9912e04e262499",  # velvet
    "ed0770eec1d6e7ca9318a447e4f7fbe1cd12b98ea38b50ec766893b8d388392e": "2fb3cd5af8769f834635b21187738cf90565c349",  # skesa
    "25787095fa9584f61542d0ce774adac37d97b2cf7202f0d06bb0e50dc0f536ee": "ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9",  # idba-ud
    "36ae5c23a20e86cf1f93ef9e85fe9fee8b89b38c405f133e800aecc86a094a94": "ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9",  # idba-ud
    "d218919d19ac1e053e15905a222a1f05ae085d6f7e0e0e620817bd06913df08e": "ff75f0f2dca4b8b26dd8520638e4981d02484fbe",  # minia
    "ef26acf7212682124adde73329a4395aedf7e7a4d4a06e94a48307a59a353aad": "9e02a9205fc338e1be4f0cd4a8dd4a13b406ae88",  # ray
    "7eded2788631859bb0fbe6b6f84f3d28e12d0546e0b11dd5a019b72e1ec4c411": "5ad7874fe193043fa378063efc123018bff546da",  # unicycler
    "c736c0c3607002a0198db0bdd9eb36fe2ec7af0b450b4debd2380d3affc8b65e": "3fd7f695c378875fd7b3b80ca263601a66476c2f",  # tadpole
    "bac9c5c1b45ea8e9f0d9501357bd9bf1ebe2412fefa73598ce96e5ce0fd6d8e6": "39cfa22fad92157680382d1ea124b70b2e8515b3",  # soapdenovo2
    "3cfc23c8b1bd7311d8bdc7c4c615092a7bdcc075e55541290bbee418fda6006e": "7947c2a201cf942ca11e76faf0f3a23a900c0d5c",  # fermi-lite
    "458ff3d095ecf7db1b3622b56dafb9eec0947f2c3e567fcc3da3ea69f7dba924": "8e7c55a3ebcaa4584cb09b1ac743bb5320bd1257",  # penguin
    "8182d770ecb889b5286833e2262fa1e68183975429a65a11f1265c05f68e2ffe": "0919ffa97f609b6f0b650ce834f0fc79822f18e5",  # savage-denovo
    "ad3ab70cea65ef738f143242cf456bf9ed7541c327c121b4f7daecef126b1c59": "0919ffa97f609b6f0b650ce834f0fc79822f18e5",  # savage-denovo
    "89f0f62c892b72038b5571dca6d9c0f5be3a93e61de2012d4f040b4a55cfd5ce": "0919ffa97f609b6f0b650ce834f0fc79822f18e5",  # savage-denovo
}


def contract(image):
    source = IMAGE_SOURCE.get(image)
    return ({"image_sha256": image, "adapter_source_commit": source,
             "pipeline_contract_sha256": CONTRACT_SHA256} if source else None)
