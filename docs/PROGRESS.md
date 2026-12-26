# Progress log

## Phase 0: project setup (25 Dec 2026)

**Built:** folder skeleton, pinned Python packages, Git ignore rules, setup check, tests, GitHub
Actions workflow and docs. The old notebook and requirements file were removed on this branch only.
They remain on `main`.

**Why:** a repeatable setup means results can be reproduced, and data or secrets cannot be committed
by accident.

**Commands:** `ruff check .`, `ruff format --check .`, `pytest`, `python -m scripts.check_env`

**Results:** on Linux with Python 3.12.3, lint and format checks were clean and 14 of 14 tests passed.
`check_env` found all 19 pinned packages and warned that there was no GPU, as expected there.

**Problems:** on Shoyal's Windows laptop, Python 3.12 was missing, so no `.venv` was made and the
packages went into Anaconda. The setup is now one script that stops at the first error
(`scripts/setup_windows.sh`).

**Next:** system design and the phase 1 plan.

## Design and phase 1 planning (25 Dec 2026)

**Built:** [system design](SYSTEM_DESIGN.md), [way of working](WORKFLOW.md) and a first look at BRISC.

**Why:** one person is building this on more than one computer, so the design and next steps must be
readable without the chat.

**Results:** BRISC downloads without a Kaggle login. The first look found 109 test images with a
near-identical training image. Phase 1 raised this to 571, because the first look missed mirrored copies.

**Problems:** BRISC's own test set is not cleanly separated from its training set.

**Next:** approve the phase 1 plan, then audit, deduplicate and write the split files.

## Phase 1: dataset audit and splits (25 Dec 2026)

**Built:** download, audit and split scripts, their tests, the split lists in `data/splits/`, and a new
data exploration notebook.

**Why:** if test images also appear in training, a model can score well by memory. The splits must be
fair before any training starts.

**Commands:** `python -m scripts.download_data`, `python -m scripts.audit_datasets`,
`python -m scripts.make_splits`, `pytest`

**Results:** 571 of BRISC's 1,000 test images have a copy in training, mostly mirrored. After cleaning
we have 3,283 training, 548 validation and 1,000 test images, and no similar images shared between
them. All 29 tests passed on Linux.

**Problems:** BRISC has no patient IDs, so some patient overlap can remain. Kaggle limits repeated
downloads, so the script asks you to wait and run it again when that happens.

**Next:** the splits are approved and locked. Phase 2 is shared preprocessing. It should keep each image's
proportions, because image shape differs by class.

## Phase 2: shared preprocessing (25 Dec 2026)

**Built:** `backend/services/preprocessing.py`, its tests, and `scripts/check_preprocessing.py`.

**What it does:** decodes a PNG or JPEG, converts it to greyscale, trims the dark border, pads to a
square, resizes, and normalises. It treats masks the same way and can map model output back onto the
original image.

**Why:** training and the app must see images in exactly the same form. Trimming and padding also stop
the model from using image shape as a clue.

**Commands:** `pytest`, `python -m scripts.check_preprocessing`

**Results:** all 53 tests passed on Linux. On all 3,831 training and validation images:

- No image lost any tumor pixels.
- Masks shrunk to 256×256 and mapped back matched the originals with a mean Dice of 0.982. So
  resizing alone costs only a little accuracy.
- Using shape alone to find "no tumor" scored F1 0.80 before preprocessing and 0.49 after. Always
  answering "no tumor" scores 0.43, so most of that clue is gone.

**Problems:** some shape information remains, because heads differ in shape between views.

**Laptop check:** on Shoyal's Windows laptop (Python 3.12.10, RTX 4060 with 8 GB), all 53 tests passed.
The datasets are downloaded there, and `check_preprocessing` gave the same results as on Linux.

**Next:** phase 3 (classifier training).

## Phase 3: classifier training (25 Dec 2026)

**Built:** `models/classifier/` (models, data loading, training, comparison), its tests, and
[notebook 02](../notebooks/02_classification_train.ipynb) with the results.

**How it works:** both networks start from ImageNet weights. First only the new last layer learns for
3 epochs, then the whole network learns slowly. Training images get mild random mirroring, rotation,
zoom, shift and brightness. Training stops after 8 epochs without improvement.

**Why:** pretrained weights help because 3,283 images are few. Three seeds per model show whether a
difference is real or luck.

**Tools:** PyTorch and torchvision for the networks, scikit-learn for the scores, one RTX 4060 laptop.

**Commands:** `python -m models.classifier.compare`

**Results (validation, not test):**

| Model | Mean macro-F1 of 3 runs | Spread | Parameters |
|---|---|---|---|
| **EfficientNet-B0** | **0.990** | 0.003 | 4.0 million |
| ResNet18 | 0.985 | 0.003 | 11.2 million |

EfficientNet-B0 wins. Its best run (seed 42) got 544 of 548 images right. One of the 4 mistakes is a
meningioma called "no tumor" (image 01248). It matters most, because the outline step is then skipped.

**Problems:** the gap between the models is small. The best epoch and the best run were chosen on these
same images, so the scores are slightly optimistic. The shortcut check below also shows that this high
score does not prove that the model looks at tumors.

## Phase 4: final test

Moved to the very end, so that it runs once for the whole system. See "Final test" at the end of this page.

## Phase 5: U-Net training (25 Dec 2026)

**Built:** `models/segmenter/` (U-Net, data loading, scores, training), its tests, and
[notebook 03](../notebooks/03_segmentation_train.ipynb) with the results.

**How it works:** the U-Net shrinks the image step by step to understand it, then grows it back to draw the
outline. Links between both halves keep fine details. It learns from scratch, from images with and without
a tumor.

**Why:** we wrote it ourselves to be able to explain every layer. The loss adds Dice, which protects small
tumors, to cross-entropy, which judges each pixel.

**Tools:** PyTorch, one RTX 4060 laptop, 16-bit maths for speed.

**Commands:** `python -m models.segmenter.train`

**Results (validation, not test):**

| Seed | Dice, all images | Dice, tumor images | Tumors with Dice 0 (of 398) | False tumors (of 150) |
|---|---|---|---|---|
| 42 | 0.848 | 0.795 | 16 | 2 |
| **43** | **0.853** | **0.800** | 9 | 1 |
| 44 | 0.850 | 0.799 | 11 | 2 |

The mean over all images is 0.850, with a spread of 0.003. We use seed 43.

**Problems:** glioma is much weaker (Dice 0.66) than pituitary (0.82) and meningioma (0.92). Gliomas stand
out about a third as much from the tissue around them as meningiomas do, which is a likely reason. The first
attempt was stopped and lost 45 minutes, so training now saves after every epoch.

## Phase 6: Grad-CAM (25 Dec 2026)

**Built:** `models/gradcam/gradcam.py`, written by hand, with tests.

**Why:** it shows which areas raised the score of the predicted class. We wrote it ourselves because it
is about 20 lines and easier to explain than a library call.

**Results:** tests confirm that it does not change the prediction, and that it points at the deciding
area of a small model whose right answer is known.

**Problems:** the map is only 7×7, so it is coarse. It is not a tumor outline.

## Phase 7: full pipeline (25 Dec 2026)

**Built:** `backend/services/inference.py` and `rendering.py`.

**How it works:** classify, explain with Grad-CAM, then run the U-Net only if a tumor is predicted. All
maps are placed back onto the original image.

**Why:** the pipeline knows nothing about the web, so the notebooks, tests and API use the same code.

**Results:** tests cover a tumor, no tumor, low confidence, and the case where the classifier says tumor
but the U-Net finds none. That last case shows a warning.

## Phase 8: API (25 Dec 2026)

**Built:** `backend/main.py` with `/health` and `/predict`, upload checks and a request limit.

**Tools:** FastAPI, because it checks inputs and writes API documentation by itself. Pillow reads images.

**Commands:** `uvicorn backend.main:app --reload`

**Results:** all 3,831 training and validation images pass the upload check, while colour photos and
documents are refused.

**Problems:** the first check refused one real scan with a dark grey background, so the limit was
raised. The check cannot tell MRI from CT.

## Phase 9: web page (25 Dec 2026)

**Built:** `frontend/`, one page to choose a scan, analyse it and read the result.

**Tools:** React for the page, Vite to build it, Tailwind CSS for styling, Vitest for tests.

**Commands:** in `frontend/`: `npm ci`, `npm run dev`, `npm run lint`, `npm test`, `npm run build`

**Results:** 11 tests pass. We checked it in a browser at desktop and phone width, with no console errors
and no sideways scrolling.

**Problems:** the browser checks used stand-in models. The check with the trained models is still to do.

## Shortcut check (25 Dec 2026)

**Built:** `models/evaluation/shortcuts.py`, `hide_tumor.py` and `models/classifier/robust.py`.

**Why:** the literature review found a [2026 audit of BRISC](https://github.com/MASOUD-AJUMS/brisc-shortcut-audit).
It reports that 83% of its sampled no-tumor images were made without contrast agent, against 2% of
tumor images, and that its models still said "tumor" in 94 to 97% of cases after the tumor was removed.
So a model can score very well here without looking at any tumor.

**Our first result:** a simple model that sees only how many pixels have each grey level, **with all
tumor pixels left out**, separates tumor from no-tumor images with 96.7% balanced accuracy on our
validation set. Guessing gives 50%. The shortcut is real in our data too.

**What we test next:** whether our own classifier uses it, by painting over the tumor, and with LGG
slices taken before and after contrast agent. We also train a second version with edited images, where
hiding the tumor changes the label to "no tumor".

**Commands:** `python -m models.evaluation.shortcuts`, `python -m models.classifier.robust`

## Phase 10: error handling and security (25 Dec 2026)

**Found and fixed:**

| Gap | Fix |
|---|---|
| An upload that does not state its size could be of any length | Refused before it is read |
| After a server error, the browser showed a connection error | The reply is now readable, without internal details |
| Many large images at once could fill the memory | Two analyses run at a time, others wait |
| Browsers could store a result | Replies are marked as not to be stored |

**Already in place:** checks on size, file type and content, a request limit per address, one allowed
website address, no stored uploads, and model files that cannot run code when loaded.

**Results:** 116 Python and 11 web tests pass. `pip-audit` and `npm audit` found no known problems in our
pinned packages.

**Problems:** behind a hosting proxy, all visitors may share one address and so one request limit. Set
uvicorn's `FORWARDED_ALLOW_IPS` for the chosen host. There is no login, which is fine for a demo.

## Phase 11: Docker and hosting (25 Dec 2026)

**Built:** `backend/Dockerfile`, `frontend/Dockerfile` and `docker-compose.yml`.

**Why:** Docker packs the app with everything it needs, so it runs the same on any computer.

**Commands:** `docker compose up --build`, then open http://localhost:5173

**Results, on Linux with stand-in weights of the real size:** both containers work together in a browser.

| Memory | Result |
|---|---|
| 512 MB | Stopped by the system, even with one 4-megapixel image at a time |
| 2 GB, 2 CPU cores | Highest use 1.35 GB, with four 24-megapixel images at once. A normal slice takes 0.24 s |

So the API needs at least 1 GB, better 2 GB. Free plans with 512 MB will not work.

**Problems:** the trained weights are not on GitHub, so the API image must be built on the laptop. The
backend host is not chosen yet.

## Stopped here (25 Dec 2026, 3:30 AM IST)

Shoyal asked for all work to stop. It continued later the same day, see the next entry.

**Finished:** phases 0 to 3 and 6 to 11, except for the checks that need the trained U-Net. All code and
docs are on `feature/rebuild-v2`. The web page is online at https://neuroscandx.vercel.app, but it cannot
analyse scans until a backend is hosted.

**Cut off: phase 5, U-Net training.** No run finished, so there is no U-Net model yet. The script saves a
model only when a run ends, so these runs must start again from epoch 1.

| Seed | Stopped after | Best Dice, all validation images | Best Dice, tumor images |
|---|---|---|---|
| 42 | epoch 48 | 0.839 (epoch 46) | 0.785 |
| 43 | epoch 46 | 0.838 (epoch 46) | 0.785 |
| 44 | not started | | |

These numbers come from unfinished runs. Do not use them as results.

**Not started:** evaluation of the whole system on validation images, the shortcut check on our own
classifier, training of the second classifier, a check of the app with the real models, notebook 03 and
the final test.

**Only on the laptop (`D:\NeuroScanDX`), not on GitHub:**

- `models/classifier/weights/best_model.pt`, the finished classifier. Copy it to a USB drive or private
  cloud folder.
- `runs/`, with the training logs and all six classifier runs.
- `data/raw/`, which can be downloaded again.

**Next step:** in Git Bash on the laptop:

```bash
cd /d/NeuroScanDX
git switch feature/rebuild-v2 && git pull
source .venv/Scripts/activate
python -m models.segmenter.train
```

After training, run these in order:

```bash
python -m models.evaluation.evaluate
python -m models.evaluation.shortcuts
python -m models.classifier.robust
python -m models.evaluation.shortcuts --classifier models/classifier/weights/best_model_robust.pt --report docs/results/shortcuts_robust.json
```

The final test comes last, after every choice is final.

## Resumed: checkpoints after every epoch (25 Dec 2026)

**Built:** both training scripts now save their full state after each epoch (`progress.pt` in the run's
folder, not on GitHub). Running the same command again continues after the last finished epoch.

**Why:** the stop above lost about 45 minutes of training.

**Results:** tests stop a run halfway and continue it. Scores and history are identical to a run that was
never stopped. All 120 Python tests pass.

**Next:** train the U-Net, then the steps listed above.

## Full system on validation images (25 Dec 2026)

**Built:** `models/evaluation/evaluate.py`. It scores the pipeline exactly as the app runs it.

**Why:** a mistake by the classifier can remove the outline, so scores of separate models are not enough.

**Results with the first classifier (548 images, saved in `docs/results/system_val_original.json`):**

| Measure | Result |
|---|---|
| Macro-F1 | 0.993 |
| Tumors called "no tumor" | 1 of 398 |
| Healthy scans called tumor | 0 of 150 |
| Outline Dice on tumor images: U-Net alone, full system | 0.801, 0.798 |
| Calibration error (0 is best) | 0.006 |
| Hottest point of the heatmap lies on the tumor | 34% |

**Problems:** the heatmap points at the tumor in only a third of cases. Its 7×7 grid is coarse, but this
also fits the shortcut below.

## Shortcut check: results and improved classifier (25 Dec 2026)

**What we tested:** painting over the tumor with the tissue around it, painting over another area as a
control, and LGG slices before and after contrast agent.

**How the improved classifier was trained:** same network and settings, plus 1,427 edited training images.
A painted-over tumor gets the label "no tumor". A patch elsewhere keeps the original label.

| How often it says "tumor" | First classifier | Improved | Wanted |
|---|---|---|---|
| Tumor painted over | 99.7% | **0.0%** | Low |
| Another area painted over | 100% | 89.3% | High |
| LGG slice with a tumor, before contrast | 65.0% | 64.7% | High |
| LGG slice without a visible tumor, before contrast | 66.0% | 52.3% | Low |
| LGG slice with a tumor, after contrast | 91.7% | 89.7% | High |
| LGG slice without a visible tumor, after contrast | 91.3% | 84.7% | Low |
| Mean validation macro-F1 of 3 runs | 0.990 | 0.991 | High |

**What this means:**

- The first classifier hardly uses the tumor to decide whether there is one. Its 0.990 does not prove that
  it recognises tumors.
- The improved one does react to the tumor, with the same validation score.
- The problem is reduced, not solved. On LGG, contrast agent still sways the answer more than the tumor.

**Cautions:** the improved model was trained on the same kind of painted images, so 0.0% is an easy test
for it. The control shows that 1 in 10 patches elsewhere still misleads it. All LGG patients have a tumor,
so a slice without a visible one is not a healthy scan. LGG is the harder and fairer test.

**Commands:** `python -m models.evaluation.shortcuts`, `python -m models.classifier.robust`

**Next:** we continue with the improved classifier. The first one is kept, and Shoyal can still switch until
the models are frozen. Then repeat the system evaluation, check the app with the real models, and run the
final test once.

## App check with the real models (25 Dec 2026)

**What we did:** started the API and the web page on the laptop with the improved classifier and the U-Net,
then sent one validation image per class.

**Results:** all four answers were right, in 0.06 to 0.16 s each on the processor. A text file was refused
with a clear message. A glioma scan uploaded through the page showed its label, outline and scores.

**Full system with the improved classifier (548 validation images):**

| Measure | First classifier | Improved |
|---|---|---|
| Macro-F1 | 0.993 | 0.995 |
| Wrong answers | 4 | 3 |
| Tumors called "no tumor" | 1 of 398 | 1 of 398 |
| Healthy scans called tumor | 0 of 150 | 1 of 150 |
| Outline Dice on tumor images, full system | 0.798 | 0.798 |
| Calibration error, before and after temperature scaling | 0.006, 0.004 | 0.006, 0.007 |
| Hottest point of the heatmap lies on the tumor | 34% | 35% |

One image more or less proves nothing, so the reason to prefer the improved model is the shortcut check.
Temperature scaling did not help it, so the app does not use it.

**Problems:** the heatmap still points at the tumor in only a third of cases. Do not present it as showing
where the tumor is.

**Next:** Shoyal froze these models on 25 Dec. The final test now runs once. It scores the full system, and
also the first classifier for comparison. The improved system stays the main result, whatever the numbers.

## Final test (25 Dec 2026)

**What we did:** Shoyal approved the frozen models, and the test ran once on the 1,000 official test images.
Before it, all 122 tests passed and a repeat of the validation run gave exactly the same scores. The weight
files were the same before and after.

**Command:** `python -m models.evaluation.evaluate --split test --final-test` (it refuses to run twice)

**Main results** (all numbers are in `docs/results/system_test.json`):

| Measure | Validation | **Test** |
|---|---|---|
| Accuracy | 0.995 | **0.949** |
| Macro-F1 | 0.995 | **0.949** (95% interval 0.935 to 0.962) |
| Tumors called "no tumor" | 1 of 398 | **16 of 860** |
| Healthy scans called tumor | 1 of 150 | **0 of 140** |
| Outline Dice on tumor images, U-Net alone | 0.801 | **0.798** |
| Outline Dice on tumor images, full system | 0.798 | **0.785** |
| Calibration error | 0.006 | **0.035** |
| Hottest point of the heatmap lies on the tumor, class correct | 35% | **38%** |

| Class | Precision | Recall | F1 | Outline Dice, U-Net alone |
|---|---|---|---|---|
| Glioma | 0.972 | 0.957 | 0.964 | 0.676 |
| Meningioma | 0.960 | 0.873 | 0.914 | 0.876 |
| No tumor | 0.897 | 1.000 | 0.946 | |
| Pituitary | 0.946 | 0.997 | 0.971 | 0.820 |

**The first classifier on the same images:** accuracy 0.955, macro-F1 0.955 (interval 0.941 to 0.967). It got
6 more images right. The two intervals overlap widely, so this does not show that either is more accurate.
We keep the improved model. The choice was fixed before the test, and its reason was the shortcut check.

**What this means:**

- Classification is clearly lower than on validation. The best epochs, runs and model were chosen on the
  validation images, so those scores were too optimistic. This is why a separate test set matters.
- Meningioma is the main weakness: 39 of the 51 mistakes. All 16 missed tumors are meningiomas.
- Those misses cost 0.013 Dice, because no outline is drawn after a "no tumor" answer.
- The model is too sure of itself. When its confidence averaged 99.7%, it was right 97.0% of the time.

**Limits:** the test images come from the same dataset, so this says little about scans from other hospitals.
The LGG check suggests that the system would struggle there. The intervals treat images as independent, but
some come from the same patient. One test image has a doubtful label, as described in
[DATASETS.md](DATASETS.md).

**Problems:** one test in the code passed or failed by luck, and it stopped the first attempt before any test
image was used. All tests now use a fixed random seed.

**Next:** accounts and a usage log, then the new page design.

## 25 Dec 2026: accounts, clinics, usage log and PDF summary (server part)

**What:** people sign up as doctor, radiologist or student. An admin approves each person and each clinic
before they can analyze a scan. Approved clinics get a code that their staff use to join. The server logs who
did what and when, and can return a one-page PDF summary. The web pages for this come after the design is
approved.

**Why:** Shoyal asked for logins, clinic registration, a usage log and a PDF. The site cannot check a medical
or college ID by itself, so a person does it.

**How it works:**

- **Database:** SQLite, one file at `data/neuroscandx.db`. It needs no server, and Git ignores it.
  SQLAlchemy talks to it, so moving to PostgreSQL later means changing one setting.
- **Passwords:** stored only as salted scrypt hashes, which are slow to guess.
- **Login:** the browser gets a random token in a cookie that page scripts cannot read. The database keeps
  only its SHA-256 fingerprint. A login ends after 12 hours or at log out.
- **Who sees which log lines:** you see your own, a clinic manager the clinic's, an admin all.
- **Not stored:** scans, file names and patient names. A line holds only the predicted class and confidence.
- **PDF:** the browser sends the scan again and the server repeats the analysis, because nothing is stored
  and numbers sent by a browser could have been changed.

**Make the first admin:** `python -m scripts.create_admin`. Nobody can sign up as admin on the web page.

**Results:** all 142 Python tests pass, 20 of them new. `pip-audit` reports one
known problem, CVE-2026-137940 in Pillow 13.0.0, with no fixed version yet. It affects only the ImageMath
functions on 32-bit images such as TIFF. This app does not use ImageMath and accepts only PNG and JPEG.

**Problem:** the slow password hash made the new tests take 35 seconds. Tests now use a fast setting and take
5 seconds. The real setting is unchanged.

**Limits:** there is no password reset and no email check yet. PDF names in Hindi or other non-Latin letters
appear as question marks.

**Next:** Shoyal approved the design in Figma, so the new pages come next.

## 25 Dec 2026: new web pages in the approved design

**What:** ten pages in the "dark reading room" design, with a light mode switch: home, sign up, log in,
waiting for approval, analyze, result with PDF download, history, my clinic, admin and about the model.

**Why:** Shoyal approved the
[Figma draft](https://www.figma.com/design/4MmUZBTTHOGy8u5Ut8pylY) and asked for both modes.

**How it works:**

- The page name is in the address after `#`, for example `#/history`. This needs no router library and works
  on any host for static files.
- The menu shows only what an account may use. The server checks every permission again, because a menu can be
  changed in the browser.
- A scan is analyzed as soon as it is chosen. The last 8 scans stay in the browser tab for comparison, and are
  gone after log out or reload.
- The scan always sits on black, also in light mode, because dark surroundings make grey tones easier to judge.
- On a phone, each table row becomes a small block, and the menu says "About", so nothing is cut off.

**Commands:** `npm run lint`, `npm test` and `npm run build` in `frontend/`.

**Results:** 30 page tests pass. In a real browser with the real API, a radiologist signed up with a clinic,
an admin approved both, and the radiologist analyzed a scan, downloaded the PDF and saw the log. That run used
stand-in models. The API container was also tested with untrained stand-in weights: the database works
without root rights, and accounts and the log survive replacing the container.

**Problem:** on a slow start the page is ready before the API, because loading PyTorch takes a while. The page
then says that it cannot reach the server.

**Next:** test everything with the trained models on Shoyal's laptop, then choose a host.

## 25 Dec 2026: checked with the trained models on the laptop

**Results:** 4 of 4 validation scans were right. The first took 1.8 seconds, the others under 0.2. The PDF and
the usage log worked. All 48 API tests and 30 page tests passed there.

**Problem:** the page, PDF and log rounded 99.6% to "100% confidence", but the model is never certain and is
known to be too sure of itself. They now show one decimal, and "over 99.9%" above that.

## 25 Dec 2026: tumor box image

**What:** the result page and the PDF show a second picture: the plain scan with a neon green box around the
tumor and the predicted type as a tag. A "Tumor box" button hides it.

**Why:** Shoyal asked for it while testing. It shows at one glance where the model sees the tumor.

**How it works:** the box comes from the U-Net's outline, not from the heatmap. The hottest point of the
heatmap lay on the tumor in only 38% of the test images, so a box from it would often be in the wrong place.
Each separate outlined region gets a box if it is at least a tenth of the largest one. Without an outline
there is no box. SciPy finds the regions, so it is now a requirement of the API as well.

**Results:** 33 page tests and 39 API, account and box tests pass. Checked in a browser on desktop and phone
size, and in the PDF.

**Limits:** the box is only as good as the outline. The tag names the predicted type, which can be wrong.

### How good is the box?

Checked on the laptop with the trained models, on the 398 validation scans that have a tumor. The test images
were not used. "Good match" means that the main box and the box around the true outline overlap by at least
50% (intersection over union, with the same margin on both).

| | Good match |
|---|---|
| Meningioma | 96% |
| Pituitary | 86% |
| Glioma | 72% |
| All scans with a box | 85% (333 of 393) |
| All tumor scans, with or without a box | 84% (333 of 398) |

- The shares per class count only the 393 scans with a box. 5 scans got none. 46 got more than one box, mostly gliomas.
- **In 5 scans every box missed the tumor** (4 gliomas, 1 pituitary), although the type was right.
- The page gave no warning in those cases. The page, the PDF and "About the model" now say that the outline
  and box can be in the wrong place.

## 25 Dec 2026: test of the whole project

**What:** everything was tested again after the new pages, on the development server and on Shoyal's laptop with
the trained models. The 1,000 test images were not used.

| Part | Result |
|---|---|
| Automatic tests | 147 Python and 33 page tests pass |
| Every role in a browser, stand-in models | 21 of 21 checks pass |
| Wrong uploads: other photos, empty, damaged, renamed, too large | All 10 refused with a clear message |
| Requests without a login, with a fake cookie or from another website | All refused |
| Password guessing | Blocked after 10 tries in a minute |
| 8 validation scans with the trained models | 7 right |
| Speed on the laptop's processor | 0.19 seconds per scan, 0.55 seconds for 4 at once |
| Memory | 0.7 GB after the start, 1.2 GB at most |

**Problems:** the one wrong scan was a healthy one called glioma with 74% confidence. The page warned that the
outline step found no tumor. It is the only false alarm among the 150 healthy validation scans. Two small
display flaws are fixed: "over 99.9%" broke onto two lines, and the admin tabs did not fit a 390-pixel phone.

**Not tested:** the complete Docker build on the laptop, other browsers than Chromium and Edge, a real phone,
and scans from other hospitals.

## 25 Dec 2026: logo

**What:** the simple head is in front of the site name and in the browser tab. The detailed head with NSDX on the
collar fills the right side of the home page.

**Why:** Shoyal supplied both pictures and asked for an invisible background.

**How:** the white around the heads is now transparent. The white shirt and collar stay, because the dark
letters would vanish without them. The head's dark teal is hard to see on the dark page, so dark mode has a
brighter version. Both pictures were also made smaller, from about 1 MB to under 70 KB each.

**Decision:** the home page shows the logo, so no dataset image has to go to GitHub.

## 25 Dec 2026: patient details, patient history and page texts

**Branch:** `feature/more-fixes`. Shoyal asked for all of these.

**What:**
- The site reads DICOM, the file format of MRI machines. Patient number, name, sex, age, weight, conditions,
  referring doctor and scan date fill the form by themselves. The user checks them before saving.
- "Save report" keeps a PDF in the patient's record. It names the patient, who recommended the scan, who
  analyzed it and at which clinic, and lists the results of earlier scans.
- The Patients page finds a patient by name or number. Every old report can be downloaded again.
- The upload area has its own background and a dashed border on every side. It was plain black before.
- New texts on the home page. The About page names the makers.

**How:** `backend/services/dicom.py` reads the file, `backend/routes/patients.py` handles the records, and
`backend/services/report.py` draws the PDF. The PDF now uses Noto Sans, so Hindi and Bengali names print
correctly. `scripts/make_sample_dicom.py` turns a picture into a DICOM file with an invented patient.

**Safety choices:**
- A clinic sees only its own patients. Someone without a clinic sees only their own. Students see none.
- The same number with another name is refused, so two people are never mixed.
- The usage log holds only the record's number, never a patient's name.
- The report says that earlier results come from the model and are not confirmed diagnoses.

**Results:** 186 Python tests and 37 page tests pass. All 21 checks of every role in a browser pass
again, and the new steps work there from the MRI file to the second report. pip-audit finds only the known
Pillow problem, in a part that the app does not use.

**Limits:** one slice per file. Some compressed DICOM files are refused with an explanation. No file from a real
machine was tested, only files that we made. The database is not encrypted and there is no consent form, so
use invented patients only.

## 25 Dec 2026: scans straight from an MRI machine

**Branch:** `feature/mri-pipeline`. Shoyal asked for it as a separate branch.

**What:** an MRI machine sends a whole scan to the app. The app analyzes every slice and puts one line in the
clinic's inbox: patient, body area, result, and on how many slices a tumor was predicted. A doctor or
radiologist opens it, checks the filled-in details and saves the report to the patient.

**How to try it with a simulated machine:**
1. Set `DICOM_PORT=11112` in `.env` and restart the API.
2. As the clinic's manager, open "My clinic", add a machine and copy its receiver name.
3. Click "Send a test scan" beside the machine. It uses the pictures in `data/demo_scan`. Or in a terminal:
   `python -m scripts.simulate_mri scan1.jpg scan2.jpg --to NSDX_XXXXXXXX --name "Asha Sample"`
4. Open "Analyze". The scan is in the list on the right.

**How it works:** `backend/services/receiver.py` answers the DICOM messages C-ECHO (connection test) and C-STORE
(here is an image). The receiver name tells it which clinic the machine belongs to. Only the slice with the
surest tumor is kept, or without a tumor the one that shows the most brain.

**Results:** 199 Python and 38 page tests pass. In a browser, a simulated scan of 4 slices went from the machine
to the inbox and into the PDF. The blank slice was skipped, and an unknown receiver name was refused.

**With the trained models on the laptop** (validation images, sent as one scan): 17 healthy and 3 meningioma slices
gave exactly 3 tumor slices in 2.0 seconds. 20 healthy slices gave none in 1.8 seconds.

**False alarms add up:** the model wrongly flagged 1 of 150 healthy validation slices. If every slice behaved
like that, about 1 in 8 healthy scans of 20 slices would be flagged. This is a rough estimate, and the reason
why a person checks every scan.

**Problem found on the way:** a picture turned into DICOM gave the model slightly different brightness values.
The reader now uses the exact brightness range that the file names, so both give the same result.

**Limits:** tested only with a simulated machine. The model learned from single T1 slices with a contrast agent.
Real scans also hold other kinds of slices, where it is untested, and its false alarm rate per whole scan is
unknown. DICOM has no encryption, so the receiver must stay inside a hospital's own network. It cannot run on
free web hosts that only allow web traffic.

## 25 Dec 2026: demo data with one command

**Branch:** `feature/demo-data`. Shoyal asked for a script that fills the empty pages.

**What:** `python -m scripts.demo_data` adds 3 clinics, 5 people and a machine. Both approved clinics and each
admin get 4 patients with 8 reports. One clinic and two people wait for approval, so that step can be shown
too. `python -m scripts.demo_data --remove` takes everything away again.

**How:** all names are invented. The scans are validation images and the results are the model's real answers.
The scans in one record come from different people, so a "history" shows the feature, not a real illness.

**Safety:** own accounts, patients and log lines stay as they are, and a test checks this. The demo password is
random and shown once. Running the script again sets a new one. Remove the demo data before real use.

## 26 Dec 2026: introductions on the About page

**Branch:** `feature/about-authors`.

**What:** the About page introduces both makers. Ayaz's text is Ayaz's own. Shoyal's is written from Shoyal's CV,
without contact details or marks.

## 26 Dec 2026: footer

**Branch:** `feature/site-footer`. Every page ends with a strip that shows © 2026 and who created the site. The
names lead to the About page. Shoyal asked for it.

## 26 Dec 2026: meta tags and layout check

**Branch:** `feature/meta-tags`.

**What:** the page now has a full title, description, author, browser bar color, and a preview picture for shared
links (Open Graph and Twitter tags). Each page has its own name in the browser tab.

**Check:** 15 page views at 7 widths from 320 to 1920 pixels, in dark and light mode, with demo data: 210 checks.
Nothing is cut off and nothing scrolls sideways. Before the fix, the phone menu, the admin tabs and two tables
were slightly too wide.

**Limits:** the link preview works only once this version is online. Its addresses point to
`https://neuroscandx.vercel.app` and must change if the address changes. Checked in Chromium only.
