"""Code indexing engine.

Scans project directories, parses code files, and builds/maintains
the code knowledge graph with incremental update support.
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Set, Tuple

from codegraph.graph import CodeGraph, CodeNode, CodeEdge, EdgeType, NodeType
from codegraph.parser import get_parser, supported_extensions
from codegraph.utils import (
    compute_file_hash,
    get_file_extension,
    is_binary_file,
    normalize_path,
    read_file_content,
    should_ignore_path,
    get_default_ignore_patterns,
)


# Default cache directory name
CACHE_DIR = ".codegraph"
METADATA_FILE = "metadata.json"
GRAPH_FILE = "graph.json"


class IndexMetadata:
    """Tracks file indexing state for incremental updates.

    Attributes:
        file_hashes: Dictionary mapping file paths to their content hashes.
        file_mtimes: Dictionary mapping file paths to modification timestamps.
        indexed_files: Set of indexed file paths.
    """

    def __init__(self):
        self.file_hashes: Dict[str, str] = {}
        self.file_mtimes: Dict[str, float] = {}
        self.indexed_files: Set[str] = set()

    def to_dict(self) -> Dict:
        """Serialize metadata to a dictionary."""
        return {
            "file_hashes": self.file_hashes,
            "file_mtimes": self.file_mtimes,
            "indexed_files": list(self.indexed_files),
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "IndexMetadata":
        """Deserialize metadata from a dictionary."""
        meta = cls()
        meta.file_hashes = data.get("file_hashes", {})
        meta.file_mtimes = data.get("file_mtimes", {})
        meta.indexed_files = set(data.get("indexed_files", []))
        return meta

    def save(self, file_path: str) -> None:
        """Save metadata to a JSON file."""
        os.makedirs(os.path.dirname(file_path) if os.path.dirname(file_path) else ".", exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, file_path: str) -> "IndexMetadata":
        """Load metadata from a JSON file."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return cls.from_dict(data)
        except (IOError, OSError, json.JSONDecodeError):
            return cls()


class Indexer:
    """Code indexing engine that scans directories and builds knowledge graphs.

    Supports incremental indexing by tracking file modification times and
    content hashes.

    Attributes:
        project_root: Root directory of the project.
        cache_dir: Directory for storing index cache files.
        ignore_patterns: List of file/path patterns to ignore.
        max_workers: Maximum number of parallel workers for indexing.
    """

    def __init__(
        self,
        project_root: str,
        cache_dir: Optional[str] = None,
        ignore_patterns: Optional[List[str]] = None,
        max_workers: int = 4,
    ):
        self.project_root = os.path.abspath(project_root)
        self.cache_dir = cache_dir or os.path.join(self.project_root, CACHE_DIR)
        self.ignore_patterns = ignore_patterns or []
        self.max_workers = max_workers

        # Combine user patterns with defaults
        self._all_patterns = get_default_ignore_patterns() + self.ignore_patterns

        # Load existing metadata
        self.metadata = IndexMetadata.load(
            os.path.join(self.cache_dir, METADATA_FILE)
        )

    def _get_graph_path(self) -> str:
        """Get the path to the graph cache file."""
        return os.path.join(self.cache_dir, GRAPH_FILE)

    def _get_metadata_path(self) -> str:
        """Get the path to the metadata cache file."""
        return os.path.join(self.cache_dir, METADATA_FILE)

    def _scan_directory(self) -> List[str]:
        """Scan the project directory for source files.

        Returns:
            List of absolute file paths to indexable source files.
        """
        source_files = []
        supported_exts = set(supported_extensions())

        for root, dirs, files in os.walk(self.project_root):
            # Filter out ignored directories
            dirs[:] = [
                d for d in dirs
                if not should_ignore_path(os.path.join(root, d), self._all_patterns)
            ]

            for filename in files:
                file_path = os.path.join(root, filename)
                rel_path = os.path.relpath(file_path, self.project_root)

                # Check ignore patterns
                if should_ignore_path(rel_path, self._all_patterns):
                    continue

                # Check file extension
                ext = get_file_extension(file_path)
                if ext and ".{}".format(ext) in supported_exts:
                    # Check if binary
                    if not is_binary_file(file_path):
                        source_files.append(file_path)

        return source_files

    def _needs_reindex(self, file_path: str) -> bool:
        """Check if a file needs to be re-indexed.

        A file needs re-indexing if:
        - It has never been indexed
        - Its modification time has changed
        - Its content hash has changed

        Args:
            file_path: Absolute path to the file.

        Returns:
            True if the file needs re-indexing.
        """
        rel_path = normalize_path(os.path.relpath(file_path, self.project_root))

        try:
            current_mtime = os.path.getmtime(file_path)
        except OSError:
            return False

        if rel_path not in self.metadata.indexed_files:
            return True

        if rel_path not in self.metadata.file_mtimes:
            return True

        if abs(self.metadata.file_mtimes[rel_path] - current_mtime) > 0.001:
            # mtime changed, verify with hash
            current_hash = compute_file_hash(file_path)
            if current_hash != self.metadata.file_hashes.get(rel_path, ""):
                return True

        return False

    def _parse_file(self, file_path: str) -> List[CodeNode]:
        """Parse a single file and return its code nodes.

        Args:
            file_path: Absolute path to the file.

        Returns:
            List of CodeNode objects extracted from the file.
        """
        parser = get_parser(file_path)
        if parser is None:
            return []

        content = read_file_content(file_path)
        if not content:
            return []

        return parser.parse(file_path, content)

    def _build_edges(self, graph: CodeGraph, nodes: List[CodeNode], file_path: str) -> List[CodeEdge]:
        """Build edges between nodes in a file.

        Creates CONTAINS edges (file -> entity), BELONGS_TO edges (method -> class),
        and IMPORTS edges.

        Args:
            graph: The code graph.
            nodes: List of nodes from a single file.
            file_path: Path of the file.

        Returns:
            List of CodeEdge objects.
        """
        edges = []
        file_node = None
        class_nodes = {}

        for node in nodes:
            if node.node_type == NodeType.FILE:
                file_node = node
            elif node.node_type == NodeType.CLASS:
                class_nodes[node.name] = node

        if file_node is None:
            return edges

        for node in nodes:
            if node.node_type == NodeType.FILE:
                continue

            # File contains entity
            edges.append(CodeEdge(
                source_id=file_node.node_id,
                target_id=node.node_id,
                edge_type=EdgeType.CONTAINS,
            ))

            # Method belongs to class
            if node.node_type == NodeType.METHOD:
                # Try to find the containing class by checking line ranges
                for class_name, class_node in class_nodes.items():
                    if class_node.line_start < node.line_start < class_node.line_end:
                        edges.append(CodeEdge(
                            source_id=class_node.node_id,
                            target_id=node.node_id,
                            edge_type=EdgeType.BELONGS_TO,
                        ))
                        break

            # Import edges
            if node.node_type == NodeType.IMPORT:
                module = node.metadata.get("module", "")
                if module:
                    # Try to find a matching file or module node
                    for target_node in graph.nodes.values():
                        if target_node.node_type == NodeType.FILE:
                            target_name = os.path.basename(target_node.file_path)
                            target_name_no_ext = os.path.splitext(target_name)[0]
                            if module.endswith(target_name_no_ext) or module == target_name:
                                edges.append(CodeEdge(
                                    source_id=file_node.node_id,
                                    target_id=target_node.node_id,
                                    edge_type=EdgeType.IMPORTS,
                                ))
                                break

        return edges

    def index(self, incremental: bool = True, verbose: bool = False) -> Dict:
        """Index the project directory and build/update the knowledge graph.

        Args:
            incremental: If True, only re-index changed files.
            verbose: If True, print progress information.

        Returns:
            Dictionary with indexing statistics.
        """
        # Scan for source files
        all_files = self._scan_directory()

        if verbose:
            print("Found {} source files".format(len(all_files)))

        # Determine which files need indexing
        if incremental:
            files_to_index = [f for f in all_files if self._needs_reindex(f)]
        else:
            files_to_index = all_files

        if verbose:
            print("Need to index {} files".format(len(files_to_index)))

        # Load existing graph for incremental updates
        graph = CodeGraph.load(self._get_graph_path())

        # Remove nodes for files that are being re-indexed
        files_to_remove = set()
        for fp in files_to_index:
            rel_path = normalize_path(os.path.relpath(fp, self.project_root))
            files_to_remove.add(rel_path)

        for rel_path in files_to_remove:
            node_ids = list(graph.file_index.get(rel_path, []))
            for nid in node_ids:
                graph.remove_node(nid)

        # Also remove nodes for deleted files
        current_rel_paths = set()
        for fp in all_files:
            current_rel_paths.add(normalize_path(os.path.relpath(fp, self.project_root)))

        deleted_files = self.metadata.indexed_files - current_rel_paths
        for rel_path in deleted_files:
            node_ids = list(graph.file_index.get(rel_path, []))
            for nid in node_ids:
                graph.remove_node(nid)
            self.metadata.indexed_files.discard(rel_path)
            self.metadata.file_hashes.pop(rel_path, None)
            self.metadata.file_mtimes.pop(rel_path, None)

        # Parse files and build graph
        new_nodes_count = 0
        new_edges_count = 0

        def process_file(file_path):
            """Process a single file and return its nodes and edges."""
            nodes = self._parse_file(file_path)
            edges = self._build_edges(graph, nodes, file_path)
            return file_path, nodes, edges

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(process_file, fp): fp for fp in files_to_index
            }

            for future in as_completed(futures):
                file_path = futures[future]
                try:
                    fp, nodes, edges = future.result()
                    for node in nodes:
                        graph.add_node(node)
                    for edge in edges:
                        graph.add_edge(edge)
                    new_nodes_count += len(nodes)
                    new_edges_count += len(edges)

                    # Update metadata
                    rel_path = normalize_path(os.path.relpath(file_path, self.project_root))
                    self.metadata.file_hashes[rel_path] = compute_file_hash(file_path)
                    self.metadata.file_mtimes[rel_path] = os.path.getmtime(file_path)
                    self.metadata.indexed_files.add(rel_path)

                    if verbose:
                        print("  Indexed: {}".format(rel_path))
                except Exception as e:
                    if verbose:
                        print("  Error indexing {}: {}".format(file_path, e))

        # Save graph and metadata
        graph.save(self._get_graph_path())
        self.metadata.save(self._get_metadata_path())

        stats = graph.get_statistics()
        stats["files_indexed"] = len(files_to_index)
        stats["new_nodes"] = new_nodes_count
        stats["new_edges"] = new_edges_count
        stats["deleted_files"] = len(deleted_files)

        return stats

    def get_graph(self) -> CodeGraph:
        """Load and return the current code graph.

        Returns:
            CodeGraph instance with all indexed data.
        """
        return CodeGraph.load(self._get_graph_path())

    def clean(self) -> None:
        """Remove all index cache files."""
        import shutil
        if os.path.exists(self.cache_dir):
            shutil.rmtree(self.cache_dir)
        self.metadata = IndexMetadata()
