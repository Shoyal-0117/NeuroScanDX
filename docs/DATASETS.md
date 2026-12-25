# Datasets

Facts below come from the Kaggle pages and the BRISC paper, checked on 25 Dec 2026 (IST). Our own
audit is below. No dataset here is perfect, so each one lists its limits.

| | BRISC 2025 | Nickparvar v2 | LGG |
|---|---|---|---|
| Planned use | Main dataset for both models (approved) | Audit and overlap check | Side test for segmentation |
| Source | [Kaggle](https://www.kaggle.com/datasets/briscdataset/brisc2025), [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC12982668/) | [Kaggle](https://www.kaggle.com/datasets/masoudnickparvar/brain-tumor-mri-dataset) | [Kaggle](https://www.kaggle.com/datasets/mateuszbuda/lgg-mri-segmentation) |
| Licence | CC BY 4.0 | CC BY 4.0 | CC BY-NC-SA 4.0 (non-commercial) |
| Size | 6,000 images (5,000 train, 1,000 test) | 7,200 images (5,600 train, 1,600 test) | 3,929 image-mask pairs, 110 patients |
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

## Our audit (25 Dec 2026)

Created by `python -m scripts.audit_datasets`. All numbers are in
[dataset_audit.json](dataset_audit.json). No unreadable images were found in any dataset.

### Test images that also appear in training

| | BRISC 2025 | Nickparvar v2 |
|---|---|---|
| Official test images | 1,000 | 1,600 |
| Byte-identical copy in training | 7 | 0 |
| Found by perceptual hash (4 bits or fewer) | 324 | 714 |
| **Same image, including mirrored copies** | **571 (57%)** | **1,096 (69%)** |
| Same image or likely the same patient | 648 (65%) | 1,189 (74%) |

Most copies are mirrored left to right, so a file hash or perceptual hash misses them. This differs
from the BRISC paper, which says duplicates were removed before splitting, and from the Nickparvar
page, which says version 2 has no train/test overlap.

**We are not the first to report this.** A [2026 audit](https://github.com/MASOUD-AJUMS/brisc-shortcut-audit)
found that 49.8% of BRISC test images likely share a patient with training. It used another method, so the
numbers differ. The literature review lists more studies.

**How we compare images:** each image is shrunk to 64×64 and compared with every other image by
correlation, also mirrored and with the dark border cut away. We looked at sample pairs to choose the
limits:

- 0.98 or more: the pairs we viewed were the same slice.
- 0.95 to 0.98: the pairs we viewed looked like neighbouring slices of one patient. BRISC has no
  patient IDs, so this cannot be proven.

### Other findings

- **Overlap:** 4,844 of 6,000 BRISC images also appear in Nickparvar.
- **Wrong labels:** three pairs of identical images are labelled both meningioma and pituitary. Two
  pairs are in training and were removed. One pair is inside the official test set and stays, so one
  of those two answers will always count as wrong.
- **Image size differs by class:** every glioma image is 512×512, but only 31% of no-tumor images are.
  A model could use this as a shortcut.
- **Some images look like CT, not MRI.** We noticed them while viewing pairs and have not counted them.
- **Masks:** none are empty. 1,867 of 4,793 cover less than 1% of the image. All contain in-between
  grey values, so we treat values above 127 as tumor.
- **LGG:** 3,929 images from 110 patients, each with a mask matched by filename. 2,556 masks (65%)
  are empty.

## Our BRISC splits

Created by `python -m scripts.make_splits` with seed 42.

| | Glioma | Meningioma | No tumor | Pituitary | Total |
|---|---|---|---|---|---|
| Train | 827 | 854 | 900 | 702 | 3,283 |
| Validation | 138 | 142 | 150 | 118 | 548 |
| Test (official, unchanged) | 254 | 306 | 140 | 300 | 1,000 |

- 1,165 training images were removed because they are linked to a test image, and 4 because of
  conflicting labels.
- Similar images always stay in the same split.
- Classifier and U-Net use the same lists, so the full pipeline is tested on images neither has seen.

## Known limits

- **BRISC:** the authors cannot guarantee that a patient appears in only one split. Our scores must
  state this.
- **Tumor and no-tumor images are different kinds of scan.** Most no-tumor images were made without
  contrast agent. Grey levels outside the tumor already separate the two groups with 96.7% balanced
  accuracy. A high score therefore does not prove that a model looks at tumors. See the shortcut check
  in the [progress log](PROGRESS.md).
- **BRISC and Nickparvar overlap:** BRISC was filtered from Nickparvar, so Nickparvar is not an
  independent test set.
- **Nickparvar:** its own test set must not be used to judge a model trained on its training set.
- **LGG:** masks mark FLAIR abnormality and images combine several MRI sequences. BRISC is
  contrast-enhanced T1, so a low LGG score would not show that the U-Net is bad.
- **BRISC 2027:** a [newer release](https://www.kaggle.com/datasets/briscdataset/brisc2027) keeps
  4,550 curated pairs. We have not compared it with our cleaned lists.
