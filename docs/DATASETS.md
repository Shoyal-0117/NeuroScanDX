# Datasets

Facts below come from the Kaggle pages and the BRISC paper, checked on 25 Dec 2026 (IST). Our own file
audit happens in phase 1. No dataset here is perfect, so each one lists its limits.

| | BRISC 2025 | Nickparvar v2 | LGG |
|---|---|---|---|
| Planned use | Main dataset for both models (approved) | Audit and overlap check | Side test for segmentation |
| Source | [Kaggle](https://www.kaggle.com/datasets/briscdataset/brisc2025), [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC12982668/) | [Kaggle](https://www.kaggle.com/datasets/masoudnickparvar/brain-tumor-mri-dataset) | [Kaggle](https://www.kaggle.com/datasets/mateuszbuda/lgg-mri-segmentation) |
| Licence | CC BY 4.0 | CC BY 4.0 | CC BY-NC-SA 4.0 (non-commercial) |
| Size | 6,000 images (5,000 train, 1,000 test) | 7,200 images (5,600 train, 1,600 test) | 7,858 TIF files, 110 patients (team notebook) |
| Classes | Glioma, meningioma, pituitary, no tumor | Same four | Lower-grade glioma only |
| Masks | 4,793 pairs | None | One per image, many empty |
| Patient IDs | None | None listed | Yes, one folder per patient |

## BRISC 2025 images per class

| Class | Train | Test |
|---|---|---|
| Glioma | 1,147 | 254 |
| Meningioma | 1,329 | 306 |
| Pituitary | 1,457 | 300 |
| No tumor | 1,067 | 140 |

The 4,793 mask pairs equal the number of tumor images, so no-tumor images appear to have no mask.

## First look at the BRISC files (25 Dec 2026)

A quick check of the downloaded files, before the full phase 1 audit:

- All counts match the table above. All 4,793 masks are non-empty, and no-tumor images have no mask.
- **109 of 1,000 test images have a near-identical image in training** (correlation of at least 0.98 at
  64×64 pixels). 99 of them are meningioma. 7 are byte-for-byte copies.
- **Image size differs by class.** Every glioma image is 512×512, but 830 of 1,207 no-tumor images are
  another size. A model could use such differences as a shortcut.
- 1,867 of 4,793 masks cover less than 1% of the image, so small tumors are common.
- Mask files contain in-between grey values, so they need a threshold before use.

## Known limits

- **BRISC:** the authors cannot guarantee that a patient appears in only one split. Our scores must
  state this.
- **BRISC and Nickparvar overlap:** BRISC was filtered from Nickparvar, so Nickparvar is not an
  independent test set.
- **Nickparvar:** version 2 says duplicates and train/test overlap were removed. We have not
  verified that.
- **LGG:** masks mark FLAIR abnormality and images combine several MRI sequences. BRISC is
  contrast-enhanced T1, so a low LGG score would not show that the U-Net is bad.
- **BRISC 2027:** a [newer release](https://www.kaggle.com/datasets/briscdataset/brisc2027) keeps
  4,550 curated pairs. Phase 1 will check which 2025 pairs it dropped.
