"""Knowledge graph data structures for CodeGraph.

Defines CodeNode, CodeEdge, and CodeGraph classes for representing
and managing code entities and their relationships.
"""

import json
import os
from enum import Enum
from typing import Dict, List, Optional


class NodeType(Enum):
    """Types of code entities that can be represented as nodes."""

    FILE = "file"
    CLASS = "class"
    FUNCTION = "function"
    METHOD = "method"
    VARIABLE = "variable"
    IMPORT = "import"
    MODULE = "module"
    INTERFACE = "interface"
    STRUCT = "struct"
    ENUM = "enum"
    TRAIT = "trait"
    NAMESPACE = "namespace"
    PACKAGE = "package"
    CONSTANT = "constant"


class EdgeType(Enum):
    """Types of relationships between code entities."""

    CONTAINS = "contains"          # File contains a class/function
    CALLS = "calls"                # Function calls another function
    IMPORTS = "imports"            # File imports a module
    INHERITS = "inherits"          # Class inherits from another class
    IMPLEMENTS = "implements"      # Class implements an interface
    REFERENCES = "references"      # General reference relationship
    BELONGS_TO = "belongs_to"      # Method belongs to a class
    DEPENDS_ON = "depends_on"      # File depends on another file


class CodeNode:
    """Represents a code entity in the knowledge graph.

    Attributes:
        node_id: Unique identifier for this node.
        name: Name of the code entity.
        node_type: Type of the entity (class, function, etc.).
        file_path: Path to the source file.
        line_start: Starting line number in the source file.
        line_end: Ending line number in the source file.
        signature: Code signature (e.g., function signature).
        docstring: Documentation string or comment.
        metadata: Additional metadata as a dictionary.
    """

    def __init__(
        self,
        node_id: str,
        name: str,
        node_type: NodeType,
        file_path: str = "",
        line_start: int = 0,
        line_end: int = 0,
        signature: str = "",
        docstring: str = "",
        metadata: Optional[Dict] = None,
    ):
        self.node_id = node_id
        self.name = name
        self.node_type = node_type
        self.file_path = file_path
        self.line_start = line_start
        self.line_end = line_end
        self.signature = signature
        self.docstring = docstring
        self.metadata = metadata or {}

    def to_dict(self) -> Dict:
        """Serialize the node to a dictionary."""
        return {
            "node_id": self.node_id,
            "name": self.name,
            "node_type": self.node_type.value,
            "file_path": self.file_path,
            "line_start": self.line_start,
            "line_end": self.line_end,
            "signature": self.signature,
            "docstring": self.docstring,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "CodeNode":
        """Deserialize a node from a dictionary."""
        return cls(
            node_id=data["node_id"],
            name=data["name"],
            node_type=NodeType(data["node_type"]),
            file_path=data.get("file_path", ""),
            line_start=data.get("line_start", 0),
            line_end=data.get("line_end", 0),
            signature=data.get("signature", ""),
            docstring=data.get("docstring", ""),
            metadata=data.get("metadata", {}),
        )

    def __repr__(self):
        return (
            f"CodeNode(id={self.node_id!r}, name={self.name!r}, "
            f"type={self.node_type.value!r})"
        )


class CodeEdge:
    """Represents a relationship between two code entities.

    Attributes:
        source_id: ID of the source node.
        target_id: ID of the target node.
        edge_type: Type of the relationship.
        metadata: Additional metadata as a dictionary.
    """

    def __init__(
        self,
        source_id: str,
        target_id: str,
        edge_type: EdgeType,
        metadata: Optional[Dict] = None,
    ):
        self.source_id = source_id
        self.target_id = target_id
        self.edge_type = edge_type
        self.metadata = metadata or {}

    def to_dict(self) -> Dict:
        """Serialize the edge to a dictionary."""
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "edge_type": self.edge_type.value,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "CodeEdge":
        """Deserialize an edge from a dictionary."""
        return cls(
            source_id=data["source_id"],
            target_id=data["target_id"],
            edge_type=EdgeType(data["edge_type"]),
            metadata=data.get("metadata", {}),
        )

    def __repr__(self):
        return (
            f"CodeEdge(source={self.source_id!r}, target={self.target_id!r}, "
            f"type={self.edge_type.value!r})"
        )


class CodeGraph:
    """Manages the code knowledge graph.

    Stores nodes and edges, provides CRUD operations, serialization,
    and statistics about the graph.

    Attributes:
        nodes: Dictionary mapping node IDs to CodeNode objects.
        edges: List of CodeEdge objects.
        file_index: Dictionary mapping file paths to lists of node IDs.
    """

    def __init__(self):
        self.nodes: Dict[str, CodeNode] = {}
        self.edges: List[CodeEdge] = []
        self.file_index: Dict[str, List[str]] = {}

    def add_node(self, node: CodeNode) -> None:
        """Add a node to the graph.

        Args:
            node: The CodeNode to add.
        """
        self.nodes[node.node_id] = node
        # Update file index
        if node.file_path:
            if node.file_path not in self.file_index:
                self.file_index[node.file_path] = []
            if node.node_id not in self.file_index[node.file_path]:
                self.file_index[node.file_path].append(node.node_id)

    def remove_node(self, node_id: str) -> bool:
        """Remove a node and all its connected edges from the graph.

        Args:
            node_id: ID of the node to remove.

        Returns:
            True if the node was found and removed, False otherwise.
        """
        if node_id not in self.nodes:
            return False

        node = self.nodes[node_id]

        # Remove from file index
        if node.file_path and node.file_path in self.file_index:
            self.file_index[node.file_path] = [
                nid for nid in self.file_index[node.file_path] if nid != node_id
            ]
            if not self.file_index[node.file_path]:
                del self.file_index[node.file_path]

        # Remove connected edges
        self.edges = [
            e for e in self.edges
            if e.source_id != node_id and e.target_id != node_id
        ]

        del self.nodes[node_id]
        return True

    def add_edge(self, edge: CodeEdge) -> None:
        """Add an edge to the graph.

        Args:
            edge: The CodeEdge to add.
        """
        # Only add if both nodes exist
        if edge.source_id in self.nodes and edge.target_id in self.nodes:
            self.edges.append(edge)

    def remove_edges_for_file(self, file_path: str) -> int:
        """Remove all edges connected to nodes in a specific file.

        Args:
            file_path: Path of the file whose edges should be removed.

        Returns:
            Number of edges removed.
        """
        node_ids = set(self.file_index.get(file_path, []))
        if not node_ids:
            return 0

        original_count = len(self.edges)
        self.edges = [
            e for e in self.edges
            if e.source_id not in node_ids and e.target_id not in node_ids
        ]
        return original_count - len(self.edges)

    def get_node(self, node_id: str) -> Optional[CodeNode]:
        """Get a node by its ID.

        Args:
            node_id: ID of the node to retrieve.

        Returns:
            CodeNode if found, None otherwise.
        """
        return self.nodes.get(node_id)

    def get_nodes_by_file(self, file_path: str) -> List[CodeNode]:
        """Get all nodes belonging to a specific file.

        Args:
            file_path: Path of the file.

        Returns:
            List of CodeNode objects in the file.
        """
        node_ids = self.file_index.get(file_path, [])
        return [self.nodes[nid] for nid in node_ids if nid in self.nodes]

    def get_nodes_by_type(self, node_type: NodeType) -> List[CodeNode]:
        """Get all nodes of a specific type.

        Args:
            node_type: The NodeType to filter by.

        Returns:
            List of CodeNode objects of the given type.
        """
        return [n for n in self.nodes.values() if n.node_type == node_type]

    def get_edges_from(self, node_id: str) -> List[CodeEdge]:
        """Get all edges originating from a node.

        Args:
            node_id: ID of the source node.

        Returns:
            List of CodeEdge objects.
        """
        return [e for e in self.edges if e.source_id == node_id]

    def get_edges_to(self, node_id: str) -> List[CodeEdge]:
        """Get all edges pointing to a node.

        Args:
            node_id: ID of the target node.

        Returns:
            List of CodeEdge objects.
        """
        return [e for e in self.edges if e.target_id == node_id]

    def get_neighbors(self, node_id: str, edge_type: Optional[EdgeType] = None) -> List[CodeNode]:
        """Get neighboring nodes connected by edges.

        Args:
            node_id: ID of the node.
            edge_type: Optional edge type to filter by.

        Returns:
            List of neighboring CodeNode objects.
        """
        neighbor_ids = set()
        for edge in self.edges:
            if edge_type and edge.edge_type != edge_type:
                continue
            if edge.source_id == node_id:
                neighbor_ids.add(edge.target_id)
            elif edge.target_id == node_id:
                neighbor_ids.add(edge.source_id)

        return [self.nodes[nid] for nid in neighbor_ids if nid in self.nodes]

    def get_files(self) -> List[str]:
        """Get all indexed file paths.

        Returns:
            Sorted list of file paths.
        """
        return sorted(self.file_index.keys())

    def get_statistics(self) -> Dict:
        """Compute statistics about the graph.

        Returns:
            Dictionary containing various statistics.
        """
        type_counts = {}
        for node in self.nodes.values():
            t = node.node_type.value
            type_counts[t] = type_counts.get(t, 0) + 1

        edge_type_counts = {}
        for edge in self.edges:
            t = edge.edge_type.value
            edge_type_counts[t] = edge_type_counts.get(t, 0) + 1

        # Count files by extension
        ext_counts = {}
        for fp in self.file_index:
            _, ext = os.path.splitext(fp)
            ext = ext.lstrip(".").lower() or "no_ext"
            ext_counts[ext] = ext_counts.get(ext, 0) + 1

        return {
            "total_nodes": len(self.nodes),
            "total_edges": len(self.edges),
            "total_files": len(self.file_index),
            "node_types": type_counts,
            "edge_types": edge_type_counts,
            "file_extensions": ext_counts,
        }

    def clear(self) -> None:
        """Remove all nodes and edges from the graph."""
        self.nodes.clear()
        self.edges.clear()
        self.file_index.clear()

    def to_dict(self) -> Dict:
        """Serialize the entire graph to a dictionary.

        Returns:
            Dictionary with 'nodes', 'edges', and 'file_index' keys.
        """
        return {
            "nodes": {nid: n.to_dict() for nid, n in self.nodes.items()},
            "edges": [e.to_dict() for e in self.edges],
            "file_index": self.file_index,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "CodeGraph":
        """Deserialize a graph from a dictionary.

        Args:
            data: Dictionary with 'nodes', 'edges', and 'file_index' keys.

        Returns:
            CodeGraph instance.
        """
        graph = cls()
        for nid, ndata in data.get("nodes", {}).items():
            graph.nodes[nid] = CodeNode.from_dict(ndata)
        for edata in data.get("edges", []):
            graph.edges.append(CodeEdge.from_dict(edata))
        graph.file_index = data.get("file_index", {})
        return graph

    def save(self, file_path: str) -> None:
        """Save the graph to a JSON file.

        Args:
            file_path: Path to the output JSON file.
        """
        os.makedirs(os.path.dirname(file_path) if os.path.dirname(file_path) else ".", exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, file_path: str) -> "CodeGraph":
        """Load a graph from a JSON file.

        Args:
            file_path: Path to the input JSON file.

        Returns:
            CodeGraph instance, or empty graph on error.
        """
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return cls.from_dict(data)
        except (IOError, OSError, json.JSONDecodeError, KeyError):
            return cls()

    def __repr__(self):
        return f"CodeGraph(nodes={len(self.nodes)}, edges={len(self.edges)}, files={len(self.file_index)})"
