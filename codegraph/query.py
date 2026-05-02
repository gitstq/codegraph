"""Query engine for the code knowledge graph.

Provides search functionality including keyword search, file path search,
dependency queries, and relevance ranking.
"""

import os
import re
from typing import Dict, List, Optional, Tuple

from codegraph.graph import CodeGraph, CodeNode, CodeEdge, EdgeType, NodeType


class QueryResult:
    """Represents a single query result with relevance scoring.

    Attributes:
        node: The matching CodeNode.
        score: Relevance score (higher is more relevant).
        match_type: Type of match (e.g., 'name', 'path', 'content').
        match_details: Additional details about the match.
    """

    def __init__(
        self,
        node: CodeNode,
        score: float = 0.0,
        match_type: str = "",
        match_details: str = "",
    ):
        self.node = node
        self.score = score
        self.match_type = match_type
        self.match_details = match_details

    def __repr__(self):
        return "QueryResult(node={!r}, score={:.2f}, type={!r})".format(
            self.node.name, self.score, self.match_type
        )


class QueryEngine:
    """Query engine for searching and navigating the code knowledge graph.

    Supports keyword search, file path search, dependency relationship
    queries, and relevance-based ranking of results.

    Attributes:
        graph: The CodeGraph to query against.
    """

    def __init__(self, graph: CodeGraph):
        self.graph = graph

    def search(
        self,
        keyword: str,
        node_types: Optional[List[NodeType]] = None,
        max_results: int = 50,
        file_filter: Optional[str] = None,
    ) -> List[QueryResult]:
        """Search for code entities matching a keyword.

        Performs fuzzy matching against entity names, signatures, and
        docstrings. Results are ranked by relevance score.

        Args:
            keyword: Search keyword or pattern.
            node_types: Optional list of node types to filter by.
            max_results: Maximum number of results to return.
            file_filter: Optional file path pattern to filter results.

        Returns:
            List of QueryResult objects, sorted by relevance score (descending).
        """
        results = []
        keyword_lower = keyword.lower()

        # Build regex pattern for fuzzy matching
        try:
            pattern = re.compile(re.escape(keyword_lower), re.IGNORECASE)
        except re.error:
            pattern = re.compile(re.escape(keyword), re.IGNORECASE)

        for node in self.graph.nodes.values():
            # Filter by node type
            if node_types and node.node_type not in node_types:
                continue

            # Filter by file path
            if file_filter:
                if file_filter.lower() not in node.file_path.lower():
                    continue

            # Skip file nodes in keyword search unless explicitly searching for files
            if node.node_type == NodeType.FILE and node_types is None:
                continue

            score = 0.0
            match_type = ""

            # Exact name match (highest score)
            if node.name.lower() == keyword_lower:
                score = 100.0
                match_type = "exact_name"
            # Name starts with keyword
            elif node.name.lower().startswith(keyword_lower):
                score = 80.0
                match_type = "prefix_name"
            # Name contains keyword
            elif keyword_lower in node.name.lower():
                score = 60.0
                match_type = "contains_name"
            # Keyword matches name parts (camelCase/snake_case splitting)
            elif self._fuzzy_name_match(node.name, keyword_lower):
                score = 50.0
                match_type = "fuzzy_name"
            # Signature match
            elif pattern.search(node.signature):
                score = 40.0
                match_type = "signature"
            # Docstring match
            elif node.docstring and keyword_lower in node.docstring.lower():
                score = 20.0
                match_type = "docstring"

            if score > 0:
                results.append(QueryResult(
                    node=node,
                    score=score,
                    match_type=match_type,
                ))

        # Sort by score descending
        results.sort(key=lambda r: r.score, reverse=True)

        return results[:max_results]

    def search_by_file(
        self,
        file_path: str,
        max_results: int = 100,
    ) -> List[QueryResult]:
        """Search for all entities in a specific file.

        Args:
            file_path: File path or partial path to search for.
            max_results: Maximum number of results.

        Returns:
            List of QueryResult objects for entities in matching files.
        """
        results = []
        file_path_lower = file_path.lower().replace("\\", "/")

        for node in self.graph.nodes.values():
            node_path = node.file_path.lower().replace("\\", "/")

            # Check if the file path matches
            if file_path_lower in node_path:
                results.append(QueryResult(
                    node=node,
                    score=100.0 if node_path.endswith(file_path_lower) else 50.0,
                    match_type="file_path",
                ))

        results.sort(key=lambda r: r.score, reverse=True)
        return results[:max_results]

    def get_dependencies(
        self,
        node_id: str,
        direction: str = "outgoing",
        edge_types: Optional[List[EdgeType]] = None,
        depth: int = 1,
    ) -> List[CodeNode]:
        """Get dependency nodes connected to a given node.

        Args:
            node_id: ID of the starting node.
            direction: 'outgoing' for edges from this node, 'incoming' for edges to this node.
            edge_types: Optional list of edge types to follow.
            depth: How many hops to traverse (1 = direct neighbors only).

        Returns:
            List of connected CodeNode objects.
        """
        if node_id not in self.graph.nodes:
            return []

        visited = set()
        visited.add(node_id)
        current_level = {node_id}
        result_nodes = []

        for _ in range(depth):
            next_level = set()
            for nid in current_level:
                if direction == "outgoing":
                    edges = self.graph.get_edges_from(nid)
                else:
                    edges = self.graph.get_edges_to(nid)

                for edge in edges:
                    if edge_types and edge.edge_type not in edge_types:
                        continue

                    target_id = edge.target_id if direction == "outgoing" else edge.source_id
                    if target_id not in visited:
                        visited.add(target_id)
                        next_level.add(target_id)
                        target_node = self.graph.get_node(target_id)
                        if target_node:
                            result_nodes.append(target_node)

            current_level = next_level

        return result_nodes

    def get_callers(self, node_id: str, depth: int = 1) -> List[CodeNode]:
        """Get nodes that call or reference the given node.

        Args:
            node_id: ID of the target node.
            depth: How many hops to traverse.

        Returns:
            List of CodeNode objects that reference the target.
        """
        return self.get_dependencies(
            node_id, direction="incoming",
            edge_types=[EdgeType.CALLS, EdgeType.REFERENCES],
            depth=depth,
        )

    def get_callees(self, node_id: str, depth: int = 1) -> List[CodeNode]:
        """Get nodes that the given node calls or references.

        Args:
            node_id: ID of the source node.
            depth: How many hops to traverse.

        Returns:
            List of CodeNode objects referenced by the source.
        """
        return self.get_dependencies(
            node_id, direction="outgoing",
            edge_types=[EdgeType.CALLS, EdgeType.REFERENCES],
            depth=depth,
        )

    def get_imports(self, file_path: str) -> List[CodeNode]:
        """Get all import nodes for a specific file.

        Args:
            file_path: Path of the file.

        Returns:
            List of import CodeNode objects.
        """
        nodes = self.graph.get_nodes_by_file(file_path)
        return [n for n in nodes if n.node_type == NodeType.IMPORT]

    def get_classes(self, file_path: Optional[str] = None) -> List[CodeNode]:
        """Get all class nodes, optionally filtered by file.

        Args:
            file_path: Optional file path to filter by.

        Returns:
            List of class CodeNode objects.
        """
        if file_path:
            nodes = self.graph.get_nodes_by_file(file_path)
            return [n for n in nodes if n.node_type == NodeType.CLASS]
        return self.graph.get_nodes_by_type(NodeType.CLASS)

    def get_functions(self, file_path: Optional[str] = None) -> List[CodeNode]:
        """Get all function/method nodes, optionally filtered by file.

        Args:
            file_path: Optional file path to filter by.

        Returns:
            List of function/method CodeNode objects.
        """
        if file_path:
            nodes = self.graph.get_nodes_by_file(file_path)
            return [n for n in nodes if n.node_type in (NodeType.FUNCTION, NodeType.METHOD)]
        return (
            self.graph.get_nodes_by_type(NodeType.FUNCTION)
            + self.graph.get_nodes_by_type(NodeType.METHOD)
        )

    def _fuzzy_name_match(self, name: str, keyword: str) -> bool:
        """Check if a keyword fuzzy-matches a name by splitting on common separators.

        Splits names on camelCase boundaries, underscores, and dots, then
        checks if any part starts with the keyword.

        Args:
            name: The entity name.
            keyword: The search keyword (lowercase).

        Returns:
            True if a fuzzy match is found.
        """
        # Split on camelCase boundaries, underscores, dots
        parts = re.split(r'(?<=[a-z])(?=[A-Z])|[_\.\-]', name)
        parts = [p.lower() for p in parts if p]

        for part in parts:
            if part.startswith(keyword):
                return True

        return False

    def get_related_context(
        self,
        node_ids: List[str],
        max_nodes: int = 20,
    ) -> List[CodeNode]:
        """Get a set of related nodes for context building.

        Expands from the given nodes by following edges to build a
        relevant context neighborhood.

        Args:
            node_ids: List of starting node IDs.
            max_nodes: Maximum number of nodes to return.

        Returns:
            List of CodeNode objects forming the context.
        """
        collected = []
        seen_ids = set(node_ids)

        # Add the starting nodes
        for nid in node_ids:
            node = self.graph.get_node(nid)
            if node:
                collected.append(node)

        # Expand one level
        for nid in node_ids:
            neighbors = self.graph.get_neighbors(nid)
            for neighbor in neighbors:
                if neighbor.node_id not in seen_ids:
                    seen_ids.add(neighbor.node_id)
                    collected.append(neighbor)

        # Sort by relevance (prefer classes, functions over imports)
        type_priority = {
            NodeType.CLASS: 5,
            NodeType.INTERFACE: 5,
            NodeType.STRUCT: 5,
            NodeType.TRAIT: 5,
            NodeType.FUNCTION: 4,
            NodeType.METHOD: 4,
            NodeType.ENUM: 3,
            NodeType.CONSTANT: 2,
            NodeType.IMPORT: 1,
            NodeType.FILE: 0,
        }

        collected.sort(
            key=lambda n: type_priority.get(n.node_type, 0),
            reverse=True,
        )

        return collected[:max_nodes]
