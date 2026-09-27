# CropCare: Data Scope Table

Version 1.0 · 26 Sep 2026 · Companion to the TDD (01) and Data Model (03)

This table records, for every class and organ in the original proposal, whether it is kept or discarded, which public data backs it, and why. It was produced from two rounds of dataset verification across Kaggle, Mendeley Data, Zenodo, Figshare, Roboflow Universe, Hugging Face, GitHub, OSF, IEEE DataPort, GBIF and the source papers.

**Rules applied**

1. Public data only. The team cannot collect field images.
2. A class is kept only if a real, downloadable, labelled source exists with credible labels.
3. A kept class must end up with at least 100 dedup groups (distinct leaves or tubers after near-duplicate grouping, TDD section 5.4). A class that falls below this at data freeze is dropped automatically.
4. Web-scraped, undocumented Roboflow uploads are not used as the sole source of any class.
5. Classes not relevant to Indian agriculture are discarded.

**Result:** 28 classes planned in 4 crop-organ heads. At the data freeze (27 Sep 2026, `data/reports/data_freeze.md`) 2 were dropped, leaving 26: tomato leaf 11, potato leaf 6, maize leaf 6, potato tuber 3. Tuber mode is disabled by the tuber head gate.

**Evidence levels used below**

| Level | Meaning |
|---|---|
| Strong | 2 or more training sources, at least one captured in the field |
| Moderate | Lab-only training data, but an independent field test set exists (PlantDoc) |
| Limited | No independent field test set; accuracy is measured in-distribution only |

## Kept classes (28 planned; 26 after freeze)

| Crop | Organ | Kept or discarded | Data source | Reason for keeping or discarding |
|---|---|---|---|---|
| Tomato | Leaf | Kept: Bacterial spot | PlantVillage 2,127. Field test: PlantDoc 110 | Large expert-labelled set; independent field test exists. Moderate evidence |
| Tomato | Leaf | Kept: Early blight | PlantVillage 1,000. Field test: PlantDoc 88. Field dev: Tomato-Village 496 | Field images from Indian farms (Rajasthan) available for model choices. Moderate evidence |
| Tomato | Leaf | Kept: Late blight | PlantVillage 1,909, TOM2024 74. Field test: PlantDoc 111. Field dev: Tomato-Village 904 | Two sources, one field; Indian field images for model choices. Strong evidence |
| Tomato | Leaf | Kept: Leaf mold | PlantVillage 952. Field test: PlantDoc 91 | Adequate lab data with a field test. Moderate evidence |
| Tomato | Leaf | Kept: Septoria leaf spot | PlantVillage 1,771, CCMT 2,343, TCP 1,617. Field test: PlantDoc 151 | Three sources, two from the field (Ghana, India). Best-backed tomato class. Strong evidence |
| Tomato | Leaf | Kept: Target spot | PlantVillage 1,404 | Enough lab images; no field test exists anywhere. Limited evidence |
| Tomato | Leaf | Kept: Yellow leaf curl virus | PlantVillage 5,357 (capped at 3,000). Field test: PlantDoc 76 | Very large set with a field test. CCMT "leaf curl" is excluded because its label is not specific to TYLCV. Moderate evidence |
| Tomato | Leaf | Kept: Mosaic virus | PlantVillage 373. Field test: PlantDoc 54 | Small but above the 100-image floor, with a field test. Moderate evidence |
| Tomato | Leaf | Kept: Two-spotted spider mite | PlantVillage 1,676, TOM2024 Mite 390 | Two sources, one field. Strong evidence |
| Tomato | Leaf | Kept: Verticillium wilt | CCMT 773, TCP 673 | Two independent field sources (Ghana, India). Strong evidence |
| Tomato | Leaf | Kept: Healthy | PlantVillage 1,591, CCMT 500, TOM2024 782, TCP 1,378. Field test: PlantDoc 63. Field dev: Tomato-Village 216 | Four sources, three field. Strong evidence |
| Potato | Leaf | Kept: Early blight | PlantVillage 1,000, Irish Potato Tanzania (2,000 sampled; each zip holds about 500 images, so the 17,772 figure could not be confirmed). Spot check: Tanzania early-blight images often show tan papery necrosis without target rings; labels kept as published. Field test: PlantDoc 117 | Large smartphone field set. Strong evidence |
| Potato | Leaf | Kept: Late blight | PlantVillage 1,000, Tanzania about 20,499 (sampled to quota), Shabrina Phytophthora 347. Field test: PlantDoc 105 | Three sources, two field. Strong evidence |
| Potato | Leaf | Kept: Healthy | PlantVillage 152, Tanzania 20,438 (2,000 sampled), Shabrina 201 | Three sources, two field. Strong evidence |
| Potato | Leaf | Kept: Bacterial infection | Shabrina "Bacteria" 569 | Only public source; field images (Indonesia). Limited evidence |
| Potato | Leaf | Kept: Viral infection | Shabrina "Virus" 532 | Only public source; field images. Limited evidence |
| Potato | Leaf | Kept: Insect pest damage | Shabrina "Pest" 611 | Only public source; field images. Limited evidence |
| Maize | Leaf | Kept: Gray leaf spot | PlantVillage 513. Field test: PlantDoc 68 | Lab data with a field test. Moderate evidence |
| Maize | Leaf | Kept: Common rust | PlantVillage 1,192, TOM2024 Rust 99. Field test: PlantDoc 116 | Two sources, one field. Strong evidence |
| Maize | Leaf | Kept: Northern leaf blight | PlantVillage 985, Cornell NLB handheld subset (lesion-positive images). Field test: PlantDoc 192 | Two sources, one large field set. TOM2024 "Helminthosporiosis" is excluded because it may include southern leaf blight. Strong evidence |
| Maize | Leaf | Kept: Fall armyworm damage | CCMT raw, TOM2024 FAW 1,216 | Two field sources; major pest in India since 2018. Strong evidence |
| Maize | Leaf | Kept: Grasshopper damage | CCMT raw | Only public source; field images. Limited evidence |
| Maize | Leaf | **Dropped at freeze:** Leaf beetle damage | CCMT raw | Label spot check found 6 of 20 images are ladybirds (predators), not leaf beetles. CCMT is the only source, so the class is dropped |
| Maize | Leaf | Kept: Healthy | PlantVillage 1,162, CCMT raw, TOM2024 585, Cornell NLB handheld lesion-negative | Four sources, three field. Strong evidence |
| Potato | Tuber | Kept: Dry rot | PotatoCare 1,355 (before dedup), Mendeley pmbc875pr7, Faria et al. 60 | Largest tuber class. Many PotatoCare images are likely augmented copies; dedup decides the true count. Limited evidence |
| Potato | Tuber | **Dropped at freeze:** Soft rot | PotatoCare 560 (before dedup), pmbc875pr7 | PotatoCare is byte-identical to the pmbc875pr7 augmented folders: 80 original tubers plus rotated/zoomed copies. 74 dedup groups (< 100) |
| Potato | Tuber | Kept: Blackspot bruising | PotatoCare 770 (before dedup), pmbc875pr7 | A mechanical or physiological disorder, not a pathogen. Advice is handling-only. Limited evidence |
| Potato | Tuber | Kept: Healthy | PotatoCare 815 (before dedup), pmbc875pr7, Faria et al. 80 | Needed as the tuber baseline. Limited evidence |

**Tuber head gate (result: failed at freeze, tuber mode disabled; soft rot 74 groups):** the whole tuber mode ships only if all 4 tuber classes keep at least 100 dedup groups and the head reaches macro F1 of at least 0.80 on its held-out split. Otherwise tuber mode is disabled by config and the app offers leaf only (TDD section 6.9).

**Counted during data preparation:** the three CCMT maize classes have no reliable published raw per-class count; the published numbers include augmentation. The manifest script counts them in phase 1. They are subject to the same 100-group floor.

## Discarded organs

| Crop | Organ | Kept or discarded | Data source | Reason for keeping or discarding |
|---|---|---|---|---|
| Tomato | Stem | Discarded (stem canker, healthy stem) | None. Nearest is bacterial wilt in the China greenhouse set (Mendeley c2x8rynybg, CC BY-NC), which is a different disease | No public labelled images of tomato stems with canker exist. Roboflow "canker" sets are mango or unspecified crops |
| Maize | Stalk | Discarded (stalk rot, healthy stalk) | Two papers hold data (Peru 2026: 780 images; cascading FSR model 2023: 1,364), both "available on request" only | Not publicly downloadable |
| Maize | Cob | Discarded (Fusarium ear rot, common smut, healthy cob) | Ear rot: Roboflow 115 + 25 images, undocumented. Smut: Roboflow "Corn-smut" 183, undocumented and mixed leaf/ear. Healthy cobs: detection sets with no disease labels | Too thin and uncredible for a 3-class head. Gibberella and Aspergillus ear rot have no data at all |
| Tomato | Fruit | Discarded (anthracnose, blossom end rot, healthy fruit) | Healthy: TOM2024 552, TCP 325. Blossom end rot: TOM2024 118. Anthracnose: Roboflow only, unverified counts and provenance | Two of three classes are thin or unverifiable. Team decision to leave out the fruit organ |

## Discarded classes within kept organs

| Crop | Organ | Kept or discarded | Data source | Reason for keeping or discarding |
|---|---|---|---|---|
| Tomato | Leaf | Discarded: Black mold | Taiwan tomato (Mendeley ngdgg79rzb, CC BY 4.0): 67 originals | Below the 100-image floor; single source. The 536 "augmented" images are copies of the 67 |
| Tomato | Leaf | Discarded: Gray leaf spot | Taiwan tomato: 84 originals. A Plant Methods 2024 set (400) is only partly released | Below the floor; single source |
| Tomato | Leaf | Discarded: Powdery mildew | Taiwan tomato: 157 originals. AI Challenger 2018: about 1,469, hosted on Baidu AI Studio (account required, known label noise) | One usable source, and the larger one is not reliably downloadable. Kaggle copies are derived from the Taiwan set |
| Potato | Leaf | Discarded: Nematode damage | Shabrina "Nematode": 68 | Below the floor. Roboflow copies are augmentations of the same 68 |
| Potato | Leaf | Discarded: Shabrina "Fungi" group | Shabrina: 748 | A mixed fungal group that cannot be mapped to one named disease |
| Maize | Leaf | Discarded: Maize streak virus | CCMT (Ghana) only | Not reported in India (endemic to sub-Saharan Africa). African-only training data risks false positives on Indian maize |
| Maize | Leaf | Discarded: CCMT "leaf blight" and "leaf spot" | CCMT | Ambiguous labels that cannot be mapped to NLB or gray leaf spot without expert relabelling |
| Tomato | Leaf | Discarded: CCMT "leaf blight" | CCMT: 1,301 | Ambiguous label (early vs late blight not specified) |
| Potato | Tuber | Discarded: Common scab | PotatoCare 60 (identical to Faria et al. 60), Wasi34 GitHub 101 (no licence, likely overlapping), Roboflow boxes | Fewer than 100 unique, credibly licensed images. Larger sets (ScabyNet, Türkiye 2026) are request-only |
| Potato | Tuber | Discarded: Black scurf | Faria et al. 49, Wasi34 93 (overlapping) | Below the floor |
| Potato | Tuber | Discarded: Silver scurf | Oppenheim et al. 2019 only, not public | No public data |
| Potato | Tuber | Discarded: Black dot | Oppenheim et al. 2019 only, not public | No public data |
| Potato | Tuber | Discarded: Pink rot | Faria et al. / PotatoCare 57 | Below the floor |
| Potato | Tuber | Discarded: Brown rot | PotatoCare 105, probably augmented | Below the floor after dedup |
| Potato | Tuber | Discarded: Blackleg | Faria et al. 60 / PotatoCare 47 | Below the floor; blackleg is primarily a stem disease |
| Potato | Tuber | Discarded: PotatoCare "Miscellaneous" | PotatoCare 73 | Not a condition |

## Datasets used, with licence

| Dataset | Use | Licence | Location |
|---|---|---|---|
| PlantVillage | Train (color + segmented folders) | No licence file in repo; CC0 per third-party listing. Academic use with citation | github.com/spMohanty/PlantVillage-Dataset |
| CCMT (raw folder only) | Train | Mendeley default, cite Mensah et al. 2023 | data.mendeley.com/datasets/bwh3zbpkpv/1 |
| TCP Tomato-Chilli-Papaya | Train. Not independent: many images are copies of CCMT, PlantVillage and PlantDoc images; dedup groups them | CC BY 4.0 (per preprint) | data.mendeley.com/datasets/m4m6j2tjfj/2 |
| TOM2024 | Train | CC BY 4.0 | data.mendeley.com/datasets/3d4yg89rtr/1 |
| Irish Potato Tanzania | Train | CC BY 4.0 | zenodo.org/records/17553016 |
| Shabrina Potato Leaf | Train | CC BY 4.0 | data.mendeley.com/datasets/ptz377bwb8/1 |
| Cornell NLB (handheld subset) | Train | OSF, cite Wiesner-Hanks et al. 2018 | osf.io/p67rz |
| PotatoCare | Train | Mendeley default, cite Islam & Afrin 2025 | data.mendeley.com/datasets/7vm7xskfg4 |
| Potato Disease Recognition | Train | Mendeley default | data.mendeley.com/datasets/pmbc875pr7/1 |
| Faria et al. 2023 | Train | MIT | github.com/Mukaffi28/Potato-Disease |
| PlantDoc | Field test set: final reporting only, never trained on or used for choices | CC BY 4.0 | github.com/pratikkayal/PlantDoc-Dataset |
| Tomato-Village | Field development set: used only to choose between options, never trained on | No licence file; used for evaluation only, not redistributed | github.com/mamta-joshi-gehlot/Tomato-Village |
| Cornell NLB boom subset (300 images) | Compositing backgrounds only | OSF, cite Wiesner-Hanks et al. 2018 | osf.io/p67rz |
| Taiwan tomato leaves (powdery mildew folder) | Out-of-taxonomy sample and test fixture only, never trained on | CC BY 4.0 | data.mendeley.com/datasets/ngdgg79rzb/1 |
| PlantSeg | Lesion segmentation head | CC BY-NC 4.0 (academic use permitted) | zenodo.org/records/17719108 |
| COCO val2017 | "Not a plant" negatives | CC BY 4.0 (annotations); images under Flickr terms | cocodataset.org |

All datasets are used for a non-commercial academic project. Every source is cited in the project report.
