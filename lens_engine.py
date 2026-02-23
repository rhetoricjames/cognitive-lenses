"""
lens_engine.py — Cognitive Lens Engine for MCP Memory Layers

Stores, activates, and applies cognitive lenses as forcing functions
for recursive evaluation of contemplated output.

Designed to sit on top of any MCP-compatible memory layer.

Usage:
    from lens_engine import LensEngine

    engine = LensEngine(mcp_client)
    engine.load_lenses("lenses.txt")
    engine.activate("abduction")
    engine.activate("absence_audit")

    # Before committing output, force evaluation:
    evaluation = engine.evaluate("Your contemplated output here")
    # Returns structured evaluation through each active lens
"""

import json
import re
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class Lens:
    """A single cognitive lens."""
    id: str
    name: str
    category: str  # process, perceptual, meta
    operation: str
    prompt_form: str
    fires_when: str = ""
    failure_mode: str = ""
    attribution: str = ""
    position: int = 0  # for process lenses: position in cycle
    active: bool = False

    def to_evaluation_prompt(self, contemplated_output: str) -> str:
        """Format this lens as a forcing function against a contemplated output."""
        return (
            f"LENS: {self.name} ({self.category})\n"
            f"OPERATION: {self.operation}\n\n"
            f"EVALUATE THIS OUTPUT THROUGH THE LENS ABOVE:\n"
            f"---\n"
            f"{contemplated_output}\n"
            f"---\n\n"
            f"FORCING QUESTION: {self.prompt_form}\n\n"
            f"What does this lens reveal that the output misses, "
            f"distorts, or takes for granted? Be specific. "
            f"If the output survives the lens intact, say so and why."
        )


class LensEngine:
    """
    Manages cognitive lenses on top of an MCP memory layer.

    The MCP client should support:
        - store(content, metadata) -> hash
        - search(query, tags) -> list of memories
        - update(hash, updates) -> success
        - delete(hash) -> success
        - list(tags) -> list of memories

    Adapt the method calls in _mcp_* methods to match your
    specific MCP implementation.
    """

    LENS_TAG = "cognitive-lens"
    ACTIVE_TAG = "lens-active"
    INACTIVE_TAG = "lens-inactive"

    def __init__(self, mcp_client=None):
        """
        Initialize with an optional MCP client.
        Works without MCP for local-only use.
        """
        self.mcp = mcp_client
        self.lenses: dict[str, Lens] = {}

    # ─── Loading ─────────────────────────────────────────────

    def load_lenses(self, filepath: str) -> int:
        """
        Parse lenses.txt and load all lenses into memory.
        Returns count of lenses loaded.
        """
        with open(filepath, "r") as f:
            content = f.read()

        lenses = self._parse_lenses_file(content)
        for lens in lenses:
            self.lenses[lens.id] = lens

        return len(lenses)

    def load_custom_lens(self, filepath: str) -> Lens:
        """Load a single lens from a template.txt-format file."""
        with open(filepath, "r") as f:
            content = f.read()

        lenses = self._parse_lenses_file(content)
        if not lenses:
            raise ValueError(f"No lens found in {filepath}")

        lens = lenses[0]
        self.lenses[lens.id] = lens
        return lens

    # ─── Activation ──────────────────────────────────────────

    def activate(self, lens_id: str) -> bool:
        """Activate a lens. Returns True if found and activated."""
        if lens_id not in self.lenses:
            return False
        self.lenses[lens_id].active = True
        if self.mcp:
            self._mcp_update_activation(lens_id, active=True)
        return True

    def deactivate(self, lens_id: str) -> bool:
        """Deactivate a lens. Returns True if found and deactivated."""
        if lens_id not in self.lenses:
            return False
        self.lenses[lens_id].active = False
        if self.mcp:
            self._mcp_update_activation(lens_id, active=False)
        return True

    def activate_category(self, category: str) -> int:
        """Activate all lenses in a category. Returns count activated."""
        count = 0
        for lens in self.lenses.values():
            if lens.category == category:
                lens.active = True
                count += 1
        return count

    def deactivate_all(self) -> int:
        """Deactivate all lenses. Returns count deactivated."""
        count = 0
        for lens in self.lenses.values():
            if lens.active:
                lens.active = False
                count += 1
        return count

    def get_active(self) -> list[Lens]:
        """Return all currently active lenses, process lenses sorted by cycle position."""
        active = [l for l in self.lenses.values() if l.active]
        # Process lenses run in cycle order, then perceptual, then meta
        category_order = {"process": 0, "perceptual": 1, "meta": 2}
        return sorted(active, key=lambda l: (category_order.get(l.category, 9), l.position))

    def list_all(self) -> list[dict]:
        """List all lenses with their activation status."""
        return [
            {"id": l.id, "name": l.name, "category": l.category, "active": l.active}
            for l in sorted(self.lenses.values(), key=lambda l: (l.category, l.id))
        ]

    # ─── Evaluation (the forcing function) ───────────────────

    def evaluate(self, contemplated_output: str) -> list[dict]:
        """
        Force recursive evaluation of contemplated output through
        each active lens. Returns structured evaluation prompts.

        The calling agent passes each prompt to its own LLM for
        evaluation, then decides whether to revise the output.

        This function does NOT call an LLM — it builds the prompts
        that force the evaluation. The agent's own reasoning loop
        handles execution.
        """
        active = self.get_active()
        if not active:
            return []

        evaluations = []
        for lens in active:
            evaluations.append({
                "lens_id": lens.id,
                "lens_name": lens.name,
                "category": lens.category,
                "prompt": lens.to_evaluation_prompt(contemplated_output),
            })

        return evaluations

    def build_system_directive(self) -> str:
        """
        Build a system prompt section from all active lenses.
        Drop this into your agent's system prompt or instructions.

        This is the simplest integration path: just add the output
        of this method to whatever prompt your agent reads at the
        start of each turn.
        """
        active = self.get_active()
        if not active:
            return ""

        lines = [
            "ACTIVE COGNITIVE LENSES",
            "=" * 40,
            "These are operations to perform, not facts to remember.",
            "Before committing to output, evaluate through each active lens.",
            ""
        ]

        for lens in active:
            lines.append(f"[{lens.id}] {lens.name}")
            lines.append(f"  {lens.prompt_form}")
            lines.append("")

        return "\n".join(lines)

    # ─── MCP Integration ─────────────────────────────────────

    def sync_to_mcp(self) -> int:
        """
        Store all loaded lenses to the MCP memory layer.
        Each lens becomes a tagged memory entry.
        Returns count of lenses stored.
        """
        if not self.mcp:
            raise RuntimeError("No MCP client configured")

        count = 0
        for lens in self.lenses.values():
            tags = [
                self.LENS_TAG,
                f"lens-{lens.id}",
                f"lens-category-{lens.category}",
                self.ACTIVE_TAG if lens.active else self.INACTIVE_TAG,
            ]

            content = (
                f"COGNITIVE LENS: {lens.name}\n"
                f"ID: {lens.id}\n"
                f"Category: {lens.category}\n"
                f"Operation: {lens.operation}\n"
                f"Prompt: {lens.prompt_form}\n"
                f"Fires when: {lens.fires_when}\n"
                f"Failure mode: {lens.failure_mode}\n"
                f"Attribution: {lens.attribution}"
            )

            self._mcp_store(content, tags)
            count += 1

        return count

    def load_from_mcp(self) -> int:
        """
        Load lenses from the MCP memory layer.
        Returns count of lenses loaded.
        """
        if not self.mcp:
            raise RuntimeError("No MCP client configured")

        results = self._mcp_search_by_tag(self.LENS_TAG)
        count = 0
        for entry in results:
            lens = self._parse_mcp_entry(entry)
            if lens:
                self.lenses[lens.id] = lens
                count += 1

        return count

    # ─── MCP Adapter Methods ─────────────────────────────────
    #
    # Override these to match your specific MCP implementation.
    # The default assumes the common memory_store / memory_search
    # / memory_list / memory_update interface.

    def _mcp_store(self, content: str, tags: list[str]):
        """Store a memory entry. Adapt to your MCP client."""
        self.mcp.memory_store(
            content=content,
            metadata={"tags": tags, "type": "cognitive-lens"}
        )

    def _mcp_search_by_tag(self, tag: str) -> list:
        """Search memories by tag. Adapt to your MCP client."""
        return self.mcp.memory_list(tags=[tag])

    def _mcp_update_activation(self, lens_id: str, active: bool):
        """Update a lens's activation status in MCP. Adapt to your MCP client."""
        results = self._mcp_search_by_tag(f"lens-{lens_id}")
        if results:
            entry = results[0]
            content_hash = entry.get("content_hash", entry.get("hash", ""))
            if content_hash:
                current_tags = entry.get("tags", [])
                # Remove old activation tag, add new one
                new_tags = [
                    t for t in current_tags
                    if t not in (self.ACTIVE_TAG, self.INACTIVE_TAG)
                ]
                new_tags.append(self.ACTIVE_TAG if active else self.INACTIVE_TAG)
                self.mcp.memory_update(
                    content_hash=content_hash,
                    updates={"tags": new_tags}
                )

    # ─── Parsing ─────────────────────────────────────────────

    def _parse_lenses_file(self, content: str) -> list[Lens]:
        """Parse a lenses.txt format file into Lens objects."""
        lenses = []
        # Split on lens blocks (--- delimited with LENS: header)
        blocks = re.split(r'\n---\n', content)

        for block in blocks:
            lens = self._parse_lens_block(block)
            if lens:
                lenses.append(lens)

        return lenses

    def _parse_lens_block(self, block: str) -> Optional[Lens]:
        """Parse a single lens block."""
        lines = block.strip().split('\n')

        # Must have LENS: and ID: fields
        fields = {}
        current_field = None
        current_value = []

        for line in lines:
            # Check for field headers
            field_match = re.match(
                r'^(LENS|ID|CATEGORY|POSITION IN CYCLE|OPERATION|PROMPT FORM|'
                r'FIRES WHEN|FAILURE MODE|ATTRIBUTION):\s*(.*)',
                line
            )
            if field_match:
                # Save previous field
                if current_field:
                    fields[current_field] = '\n'.join(current_value).strip()
                current_field = field_match.group(1)
                current_value = [field_match.group(2)]
            elif current_field:
                current_value.append(line)

        # Save last field
        if current_field:
            fields[current_field] = '\n'.join(current_value).strip()

        if 'LENS' not in fields or 'ID' not in fields:
            return None

        # Clean up prompt form — remove surrounding quotes
        prompt = fields.get('PROMPT FORM', '')
        prompt = re.sub(r'^["\s]+|["\s]+$', '', prompt, flags=re.MULTILINE)
        prompt = re.sub(r'\n\s+', ' ', prompt)

        # Parse position
        position = 0
        pos_str = fields.get('POSITION IN CYCLE', '')
        pos_match = re.search(r'(\d+)', pos_str)
        if pos_match:
            position = int(pos_match.group(1))

        # Clean up multi-line fields
        operation = fields.get('OPERATION', '')
        operation = re.sub(r'\n\s+', ' ', operation).strip()

        fires_when = fields.get('FIRES WHEN', '')
        fires_when = re.sub(r'\n\s+', ' ', fires_when).strip()

        failure_mode = fields.get('FAILURE MODE', '')
        failure_mode = re.sub(r'\n\s+', ' ', failure_mode).strip()

        return Lens(
            id=fields['ID'].strip(),
            name=fields['LENS'].strip(),
            category=fields.get('CATEGORY', 'custom').strip().lower(),
            operation=operation,
            prompt_form=prompt,
            fires_when=fires_when,
            failure_mode=failure_mode,
            attribution=fields.get('ATTRIBUTION', '').strip(),
            position=position,
        )

    def _parse_mcp_entry(self, entry: dict) -> Optional[Lens]:
        """Parse an MCP memory entry back into a Lens object."""
        content = entry.get("content", "")
        tags = entry.get("tags", [])

        fields = {}
        for line in content.split('\n'):
            if ':' in line:
                key, _, value = line.partition(':')
                fields[key.strip()] = value.strip()

        if 'ID' not in fields:
            return None

        active = self.ACTIVE_TAG in tags
        category = "custom"
        for tag in tags:
            if tag.startswith("lens-category-"):
                category = tag.replace("lens-category-", "")

        return Lens(
            id=fields['ID'],
            name=fields.get('COGNITIVE LENS', fields['ID']),
            category=category,
            operation=fields.get('Operation', ''),
            prompt_form=fields.get('Prompt', ''),
            fires_when=fields.get('Fires when', ''),
            failure_mode=fields.get('Failure mode', ''),
            attribution=fields.get('Attribution', ''),
            active=active,
        )


# ─── Convenience for quick use ───────────────────────────────

def quick_evaluate(lenses_file: str, output: str, active_ids: list[str]) -> list[dict]:
    """
    One-call evaluation. No MCP needed.

        results = quick_evaluate("lenses.txt", "my output", ["abduction", "absence_audit"])
    """
    engine = LensEngine()
    engine.load_lenses(lenses_file)
    for lid in active_ids:
        engine.activate(lid)
    return engine.evaluate(output)


def quick_directive(lenses_file: str, active_ids: list[str]) -> str:
    """
    One-call system directive generation. No MCP needed.

        directive = quick_directive("lenses.txt", ["abduction", "absence_audit"])
        # Add directive to your agent's system prompt
    """
    engine = LensEngine()
    engine.load_lenses(lenses_file)
    for lid in active_ids:
        engine.activate(lid)
    return engine.build_system_directive()


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage:")
        print("  python lens_engine.py list [lenses.txt]")
        print("  python lens_engine.py directive [lenses.txt] lens_id [lens_id ...]")
        print("  python lens_engine.py evaluate [lenses.txt] lens_id [lens_id ...] -- 'output to evaluate'")
        sys.exit(1)

    command = sys.argv[1]
    lenses_file = "lenses.txt"
    remaining = sys.argv[2:]

    # Check if first remaining arg is a file
    if remaining and remaining[0].endswith(".txt"):
        lenses_file = remaining[0]
        remaining = remaining[1:]

    engine = LensEngine()
    loaded = engine.load_lenses(lenses_file)

    if command == "list":
        print(f"Loaded {loaded} lenses from {lenses_file}\n")
        for info in engine.list_all():
            status = "ON" if info["active"] else "off"
            print(f"  [{status:>3}] {info['id']:25s} {info['category']:12s} {info['name']}")

    elif command == "directive":
        for lid in remaining:
            engine.activate(lid)
        print(engine.build_system_directive())

    elif command == "evaluate":
        if "--" in remaining:
            sep = remaining.index("--")
            lens_ids = remaining[:sep]
            output_text = " ".join(remaining[sep + 1:])
        else:
            print("Usage: evaluate [lenses.txt] lens_id [...] -- 'output text'")
            sys.exit(1)

        for lid in lens_ids:
            engine.activate(lid)

        results = engine.evaluate(output_text)
        for r in results:
            print(f"\n{'=' * 60}")
            print(r["prompt"])
