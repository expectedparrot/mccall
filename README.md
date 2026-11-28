# McCall

<p align="center">
  <img src="assets/mccall-job-post-artwork.png" width="900" alt="An Expected Parrot reviewing a help-wanted advertisement with a red pencil">
</p>

McCall is a local-first CLI for testing job posts with simulated candidate panels. It builds portable EDSL studies, preserves the provenance of every persona and post, and compares multiple advertisements using the same experimental design.

[Read the worked economist job-post tutorial](https://expectedparrot.github.io/mccall/).

Synthetic responses are diagnostic evidence. They are not measurements of real applicant behavior, representative labor-market estimates, or legal compliance findings.

Planning a study with McCall? Read the [workflow guide](GUIDE.md) before drafting the plan. It is available before installation.

## Quick start

```bash
pip install -e '.[edsl]'

mccall init hiring-study
cd hiring-study

# role.json contains at least {"title": "Backend Engineer"}; it may also
# include responsibilities, required_qualifications, compensation, and other
# private ground-truth fields.
mccall role import ../role.json

mccall post add ../post-a.md --label "Current post"
mccall post add ../post-b.md --label "Concise alternative"
mccall panel preset broad

# Omit --post to include every registered post.
mccall study build --panel broad --post post-a --post post-b \
  --id first-comparison --output first-comparison.jobs.ep
```

`study build` creates `first-comparison.jobs.ep` in the current directory but does not execute it. Run that artifact with `ep`, then ingest the resulting `Results`:

```bash
ep run --jobs first-comparison.jobs.ep --model MODEL \
  --output first-comparison-results.ep
mccall results ingest first-comparison-results.ep --study first-comparison
mccall report build --study first-comparison
```

## Persona provenance

Every persona requires a `source_type`. Recommended values are:

- `synthetic`: deliberately constructed from the role brief or a stress-test design.
- `observed_anonymized`: derived from applicant or employee material with identifying details removed and an appropriate basis for use.
- `research`: derived from a named public dataset or occupational source.
- `manual`: authored by a researcher or hiring team member.

Example:

```json
{
  "name": "Experienced adjacent-industry candidate",
  "source_type": "manual",
  "source_note": "Authored by the recruiting team during study design",
  "traits": {
    "career_situation": "Five years in an adjacent regulated industry",
    "fit": "Meets every required skill but lacks sector-specific experience",
    "decision_style": "Looks for evidence that adjacent experience is valued"
  }
}
```

Add it to an existing panel with:

```bash
mccall panel add-persona persona.json --panel broad
```

Do not place names, contact details, profile URLs, or other direct identifiers in persona traits. Keep raw source material outside `.mccall` and record only the minimum provenance needed to audit the panel.

## Design principles

- Posts are independent variants. A project may test competing drafts, competitor examples used with permission, or revisions over time.
- Candidate-facing simulations see only the job post. The private role brief is retained for later evaluator studies and never silently disclosed to candidates.
- EDSL construction, execution, and results ingestion are separate operations.
- Posts and EDSL artifacts are content-addressed or Git-backed so comparisons can be reproduced.
