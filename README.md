# KnowKnock

**Knock. Know. Grow.**

*Where ideas meet and grow.*

A local-first human–AI collaborative knowledge workspace.

## Status
Early foundation, not yet the complete P1 application. The Python core supports nodes, typed edges, synthesis, revisions, search, and atomic AI proposal review. The visual editor, API and agent installation are planned.

## Development
Python 3.10+; no external dependencies for the core.

```sh
python3 -m unittest discover -s tests -v
```

```python
from knowknock.engine import Garden
g = Garden()
a = g.create(title="What should I explore?")
b = g.create(title="A new observation", kind="observation")
g.connect(source_id=a["id"], target_id=b["id"], relation="explores")
print(g.graph())
```

Default database: `~/.knowknock/knowknock.db`. Override with the KNOWKNOCK_DB environment variable. Personal data belongs outside Git. Do not put sensitive information into AI prompts unless you consent to the provider processing it.

See [P1 requirements](docs/PRD.md).
