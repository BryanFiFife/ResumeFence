# ResumeFence

[![CI](https://github.com/BryanFiFife/ResumeFence/actions/workflows/ci.yml/badge.svg)](https://github.com/BryanFiFife/ResumeFence/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/runtime%20dependencies-0-success)
![License](https://img.shields.io/badge/license-MIT-blue)
![TOCTOU](https://img.shields.io/badge/agent%20resume-state%20revalidation-8A2BE2)
![Mode](https://img.shields.io/badge/gate-fail%20closed-success)

**A durable workflow can resume perfectly into a world that no longer exists.**

ResumeFence is a zero-dependency checkpoint verifier for long-running AI agents. It freezes the state a plan depends on, then revalidates that state when a paused, retried or human-interrupted workflow is about to resume.

## Failure mode

An agent plans at 09:00, waits for approval, retries after a crash, or wakes hours later. Its workflow engine faithfully restores the old state. Meanwhile:

- the policy file changed,
- the tool implementation changed,
- the deployment plan changed,
- a selected JSON configuration value changed,
- or the checkpoint simply got too old.

ResumeFence refuses to treat durable memory as current reality.

## Capture

```bash
PYTHONPATH=src python -m resumefence.cli capture \
  --id deploy-42 --root . \
  --file plan.json \
  --json config.json::/policy/version \
  --dir tools \
  --ttl 1800 \
  -o deploy-42.fence.json
```

It records SHA-256 digests of exact files, deterministic recursive directory snapshots, selected JSON Pointer values, creation time and optional expiry. Paths are confined to the declared root. Symlinks are refused rather than silently followed.

## Verify before resume

```bash
PYTHONPATH=src python -m resumefence.cli verify deploy-42.fence.json
```

Exit `0` means the checkpoint still matches. Exit `2` means a valid checkpoint is stale or changed. Exit `3` means malformed input or a verifier error.

Or gate a command directly:

```bash
PYTHONPATH=src python -m resumefence.cli run deploy-42.fence.json -- python worker.py --resume deploy-42
```

## JSON Pointer checks

Whole-file hashing is often too strict. If unrelated configuration may change, freeze only the value the plan relied on:

```text
--json config.json::/policy/version
```

A change elsewhere in `config.json` will not invalidate the checkpoint; a change to `/policy/version` will.

## Important boundary

ResumeFence **does not claim to eliminate TOCTOU**. A resource can still change after verification if the surrounding system cannot lock or transactionally compare it. The safest integration calls `verify_manifest()` inside the executor, immediately before the privileged effect, and adds provider-native conditional writes where available.

## Tests

```bash
python -m compileall -q src tests
PYTHONPATH=src python -m unittest discover -s tests -v
```

The suite covers file and directory mutation, added/removed files, JSON-pointer targeting, unrelated JSON edits, root escape attempts, symlink substitution, expiry boundaries, portable root overrides and command gating.

## License
MIT.
