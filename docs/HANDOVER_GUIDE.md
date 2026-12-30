# Handover Guide — `islamic-reel-pl` (`hms` / Hadith Motion Studio)

## 1. Quick Start (English + বাংলা)

### Launch Desktop Studio (Dev)
```bash
cd /Users/parvez/CODE/islamic-reel-pl
pnpm dev           # Web preview in browser (http://localhost:1420)
pnpm tauri:dev     # Native macOS desktop window (Tauri 2)
```
> **Sweet Light & Studio Dark Theme:** Top header bar-এর Sun/Moon বোতামে ক্লিক করে সাথে সাথে প্রিমিয়াম **Sweet Light Mode** (default) ও **Studio Dark Mode**-এ সুইচ করতে পারবেন। পাশে **EN / বাংলা** toggle আছে।

### Build Native Apple Silicon `.app` / `.dmg`
```bash
pnpm --filter @islamic-reel-pl/desktop tauri build --target aarch64-apple-darwin
```
(Code signing ও notarization-এর জন্য দেখুন: `docs/RELEASE_SIGNING.md`।)

---

## 2. Environment & Real Keys Setup (`.env.local`)
```bash
cp .env.example .env.local
```
Set your real keys locally (never committed to git):
- `GEMINI_API_KEY` — Primary script writer + `gemini-3.8-flash-tts` (`bn-BD` male Alim)
- `ELEVENLABS_API_KEY` *(optional)* — **Uses `eleven_v3` only**
- `PUBLISHER_WEBHOOK_URL` or `PUBLISHER_CLI_CMD` — Connects `vault/outbox/<job_id>/` to your existing Facebook/YouTube auto-publisher
- `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` *(optional)* — 1-Tap Mobile Approval

Pull local embedding model when ready (for `sqlite-vec` cross-book Bangla/Arabic dedupe):
```bash
ollama pull bge-m3
```
*(You already have `qwen3.5:4b` installed locally!)*

---

## 3. Importing Your First Real Hadith PDF
1. Drop your Bangla/Arabic Hadith PDF into:
   ```text
   ~/Library/Application Support/com.projuktilabs.islamic-reel-pl/vault/books_pdf/
   ```
   অথবা অ্যাপের **Book Library** পেইজে drag-and-drop করুন।
2. Extract & run OCR spike:
   ```bash
   python3 workers/py-ai/pdf_extract.py --pdf "<path-to-pdf>" --pages 1-5
   ```
3. Verify the Hadith inside **Script Approval Studio** (Split-View: original PDF + `grade_source` vs. easy Alim Bangla script).

---

## 4. Daily CLI Commands (`scripts/hms.sh`)
```bash
./scripts/hms.sh doctor               # Full M1 dependency, VideoToolbox, Tesseract & DB check
./scripts/hms.sh bench                # RAM / vm_stat / Ollama idle check
./scripts/hms.sh backup               # WAL checkpoint + online VACUUM INTO + integrity_check
./scripts/hms.sh exclude-cache        # Re-apply Time Machine exclusion to ~/Library/Caches/...
./scripts/hms.sh run-daily --count 2  # Overnight batch trigger (used by macOS launchd plist)
```

---

## 5. Connecting Your Local Auto-Publisher
Every finished job writes an idempotent bundle inside:
```text
~/Library/Application Support/com.projuktilabs.islamic-reel-pl/vault/outbox/<job_id>/
  ├── video_9x16.mp4
  ├── video_16x9.mp4
  ├── thumbnail.jpg
  ├── quote_card.png
  ├── subtitles_bn.srt
  └── publish_meta.json   # Includes idempotency_key + Auto Pinned Comment w/ Arabic & grade_source
```
- **Webhook Mode:** Configure `PUBLISHER_WEBHOOK_URL` inside **Settings** (strictly scoped localhost allowed by Tauri CSP).
- **CLI Mode:** Configure `PUBLISHER_CLI_CMD` inside **Settings**.
- **Duplicate Protection:** SQLite `publish_attempts` table locks `idempotency_key` so retries never double-post.
