"""Python language parser.

Extracts functions, classes, imports, and decorators from Python source files.
"""

import re
from typing import List

from codegraph.graph import CodeNode, NodeType
from codegraph.parser.base import BaseParser


class PythonParser(BaseParser):
    """Parser for Python source files."""

    # Pattern for function definitions (including async)
    FUNC_PATTERN = re.compile(
        r"^[ \t]*(?P<decorators>(?:@\w+(?:\([^)]*\))?\s*\n[ \t]*)*)"
        r"(?P<async>async\s+)?"
        r"def\s+(?P<name>\w+)\s*\((?P<params>[^)]*)\)"
        r"(?:\s*->\s*(?P<return_type>[^:]+))?\s*:",
        re.MULTILINE,
    )

    # Pattern for class definitions
    CLASS_PATTERN = re.compile(
        r"^[ \t]*(?P<decorators>(?:@\w+(?:\([^)]*\))?\s*\n[ \t]*)*)"
        r"class\s+(?P<name>\w+)"
        r"(?:\((?P<bases>[^)]*)\))?\s*:",
        re.MULTILINE,
    )

    # Pattern for import statements
    IMPORT_PATTERN = re.compile(
        r"^(?:from\s+(?P<module>[\w.]+)\s+import\s+(?P<names>[\w,\s.*]+))"
        r"|(?:import\s+(?P<module_only>[\w., ]+))",
        re.MULTILINE,
    )

    # Pattern for module-level assignments (constants)
    CONSTANT_PATTERN = re.compile(
        r"^(?P<name>[A-Z_][A-Z0-9_]*)\s*=\s*(?P<value>.+)$",
        re.MULTILINE,
    )

    def parse(self, file_path: str, content: str) -> List[CodeNode]:
        """Parse Python source code and extract code entities.

        Args:
            file_path: Path to the source file.
            content: Python source code content.

        Returns:
            List of CodeNode objects.
        """
        nodes = []
        lines = content.split("\n")

        # Create file node
        file_node = CodeNode(
            node_id=self._make_node_id(file_path, "__file__", 0),
            name=file_path,
            node_type=NodeType.FILE,
            file_path=file_path,
            line_start=1,
            line_end=len(lines),
        )
        nodes.append(file_node)

        # Extract imports
        for match in self.IMPORT_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            module = match.group("module") or match.group("module_only") or ""
            names = match.group("names") or ""
            full_import = match.group(0).strip()

            node = CodeNode(
                node_id=self._make_node_id(file_path, full_import, start_line),
                name=full_import,
                node_type=NodeType.IMPORT,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature=full_import,
                metadata={"module": module.strip(), "names": names.strip()},
            )
            nodes.append(node)

        # Extract classes
        for match in self.CLASS_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            bases = match.group("bases") or ""
            decorators = match.group("decorators") or ""

            # Find the end of the class (next def/class at same or lower indentation)
            end_line = self._find_block_end(lines, start_line - 1)

            signature = f"class {name}"
            if bases.strip():
                signature += f"({bases.strip()})"
            if decorators.strip():
                signature = decorators.strip() + "\n" + signature

            docstring = self._extract_docstring_lines(content, start_line)

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.CLASS,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
                metadata={"bases": [b.strip() for b in bases.split(",") if b.strip()]},
            )
            nodes.append(node)

        # Extract functions
        for match in self.FUNC_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            params = match.group("params") or ""
            return_type = match.group("return_type") or ""
            is_async = bool(match.group("async"))
            decorators = match.group("decorators") or ""

            # Check if this function is inside a class (indented)
            is_method = self._is_indented(lines, start_line - 1)

            end_line = self._find_block_end(lines, start_line - 1)

            prefix = "async " if is_async else ""
            signature = f"{prefix}def {name}({params})"
            if return_type.strip():
                signature += f" -> {return_type.strip()}"
            if decorators.strip():
                signature = decorators.strip() + "\n" + signature

            docstring = self._extract_docstring_lines(content, start_line)

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.METHOD if is_method else NodeType.FUNCTION,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
                metadata={
                    "params": params.strip(),
                    "return_type": return_type.strip(),
                    "is_async": is_async,
                },
            )
            nodes.append(node)

        # Extract module-level constants
        for match in self.CONSTANT_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            # Skip if inside a function or class
            if self._is_indented(lines, start_line - 1):
                continue

            name = match.group("name")
            value = match.group("value").strip()

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.CONSTANT,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature=f"{name} = {value}",
            )
            nodes.append(node)

        return nodes

    def _find_block_end(self, lines: List[str], start_idx: int) -> int:
        """Find the end line of a code block by tracking indentation.

        Args:
            lines: List of source code lines.
            start_idx: 0-based index of the block's first line.

        Returns:
            1-based line number of the block's last line.
        """
        if start_idx >= len(lines):
            return len(lines)

        # Get the indentation of the block's first line
        first_line = lines[start_idx]
        base_indent = len(first_line) - len(first_line.lstrip())

        # The block body starts at the next line with greater indentation
        body_indent = None
        for i in range(start_idx + 1, len(lines)):
            line = lines[i]
            if line.strip() == "":
                continue
            current_indent = len(line) - len(line.lstrip())
            if current_indent > base_indent:
                body_indent = current_indent
                break
            else:
                # No body found
                return start_idx + 1

        if body_indent is None:
            return start_idx + 1

        # Find the last line that has indentation >= body_indent
        end_idx = start_idx + 1
        for i in range(start_idx + 1, len(lines)):
            line = lines[i]
            if line.strip() == "":
                end_idx = i
                continue
            current_indent = len(line) - len(line.lstrip())
            if current_indent >= body_indent:
                end_idx = i
            else:
                break

        return end_idx + 1  # Convert to 1-based

    def _is_indented(self, lines: List[str], line_idx: int) -> bool:
        """Check if a line is indented (inside a class or function).

        Args:
            lines: List of source code lines.
            line_idx: 0-based index of the line to check.

        Returns:
            True if the line is indented.
        """
        if line_idx <= 0:
            return False
        line = lines[line_idx]
        if line.strip() == "":
            return False
        current_indent = len(line) - len(line.lstrip())
        return current_indent > 0
