# Decisions

## Locked (from the project summary)

- PyTorch, FastAPI and React with Vite.
- Classifier is ResNet18 or EfficientNet-B0, chosen by validation macro-F1.
- Classifier takes 3×224×224 and returns 4 raw logits. Softmax happens in `inference.py`.
- Class order: 0 glioma, 1 meningioma, 2 notumor, 3 pituitary.
- U-Net takes 3×256×256 and returns 1 logit channel, then sigmoid with a 0.5 threshold.
- Segmentation runs only if a tumor is predicted. Grad-CAM always runs.

## Approved by Shoyal on 25 Dec 2026

- BRISC 2025 is the main dataset for both models.
- BRISC's official 1,000 test images are kept for one final test. Validation comes from the other 5,000.
  For classification this replaces the earlier 70/15/15 rule.
- Training images that match a test image are removed. The test set stays as published.
- **Splits locked:** strict cleaning at 0.95 similarity, giving 3,283 training, 548 validation and 1,000
  test images. The lists in `data/splits/` no longer change.

Tech stack additions, approved the same day:

| Choice | Reason |
|---|---|
| Python 3.12 instead of 3.10+ | Current NumPy and scikit-learn releases need 3.12 |
| Add Tailwind CSS | Quicker, consistent styling for one person |
| Write U-Net and Grad-CAM by hand | Easier to explain in the viva than a library call |
| Use Pillow and NumPy instead of OpenCV | They cover our resizing and overlays with one less dependency |

Approved later the same day:

- **One final test at the very end**, for the whole system. It replaces the separate classifier test in
  phase 4, because every choice must be final before the test images are seen.
- **Node.js 24** instead of "Node 20 or newer". Node 20 support has ended.
- **The web page will be redesigned later**, after the models and backend run.

- **Models frozen for the final test:** the improved EfficientNet-B0 (`best_model_robust.pt`, seed 43) and
  the U-Net (`best_unet.pt`, seed 43). They stay the main result, whatever the test shows.

## Added on 25 Dec 2026, asked for by Shoyal

| Choice | Reason |
|---|---|
| Accounts for doctors, radiologists and students, approved by an admin | IDs cannot be checked automatically |
| Clinics register and get a join code | Staff can be linked to the right clinic |
| Usage log without scans, file names or patient names | Shows who used it without storing medical data |
| SQLite through SQLAlchemy (technical choice by Claude) | One file, no server, and PostgreSQL stays possible |
| Dark reading room design with a light mode | Chosen by Shoyal and approved in Figma |
| One branch per feature | An error is easy to trace and undo |
| Neon box from the U-Net outline, not the heatmap | Asked for by Shoyal. The heatmap often misses the tumor |
| Patient records with reports over the years | Asked for by Shoyal. Replaces the earlier rule that nothing is stored. Only invented patients are allowed |
| Read DICOM with pydicom (technical choice by Claude) | The format of MRI machines. It carries the patient's details, and pydicom is the standard Python library |
| Store the finished PDF, not the scan file (technical choice by Claude) | An old report always opens exactly as it was |
| The clinic's patient number identifies a patient (technical choice by Claude) | Two people can share a name |
| Students cannot open patient records (technical choice by Claude) | They do not treat patients |
| MRI machines send scans straight to the app | Asked for by Shoyal, on its own branch `feature/mri-pipeline` |
| pynetdicom as the receiver (technical choice by Claude) | It speaks the same DICOM network language as real machines and hospital archives |
| Machine scans wait in an inbox until a person saves them (technical choice by Claude) | A model's answer must not enter a patient's record unchecked, and the report has to name the doctor |
| Keep one slice per scan (technical choice by Claude) | Less patient data stored. The report says how many slices were analyzed |
| fpdf2 for the PDF summary (technical choice by Claude) | Small, and needs no browser or system program |

## Chosen overnight on 25 Dec 2026, for Shoyal to review

Shoyal allowed the build to continue overnight. These choices are easy to change.

| Choice | Reason |
|---|---|
| Three seeds per model | One lucky run proves little |
| U-Net: Dice + cross-entropy loss, Adam 0.001, batch 16, up to 80 epochs | Dice protects small tumors, cross-entropy keeps training stable |
| Warn below 70% confidence | A round starting value, not tuned |
| At most 20 requests a minute per account, and 2 analyses at a time | Protects a small server |
| Refuse images without a dark background or with colour | Stops obvious non-scans |
| Test a second classifier, trained on edited images | The shortcut check shows why it may be needed |

## Waiting for approval

| Proposal | Reason |
|---|---|
| Backend host with at least 1 GB of memory | 512 MB was not enough in our test |

**Hosting facts (25 Dec 2026):** Render's free service has
[512 MB of RAM](https://render.com/pricing). Hugging Face needs a
[paid plan to create Docker Spaces](https://huggingface.co/docs/hub/spaces-overview).
