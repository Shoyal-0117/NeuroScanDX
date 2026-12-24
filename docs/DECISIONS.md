# Decisions

## Locked (from the project summary)

- PyTorch, FastAPI and React with Vite.
- Classifier is ResNet18 or EfficientNet-B0, chosen by validation macro-F1.
- Classifier takes 3×224×224 and returns 4 raw logits. Softmax happens in `inference.py`.
- Class order: 0 glioma, 1 meningioma, 2 notumor, 3 pituitary.
- U-Net takes 3×256×256 and returns 1 logit channel, then sigmoid with a 0.5 threshold.
- Segmentation runs only if a tumor is predicted. Grad-CAM always runs.

## Waiting for approval

| Proposal | Reason |
|---|---|
| Python 3.12 instead of 3.10+ | Current NumPy and scikit-learn releases need 3.12 |
| Add Tailwind CSS | Quicker, consistent styling for one person |
| Write U-Net and Grad-CAM by hand | Easier to explain in the viva than a library call |
| Use Pillow and NumPy instead of OpenCV | They cover our resizing and overlays with one less dependency |
| Choose the backend host in phase 11 | Free limits changed, see below |
| BRISC 2025 as the main dataset | Has all four classes and masks |
| Keep BRISC's official test set | Comparable with published work. Changes the 70/15/15 rule |

**Hosting facts (25 Dec 2026):** Render's free service has
[512 MB of RAM](https://render.com/pricing), which is probably too little for PyTorch and two models.
Hugging Face now needs a [paid plan to create Docker Spaces](https://huggingface.co/docs/hub/spaces-overview).
We will measure the app's real memory use before choosing.
