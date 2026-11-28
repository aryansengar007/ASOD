<div align="center">

<!-- ╔══════════════════════════════════════════════════════════════╗ -->
<!--                   ANIMATED WAVE HEADER                         -->
<!-- ╚══════════════════════════════════════════════════════════════╝ -->

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0f172a,40:1e3a5f,80:1d4ed8,100:3b82f6&height=220&section=header&text=Assignment%20Similarity%20and%20Overlap%20Detector&fontSize=28&fontColor=ffffff&fontAlignY=38&desc=NLP-Powered%20Textual%20Overlap%20Detection%20for%20Academic%20Review&descSize=15&descAlignY=60&animation=fadeIn" width="100%"/>

<!-- ╔══════════════════════════════════════════════════════════════╗ -->
<!--                  ANIMATED TYPING TAGLINE                       -->
<!-- ╚══════════════════════════════════════════════════════════════╝ -->

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&size=18&duration=2800&pause=900&color=60A5FA&center=true&vCenter=true&width=780&lines=Compare+2%E2%80%9310+Documents+for+Textual+Overlap+%F0%9F%93%84;Exact+and+Near-Copy+Token+Sequence+Alignment;difflib+SequenceMatcher+%7C+Unicode+NFKC+Normalization;FastAPI+%2B+Python+3.13+%7C+99+Tests+Passing+%E2%9C%85;PAN-PC-11+Benchmark+%7C+49%2C620+Overlap+Annotations" alt="Typing SVG"/>

<br/>

<!-- CTA BUTTONS -->
[![GitHub Repo](https://img.shields.io/badge/💻%20Source%20Code-GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/aryansengar007/ASOD)
[![Tests](https://img.shields.io/badge/Tests-99%20Passed-10b981?style=for-the-badge&logo=pytest&logoColor=white)](https://github.com/aryansengar007/ASOD)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-f59e0b?style=for-the-badge)](LICENSE)

<br/>

<!-- ANIMATED SKILL ICONS -->
<img src="https://skillicons.dev/icons?i=python,fastapi,html,css,js&theme=dark&perline=5" />

<br/><br/>

![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/difflib-Token%20Alignment-3776AB?style=flat-square&logo=python&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-TF--IDF-F7931E?style=flat-square&logo=scikitlearn&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-99%20Tests-0A9EDC?style=flat-square&logo=pytest&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-Numerics-013243?style=flat-square&logo=numpy&logoColor=white)

</div>

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

> ⚠️ **Decision-Support Tool Only:** ASOD surfaces textual evidence for human reviewers. It does **not** make automated decisions about plagiarism or academic misconduct. A detected match is an indication of similarity — not proof.

<br/>

## 📖 Overview

**Assignment Similarity and Overlap Detector (ASOD)** is an academic NLP project that compares submitted documents, identifies potentially shared text, and presents passage-level evidence for human review.

The system focuses on **textual overlap detection** — not plagiarism judgement. Upload 2–10 documents, and ASOD returns matching passages, token counts, similarity values, and character offsets to help reviewers make informed decisions.

<br/>

<div align="center">

| 📄 2–10 Documents | 🔍 Exact Overlap | 🔄 Near-Copy Detection | 📊 Passage Evidence |
|:---:|:---:|:---:|:---:|
| TXT and DOCX formats | Verbatim token match | Edited copy detection | Offsets and similarity values |

</div>

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 🖥️ Dashboard Preview

<div align="center">

<img src="assets_readme/hero.png" alt="ASOD Dashboard Preview" width="90%" style="border-radius: 12px;"/>

*ASOD browser-based comparison dashboard — upload documents and inspect matching passages with offsets and similarity scores.*

</div>

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## ✨ Features

<details>
<summary><strong>📄 Live Document Comparison — click to expand</strong></summary>
<br/>

| Feature | Detail |
|:---|:---|
| Multi-document upload | Compare **2–10 documents** in one session |
| Supported formats | `.txt` and `.docx` |
| Upload size limit | **10 MB per file** |
| Pairwise comparison | Every unique pair is compared |
| Exact match detection | Verbatim shared token sequences |
| Near-copy detection | Regions with limited insertions, deletions, or substitutions |
| Evidence output | Matching passages, token counts, similarity values, source/target character offsets |
| Browser interface | Results displayed in a live web UI |

</details>

<details>
<summary><strong>🔤 Text Processing and Matching — click to expand</strong></summary>
<br/>

| Feature | Detail |
|:---|:---|
| Format extraction | TXT and DOCX text extraction |
| Normalization | Unicode **NFKC** normalization + case folding |
| Alignment algorithm | Python `difflib.SequenceMatcher` with `autojunk=False` |
| Offset preservation | Evidence traceable back to extracted document text |

</details>

<details>
<summary><strong>🔬 Research and Benchmark Components — click to expand</strong></summary>
<br/>

| Component | Detail |
|:---|:---|
| Corpus | **PAN-PC-11** plagiarism-detection benchmark |
| Retrieval method | TF-IDF-based document and passage retrieval experiments |
| Separation | Offline corpus experiments are **separate** from the live workflow |

> ⚠️ The PAN-PC-11 retrieval prototype is research work. Exhaustive passage-level validation and test-split evaluation have not been completed — no final retrieval precision, recall, MRR, F1, or overall accuracy is claimed.

</details>

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 🏗️ System Workflow

```text
User selects documents in the browser
                 |
                 v
        FastAPI upload endpoint
                 |
                 v
       File validation and loading
          (TXT / DOCX)
                 |
                 v
       Text extraction and tokenization
                 |
                 v
       Pairwise document comparison
                 |
                 v
       Exact and near-copy alignment
                 |
                 v
     Evidence, counts, similarity, offsets
                 |
                 v
       Results displayed in the UI
```

> The PAN-PC-11 retrieval and evaluation pipeline is a **separate offline workflow** — it is not required for ordinary live document comparisons.

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 🛠️ Tech Stack

<div align="center">

<img src="https://skillicons.dev/icons?i=python,fastapi,html,css,js&theme=dark" />

<br/><br/>

| Area | Technologies |
|:---:|:---|
| 🐍 **Language** | Python 3.13 |
| ⚙️ **API / Backend** | FastAPI + Uvicorn |
| 📄 **Document Processing** | python-docx |
| 🔤 **Text Matching** | Python `difflib`, Unicode NFKC normalization |
| 📊 **Numerical and Retrieval** | NumPy, SciPy, scikit-learn (TF-IDF) |
| 🌐 **Frontend** | HTML, CSS, JavaScript |
| 🧪 **Testing** | pytest |
| 📚 **Benchmark Corpus** | PAN-PC-11 |

</div>

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 📁 Project Structure

```text
ASOD/
├── 📂 frontend/                 # Browser interface and static assets
├── 📂 src/
│   ├── 📂 api/                  # FastAPI application and routes
│   ├── 📂 preprocessing/        # Document loading and text extraction
│   ├── 📂 overlap/              # Token alignment and pairwise comparison
│   └── 📂 similarity/           # TF-IDF retrieval and PAN experiments
├── 📂 tests/                    # Automated tests (99 passing)
├── requirements.txt             # Python dependencies
├── README.md
└── PROJECT_COMPLETION_REPORT.md
```

> Additional research data, generated indexes, checkpoints, and local corpus files may be stored outside the repository. They are not required to run the live comparison application.

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 📦 Requirements

<div align="center">

| Requirement | Detail |
|:---:|:---|
| 🖥️ OS | Windows, macOS, or Linux |
| 🐍 Python | **3.13** (development environment) |
| 🔧 Git | Optional — for cloning the repository |

</div>

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 🚀 Setup

### 1. Clone the Repository

```bash
git clone https://github.com/aryansengar007/ASOD.git
cd ASOD
```

### 2. Create a Virtual Environment

**Windows PowerShell:**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, run first:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## ▶️ Run the Application

From the repository root with the virtual environment activated:

```bash
python -m uvicorn src.api.main:app --reload
```

Open in your browser:

```
http://127.0.0.1:8000
```

Stop the server with `Ctrl+C`.

<br/>

## 🧪 Run Tests

```bash
python -m pytest tests/ -v
```

<div align="center">

| Test Status | Count | Date |
|:---:|:---:|:---:|
| ✅ Passed | **99** | 28 November 2026 |
| ❌ Failed | 0 | — |

</div>

> ℹ️ This confirms automated tests passed in the recorded environment. It is not a measurement of detection accuracy on arbitrary documents.

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 📋 How to Use

```
1. Start the application
2. Open http://127.0.0.1:8000
3. Select between 2 and 10 TXT or DOCX documents
4. Submit the documents for comparison
5. Review document-pair results and inspect matching regions
6. Use passages and offsets as supporting evidence — not as a final verdict
```

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 🔬 Detection Methodology

<div align="center">

| Method | Description |
|:---:|:---|
| **Exact Overlap** | Normalized token sequences — surfaces verbatim or unchanged reused text via contiguous matching blocks |
| **Near-Copy Overlap** | Groups matching blocks satisfying grouping/region criteria — surfaces edited copies with limited insertions or deletions |
| **Character Offsets** | Evidence offsets refer to positions in ASOD-extracted text — not original DOCX byte offsets or page coordinates |

</div>

> ℹ️ Near-copy detection is a **lexical heuristic**, not a semantic language model. A similarity value describes the matched region under the implemented scoring rule — it is not the probability that plagiarism occurred.

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 📚 PAN-PC-11 Research Data

<div align="center">

| Dataset Item | Count |
|:---:|:---:|
| Total Documents | **19,083** |
| Suspicious Documents | 11,093 |
| Source / Reference Documents | 7,990 |
| Document Pairs | 17,674 |
| Valid Overlap Annotations | **49,620** |

</div>

**Protocol A Split:**

| Split | Suspicious Docs | Reference Docs |
|:---:|:---:|:---:|
| Training | 7,765 | 7,990 (shared) |
| Validation | 1,664 | 7,990 (shared) |
| Test | 1,664 | 7,990 (shared) |

> ⚠️ Corpus, generated indexes, and checkpoints are **not bundled** with the repository. Reproduce research experiments by obtaining the dataset from its official source, following its terms, and configuring paths for your machine.

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## ⚠️ Scope and Limitations

| # | Limitation |
|:---:|:---|
| 01 | Live application supports **TXT and DOCX only** — no PDF or OCR |
| 02 | Matching is **lexical** — semantic paraphrase detection is not implemented |
| 03 | **Cross-language** plagiarism detection is not implemented |
| 04 | **AI-generated-text detection** is a separate problem and is not implemented in this version |
| 05 | TF-IDF retrieval is a **research prototype** — not integrated into the live comparison workflow |
| 06 | PAN-PC-11 passage-level validation and test evaluation are **incomplete** |
| 07 | No overall accuracy, precision, recall, F1, or retrieval score is claimed for the complete system |
| 08 | Common phrases, short matches, quotations, templates, and coincidental overlap require human interpretation |

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 🛡️ Responsible Use

ASOD is an academic prototype and **decision-support tool**.

A detected match is an indication of textual similarity — **not proof of plagiarism**. Reviewers should inspect original documents, matching context, quotations, citations, assignment instructions, and other relevant evidence before reaching any conclusion.

> ❗ Do not use ASOD as the sole basis for disciplinary or academic-integrity decisions.

<br/>

## 📄 License

This project is released under the **MIT License**. See [`LICENSE`](LICENSE) for the full license text.

<br/>

<!-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ WAVE DIVIDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━ -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=2,4,8,12,24&height=2" width="100%"/>

<br/>

## 👨‍💻 Author

<div align="center">

### Aryan Sengar

🌍 Gurgaon, India

<br/>

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/aryan-sengar-786b96290/)
[![GitHub](https://img.shields.io/badge/GitHub-aryansengar007-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/aryansengar007)
[![Repository](https://img.shields.io/badge/Repo-ASOD-1d4ed8?style=for-the-badge&logo=github&logoColor=white)](https://github.com/aryansengar007/ASOD)

</div>

<br/>

<!-- ╔══════════════════════════════════════════════════════════════╗ -->
<!--                   ANIMATED WAVE FOOTER                         -->
<!-- ╚══════════════════════════════════════════════════════════════╝ -->

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0f172a,40:1e3a5f,80:1d4ed8,100:3b82f6&height=130&section=footer&animation=fadeIn" width="100%"/>

<div align="center">

© 2025 **Aryan Sengar** — All Rights Reserved. Unauthorized copying is strictly prohibited.

<br/>

*If you found this project helpful, consider leaving a* ⭐ *— it means a lot!*

</div>
