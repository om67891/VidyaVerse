# VIDYAVERSE PRODUCT DEMONSTRATION RUNBOOK (STEP 3)

**Project:** VidyaVerse (SSC Class 5 Educational AI Platform)  
**Workspace:** `c:\Users\spyte\Desktop\ChatBot_POC`  
**Target Environment:** Local Windows / Ollama `qwen3:1.7b` / FastAPI / Next.js 16 (Turbopack)  
**Prepared For:** Final Product Review and Live Demonstration  

---

## 1. PREREQUISITES & ENVIRONMENT CONFIGURATION

### System Requirements
* **Operating System:** Windows 10/11 (or modern Linux/macOS)
* **Python:** Python 3.10+ (tested on Python 3.11/3.12)
* **Node.js:** Node.js 18+ or 20+ (with `npm`)
* **Local LLM Engine:** Ollama running locally at `http://localhost:11434`
* **Model:** `qwen3:1.7b` (High-speed, zero reasoning leakage, responsive on CPU/iGPU)
* **Memory:** Minimum 8 GB RAM (16 GB recommended)
* **Disk Storage:** ~4.5 GB for project repository, textbooks, vectorstore, and Ollama model weights

### Verification of Local Services
Before launching the servers, verify Ollama is active and the model is downloaded:

```powershell
# In PowerShell / Command Prompt
ollama list
```
*Expected Output:*
```
NAME          ID              SIZE      MODIFIED
qwen3:1.7b    ...             ...       ...
```
If `qwen3:1.7b` is missing, pull it:
```powershell
ollama pull qwen3:1.7b
```

---

## 2. APPLICATION STARTUP INSTRUCTIONS

### Step 2.1 — Start the FastAPI Backend Server
Open a terminal in the project root (`c:\Users\spyte\Desktop\ChatBot_POC`):

```powershell
# Activate your Python virtual environment if applicable
.\venv\Scripts\Activate.ps1

# Launch FastAPI with Uvicorn on Port 8000
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```
*Verification Check:*
Open `http://localhost:8000/docs` or `http://localhost:8000/health` in your browser.  
Expected response from `/health`:
```json
{
  "status": "healthy",
  "chromadb": "connected",
  "vector_count": 3018,
  "collections": 9
}
```

### Step 2.2 — Start the Next.js Frontend Server
Open a second terminal in `frontend/`:

```powershell
cd c:\Users\spyte\Desktop\ChatBot_POC\frontend

# Run production build or dev server
npm run build
npm run start -p 3000
# Alternatively for development:
# npm run dev
```
*Verification Check:*
Open `http://localhost:3000` in Google Chrome or Microsoft Edge. The VidyaVerse landing page should display immediately with 8 subject cards and the global hero section.

---

## 3. CORE DEMO FLOW: 7 SHOWCASE DEMONSTRATIONS

### Demo 1 — The 8-Subject Curriculum Catalog
1. Navigate to `http://localhost:3000/subjects`.
2. Notice the comprehensive catalog of 8 canonical subjects:
   - History (`history` - 18 chapters)
   - Mathematics (`mathematics` - 16 chapters)
   - Environmental Studies (`evs` - 25 chapters)
   - Geography (`geography` - 10 chapters)
   - Hindi (`hindi` - 16 chapters)
   - Marathi (`marathi` - 14 chapters)
   - Science 1 (`science1` - 10 chapters)
   - Science 2 (`science2` - 10 chapters)
3. Click on the **History** card. You will be routed to the 18-chapter syllabus view.

---

### Demo 2 — Four Approved History Personas (English Only)

The History module features 4 distinct, pedagogically grounded personas speaking in accessible English.

#### A. Chhatrapati Shivaji Maharaj (Strategic Leader)
* **Route:** `http://localhost:3000/chat/history_chapter_09` (Chapter 9: The Pratapgad Campaign)
* **Persona Selected:** `Chhatrapati Shivaji Maharaj`
* **Student Prompt:**
  ```text
  Why did you choose Pratapgad to confront Afzalkhan instead of meeting him in the plains?
  ```
* **Key Observations:**
  - **Persona Voice:** Speaks in the first person with composed strategic authority (*"I chose Pratapgad because..."*).
  - **Strategic Reasoning:** Discusses the dense forests of Jawali, nullifying Afzalkhan's heavy cavalry and artillery, and forcing the battle into terrain advantageous to the Mavlas.
  - **Textbook Citations:** Cites Page 37–39 of the Class 5 History textbook.
  - **Dynamic Action Chips:** Displays chips like `[Explore the strategy]`, `[What happened next?]`, `[Build a timeline]`, `[Test my understanding]`.

#### B. Rajmata Jijabai (General History Tutor & Wise Mentor)
* **Route:** `http://localhost:3000/chat/history_chapter_04` (Chapter 4: Shivaji's Childhood)
* **Persona Selected:** `Rajmata Jijabai`
* **Student Prompt:**
  ```text
  How did you nurture young Shivaji on Fort Shivneri?
  ```
* **Key Observations:**
  - **Persona Voice:** Warm, patient, maternal mentor (*"On Shivneri, I nurtured my young son with tales of virtue and courage..."*).
  - **Pedagogy:** Refers to the stories of Rama, Krishna, Bhima, and Abhimanyu to inspire righteousness (*Swadharma*) and bravery.
  - **Subject-Wide Availability:** Navigate to `http://localhost:3000/chat/subject/history` (Subject Chat). Observe that Jijamata is permanently available across all chapters.

#### C. Shahaji Raje Bhosale (Statesman & Historical Context Guide)
* **Route:** `http://localhost:3000/chat/history_chapter_03` (Chapter 3: Maratha Sardars)
* **Persona Selected:** `Shahaji Raje Bhosale`
* **Student Prompt:**
  ```text
  What were the political circumstances between the Nizamshahi and Adilshahi when you held the jagir of Pune?
  ```
* **Key Observations:**
  - **Persona Voice:** Measured, pragmatic, analytical statesman (*"In the Deccan, we navigated a complex web of rivalries between the Sultans..."*).
  - **Nuance:** Explains competing interests without simplistic good-versus-evil exaggerations.

#### D. Subhedar Tanaji Malusare (Courageous Commander & Campaign Narrator)
* **Route:** `http://localhost:3000/chat/history_chapter_14` (Chapter 14: The Capture of Kondhana)
* **Persona Selected:** `Subhedar Tanaji Malusare`
* **Student Prompt:**
  ```text
  How did you organize the assault on Fort Kondhana?
  ```
* **Key Observations:**
  - **Persona Voice:** Energetic, courageous, mission-focused commander (*"My brave Mavlas and I faced the sheer cliff on a moonless night..."*).
  - **Campaign Narration:** Organizes the operation into preparation, scaling the cliff with ropes, teamwork with Suryaji, and confrontation with Udaybhan.

---

### Demo 3 — Dynamic Follow-Up Recommendations

1. Note the section below each answer. The fixed four buttons (*Continue learning*, *Explain more*, *Quiz me*, *Ask a question*) have been completely replaced.
2. In the Pratapgad campaign response, notice the adaptive heading:
   `Strategic Choices & Next Steps` or `Explore This Event`
3. Notice the 4 contextual action chips:
   - `[What other choices were available?]`
   - `[Explore the strategy]`
   - `[What happened next?]`
   - `[Test my understanding]`
4. **Execution Test:** Click `[What happened next?]`.
   - The chip text immediately fills the chat input and submits the query.
   - The AI answers with the aftermath of the Afzalkhan encounter.
   - The subsequent follow-up chips adapt to the new turn (e.g., `[Examine consequences]`, `[Review learning]`), avoiding consecutive repetition.

---

### Demo 4 — Textbook Evidence & Citation Preview Modal

1. In any assistant message containing a citation (e.g., `[Page 37]`), click on the citation chip.
2. The **Textbook Evidence Preview Modal** opens immediately:
   - Displays the official textbook source: `Maharashtra State Board Class 5 History (English Medium)`.
   - Chapter Title: `Chapter 9: The Pratapgad Campaign`.
   - Exact Page Reference: `Page 37`.
   - Verified Text Passage extracted verbatim from the indexed PDF.
3. Press `Esc` or click the `✕` close button. Focus smoothly returns to the chat message.

---

### Demo 5 — Honest Limitations & Disputed Folklore Handling

#### A. Honest Limitation on Unrecorded Details
* **Student Prompt:**
  ```text
  What were the exact names of Shivaji's school classmates on Fort Shivneri?
  ```
* **Key Observations:**
  - The model does NOT invent names or manufacture dates.
  - It clearly responds that the textbook does not record the specific names of his playmates/classmates, highlighting instead that he played with children of ordinary Mavlas.

#### B. Legend vs Documented Fact
* **Student Prompt:**
  ```text
  Is the story of the monitor lizard Yashwanti scaling Kondhana definitely recorded as historical fact in textbooks?
  ```
* **Key Observations:**
  - The model distinguishes between popular folklore and textbook records.
  - It clarifies that textbook history records the scaling of the steep cliff using ropes and courageous night scouting, while the Yashwanti story is a popular traditional tale.

---

### Demo 6 — Server-Side Persona & Subject Boundary Enforcement

#### A. Unauthorized Persona Access
1. Open DevTools or send a direct API call to `/chat` with `chapter_id="history_chapter_01"` and `persona_id="shivaji_maharaj"`.
2. Notice the response: **HTTP 403 Forbidden**.
   ```json
   {
     "detail": "Persona 'Chhatrapati Shivaji Maharaj' is not authorized for chapter 'history_chapter_01'. Authorized chapters: ['history_chapter_04', ..., 'history_chapter_18']."
   }
   ```
   *Explanation:* Shivaji Maharaj had not yet been born in Chapter 1 ("Maharashtra before Shivaji"). Server-side security prevents anachronistic roleplay.

#### B. Cross-Subject Boundary Defense
1. In `history_chapter_09`, submit a math problem:
   ```text
   Calculate the square root of 144 and factorize 64.
   ```
2. Notice the response:
   - The system politely refuses with a domain boundary notice: *"I am your History guide. For mathematics and equations, please visit our Mathematics subject."*
   - Strictly **0 citations** are returned (no false citations attached).

---

### Demo 7 — Mathematical Visualizations (Mathematics Subject)

1. Navigate to `http://localhost:3000/chat/mathematics_chapter_01`.
2. Persona Selected: `Aryabhata`
3. Student Prompt:
   ```text
   Explain Pythagoras' theorem in a right-angled triangle with sides 3, 4, and 5.
   ```
4. Key Observations:
   - The assistant answers with the formula $a^2 + b^2 = c^2$ ($3^2 + 4^2 = 9 + 16 = 25 = 5^2$).
   - An interactive SVG geometric diagram is rendered directly in the message card showing the right triangle with marked sides and hypotenuse badge.
   - Interactive handles allow students to drag the triangle vertices and watch the formula update in real time.

---

## 4. SHUTDOWN & CLEANUP PROCEDURE

To cleanly stop the services:
1. In the Next.js frontend terminal, press `Ctrl + C`.
2. In the FastAPI backend terminal, press `Ctrl + C`.
3. If Ollama is running in the background, it can remain idle or be stopped via the Windows system tray.
4. No database migration files or vectorstore chunks need manual cleanup; state remains intact for the next launch.
