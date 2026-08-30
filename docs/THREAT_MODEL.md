# Threat model

ResumeFence targets state drift between **plan/checkpoint time** and **resume/execution time**. It records exact preconditions and refuses resume when they change.

It narrows TOCTOU risk but cannot eliminate changes occurring after verification in systems it cannot lock. For high-risk effects, call the library inside the executor and re-check provider-specific preconditions transactionally where possible. Fence manifests themselves must be protected from agent modification.
