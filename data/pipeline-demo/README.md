# Folio pipeline demonstration CSV files

Sign in as instructor01@example.test (or another instructor), open Pipeline,
choose a CSV, then select Run CSV pipeline. Use the same account and the order
below for the expected results. Each file contains 20 data rows plus its header.
The first five files contain new prompts distinct from the original seeded bank.

| File | Demonstrates | Expected first-run result |
|---|---|---|
| 01_valid_arithmetic.csv | Successful acquisition through storage and serving | 20 imported |
| 02_valid_string_slices.csv | A second topic and A-D answer positions | 20 imported |
| 03_valid_modulo.csv | Another complete successful run | 20 imported |
| 04_clean_whitespace_and_case.csv | Trimming fields, lowercase answer letters, consistent topic spelling | 20 imported under Demo cleanup |
| 05_remove_duplicate_prompts.csv | 15 distinct prompts plus 5 case/whitespace variants | 15 imported, 5 duplicate rejections in Clean |
| 06_reject_missing_prompt.csv | Required question prompt missing on CSV line 9 | Validate fails; no questions imported |
| 07_reject_invalid_difficulty.csv | Invalid expert difficulty on CSV line 13 | Validate fails; no questions imported |
| 08_reject_missing_answer_column.csv | Required answer header missing | Acquire fails; no questions imported |

For successful files, show all six stages: Acquire, Validate, Clean, Process,
Store, Serve. File 05 completes with five logged duplicate rejections; it is not
a validation failure. Invalid files stop at the failing stage and create a failed
pipeline report without adding question records, even though other rows are valid.

Upload file 01 again to show existing-bank duplicate detection: Clean fails with
no new questions and no duplicate insertion. Other successful files also behave
this way on repeat upload to the same account. A new instructor account starts
with a separate bank. Do not expect original import counts on repeated uploads.

These are real imports if you upload them; they add 95 questions total across
the first five files. Generated CSVs were verified locally in a temporary test
database; no files have been uploaded to the live site automatically.

To regenerate and verify:

```powershell
cd F:\Desktop\activities\cs_py
.\.venv\Scripts\python.exe -m scripts.build_pipeline_demos
```

verification.json records the expected results from the actual pipeline.
