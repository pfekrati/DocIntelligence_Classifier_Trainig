# Azure Document Intelligence Classifier Training Helper

Automates:
1. Batch layout analysis (`prebuilt-layout:analyzeBatch`) for each document type prefix found in a blob container.
2. Classifier build (`documentClassifiers:build`) using those prefixes.
3. Polling of each asynchronous operation until completion.

## Setup

1. Create a Python virtual environment.
2. Install dependencies:
```powershell
pip install -r requirements.txt
```
3. Copy `.env.example` to `.env` and fill in values:
   - `AZURE_DOCINTEL_ENDPOINT` (your resource endpoint)
   - `AZURE_DOCINTEL_KEY` (subscription key)
   - `AZURE_TRAIN_CONTAINER_URL` (container URL without SAS; must permit listing & reading)
   - `AZURE_RESULT_CONTAINER_SAS_URL` (same container with SAS including write perms for results)
   - `CLASSIFIER_ID` (desired classifier id)

Ensure your container structure:
```
<container>
  IRS-1040-A/train/<files>
  IRS-1040-B/train/<files>
  ...
```
Each top-level prefix with a `train/` subfolder becomes a `docType`.

## Run (Dry Run)
```powershell
python train_classifier.py --dry-run
```

## Run (Execute)
```powershell
python train_classifier.py --classifier-id my_classifier
```

Optional flags:
- `--prefix-filter TAX` (only prefixes containing substring)
- `--fail-fast` (abort if any analyze batch fails)
- `--base-classifier-id existing_classifier` (incremental training)

## How It Works
- Discovers prefixes by scanning blobs whose path matches `Prefix/train/...`.
- Submits batch analysis for each prefix storing output under the same prefix.
- Waits for success/failure, then builds the classifier referencing all prefixes.
- Polls classifier operation until `succeeded` or `failed`.

## Notes
- Polling uses exponential backoff (2s -> up to 15s) with 30 min timeout for batch, 15 min for classifier.
- Results retained for 24h by batch operation endpoint; raw OCR JSON written directly to your result container.
- Keep your key secure; avoid committing `.env`.

## Incremental Training
To extend an existing classifier:
```powershell
python train_classifier.py --base-classifier-id existingClassifierId --classifier-id newClassifierId
```

## Troubleshooting
- Missing environment vars: script raises early with clear error.
- Network / auth errors: HTTP exceptions bubble up with status code.
- No prefixes found: verify blob structure and permissions.

## Future Improvements
- Parallel submission/polling of batch jobs.
- Structured logging (JSON) for automation pipelines.
- Manifest fileList variant if `.jsonl` manifest files are stored.

## License
Internal use example; adapt as needed.
