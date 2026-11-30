# CI budget

Pull requests and main pushes run one **Quick checks** job: Python regression
tests, JavaScript syntax, repository hygiene and Helm validation. Different PRs
queue behind one shared runner slot; newer commits cancel obsolete runs for the
same PR. No browser download or complete fixture build runs automatically.

The full browser regression matrix is preserved as **Full browser suite**:

```bash
gh workflow run browser.yml --ref main -f revision=<commit-sha>
```

Use an immutable candidate SHA when preparing a release. The fixture job resolves
the revision once, and all browser jobs check out that exact SHA and verify the
fixture provenance. All 51 existing browser shards remain; at most two run at a
time. Only one suite can run per repository. A newer manual request replaces an
older queued request, but never cancels the active suite. Failure artifacts are
retained for three days.

This makes ordinary feedback cheap; it does not make the full compatibility
suite fast. Full-map CSS evaluation and manual checkpoint tests remain expensive.
Run relevant browser tests in isolated, memory-limited containers during emulator
work, record the evidence in the PR, and use the complete suite for release
validation. Quick CI success is not a browser/game compatibility claim.

Keep the quick policy on stacked branches before pushing more work. Their old
workflow definitions otherwise launch the old full matrix again. CI-only changes
have no image input or application deployment effect.
