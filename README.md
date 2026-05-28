# Audio Transcription Pipeline

A Python-based audio transcription pipeline that validates audio files, transcribes speech to text using AssemblyAI, and returns timestamped segments.

---

## Project Structure

```
transcription_pipeline/
├── audio_input_service.py              # Part 1a – File validation layer
├── transcription_service.py            # Part 1b – Speech-to-text via AssemblyAI
├── timestamped_transcription_service.py # Part 1c – Transcription with timestamps
├── requirements.txt                    # Python dependencies
└── README.md                           # This file
```

---

## Part 1: Transcription Pipeline

### How It Works

The pipeline is split into three progressive services, each building on the last.

#### 1. Audio Input Service (`audio_input_service.py`)

This is a simple validation layer that acts as a gatekeeper for the pipeline.

- Checks whether the file actually exists on disk
- Checks the file extension against a whitelist: `.wav`, `.mp3`, `.m4a`, `.flac`
- Returns a structured response with `status: success` or `status: error`
- Prevents wrong or unsupported input from entering the processing pipeline

**Why this matters:** Without this layer, the transcription API would receive bad input and return confusing errors. Validating early gives clear, actionable feedback.

#### 2. Transcription Service (`transcription_service.py`)

Extends the validation logic and adds actual speech-to-text transcription using the AssemblyAI API.

- Validates the audio file using the same extension/existence checks
- Sends the file to AssemblyAI's transcription endpoint
- Returns the full transcribed text as a string
- Catches and returns any API errors gracefully

**How different audio formats are handled:**
Different audio formats are handled by validating the file extension (wav, mp3, m4a, flac) before processing. All supported formats pass through the same whitelist check. After validation, the same transcription flow is used for all formats since AssemblyAI automatically handles different audio encodings internally. If a format is not in the allowed list, the request is rejected early to avoid processing errors downstream.

#### 3. Timestamped Transcription Service (`timestamped_transcription_service.py`)

The most complete service — validates the file, transcribes it, and returns the result broken into segments with start and end timestamps per utterance.

- Validates and accepts the audio file
- Uses `aai.TranscriptionConfig()` for transcription settings
- Iterates over `result.utterances` to extract per-segment timestamps
- Returns a list of segments, each with `start`, `end`, and `text` fields

**Example output:**
```json
{
  "status": "success",
  "segments": [
    { "start": 0, "end": 3200, "text": "Hello, welcome to the demo." },
    { "start": 3500, "end": 7100, "text": "This is the transcription pipeline." }
  ]
}
```

---

## Setup and Usage

### Prerequisites

- Python 3.8+
- An AssemblyAI API key (get one free at https://www.assemblyai.com)

### Installation

```bash
pip install -r requirements.txt
```

### Running the services

**Validate only:**
```bash
python audio_input_service.py
```

**Transcribe audio:**
```bash
# Edit the API_KEY and audio_file variables in the script first
python transcription_service.py
```

**Transcribe with timestamps:**
```bash
# Edit the API_KEY and audio_file variables in the script first
python timestamped_transcription_service.py
```

Replace `YOUR_ASSEMBLYAI_API_KEY` with your actual key and update the audio file path before running.

---

## Part 2: System Design

> No implementation required — design thoughts below.

### How would you handle concurrent uploads?

For concurrent uploads, I would use an async task queue like **Celery with Redis** as the broker. When a user uploads an audio file, the API immediately accepts the file, saves it to storage, and pushes a transcription job onto the queue. This returns a `job_id` to the user right away without blocking.

Workers pick up jobs from the queue and process them independently. Multiple workers can run in parallel, so many uploads can be transcribed at the same time without blocking each other. The queue also acts as a buffer — if AssemblyAI has rate limits, the queue absorbs the backlog and retries as capacity becomes available.

For the upload endpoint itself, I would use an async web framework like **FastAPI** with `async def` route handlers so the server can accept many uploads simultaneously without being blocked by I/O.

### How would you store audio and transcripts?

**Audio files:** Store raw audio in **cloud object storage** (AWS S3, Google Cloud Storage, or Azure Blob). These services are cheap, scalable, and designed for large binary files. Each file gets a unique key (e.g., `uploads/{user_id}/{job_id}.mp3`). Files can be set to auto-delete after a retention period to control storage costs.

**Transcripts:** Store transcription results in a **relational database** (PostgreSQL). A `transcriptions` table would hold:

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| job_id | UUID | Links to the upload job |
| user_id | UUID | Owner of the transcription |
| audio_url | TEXT | S3/GCS path to the audio file |
| status | TEXT | pending / processing / completed / failed |
| transcript_text | TEXT | Full transcribed text |
| segments | JSONB | Timestamped segments array |
| created_at | TIMESTAMP | When the job was created |
| updated_at | TIMESTAMP | Last status update |

Using JSONB for segments allows flexible querying while keeping the schema simple.

### How do you retry or recover failed transcriptions?

Retries are handled at the **task queue level**. If a Celery worker fails to transcribe a file (network error, API timeout, AssemblyAI outage), the task is automatically retried with **exponential backoff** — for example: retry after 10s, then 30s, then 2 minutes. A max retry limit (e.g., 3 attempts) prevents infinite loops.

The database record tracks status throughout: `pending → processing → completed` or `failed`. If all retries are exhausted, status is set to `failed` with the error message logged. An admin can then manually re-queue failed jobs.

For AssemblyAI-specific failures, I would also check the AssemblyAI job status via their API on a polling loop, since their API is async by nature — the file is submitted and then polled until the result is ready.

Dead-letter queues (DLQ) in Redis/RabbitMQ can capture permanently failed jobs for investigation without losing them.

### How would you expose this as an API?

I would build a **REST API using FastAPI** with the following endpoints:

```
POST   /upload              # Accept audio file, return job_id
GET    /transcription/{id}  # Poll for result by job_id
GET    /transcriptions      # List all jobs for authenticated user
DELETE /transcription/{id}  # Delete a job and its audio file
```

**Upload flow:**
1. `POST /upload` receives the audio file (multipart form-data)
2. Validates format (same extension whitelist)
3. Saves to S3 and creates a DB record with `status: pending`
4. Pushes job to Celery queue
5. Returns `{ job_id: "...", status: "pending" }`

**Polling flow:**
1. Client calls `GET /transcription/{job_id}` repeatedly
2. Returns current status and result when ready

**Authentication:** JWT tokens for user identification. Each user can only access their own jobs.

**Rate limiting:** Limit uploads per user per minute using Redis-based counters to prevent abuse.

**API documentation** is automatically generated by FastAPI at `/docs` (Swagger UI).

---

## Key Design Decisions

- **AssemblyAI over self-hosted models:** AssemblyAI handles multiple audio formats, speaker diarization, and timestamp extraction out of the box. Building this in-house would require significant ML infrastructure. Using a managed API lets the pipeline stay focused on orchestration.

- **Separation of concerns:** Each service file has one responsibility. Validation is separate from transcription, which is separate from timestamp extraction. This makes the code easy to test, extend, and debug.

- **Whitelist over blacklist for formats:** Allowing only known-good formats (wav, mp3, m4a, flac) is safer than blocking known-bad ones. New unsupported formats fail safely with a clear error.

- **Structured error returns:** Every function returns a dict with a `status` key. This makes error handling consistent and predictable across the pipeline.
