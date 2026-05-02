"""Tests for the code indexer module."""

import json
import os
import shutil
import tempfile
import unittest

from codegraph.indexer import Indexer, IndexMetadata
from codegraph.graph import CodeGraph, NodeType


class TestIndexMetadata(unittest.TestCase):
    """Tests for the IndexMetadata class."""

    def test_serialization(self):
        """Test that metadata can be serialized and deserialized."""
        meta = IndexMetadata()
        meta.file_hashes["test.py"] = "abc123"
        meta.file_mtimes["test.py"] = 1234567890.0
        meta.indexed_files.add("test.py")

        data = meta.to_dict()
        restored = IndexMetadata.from_dict(data)

        self.assertEqual(restored.file_hashes["test.py"], "abc123")
        self.assertEqual(restored.file_mtimes["test.py"], 1234567890.0)
        self.assertIn("test.py", restored.indexed_files)

    def test_save_and_load(self):
        """Test that metadata can be saved to and loaded from a file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "metadata.json")
            meta = IndexMetadata()
            meta.file_hashes["a.py"] = "hash1"
            meta.indexed_files.add("a.py")
            meta.save(path)

            loaded = IndexMetadata.load(path)
            self.assertEqual(loaded.file_hashes["a.py"], "hash1")
            self.assertIn("a.py", loaded.indexed_files)

    def test_load_nonexistent(self):
        """Test loading metadata from a nonexistent file returns empty metadata."""
        meta = IndexMetadata.load("/nonexistent/path/metadata.json")
        self.assertEqual(len(meta.file_hashes), 0)
        self.assertEqual(len(meta.indexed_files), 0)


class TestIndexer(unittest.TestCase):
    """Tests for the Indexer class."""

    def setUp(self):
        """Create a temporary project directory with sample files."""
        self.tmpdir = tempfile.mkdtemp()
        self.project_dir = os.path.join(self.tmpdir, "project")
        os.makedirs(self.project_dir)

        # Create a sample Python file
        self.py_file = os.path.join(self.project_dir, "main.py")
        with open(self.py_file, "w", encoding="utf-8") as f:
            f.write('''# Main module
import os
import sys

MAX_SIZE = 100

def greet(name):
    """Greet someone."""
    return "Hello, " + name

class Calculator:
    """A simple calculator."""

    def add(self, a, b):
        return a + b

    def multiply(self, a, b):
        return a * b
''')

        # Create a sample JavaScript file
        self.js_file = os.path.join(self.project_dir, "utils.js")
        with open(self.js_file, "w", encoding="utf-8") as f:
            f.write('''// Utility functions
import fs from 'fs';

export function helper(x) {
    return x * 2;
}

class Formatter {
    format(text) {
        return text.trim();
    }
}
''')

    def tearDown(self):
        """Clean up temporary directory."""
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_scan_directory(self):
        """Test that the indexer finds source files."""
        indexer = Indexer(project_root=self.project_dir)
        files = indexer._scan_directory()

        basenames = [os.path.basename(f) for f in files]
        self.assertIn("main.py", basenames)
        self.assertIn("utils.js", basenames)

    def test_full_index(self):
        """Test full indexing of a project."""
        indexer = Indexer(project_root=self.project_dir)
        stats = indexer.index(incremental=False)

        self.assertGreater(stats["files_indexed"], 0)
        self.assertGreater(stats["total_nodes"], 0)
        self.assertGreater(stats["total_files"], 0)

    def test_incremental_index(self):
        """Test incremental indexing skips unchanged files."""
        indexer = Indexer(project_root=self.project_dir)
        stats1 = indexer.index(incremental=False)
        stats2 = indexer.index(incremental=True)

        # Second index should not re-index any files
        self.assertEqual(stats2["files_indexed"], 0)

    def test_incremental_detects_changes(self):
        """Test that incremental indexing detects file changes."""
        indexer = Indexer(project_root=self.project_dir)
        indexer.index(incremental=False)

        # Modify the Python file
        with open(self.py_file, "a", encoding="utf-8") as f:
            f.write("\ndef new_function():\n    pass\n")

        stats = indexer.index(incremental=True)
        self.assertGreater(stats["files_indexed"], 0)

    def test_get_graph(self):
        """Test that the graph can be loaded after indexing."""
        indexer = Indexer(project_root=self.project_dir)
        indexer.index(incremental=False)

        graph = indexer.get_graph()
        self.assertIsInstance(graph, CodeGraph)
        self.assertGreater(len(graph.nodes), 0)

    def test_graph_contains_file_nodes(self):
        """Test that indexed graph contains file nodes."""
        indexer = Indexer(project_root=self.project_dir)
        indexer.index(incremental=False)

        graph = indexer.get_graph()
        file_nodes = graph.get_nodes_by_type(NodeType.FILE)
        self.assertGreater(len(file_nodes), 0)

    def test_graph_contains_function_nodes(self):
        """Test that indexed graph contains function nodes."""
        indexer = Indexer(project_root=self.project_dir)
        indexer.index(incremental=False)

        graph = indexer.get_graph()
        func_nodes = graph.get_nodes_by_type(NodeType.FUNCTION)
        self.assertGreater(len(func_nodes), 0)

    def test_graph_contains_class_nodes(self):
        """Test that indexed graph contains class nodes."""
        indexer = Indexer(project_root=self.project_dir)
        indexer.index(incremental=False)

        graph = indexer.get_graph()
        class_nodes = graph.get_nodes_by_type(NodeType.CLASS)
        self.assertGreater(len(class_nodes), 0)

    def test_clean(self):
        """Test that clean removes the cache directory."""
        indexer = Indexer(project_root=self.project_dir)
        indexer.index(incremental=False)
        indexer.clean()

        self.assertFalse(os.path.exists(indexer.cache_dir))

    def test_ignores_binary_files(self):
        """Test that binary files are not indexed."""
        binary_file = os.path.join(self.project_dir, "image.png")
        with open(binary_file, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")

        indexer = Indexer(project_root=self.project_dir)
        files = indexer._scan_directory()
        basenames = [os.path.basename(f) for f in files]
        self.assertNotIn("image.png", basenames)


if __name__ == "__main__":
    unittest.main()
