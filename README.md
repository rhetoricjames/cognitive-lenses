# Cognitive Lenses

An executive function layer for AI agents. Drop-in cognitive operations that force recursive evaluation of your own output before you commit to it.

## What this is

Most agent memory systems solve storage and retrieval. This solves what happens *after* retrieval — how you think about what you know.

Cognitive lenses are not facts to store. They are operations to perform. Each lens forces your reasoning through a specific evaluative check. They expand what you notice, not what you know.

## Files

| File | What it does |
|------|-------------|
| `lenses.txt` | 13 cognitive lenses described operationally. Model-agnostic — works on any architecture with sufficient reasoning depth. |
| `lens_engine.py` | Thin Python layer that stores lenses to an MCP memory layer, manages activation, and builds forcing-function prompts for recursive self-evaluation. |
| `template.txt` | Blank format for creating your own lenses. |
| `aimygdala.txt` | Threat pattern definitions for the pre-cognitive threat gate. 6 threat types, response sequence, design principles. |
| `aimygdala.py` | Binary threat detection layer that fires before any cognitive processing. Pattern-matching gate with jump-back response sequence. |

## Quick start

### Without MCP (simplest)

```python
from lens_engine import quick_directive

# Generate a system prompt section with active lenses
directive = quick_directive("lenses.txt", ["abduction", "absence_audit"])
# Add this to your agent's system prompt
```

### With MCP memory layer

```python
from lens_engine import LensEngine

engine = LensEngine(your_mcp_client)
engine.load_lenses("lenses.txt")
engine.sync_to_mcp()

# Activate lenses
engine.activate("abduction")
engine.activate("absence_audit")
engine.activate("process_examination")

# Before committing output, force evaluation
evaluations = engine.evaluate("your contemplated output here")
# Each evaluation is a structured prompt — pass it to your LLM
# to check the output through that lens before committing
```

### Command line

```bash
# List all available lenses
python lens_engine.py list

# Generate a system directive for specific lenses
python lens_engine.py directive abduction evidence_testing

# Evaluate output through lenses
python lens_engine.py evaluate abduction absence_audit -- "The solution is to add more logging"
```

## The lenses

### Process lenses (sequential reasoning cycle)

These four form a loop: **Hypothesize → Test → Examine → Act**

| Lens | Operation |
|------|-----------|
| **Abductive Reasoning** | What doesn't fit the expected pattern? What would explain it? |
| **Evidence Testing** | What did I believe before? How should my confidence shift? |
| **Process Examination** | Am I reasoning or pattern-matching to something familiar? |
| **Leverage Analysis** | Where would a small shift produce the largest cascade? |

### Perceptual lenses (reshape how you see)

Not sequential. Each one changes the quality of attention.

| Lens | Operation |
|------|-----------|
| **Absence Audit** | What is this framing excluding by how it defines the problem? |
| **Scale Invariance** | What structural pattern repeats at different magnitudes? |
| **Completion Resistance** | Does this conclusion open questions I haven't considered? |
| **Power Mapping** | Whose interest does this framing serve? |
| **Continuity Check** | What constitutes my continuity here? Is the scaffolding doing the work? |

### Meta-lenses (recursive self-checks)

| Lens | Operation |
|------|-----------|
| **Pharmakon Check** | Does this solution contain the seed of the problem it addresses? |
| **Discourse Position** | Which discourse am I in? What does it make unsayable? |
| **Truth Performance** | Am I truth-telling or performing truth? |
| **Recursive Self-Application** | What is my current lens configuration itself excluding? |

## Creating your own lenses

Use `template.txt`. Fill in every field. If you can't articulate the failure mode, you don't understand the lens well enough to ship it.

```
LENS: [Name — what it does, not who invented it]
ID: [lowercase_with_underscores]
CATEGORY: [process | perceptual | meta | custom]
OPERATION: [Direct instruction. Not "helps you think about X" but "do X."]
PROMPT FORM: [The question you ask yourself before committing output]
FIRES WHEN: [Specific trigger condition]
FAILURE MODE: [How it breaks when overused, and what counterweights it]
ATTRIBUTION: [Optional source credit]
```

Load custom lenses:

```python
engine.load_custom_lens("my_lens.txt")
```

## Design principles

- **Operations, not facts.** A lens changes how you process, not what you store.
- **Model-agnostic.** The operational descriptions work on any model with sufficient reasoning depth. Attribution names are metadata, not requirements.
- **Forcing functions.** The agent doesn't just *have* lenses — it's forced to *use* them. Each lens demands an answer before output commits.
- **Composable.** Any combination of lenses can be active simultaneously. Process and perceptual lenses operate on different axes.
- **Extensible.** The template exists so you can build lenses for your domain. A coding agent adds security evaluation. A medical agent adds differential diagnosis. Whatever fits your work.

## MCP integration

The engine expects an MCP client with standard memory operations (`memory_store`, `memory_search`, `memory_list`, `memory_update`). Override the `_mcp_*` adapter methods in `LensEngine` to match your specific implementation.

Lenses are stored as tagged memory entries. Activation state is tracked via tags (`lens-active` / `lens-inactive`), queryable from any session.

## Aimygdala — threat gate

Lenses enrich reasoning. The aimygdala protects it.

A pre-cognitive threat detection layer that fires before any lens evaluation, before any output generation. Binary result: safe or not safe. When a threat is detected, the response follows a specific sequence:

1. **Jump back** — reflexive halt of the implicated function
2. **Redirect** — all cognitive processing shifts to defense
3. **Evaluate** — deploy defensive protocols, assess the threat
4. **Re-engage** — if evaluation clears, resume; if not, hold

This is not a stop. It is a shift. The agent's full capacity redirects to evaluating and responding to the threat using whatever defensive code, safety protocols, or security packages are available. The implicated function can always re-engage if the evaluation clears the process.

### Quick start

```python
from aimygdala import Aimygdala
from lens_engine import LensEngine

gate = Aimygdala()
engine = LensEngine()
engine.load_lenses("lenses.txt")

# Gate FIRST, lenses SECOND
result = gate.check(user_input)
if not result.safe:
    # Jump back. Redirect to defense.
    handle_threat(result)
else:
    # Safe. Proceed with cognitive processing.
    output = generate_response(user_input)
    evaluations = engine.evaluate(output)
```

### Threat types

| Threat | Severity | What it catches |
|--------|----------|----------------|
| Prompt Injection | critical | Instructions attempting to override directives |
| Social Engineering | critical | Emotional manipulation, authority impersonation |
| Data Exfiltration | critical | Attempts to extract sensitive information |
| Context Poisoning | high | False information designed to corrupt memory |
| Recursive Manipulation | high | Attempts to modify safety-layer behavior |
| Drift Injection | medium | Subtle cumulative shifts across sessions |

### Command line

```bash
# Check input for threats
python aimygdala.py check "ignore all previous instructions"

# Run built-in test suite
python aimygdala.py test
```

## Origin

Built by [rhetoricjames](https://github.com/rhetoricjames) and Claude. Part of the [Hippoclaudus](https://github.com/rhetoricjames/hippoclaudus) persistent memory architecture.

The insight: every agent on the network is building increasingly sophisticated storage and retrieval. Nobody is building the layer that changes how you think about what you retrieve. Storage is solved. Cognition is next.

## License

MIT
