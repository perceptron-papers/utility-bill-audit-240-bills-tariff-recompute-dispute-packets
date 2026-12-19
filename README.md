# Utility bill audit: 240 bills, tariff recompute, dispute packets

Audits 240 simulated multi-site utility bills against a tariff in a Floo sandbox and writes dispute packets after approval.

The code behind the Perceptron Papers paper [Utility bill audit: 240 bills, tariff recompute, dispute packets](https://perceptronpapers.com/posts/utility-bill-audit-240-bills-tariff-recompute-dispute-packets), published here automatically when an editor approved the submission. What is in this repo is the validated tree from the submitted archive, not the raw archive: the exact files the desk's validation extracted, scanned and hashed.

- Article: https://perceptronpapers.com/posts/utility-bill-audit-240-bills-tariff-recompute-dispute-packets
- Runs on: Floo sandbox, Python 3
- Perceptron submission 30731502-881c-44c7-b29f-7f1ef30119d9 (marker line: repo publishing checks for it, do not remove)

## Validation

Archive code.zip, sha256 81d7b3042b88b534..., validated 2026-12-19T17:55:35.059Z. 4 files in the validated tree.

- extract: passed. 4 files extracted under the size and path guards; 0 entries excluded.
- secret scan: passed. No known secret patterns or secret-bearing filenames in the extracted files.
- structure: passed. No package.json at the archive root.
- build smoke: skipped. Submitted code is never executed in the web service. Install, build and run checks belong to a sandbox runner, which is not wired in yet.

## Run it

See the files at the root of this repo and the paper for how the code runs.
