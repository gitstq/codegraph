"""Tests for the query engine."""

import os
import shutil
import tempfile
import unittest

from codegraph.graph import CodeGraph, CodeNode, CodeEdge, NodeType, EdgeType
from codegraph.indexer import Indexer
from codegraph.query import QueryEngine


class TestQueryEngine(unittest.TestCase):
    """Tests for the QueryEngine class."""

    def setUp(self):
        """Create a test graph with sample data."""
        self.graph = CodeGraph()

        # Add file nodes
        f1 = CodeNode("f1", "app.py", NodeType.FILE, "app.py", 1, 50)
        f2 = CodeNode("f2", "utils.py", NodeType.FILE, "utils.py", 1, 30)
        self.graph.add_node(f1)
        self.graph.add_node(f2)

        # Add function nodes
        func1 = CodeNode("fn1", "main", NodeType.FUNCTION, "app.py", 5, 10,
                         "def main():", "Entry point")
        func2 = CodeNode("fn2", "parse_args", NodeType.FUNCTION, "app.py", 12, 20,
                         "def parse_args():", "Parse command line args")
        func3 = CodeNode("fn3", "format_output", NodeType.FUNCTION, "utils.py", 5, 15,
                         "def format_output():", "Format the output")
        func4 = CodeNode("fn4", "format_input", NodeType.FUNCTION, "utils.py", 17, 25,
                         "def format_input():", "Format the input")
        self.graph.add_node(func1)
        self.graph.add_node(func2)
        self.graph.add_node(func3)
        self.graph.add_node(func4)

        # Add class nodes
        cls1 = CodeNode("cls1", "Config", NodeType.CLASS, "app.py", 22, 40,
                        "class Config:", "Configuration handler")
        cls2 = CodeNode("cls2", "Formatter", NodeType.CLASS, "utils.py", 27, 30,
                        "class Formatter:", "Output formatter")
        self.graph.add_node(cls1)
        self.graph.add_node(cls2)

        # Add edges
        self.graph.add_edge(CodeEdge("f1", "fn1", EdgeType.CONTAINS))
        self.graph.add_edge(CodeEdge("f1", "fn2", EdgeType.CONTAINS))
        self.graph.add_edge(CodeEdge("f1", "cls1", EdgeType.CONTAINS))
        self.graph.add_edge(CodeEdge("f2", "fn3", EdgeType.CONTAINS))
        self.graph.add_edge(CodeEdge("f2", "fn4", EdgeType.CONTAINS))
        self.graph.add_edge(CodeEdge("f2", "cls2", EdgeType.CONTAINS))
        self.graph.add_edge(CodeEdge("fn1", "fn2", EdgeType.CALLS))
        self.graph.add_edge(CodeEdge("fn1", "fn3", EdgeType.CALLS))

        self.engine = QueryEngine(self.graph)

    def test_search_exact_name(self):
        """Test searching by exact name."""
        results = self.engine.search("main")

        self.assertGreater(len(results), 0)
        self.assertEqual(results[0].node.name, "main")
        self.assertEqual(results[0].match_type, "exact_name")

    def test_search_prefix(self):
        """Test searching by name prefix."""
        results = self.engine.search("format")

        self.assertGreater(len(results), 0)
        # Should find format_output and format_input
        names = [r.node.name for r in results]
        self.assertIn("format_output", names)
        self.assertIn("format_input", names)

    def test_search_contains(self):
        """Test searching by partial name match."""
        results = self.engine.search("arg")

        self.assertGreater(len(results), 0)
        names = [r.node.name for r in results]
        self.assertIn("parse_args", names)

    def test_search_no_results(self):
        """Test searching with no matching results."""
        results = self.engine.search("zzz_nonexistent_zzz")
        self.assertEqual(len(results), 0)

    def test_search_filter_by_type(self):
        """Test filtering search results by node type."""
        results = self.engine.search("format", node_types=[NodeType.CLASS])

        for result in results:
            self.assertEqual(result.node.node_type, NodeType.CLASS)

    def test_search_filter_by_file(self):
        """Test filtering search results by file path."""
        results = self.engine.search("format", file_filter="utils.py")

        for result in results:
            self.assertIn("utils.py", result.node.file_path)

    def test_search_max_results(self):
        """Test limiting search results."""
        results = self.engine.search("format", max_results=1)
        self.assertEqual(len(results), 1)

    def test_search_by_file(self):
        """Test searching by file path."""
        results = self.engine.search_by_file("app.py")

        self.assertGreater(len(results), 0)
        for result in results:
            self.assertIn("app.py", result.node.file_path)

    def test_search_by_file_partial(self):
        """Test searching by partial file path."""
        results = self.engine.search_by_file("utils")

        self.assertGreater(len(results), 0)
        for result in results:
            self.assertIn("utils", result.node.file_path)

    def test_get_dependencies_outgoing(self):
        """Test getting outgoing dependencies."""
        deps = self.engine.get_dependencies("fn1", direction="outgoing")
        dep_ids = [d.node_id for d in deps]

        self.assertIn("fn2", dep_ids)
        self.assertIn("fn3", dep_ids)

    def test_get_dependencies_incoming(self):
        """Test getting incoming dependencies."""
        deps = self.engine.get_dependencies("fn2", direction="incoming")
        dep_ids = [d.node_id for d in deps]

        self.assertIn("fn1", dep_ids)

    def test_get_dependencies_with_edge_type_filter(self):
        """Test getting dependencies filtered by edge type."""
        deps = self.engine.get_dependencies(
            "fn1", direction="outgoing", edge_types=[EdgeType.CALLS]
        )
        dep_ids = [d.node_id for d in deps]

        self.assertIn("fn2", dep_ids)
        self.assertIn("fn3", dep_ids)

    def test_get_dependencies_depth(self):
        """Test getting dependencies at depth > 1."""
        deps = self.engine.get_dependencies("fn1", direction="outgoing", depth=2)
        # fn1 -> fn2 (depth 1), fn1 -> fn3 (depth 1)
        # fn3 is in utils.py which contains Formatter class (via CONTAINS edge)
        dep_ids = [d.node_id for d in deps]
        self.assertIn("fn2", dep_ids)
        self.assertIn("fn3", dep_ids)

    def test_get_classes(self):
        """Test getting all classes."""
        classes = self.engine.get_classes()
        names = [c.name for c in classes]

        self.assertIn("Config", names)
        self.assertIn("Formatter", names)

    def test_get_classes_by_file(self):
        """Test getting classes filtered by file."""
        classes = self.engine.get_classes("app.py")
        self.assertEqual(len(classes), 1)
        self.assertEqual(classes[0].name, "Config")

    def test_get_functions(self):
        """Test getting all functions."""
        functions = self.engine.get_functions()
        names = [f.name for f in functions]

        self.assertIn("main", names)
        self.assertIn("parse_args", names)
        self.assertIn("format_output", names)
        self.assertIn("format_input", names)

    def test_get_functions_by_file(self):
        """Test getting functions filtered by file."""
        functions = self.engine.get_functions("utils.py")
        names = [f.name for f in functions]

        self.assertIn("format_output", names)
        self.assertIn("format_input", names)
        self.assertNotIn("main", names)

    def test_get_related_context(self):
        """Test getting related context for nodes."""
        context = self.engine.get_related_context(["fn1"])

        ids = [n.node_id for n in context]
        self.assertIn("fn1", ids)
        # Should include related nodes
        self.assertGreater(len(context), 1)

    def test_fuzzy_name_match(self):
        """Test fuzzy name matching with camelCase/snake_case."""
        self.assertTrue(self.engine._fuzzy_name_match("parseArgs", "parse"))
        self.assertTrue(self.engine._fuzzy_name_match("parse_args", "parse"))
        self.assertTrue(self.engine._fuzzy_name_match("ParseArgs", "parse"))
        self.assertFalse(self.engine._fuzzy_name_match("something", "parse"))


class TestQueryEngineWithIndexer(unittest.TestCase):
    """Integration tests for the query engine with a real indexed project."""

    def setUp(self):
        """Create a temporary project and index it."""
        self.tmpdir = tempfile.mkdtemp()
        self.project_dir = os.path.join(self.tmpdir, "project")
        os.makedirs(self.project_dir)

        # Create sample files
        with open(os.path.join(self.project_dir, "calc.py"), "w") as f:
            f.write('''"""Calculator module."""

class Calculator:
    """A simple calculator."""

    def add(self, a, b):
        """Add two numbers."""
        return a + b

    def subtract(self, a, b):
        """Subtract b from a."""
        return a - b

def create_calculator():
    """Create a Calculator instance."""
    return Calculator()
''')

        indexer = Indexer(project_root=self.project_dir)
        indexer.index(incremental=False)
        self.graph = indexer.get_graph()
        self.engine = QueryEngine(self.graph)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_indexed_search(self):
        """Test searching in an indexed project."""
        results = self.engine.search("Calculator")

        self.assertGreater(len(results), 0)
        names = [r.node.name for r in results]
        self.assertIn("Calculator", names)

    def test_indexed_search_function(self):
        """Test searching for a function in an indexed project."""
        results = self.engine.search("add")

        self.assertGreater(len(results), 0)
        names = [r.node.name for r in results]
        self.assertIn("add", names)

    def test_indexed_get_classes(self):
        """Test getting classes from an indexed project."""
        classes = self.engine.get_classes()
        names = [c.name for c in classes]

        self.assertIn("Calculator", names)


if __name__ == "__main__":
    unittest.main()
