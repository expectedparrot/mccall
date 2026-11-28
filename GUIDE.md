# McCall workflow guide

Collect the role description and the versions of the job post to compare. Choose a synthetic applicant panel and the outcomes to evaluate (for example, how candidates interpret a requirement). Keep the role, panel and measures fixed across versions.

In an initialized study, register the two texts and choose the same panel for both.

```bash
mccall post add ../post-a.md --label "Current post"
mccall post add ../post-b.md --label "Concise alternative"
mccall panel preset broad
```

Build the comparison as a saved EDSL job and inspect it before execution. Ingest the returned Results and examine paired responses for the same personas across posts. Treat those differences as hypotheses to test with real applicants.

[Package setup and reference](README.md)
