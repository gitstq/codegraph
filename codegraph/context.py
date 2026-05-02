"""AI assistant context generator.

Generates optimized context files for different AI coding assistants
such as Claude Code, Codex CLI, Cursor, and Windsurf.
"""

import os
from typing import Dict, List, Optional

from codegraph.graph import CodeGraph, CodeNode, NodeType
from codegraph.query import QueryEngine
from codegraph.token import TokenEstimator
from codegraph.utils import read_file_content, normalize_path


# Configuration for different AI assistants
ASSISTANT_CONFIGS = {
    "claude": {
        "dir": ".claude",
        "context_file": "context.md",
        "format": "markdown",
        "max_tokens": 50000,
        "description": "Claude Code",
    },
    "codex": {
        "dir": ".codex",
        "context_file": "context.md",
        "format": "markdown",
        "max_tokens": 50000,
        "description": "Codex CLI",
    },
    "cursor": {
        "dir": ".cursor",
        "context_file": "context.md",
        "format": "markdown",
        "max_tokens": 80000,
        "description": "Cursor",
    },
    "windsurf": {
        "dir": ".windsurf",
        "context_file": "context.md",
        "format": "markdown",
        "max_tokens": 80000,
        "description": "Windsurf",
    },
}


class ContextGenerator:
    """Generates AI coding assistant context files from the code graph.

    Creates optimized, token-efficient context files that include
    function signatures, class structures, and key documentation
    for the most relevant code entities.

    Attributes:
        graph: The CodeGraph to generate context from.
        query_engine: QueryEngine for finding relevant entities.
        token_estimator: TokenEstimator for controlling context size.
    """

    def __init__(self, graph: CodeGraph):
        self.graph = graph
        self.query_engine = QueryEngine(graph)
        self.token_estimator = TokenEstimator()

    def generate_context(
        self,
        assistant: str = "claude",
        files: Optional[List[str]] = None,
        keywords: Optional[List[str]] = None,
        max_tokens: Optional[int] = None,
        output_dir: Optional[str] = None,
    ) -> Dict:
        """Generate a context file for an AI coding assistant.

        Args:
            assistant: Name of the AI assistant ('claude', 'codex', 'cursor', 'windsurf').
            files: Optional list of file paths to include.
            keywords: Optional list of keywords to search for.
            max_tokens: Maximum token count for the context.
            output_dir: Optional output directory override.

        Returns:
            Dictionary with generation results including path and stats.
        """
        if assistant not in ASSISTANT_CONFIGS:
            available = ", ".join(sorted(ASSISTANT_CONFIGS.keys()))
            raise ValueError(
                "Unknown assistant '{}'. Available: {}".format(assistant, available)
            )

        config = ASSISTANT_CONFIGS[assistant]
        token_limit = max_tokens or config["max_tokens"]

        # Collect relevant nodes
        nodes = self._collect_nodes(files, keywords, token_limit)

        # Generate context content
        content = self._format_context(nodes, config["format"], assistant)

        # Estimate tokens
        token_count = self.token_estimator.estimate_tokens(content)
        code_tokens = self.token_estimator.estimate_code_tokens(content)
        comment_tokens = self.token_estimator.estimate_comment_tokens(content)

        # Determine output path
        if output_dir:
            ctx_dir = os.path.join(output_dir, config["dir"])
        else:
            ctx_dir = os.path.join(self._get_project_root(), config["dir"])

        ctx_file = os.path.join(ctx_dir, config["context_file"])
        os.makedirs(ctx_dir, exist_ok=True)

        with open(ctx_file, "w", encoding="utf-8") as f:
            f.write(content)

        return {
            "assistant": assistant,
            "output_path": ctx_file,
            "token_count": token_count,
            "code_tokens": code_tokens,
            "comment_tokens": comment_tokens,
            "node_count": len(nodes),
            "token_limit": token_limit,
        }

    def _collect_nodes(
        self,
        files: Optional[List[str]],
        keywords: Optional[List[str]],
        max_tokens: int,
    ) -> List[CodeNode]:
        """Collect relevant code nodes based on files and keywords.

        Args:
            files: Optional list of file paths.
            keywords: Optional list of search keywords.
            max_tokens: Maximum token budget.

        Returns:
            List of CodeNode objects, sorted by relevance.
        """
        collected = []
        seen_ids = set()

        # Add nodes from specified files
        if files:
            for file_path in files:
                # Try exact match first
                file_nodes = self.graph.get_nodes_by_file(file_path)
                if not file_nodes:
                    # Try partial match
                    results = self.query_engine.search_by_file(file_path)
                    file_nodes = [r.node for r in results]

                for node in file_nodes:
                    if node.node_id not in seen_ids:
                        seen_ids.add(node.node_id)
                        collected.append(node)

        # Add nodes from keyword search
        if keywords:
            for keyword in keywords:
                results = self.query_engine.search(keyword, max_results=30)
                for result in results:
                    if result.node.node_id not in seen_ids:
                        seen_ids.add(result.node.node_id)
                        collected.append(result.node)

        # If no files or keywords specified, include all non-import nodes
        if not files and not keywords:
            for node in self.graph.nodes.values():
                if node.node_type not in (NodeType.IMPORT, NodeType.FILE):
                    if node.node_id not in seen_ids:
                        seen_ids.add(node.node_id)
                        collected.append(node)

        # Sort by relevance (classes and functions first)
        type_priority = {
            NodeType.CLASS: 10,
            NodeType.INTERFACE: 10,
            NodeType.STRUCT: 10,
            NodeType.TRAIT: 10,
            NodeType.ENUM: 8,
            NodeType.FUNCTION: 7,
            NodeType.METHOD: 7,
            NodeType.CONSTANT: 5,
            NodeType.PACKAGE: 4,
            NodeType.NAMESPACE: 4,
            NodeType.MODULE: 3,
            NodeType.IMPORT: 2,
            NodeType.FILE: 1,
        }

        collected.sort(
            key=lambda n: type_priority.get(n.node_type, 0),
            reverse=True,
        )

        # Trim to fit within token budget
        result = []
        current_tokens = 0
        for node in collected:
            node_text = self._node_to_text(node)
            node_tokens = self.token_estimator.estimate_tokens(node_text)
            if current_tokens + node_tokens > max_tokens:
                break
            result.append(node)
            current_tokens += node_tokens

        return result

    def _node_to_text(self, node: CodeNode) -> str:
        """Convert a node to its text representation for token estimation.

        Args:
            node: The CodeNode to convert.

        Returns:
            Text representation of the node.
        """
        parts = []
        if node.signature:
            parts.append(node.signature)
        if node.docstring:
            parts.append(node.docstring)
        return "\n".join(parts)

    def _format_context(self, nodes: List[CodeNode], fmt: str, assistant: str) -> str:
        """Format collected nodes into a context string.

        Args:
            nodes: List of CodeNode objects to include.
            fmt: Output format ('markdown' or 'text').
            assistant: Name of the AI assistant.

        Returns:
            Formatted context string.
        """
        if fmt == "markdown":
            return self._format_markdown(nodes, assistant)
        return self._format_text(nodes, assistant)

    def _format_markdown(self, nodes: List[CodeNode], assistant: str) -> str:
        """Format context as Markdown.

        Args:
            nodes: List of CodeNode objects.
            assistant: Name of the AI assistant.

        Returns:
            Markdown-formatted context string.
        """
        lines = []
        lines.append("# CodeGraph Context")
        lines.append("Generated for: {}".format(ASSISTANT_CONFIGS.get(assistant, {}).get("description", assistant)))
        lines.append("")

        # Group nodes by file
        file_groups = {}
        for node in nodes:
            fp = node.file_path or "unknown"
            if fp not in file_groups:
                file_groups[fp] = []
            file_groups[fp].append(node)

        for file_path in sorted(file_groups.keys()):
            file_nodes = file_groups[file_path]
            # Skip file nodes themselves in the listing
            entities = [n for n in file_nodes if n.node_type != NodeType.FILE]
            if not entities:
                continue

            lines.append("## {}".format(file_path))
            lines.append("")

            for node in entities:
                type_label = node.node_type.value.upper()
                lines.append("### {} `{}` (line {})".format(
                    type_label, node.name, node.line_start
                ))
                lines.append("")

                if node.signature:
                    lines.append("```")
                    lines.append(node.signature)
                    lines.append("```")
                    lines.append("")

                if node.docstring:
                    lines.append(node.docstring)
                    lines.append("")

                # Include metadata for classes (bases, etc.)
                if node.node_type == NodeType.CLASS and node.metadata.get("bases"):
                    bases = node.metadata["bases"]
                    if isinstance(bases, list) and bases:
                        lines.append("**Inherits from:** {}".format(", ".join(bases)))
                        lines.append("")

            lines.append("---")
            lines.append("")

        return "\n".join(lines)

    def _format_text(self, nodes: List[CodeNode], assistant: str) -> str:
        """Format context as plain text.

        Args:
            nodes: List of CodeNode objects.
            assistant: Name of the AI assistant.

        Returns:
            Plain text context string.
        """
        lines = []
        lines.append("CodeGraph Context for {}".format(assistant))
        lines.append("=" * 60)
        lines.append("")

        file_groups = {}
        for node in nodes:
            fp = node.file_path or "unknown"
            if fp not in file_groups:
                file_groups[fp] = []
            file_groups[fp].append(node)

        for file_path in sorted(file_groups.keys()):
            file_nodes = file_groups[file_path]
            entities = [n for n in file_nodes if n.node_type != NodeType.FILE]
            if not entities:
                continue

            lines.append("File: {}".format(file_path))
            lines.append("-" * 40)

            for node in entities:
                type_label = node.node_type.value
                lines.append("  [{}] {} (line {})".format(
                    type_label, node.name, node.line_start
                ))
                if node.signature:
                    lines.append("    Signature: {}".format(node.signature))
                if node.docstring:
                    for doc_line in node.docstring.split("\n")[:3]:
                        lines.append("    {}".format(doc_line))

            lines.append("")

        return "\n".join(lines)

    def _get_project_root(self) -> str:
        """Determine the project root directory.

        Returns:
            Path to the project root.
        """
        files = self.graph.get_files()
        if not files:
            return "."

        # Use the common prefix of all indexed files
        common = os.path.commonpath([os.path.abspath(f) for f in files])
        return common
