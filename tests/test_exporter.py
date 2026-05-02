"""Tests for the multi-format exporter."""

import os
import tempfile
import unittest

from codegraph.graph import CodeGraph, CodeNode, CodeEdge, NodeType, EdgeType
from codegraph.exporter import Exporter


class TestExporter(unittest.TestCase):
    """Tests for the Exporter class."""

    def setUp(self):
        """Create a test graph."""
        self.graph = CodeGraph()

        f1 = CodeNode("f1", "main.py", NodeType.FILE, "main.py", 1, 30)
        f2 = CodeNode("f2", "utils.py", NodeType.FILE, "utils.py", 1, 20)
        self.graph.add_node(f1)
        self.graph.add_node(f2)

        func1 = CodeNode("fn1", "main", NodeType.FUNCTION, "main.py", 5, 10,
                         "def main():", "Entry point of the application")
        cls1 = CodeNode("cls1", "Config", NodeType.CLASS, "main.py", 12, 25,
                        "class Config:", "Application configuration")
        func2 = CodeNode("fn2", "helper", NodeType.FUNCTION, "utils.py", 5, 15,
                         "def helper():", "A helper function")
        imp1 = CodeNode("imp1", "import os", NodeType.IMPORT, "main.py", 1, 1,
                        "import os", metadata={"module": "os"})

        self.graph.add_node(func1)
        self.graph.add_node(cls1)
        self.graph.add_node(func2)
        self.graph.add_node(imp1)

        self.graph.add_edge(CodeEdge("f1", "fn1", EdgeType.CONTAINS))
        self.graph.add_edge(CodeEdge("f1", "cls1", EdgeType.CONTAINS))
        self.graph.add_edge(CodeEdge("f2", "fn2", EdgeType.CONTAINS))
        self.graph.add_edge(CodeEdge("fn1", "fn2", EdgeType.CALLS))

        self.exporter = Exporter(self.graph)

    def test_export_json(self):
        """Test exporting as JSON."""
        content = self.exporter.export("json")

        import json
        data = json.loads(content)

        self.assertIn("nodes", data)
        self.assertIn("edges", data)
        self.assertIn("statistics", data)
        self.assertGreater(len(data["nodes"]), 0)
        self.assertGreater(len(data["edges"]), 0)

    def test_export_markdown(self):
        """Test exporting as Markdown."""
        content = self.exporter.export("markdown")

        self.assertIn("# CodeGraph Report", content)
        self.assertIn("main.py", content)
        self.assertIn("utils.py", content)
        self.assertIn("main", content)
        self.assertIn("Config", content)

    def test_export_text(self):
        """Test exporting as plain text."""
        content = self.exporter.export("text")

        self.assertIn("CodeGraph Report", content)
        self.assertIn("main.py", content)
        self.assertIn("Files:", content)

    def test_export_dot(self):
        """Test exporting as DOT format."""
        content = self.exporter.export("dot")

        self.assertIn("digraph CodeGraph", content)
        self.assertIn("rankdir=LR", content)
        self.assertIn("->", content)

    def test_export_unsupported_format(self):
        """Test that exporting to an unsupported format raises ValueError."""
        with self.assertRaises(ValueError):
            self.exporter.export("xml")

    def test_export_to_file(self):
        """Test exporting to a file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "output.md")
            content = self.exporter.export("markdown", output_path=output_path)

            self.assertTrue(os.path.exists(output_path))

            with open(output_path, "r", encoding="utf-8") as f:
                file_content = f.read()

            self.assertEqual(file_content, content)

    def test_export_json_includes_statistics(self):
        """Test that JSON export includes statistics."""
        content = self.exporter.export("json")

        import json
        data = json.loads(content)

        stats = data["statistics"]
        self.assertEqual(stats["total_files"], 2)
        self.assertGreater(stats["total_nodes"], 0)
        self.assertGreater(stats["total_edges"], 0)

    def test_export_dot_has_styles(self):
        """Test that DOT export includes node styles."""
        content = self.exporter.export("dot")

        self.assertIn("fillcolor", content)
        self.assertIn("shape=box", content)

    def test_export_markdown_has_tables(self):
        """Test that Markdown export includes overview table."""
        content = self.exporter.export("markdown")

        self.assertIn("| Metric | Value |", content)
        self.assertIn("| Total Files |", content)


if __name__ == "__main__":
    unittest.main()
