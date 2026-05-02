"""Base parser class for all language parsers."""

from abc import ABC, abstractmethod
from typing import List

from codegraph.graph import CodeNode


class BaseParser(ABC):
    """Abstract base class for language-specific code parsers.

    All parsers must implement the parse() method which takes a file path
    and its content, and returns a list of CodeNode objects representing
    the code entities found in the file.
    """

    @abstractmethod
    def parse(self, file_path: str, content: str) -> List[CodeNode]:
        """Parse source code content and extract code entities.

        Args:
            file_path: Path to the source file.
            content: The source code content as a string.

        Returns:
            List of CodeNode objects representing found entities.
        """
        pass

    @staticmethod
    def _make_node_id(file_path: str, name: str, line: int) -> str:
        """Create a unique node ID based on file path, name, and line number.

        Args:
            file_path: Path to the source file.
            name: Name of the code entity.
            line: Line number where the entity is defined.

        Returns:
            Unique string identifier.
        """
        import hashlib
        raw = f"{file_path}:{name}:{line}"
        return hashlib.md5(raw.encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _extract_docstring_lines(content: str, start_line: int) -> str:
        """Extract a docstring or comment block following a definition.

        Looks for triple-quoted strings or comment blocks immediately
        following the given start line.

        Args:
            content: Full source code content.
            start_line: Line number (1-based) where the definition starts.

        Returns:
            Extracted docstring/comment text, or empty string.
        """
        lines = content.split("\n")
        # Look at lines after the definition
        doc_lines = []
        idx = start_line  # 0-based index

        # Skip the definition line itself
        if idx < len(lines):
            idx += 1

        # Skip blank lines between definition and docstring
        while idx < len(lines) and lines[idx].strip() == "":
            idx += 1

        if idx >= len(lines):
            return ""

        line = lines[idx].strip()

        # Triple-quoted string (Python style)
        if line.startswith('"""') or line.startswith("'''"):
            quote = line[:3]
            if len(line) > 3 and line.rstrip().endswith(quote) and len(line.rstrip()) > 6:
                return line[3:-3].strip()
            doc_lines.append(line[3:])
            idx += 1
            while idx < len(lines):
                if lines[idx].rstrip().endswith(quote):
                    doc_lines.append(lines[idx].rstrip()[:-3])
                    break
                doc_lines.append(lines[idx])
                idx += 1
            return "\n".join(doc_lines).strip()

        # JSDoc / JavaDoc style comments
        if line.startswith("/**"):
            if "*/" in line[3:]:
                return line[3:line.index("*/")].strip()
            doc_lines.append(line[3:].strip())
            idx += 1
            while idx < len(lines):
                if "*/" in lines[idx]:
                    doc_lines.append(lines[idx][:lines[idx].index("*/")].strip().lstrip("* "))
                    break
                stripped = lines[idx].strip()
                if stripped.startswith("*"):
                    doc_lines.append(stripped[1:].strip())
                else:
                    doc_lines.append(stripped)
                idx += 1
            return "\n".join(doc_lines).strip()

        # Single-line comment block
        if line.startswith("#") or line.startswith("//"):
            while idx < len(lines):
                stripped = lines[idx].strip()
                if stripped.startswith("#") or stripped.startswith("//"):
                    doc_lines.append(stripped.lstrip("#/ ").strip())
                    idx += 1
                else:
                    break
            return "\n".join(doc_lines).strip()

        return ""
