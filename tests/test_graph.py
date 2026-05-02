"""Tests for the code graph data structures."""

import json
import os
import tempfile
import unittest

from codegraph.graph import (
    CodeGraph, CodeNode, CodeEdge,
    NodeType, EdgeType,
)


class TestCodeNode(unittest.TestCase):
    """Tests for the CodeNode class."""

    def test_create_node(self):
        """Test creating a basic node."""
        node = CodeNode(
            node_id="test1",
            name="MyClass",
            node_type=NodeType.CLASS,
            file_path="test.py",
            line_start=10,
            line_end=50,
        )
        self.assertEqual(node.node_id, "test1")
        self.assertEqual(node.name, "MyClass")
        self.assertEqual(node.node_type, NodeType.CLASS)
        self.assertEqual(node.file_path, "test.py")
        self.assertEqual(node.line_start, 10)
        self.assertEqual(node.line_end, 50)

    def test_serialization(self):
        """Test node serialization to dict."""
        node = CodeNode(
            node_id="test1",
            name="MyFunc",
            node_type=NodeType.FUNCTION,
            file_path="test.py",
            signature="def MyFunc():",
            docstring="A test function.",
            metadata={"params": ""},
        )
        data = node.to_dict()

        self.assertEqual(data["node_id"], "test1")
        self.assertEqual(data["name"], "MyFunc")
        self.assertEqual(data["node_type"], "function")
        self.assertEqual(data["signature"], "def MyFunc():")
        self.assertEqual(data["docstring"], "A test function.")

    def test_deserialization(self):
        """Test node deserialization from dict."""
        data = {
            "node_id": "test1",
            "name": "MyClass",
            "node_type": "class",
            "file_path": "test.py",
            "line_start": 1,
            "line_end": 10,
            "signature": "class MyClass:",
            "docstring": "",
            "metadata": {"bases": []},
        }
        node = CodeNode.from_dict(data)

        self.assertEqual(node.node_id, "test1")
        self.assertEqual(node.name, "MyClass")
        self.assertEqual(node.node_type, NodeType.CLASS)

    def test_round_trip(self):
        """Test that serialization and deserialization are consistent."""
        original = CodeNode(
            node_id="abc",
            name="Test",
            node_type=NodeType.FUNCTION,
            file_path="a.py",
            line_start=5,
            line_end=20,
            signature="def Test():",
            docstring="Docs",
            metadata={"key": "value"},
        )
        restored = CodeNode.from_dict(original.to_dict())

        self.assertEqual(restored.node_id, original.node_id)
        self.assertEqual(restored.name, original.name)
        self.assertEqual(restored.node_type, original.node_type)
        self.assertEqual(restored.signature, original.signature)
        self.assertEqual(restored.docstring, original.docstring)
        self.assertEqual(restored.metadata, original.metadata)


class TestCodeEdge(unittest.TestCase):
    """Tests for the CodeEdge class."""

    def test_create_edge(self):
        """Test creating an edge."""
        edge = CodeEdge(
            source_id="node1",
            target_id="node2",
            edge_type=EdgeType.CALLS,
        )
        self.assertEqual(edge.source_id, "node1")
        self.assertEqual(edge.target_id, "node2")
        self.assertEqual(edge.edge_type, EdgeType.CALLS)

    def test_serialization(self):
        """Test edge serialization."""
        edge = CodeEdge("a", "b", EdgeType.IMPORTS, {"module": "os"})
        data = edge.to_dict()

        self.assertEqual(data["source_id"], "a")
        self.assertEqual(data["target_id"], "b")
        self.assertEqual(data["edge_type"], "imports")
        self.assertEqual(data["metadata"]["module"], "os")

    def test_deserialization(self):
        """Test edge deserialization."""
        data = {
            "source_id": "a",
            "target_id": "b",
            "edge_type": "contains",
            "metadata": {},
        }
        edge = CodeEdge.from_dict(data)

        self.assertEqual(edge.source_id, "a")
        self.assertEqual(edge.target_id, "b")
        self.assertEqual(edge.edge_type, EdgeType.CONTAINS)


class TestCodeGraph(unittest.TestCase):
    """Tests for the CodeGraph class."""

    def setUp(self):
        self.graph = CodeGraph()

    def test_empty_graph(self):
        """Test that a new graph is empty."""
        self.assertEqual(len(self.graph.nodes), 0)
        self.assertEqual(len(self.graph.edges), 0)
        self.assertEqual(len(self.graph.file_index), 0)

    def test_add_node(self):
        """Test adding a node."""
        node = CodeNode("n1", "Test", NodeType.FUNCTION, "test.py")
        self.graph.add_node(node)

        self.assertEqual(len(self.graph.nodes), 1)
        self.assertIn("n1", self.graph.nodes)

    def test_add_duplicate_node(self):
        """Test that adding a duplicate node overwrites the old one."""
        node1 = CodeNode("n1", "Old", NodeType.FUNCTION, "a.py")
        node2 = CodeNode("n1", "New", NodeType.FUNCTION, "b.py")
        self.graph.add_node(node1)
        self.graph.add_node(node2)

        self.assertEqual(len(self.graph.nodes), 1)
        self.assertEqual(self.graph.nodes["n1"].name, "New")

    def test_remove_node(self):
        """Test removing a node."""
        node = CodeNode("n1", "Test", NodeType.FUNCTION, "test.py")
        self.graph.add_node(node)
        result = self.graph.remove_node("n1")

        self.assertTrue(result)
        self.assertEqual(len(self.graph.nodes), 0)

    def test_remove_nonexistent_node(self):
        """Test removing a nonexistent node returns False."""
        result = self.graph.remove_node("nonexistent")
        self.assertFalse(result)

    def test_remove_node_removes_edges(self):
        """Test that removing a node also removes its edges."""
        n1 = CodeNode("n1", "A", NodeType.FUNCTION, "a.py")
        n2 = CodeNode("n2", "B", NodeType.FUNCTION, "b.py")
        self.graph.add_node(n1)
        self.graph.add_node(n2)
        self.graph.add_edge(CodeEdge("n1", "n2", EdgeType.CALLS))

        self.graph.remove_node("n1")
        self.assertEqual(len(self.graph.edges), 0)

    def test_add_edge(self):
        """Test adding an edge."""
        n1 = CodeNode("n1", "A", NodeType.FUNCTION, "a.py")
        n2 = CodeNode("n2", "B", NodeType.FUNCTION, "b.py")
        self.graph.add_node(n1)
        self.graph.add_node(n2)
        self.graph.add_edge(CodeEdge("n1", "n2", EdgeType.CALLS))

        self.assertEqual(len(self.graph.edges), 1)

    def test_add_edge_nonexistent_nodes(self):
        """Test that adding an edge with nonexistent nodes is ignored."""
        self.graph.add_edge(CodeEdge("n1", "n2", EdgeType.CALLS))
        self.assertEqual(len(self.graph.edges), 0)

    def test_get_nodes_by_file(self):
        """Test retrieving nodes by file path."""
        n1 = CodeNode("n1", "A", NodeType.FUNCTION, "test.py", line_start=1)
        n2 = CodeNode("n2", "B", NodeType.CLASS, "test.py", line_start=10)
        n3 = CodeNode("n3", "C", NodeType.FUNCTION, "other.py", line_start=1)
        self.graph.add_node(n1)
        self.graph.add_node(n2)
        self.graph.add_node(n3)

        test_nodes = self.graph.get_nodes_by_file("test.py")
        self.assertEqual(len(test_nodes), 2)

        other_nodes = self.graph.get_nodes_by_file("other.py")
        self.assertEqual(len(other_nodes), 1)

    def test_get_nodes_by_type(self):
        """Test retrieving nodes by type."""
        n1 = CodeNode("n1", "A", NodeType.FUNCTION, "a.py")
        n2 = CodeNode("n2", "B", NodeType.CLASS, "b.py")
        n3 = CodeNode("n3", "C", NodeType.FUNCTION, "c.py")
        self.graph.add_node(n1)
        self.graph.add_node(n2)
        self.graph.add_node(n3)

        func_nodes = self.graph.get_nodes_by_type(NodeType.FUNCTION)
        self.assertEqual(len(func_nodes), 2)

        class_nodes = self.graph.get_nodes_by_type(NodeType.CLASS)
        self.assertEqual(len(class_nodes), 1)

    def test_get_neighbors(self):
        """Test getting neighboring nodes."""
        n1 = CodeNode("n1", "A", NodeType.FUNCTION, "a.py")
        n2 = CodeNode("n2", "B", NodeType.FUNCTION, "b.py")
        n3 = CodeNode("n3", "C", NodeType.FUNCTION, "c.py")
        self.graph.add_node(n1)
        self.graph.add_node(n2)
        self.graph.add_node(n3)
        self.graph.add_edge(CodeEdge("n1", "n2", EdgeType.CALLS))
        self.graph.add_edge(CodeEdge("n1", "n3", EdgeType.CALLS))

        neighbors = self.graph.get_neighbors("n1")
        self.assertEqual(len(neighbors), 2)

    def test_get_neighbors_filtered(self):
        """Test getting neighbors filtered by edge type."""
        n1 = CodeNode("n1", "A", NodeType.FUNCTION, "a.py")
        n2 = CodeNode("n2", "B", NodeType.FUNCTION, "b.py")
        n3 = CodeNode("n3", "C", NodeType.FUNCTION, "c.py")
        self.graph.add_node(n1)
        self.graph.add_node(n2)
        self.graph.add_node(n3)
        self.graph.add_edge(CodeEdge("n1", "n2", EdgeType.CALLS))
        self.graph.add_edge(CodeEdge("n1", "n3", EdgeType.IMPORTS))

        call_neighbors = self.graph.get_neighbors("n1", EdgeType.CALLS)
        self.assertEqual(len(call_neighbors), 1)
        self.assertEqual(call_neighbors[0].node_id, "n2")

    def test_get_statistics(self):
        """Test computing graph statistics."""
        n1 = CodeNode("n1", "A", NodeType.FUNCTION, "a.py")
        n2 = CodeNode("n2", "B", NodeType.CLASS, "a.py")
        n3 = CodeNode("n3", "C", NodeType.FUNCTION, "b.py")
        self.graph.add_node(n1)
        self.graph.add_node(n2)
        self.graph.add_node(n3)
        self.graph.add_edge(CodeEdge("n1", "n2", EdgeType.CALLS))

        stats = self.graph.get_statistics()
        self.assertEqual(stats["total_nodes"], 3)
        self.assertEqual(stats["total_edges"], 1)
        self.assertEqual(stats["total_files"], 2)
        self.assertIn("function", stats["node_types"])
        self.assertIn("class", stats["node_types"])

    def test_clear(self):
        """Test clearing the graph."""
        self.graph.add_node(CodeNode("n1", "A", NodeType.FUNCTION, "a.py"))
        self.graph.add_edge(CodeEdge("n1", "n1", EdgeType.CALLS))
        self.graph.clear()

        self.assertEqual(len(self.graph.nodes), 0)
        self.assertEqual(len(self.graph.edges), 0)

    def test_serialization_round_trip(self):
        """Test graph serialization and deserialization."""
        n1 = CodeNode("n1", "Func1", NodeType.FUNCTION, "a.py", 1, 5, "def Func1():", "Doc")
        n2 = CodeNode("n2", "Class1", NodeType.CLASS, "b.py", 10, 30, "class Class1:", "")
        self.graph.add_node(n1)
        self.graph.add_node(n2)
        self.graph.add_edge(CodeEdge("n1", "n2", EdgeType.CALLS))

        data = self.graph.to_dict()
        restored = CodeGraph.from_dict(data)

        self.assertEqual(len(restored.nodes), 2)
        self.assertEqual(len(restored.edges), 1)
        self.assertEqual(restored.nodes["n1"].name, "Func1")
        self.assertEqual(restored.nodes["n2"].name, "Class1")

    def test_save_and_load(self):
        """Test saving and loading graph from file."""
        n1 = CodeNode("n1", "Test", NodeType.FUNCTION, "a.py")
        self.graph.add_node(n1)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "graph.json")
            self.graph.save(path)

            loaded = CodeGraph.load(path)
            self.assertEqual(len(loaded.nodes), 1)
            self.assertEqual(loaded.nodes["n1"].name, "Test")

    def test_load_nonexistent(self):
        """Test loading from nonexistent file returns empty graph."""
        graph = CodeGraph.load("/nonexistent/graph.json")
        self.assertEqual(len(graph.nodes), 0)


if __name__ == "__main__":
    unittest.main()
