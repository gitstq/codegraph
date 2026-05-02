"""Multi-format exporter for code graph data.

Supports exporting the code knowledge graph in JSON, Markdown,
plain text, and DOT (Graphviz) formats.
"""

import json
import os
from typing import Dict, List, Optional

from codegraph.graph import CodeGraph, CodeNode, CodeEdge, NodeType


class Exporter:
    """Exports code graph data in multiple formats.

    Supported formats:
    - json: Complete graph data as JSON
    - markdown: Human-readable Markdown document
    - text: Concise plain text summary
    - dot: Graphviz DOT format for visualization
    """

    def __init__(self, graph: CodeGraph):
        self.graph = graph

    def export(
        self,
        fmt: str,
        output_path: Optional[str] = None,
        **kwargs,
    ) -> str:
        """Export the graph in the specified format.

        Args:
            fmt: Export format ('json', 'markdown', 'text', 'dot').
            output_path: Optional file path to write the output to.
            **kwargs: Additional format-specific options.

        Returns:
            The exported content as a string.

        Raises:
            ValueError: If the format is not supported.
        """
        exporters = {
            "json": self._export_json,
            "markdown": self._export_markdown,
            "text": self._export_text,
            "dot": self._export_dot,
        }

        if fmt not in exporters:
            available = ", ".join(sorted(exporters.keys()))
            raise ValueError("Unsupported format '{}'. Available: {}".format(fmt, available))

        content = exporters[fmt](**kwargs)

        if output_path:
            os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(content)

        return content

    def _export_json(self, **kwargs) -> str:
        """Export graph as JSON.

        Returns:
            JSON string of the complete graph data.
        """
        indent = kwargs.get("indent", 2)
        data = self.graph.to_dict()

        # Add statistics
        data["statistics"] = self.graph.get_statistics()

        return json.dumps(data, ensure_ascii=False, indent=indent)

    def _export_markdown(self, **kwargs) -> str:
        """Export graph as a Markdown document.

        Returns:
            Markdown-formatted string.
        """
        lines = []
        stats = self.graph.get_statistics()

        lines.append("# CodeGraph Report")
        lines.append("")
        lines.append("## Overview")
        lines.append("")
        lines.append("| Metric | Value |")
        lines.append("|--------|-------|")
        lines.append("| Total Files | {} |".format(stats["total_files"]))
        lines.append("| Total Nodes | {} |".format(stats["total_nodes"]))
        lines.append("| Total Edges | {} |".format(stats["total_edges"]))
        lines.append("")

        # Node type breakdown
        if stats["node_types"]:
            lines.append("## Node Types")
            lines.append("")
            lines.append("| Type | Count |")
            lines.append("|------|-------|")
            for ntype, count in sorted(stats["node_types"].items()):
                lines.append("| {} | {} |".format(ntype, count))
            lines.append("")

        # File extension breakdown
        if stats["file_extensions"]:
            lines.append("## File Extensions")
            lines.append("")
            lines.append("| Extension | Files |")
            lines.append("|-----------|-------|")
            for ext, count in sorted(stats["file_extensions"].items(), key=lambda x: -x[1]):
                lines.append("| .{} | {} |".format(ext, count))
            lines.append("")

        # File details
        lines.append("## Files")
        lines.append("")

        file_groups = {}
        for node in self.graph.nodes.values():
            fp = node.file_path or "unknown"
            if fp not in file_groups:
                file_groups[fp] = []
            file_groups[fp].append(node)

        for file_path in sorted(file_groups.keys()):
            nodes = file_groups[file_path]
            entities = [n for n in nodes if n.node_type != NodeType.FILE]
            if not entities:
                continue

            lines.append("### {}".format(file_path))
            lines.append("")

            for node in entities:
                type_label = node.node_type.value
                signature = node.signature or node.name
                docstring_preview = ""
                if node.docstring:
                    preview = node.docstring.split("\n")[0][:100]
                    docstring_preview = " - {}".format(preview)

                lines.append("- **[{}]** `{}` (line {}){}".format(
                    type_label, signature, node.line_start, docstring_preview
                ))

            lines.append("")

        return "\n".join(lines)

    def _export_text(self, **kwargs) -> str:
        """Export graph as plain text.

        Returns:
            Plain text formatted string.
        """
        lines = []
        stats = self.graph.get_statistics()

        lines.append("CodeGraph Report")
        lines.append("=" * 60)
        lines.append("")
        lines.append("Summary:")
        lines.append("  Files:  {}".format(stats["total_files"]))
        lines.append("  Nodes:  {}".format(stats["total_nodes"]))
        lines.append("  Edges:  {}".format(stats["total_edges"]))
        lines.append("")

        if stats["node_types"]:
            lines.append("Node Types:")
            for ntype, count in sorted(stats["node_types"].items()):
                lines.append("  {}: {}".format(ntype, count))
            lines.append("")

        # File listing with entities
        lines.append("Files:")
        lines.append("-" * 60)

        file_groups = {}
        for node in self.graph.nodes.values():
            fp = node.file_path or "unknown"
            if fp not in file_groups:
                file_groups[fp] = []
            file_groups[fp].append(node)

        for file_path in sorted(file_groups.keys()):
            nodes = file_groups[file_path]
            entities = [n for n in nodes if n.node_type != NodeType.FILE]
            if not entities:
                continue

            lines.append("")
            lines.append("  {}".format(file_path))
            for node in entities:
                type_label = node.node_type.value
                sig = node.signature or node.name
                lines.append("    [{}] {} (L{})".format(
                    type_label, sig, node.line_start
                ))
                if node.docstring:
                    preview = node.docstring.split("\n")[0][:80]
                    lines.append("      {}".format(preview))

        lines.append("")
        return "\n".join(lines)

    def _export_dot(self, **kwargs) -> str:
        """Export graph as Graphviz DOT format.

        Returns:
            DOT format string.
        """
        lines = []
        lines.append("digraph CodeGraph {")
        lines.append("  rankdir=LR;")
        lines.append("  node [shape=box, fontname=\"Helvetica\"];")
        lines.append("  edge [fontname=\"Helvetica\"];")
        lines.append("")

        # Define node styles by type
        type_styles = {
            NodeType.FILE: ' [shape=note, fillcolor="#E8F5E9", style=filled]',
            NodeType.CLASS: ' [fillcolor="#E3F2FD", style=filled]',
            NodeType.INTERFACE: ' [fillcolor="#E3F2FD", style=filled, shape=diamond]',
            NodeType.STRUCT: ' [fillcolor="#FFF3E0", style=filled]',
            NodeType.FUNCTION: ' [fillcolor="#F3E5F5", style=filled]',
            NodeType.METHOD: ' [fillcolor="#FCE4EC", style=filled]',
            NodeType.IMPORT: ' [shape=component, fillcolor="#ECEFF1", style=filled]',
            NodeType.ENUM: ' [fillcolor="#FFF9C4", style=filled]',
            NodeType.TRAIT: ' [fillcolor="#E0F7FA", style=filled]',
            NodeType.CONSTANT: ' [shape=parallelogram, fillcolor="#F1F8E9", style=filled]',
        }

        # Add nodes
        for node_id, node in self.graph.nodes.items():
            # Escape special characters for DOT
            safe_name = node.name.replace('"', '\\"')
            label = "{}\\n({})".format(safe_name, node.node_type.value)
            style = type_styles.get(node.node_type, "")

            lines.append('  "{}" [label="{}"{}];'.format(
                node_id, label, style
            ))

        lines.append("")

        # Add edges
        edge_colors = {
            "contains": "#4CAF50",
            "calls": "#2196F3",
            "imports": "#FF9800",
            "inherits": "#9C27B0",
            "implements": "#9C27B0",
            "references": "#607D8B",
            "belongs_to": "#4CAF50",
            "depends_on": "#F44336",
        }

        for edge in self.graph.edges:
            color = edge_colors.get(edge.edge_type.value, "#999999")
            label = edge.edge_type.value
            lines.append('  "{}" -> "{}" [label="{}", color="{}", fontsize=8];'.format(
                edge.source_id, edge.target_id, label, color
            ))

        lines.append("}")
        return "\n".join(lines)
