"""Java language parser.

Extracts classes, interfaces, enums, methods, imports, and packages from Java source files.
"""

import re
from typing import List

from codegraph.graph import CodeNode, NodeType
from codegraph.parser.base import BaseParser


class JavaParser(BaseParser):
    """Parser for Java source files."""

    # Package declaration
    PACKAGE_PATTERN = re.compile(r"^package\s+(?P<name>[\w.]+)\s*;", re.MULTILINE)

    # Import statements
    IMPORT_PATTERN = re.compile(
        r"^import\s+(?:static\s+)?(?P<path>[\w.*]+)\s*;",
        re.MULTILINE,
    )

    # Class declaration
    CLASS_PATTERN = re.compile(
        r"(?:public|private|protected|abstract|final|static)?\s*"
        r"class\s+(?P<name>\w+)"
        r"(?:\s*<[^>]*>)?"
        r"(?:\s+extends\s+(?P<extends>[\w,<>\s]+?))?"
        r"(?:\s+implements\s+(?P<implements>[\w,<>\s]+?))?\s*\{",
        re.MULTILINE,
    )

    # Interface declaration
    INTERFACE_PATTERN = re.compile(
        r"(?:public|private|protected|abstract|static)?\s*"
        r"interface\s+(?P<name>\w+)"
        r"(?:\s*<[^>]*>)?"
        r"(?:\s+extends\s+(?P<extends>[\w,<>\s]+?))?\s*\{",
        re.MULTILINE,
    )

    # Enum declaration
    ENUM_PATTERN = re.compile(
        r"(?:public|private|protected|static)?\s*"
        r"enum\s+(?P<name>\w+)"
        r"(?:\s+implements\s+(?P<implements>[\w,<>\s]+?))?\s*\{",
        re.MULTILINE,
    )

    # Method declaration
    METHOD_PATTERN = re.compile(
        r"(?:public|private|protected|static|final|abstract|synchronized|native)?\s*"
        r"(?:(?:class|interface|enum|void|int|long|short|byte|char|boolean|float|double|"
        r"\w+(?:<[^>]*>)?(?:\[\])*)\s+)?"
        r"(?P<name>\w+)\s*\((?P<params>[^)]*)\)"
        r"(?:\s+throws\s+[\w,\s]+)?\s*(?:\{|;)",
        re.MULTILINE,
    )

    def parse(self, file_path: str, content: str) -> List[CodeNode]:
        """Parse Java source code and extract code entities.

        Args:
            file_path: Path to the source file.
            content: Java source code content.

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

        # Extract package declaration
        pkg_match = self.PACKAGE_PATTERN.search(content)
        if pkg_match:
            start_line = content[:pkg_match.start()].count("\n") + 1
            pkg_name = pkg_match.group("name")

            node = CodeNode(
                node_id=self._make_node_id(file_path, pkg_name, start_line),
                name=pkg_name,
                node_type=NodeType.PACKAGE,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature="package {};".format(pkg_name),
            )
            nodes.append(node)

        # Extract imports
        for match in self.IMPORT_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            path = match.group("path")

            node = CodeNode(
                node_id=self._make_node_id(file_path, path, start_line),
                name=path,
                node_type=NodeType.IMPORT,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature="import {};".format(path),
                metadata={"module": path},
            )
            nodes.append(node)

        # Extract enums
        for match in self.ENUM_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            implements = match.group("implements") or ""

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            signature = "enum {}".format(name)
            if implements.strip():
                signature += " implements {}".format(implements.strip())

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.ENUM,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
            )
            nodes.append(node)

        # Extract interfaces
        for match in self.INTERFACE_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            extends = match.group("extends") or ""

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            signature = "interface {}".format(name)
            if extends.strip():
                signature += " extends {}".format(extends.strip())

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.INTERFACE,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
            )
            nodes.append(node)

        # Extract classes
        for match in self.CLASS_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            extends = match.group("extends") or ""
            implements = match.group("implements") or ""

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            signature = "class {}".format(name)
            if extends.strip():
                signature += " extends {}".format(extends.strip())
            if implements.strip():
                signature += " implements {}".format(implements.strip())

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.CLASS,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
                metadata={
                    "extends": extends.strip(),
                    "implements": [i.strip() for i in implements.split(",") if i.strip()],
                },
            )
            nodes.append(node)

        # Extract methods (filter out keywords that look like methods)
        java_keywords = {
            "if", "else", "for", "while", "do", "switch", "case", "try",
            "catch", "finally", "return", "throw", "new", "super", "this",
            "class", "interface", "enum", "import", "package", "void",
        }

        for match in self.METHOD_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            params = match.group("params") or ""

            # Skip Java keywords
            if name in java_keywords:
                continue

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            # Determine if this is a method (inside a class) or a function
            is_method = self._is_indented(lines, start_line - 1)

            signature = "{}({})".format(name, params)

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.METHOD if is_method else NodeType.FUNCTION,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
                metadata={"params": params.strip()},
            )
            nodes.append(node)

        return nodes

    def _find_brace_end(self, lines, start_idx):
        """Find the end line of a brace-delimited block.

        Args:
            lines: List of source code lines.
            start_idx: 0-based index of the line containing the opening brace.

        Returns:
            1-based line number of the closing brace.
        """
        brace_count = 0
        found_open = False

        for i in range(start_idx, len(lines)):
            in_string = False
            string_char = ""
            in_line_comment = False
            in_block_comment = False
            line = lines[i]
            j = 0
            while j < len(line):
                ch = line[j]
                if in_block_comment:
                    if ch == '*' and j + 1 < len(line) and line[j + 1] == '/':
                        in_block_comment = False
                        j += 2
                        continue
                    j += 1
                    continue
                if in_line_comment:
                    break
                if in_string:
                    if ch == '\\':
                        j += 2
                        continue
                    if ch == string_char:
                        in_string = False
                    j += 1
                    continue
                if ch == '/' and j + 1 < len(line) and line[j + 1] == '/':
                    in_line_comment = True
                    break
                if ch == '/' and j + 1 < len(line) and line[j + 1] == '*':
                    in_block_comment = True
                    j += 2
                    continue
                if ch in ('"', "'"):
                    in_string = True
                    string_char = ch
                    j += 1
                    continue
                if ch == '{':
                    brace_count += 1
                    found_open = True
                elif ch == '}':
                    brace_count -= 1
                    if found_open and brace_count == 0:
                        return i + 1
                j += 1

        return len(lines)

    def _is_indented(self, lines, line_idx):
        """Check if a line is indented (inside a class or interface).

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
