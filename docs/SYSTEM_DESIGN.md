# System design

This page answers the questions a software engineer asks before writing code. Update it when a design
changes.

## 1. What problem are we solving?

A student or evaluator uploads one brain MRI slice and sees a predicted class, a confidence, a tumor
outline and a heatmap. The research question is how far each output can be trusted, and what happens
to the outline when the classifier is wrong.

**Not in scope:** diagnosis, 3D scans, real patient data.

## 2. What must it do well?

| Need | Target | Effect on the design |
|---|---|---|
| Correct, honest results | Metrics only from our own runs | Fixed splits, locked test set, logged runs |
| Speed | About 5 s per image on CPU | Small models, loaded once at startup |
| Safe input handling | Bad files get a clear error | Check size, type and content before the model |
| Easy to explain | Every part defensible in a viva | Small modules, simple code |
| Low cost | One person, free or cheap hosting | One API service, database in a single file |

## 3. Parts and data flow

```mermaid
flowchart LR
    U[User] --> F[React page]
    F -->|image| A[FastAPI /predict]
    A --> V[Validate file]
    V --> P[Preprocess]
    P --> C[Classifier]
    C --> G[Grad-CAM]
    C -->|tumor predicted| S[U-Net]
    G --> R[Build response]
    S --> R
    R -->|label, confidence, images| F
```

Before an analysis, the API checks the login cookie and that the account is approved. After it, the API adds
one line to the usage log. Accounts, clinics, logins and the log are in the database. A scan is kept only if a
doctor or radiologist saves it to a patient, as pictures inside the finished PDF report.

Each part has one job and a fixed input and output, so one part can change without breaking the rest:

- `run_pipeline(image)` holds the model flow and knows nothing about HTTP.
- The API only validates, calls the pipeline and formats the reply.
- Who may do what is decided in one file, `backend/services/access.py`.
- The frontend only talks to the API.
- Training and the API share one preprocessing module. If they differed, the model would see different
  images in the demo than in training.

**Scans from an MRI machine** (off unless `DICOM_PORT` is set):

```mermaid
flowchart LR
    M[MRI machine] -->|slices over DICOM| R[Receiver]
    R -->|receiver name| C[Which clinic?]
    C --> P[Same models as above]
    P --> I[Clinic inbox, best slice only]
    I --> D[Doctor checks and saves]
    D --> H[Patient record and PDF]
```

## 4. Main choices and what they cost

| Choice | Why | Cost |
|---|---|---|
| Classifier first, then U-Net | Simple, saves work when there is no tumor | A wrong "no tumor" hides the outline, so we measure how often that happens |
| Two separate models | Train, test and explain each alone | More memory than one shared model |
| One backend service | Easy to build and deploy alone | Cannot scale each model separately, which a demo does not need |
| SQLite database | Accounts and the log need saving, and one file needs no server | Not made for many writes at once, then PostgreSQL |
| An admin approves accounts | No free service can check a medical or college ID | Someone has to do it by hand |
| Login token in a cookie, checked in the database | Log out works at once, and page scripts cannot steal it | One database lookup per request |
| PDF repeats the analysis | No scan has to be stored | The models run twice |
| Images returned inside JSON | One request gives the full result | Replies are larger |

## 5. What can go wrong?

| Risk | Response |
|---|---|
| Test images also appear in training | Remove near-identical images from training before any run |
| Model learns image size or borders, not tumors | Same preprocessing for all, check Grad-CAM and errors |
| Model learns the kind of scan, not the tumor | Paint over the tumor and see if the answer changes, train with edited images |
| User uploads something that is not an MRI | Basic check plus a low-confidence warning. Neither is perfect |
| Confident wrong answer | Measure calibration and show the demo warning on the page |
| Someone guesses passwords | Slow hash and at most 10 tries a minute |
| Another website sends a request in the user's name | The API refuses requests that come from other websites |
| Patient records leak | Every query is limited to the reader's own clinic, students are refused, and tests check both. The database file is **not encrypted**, so only invented patients may be used |
| Two patients end up in one record | The clinic's patient number decides, and a different name for the same number is refused |
| A prepared DICOM file fills the memory | Image size and zipped files are checked before unpacking |
| A stranger sends scans to the receiver | It is off by default. Each machine has a secret receiver name. DICOM has no encryption, so it belongs only inside a hospital network |
| Many slices raise the chance of a false alarm | The inbox and the report say how many slices were called a tumor, and a doctor decides |
| A log line reveals a patient | Scans and file names are never written to the log |
| Model file missing | API refuses to start with a clear message |

## 6. How to think through any new feature

1. What does the user need, and how will we know it works?
2. What goes in and what comes out?
3. What are two ways to build it, and what does each cost?
4. How can it fail?
5. What is the smallest version we can test?
