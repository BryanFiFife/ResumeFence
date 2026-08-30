# Example

Freeze the plan, policy version and tool directory before a workflow pauses:

```bash
PYTHONPATH=src python -m resumefence.cli capture --id deploy-42 --root . \
  --file plan.json --json config.json::/policy/version --dir tools \
  --ttl 1800 -o deploy-42.fence.json

# Later, before resume:
PYTHONPATH=src python -m resumefence.cli verify deploy-42.fence.json
```
