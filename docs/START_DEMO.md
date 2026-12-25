# NeuroScanDX: start and show the demo

This guide starts the project on Shoyal's laptop and shows it in about 8 minutes. Every command works exactly
as written. There is nothing to replace.

> NeuroScanDX is an academic demo, not a diagnostic tool. Use only the invented patients.

## 1. Before you leave home

- Charge the laptop and bring the charger. No internet is needed for the demo.
- Start the demo once and log in, so that you know your password works.
- Remember the admin email and password. They are not written in this guide.

## 2. Start

Open the folder `D:\NeuroScanDX` and double-click **start_demo.bat**. Or open PowerShell and run these two lines:

```powershell
cd D:\NeuroScanDX
```

```powershell
.\start_demo.bat
```

Two more windows open. Leave them open, because they are the running app. After about 10 seconds (longer after a
restart) the browser opens http://localhost:5173. If it does not, type that address yourself.

## 3. Fill the site with demo data

Do this about 10 minutes before you present, while the app is running:

```powershell
cd D:\NeuroScanDX
```

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_data
```

It takes about half a minute. At the end it prints **one password for all demo accounts**. Copy it, because it is
shown only once. Lost it? Run the command again. It prints a new password and adds nothing twice.

| Demo account | Who it is |
|---|---|
| `meera@neuroscandx-demo.example` | Doctor who manages Sunrise Demo Clinic, which has the MRI machine |
| `ravi@neuroscandx-demo.example` | Radiologist in the same clinic |
| `arjun@neuroscandx-demo.example` | Doctor who manages another clinic |

## 4. Show it, about 8 minutes

| Step | What to do | What to say |
|---|---|---|
| 1. Home and About | Open the home page, then **About** | It names the tumor type, outlines the tumor and shows a heatmap. We also publish where it fails: 16 of 860 tumors were missed |
| 2. Admin | Log in with your admin account. Open **Admin**, then **Approvals**. Approve Hilltop Demo Clinic and Farah Demo | Nobody can analyze a scan before a person has checked them |
| 3. Switch account | Click **Log out**. Log in as `meera@neuroscandx-demo.example` | Each clinic sees only its own patients |
| 4. Analyze | Open **Analyze**, click **Choose a scan** and pick `asha_2026.dcm` from `D:\NeuroScanDX\data\demo_dicom` | This is DICOM, the format of MRI machines. The patient form fills itself |
| 5. Result | Switch **Tumor outline**, **Heatmap** and **Tumor box** on and off | The outline shows where the tumor is. The heatmap only shows what influenced the answer |
| 6. Report | Click **Save report**, then **Download patient report** | The PDF names the patient, the doctor who recommended the scan and the person who analyzed it |
| 7. History | Open **Patients**, then **Asha Sample** (number DEMO-001) | Old reports stay, and each new report lists the earlier results |
| 8. MRI machine | Open **My clinic**, click **Send a test scan**, then open **Analyze** and click **Open** beside Demo Patient | The scan came through the same network language as real machines. A doctor still has to check and save it |

**Say this openly:** the patients are invented. The scans are from the public BRISC 2025 dataset, and the scans in
one demo record come from different people. The MRI machine is simulated. We have not tested a real one.

In step 2, the clinic and Farah are only waiting the first time. If saving in step 6 says that the scan is already saved, you did this step before. Open the record under
**Patients** instead, or use `asha_2025.dcm`.

## 5. Stop

Close the two windows: **NeuroScanDX API** and the one that says **VITE**. Accounts and patients stay saved.

## 6. If something goes wrong

| Problem | What to do |
|---|---|
| The page does not open | Close both windows and double-click `start_demo.bat` again |
| "Can't reach the server" | The API window is closed or still loading. Wait a minute, then start again |
| "Port 5173 is already in use" | Another copy is running. Close its window, or restart the laptop, and start again |
| You were logged out | Normal. A login ends after 12 hours |
| "Too many attempts" | Wait one minute, then log in again |
| You forgot the admin password | Run `.\.venv\Scripts\python.exe -m scripts.create_admin` and make a second admin with a different email. The password stays invisible while you type |
| "Send a test scan" is missing | Start the app with `start_demo.bat`, and log in as Meera, not as admin |
| The starter itself fails | See "Start by hand" below |

### Start by hand

Open one PowerShell window and run these three lines:

```powershell
cd D:\NeuroScanDX
```

```powershell
$env:DICOM_PORT = "11112"
```

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000
```

Open a second PowerShell window and run these two lines. Then open http://localhost:5173.

```powershell
cd D:\NeuroScanDX\frontend
```

```powershell
npm.cmd run dev
```

## 7. Remove the demo data

Only when you no longer need it. It deletes the demo clinics with everything saved in them. Your own account
stays.

```powershell
cd D:\NeuroScanDX
```

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_data --remove
```
