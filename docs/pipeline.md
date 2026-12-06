# Question import pipeline

```mermaid
flowchart LR
 A[Acquire CSV or reviewed Trivia items] --> B[Validate types and ranges]
 B -->|invalid| X[Failed run with reasons]
 B -->|valid| C[Clean formats and duplicates]
 C --> D[Process owner and active state]
 D --> E[(Store question records)]
 E --> F[Serve API and Pipeline page]
```

The runner stores a private report with stage status, records in/out, milliseconds and rejection reasons. Invalid rows stop the run before storage; duplicate prompts are removed with reasons. The Model stage is omitted because this is not an ML project. `leaf_count` recursively summarizes topic/difficulty groups in successful runs.
