# Presentation rehearsal (10–15 minutes + 5–10 minutes Q&A)

## Problem and users

Explain the problem, objectives and both roles. Show the real workflow, not just the landing screen.

## Architecture

Open /architecture. Trace identity, frontend, backend, database and external API. Explain simulated versus inactive services.

## Live workflow

Register a local study user, log in, create/edit a record, reject invalid input, show role isolation and archive/delete behavior.

## External integration and pipeline

Run Open Trivia preview → review → pipeline import. Show each stage and run log.

## Tests and local setup

Run python -m unittest discover -s tests -v; pip list; python -m pipeline.run. Explain a negative and boundary test.

## Before and after

Open /compare. Explain an actual baseline contract failure and the engineered fix.

## Repository and contributors

Show feature branches, actual commits and reviews. Disclose AI assistance and do not claim contributions that have not happened.

## Defense practice

Each member explains one part written by another member. Answer without AI or teammate assistance.

Group: James Patrick Cabaluna, Carl Justen Earl Sison, Kyerbie Adam Bautista. Assign actual speaking parts before the defense. Rehearse twice with a timer.

## Proposed speaking assignment (confirm as a group)

James: problem/users and external integration. Carl: architecture, tests and local setup. Adam: main workflow and comparison. All members: repository and Q&A. These speaking assignments do not claim authorship of features.
