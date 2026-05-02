"""Go language parser.

Extracts functions, types, interfaces, imports, and packages from Go source files.
"""

import re
from typing import List

from codegraph.graph import CodeNode, NodeType
from codegraph.parser.base import BaseParser


class GoParser(BaseParser):
    """Parser for Go source files."""

    # Package declaration
    PACKAGE_PATTERN = re.compile(r"^package\s+(?P<name>\w+)", re.MULTILINE)

    # Function declaration
    FUNC_PATTERN = re.compile(
        r"func\s+(?:\(\s*(?P<receiver>[^)]+)\)\s+)?(?P<name>\w+)\s*\((?P<params>[^)]*)\)",
        re.MULTILINE,
    )

    # Type declaration
    TYPE_PATTERN = re.compile(
        r"type\s+(?P<name>\w+)\s+(?P<kind>struct|interface|map|slice|alias|func)",
        re.MULTILINE,
    )

    # Type alias (type X = Y)
    TYPE_ALIAS_PATTERN = re.compile(
        r"type\s+(?P<name>\w+)\s*=",
        re.MULTILINE,
    )

    # Import block
    IMPORT_PATTERN = re.compile(
        r"(?:import\s+(?P<module>[^\n]+)|import\s*\(\s*(?P<block>.*?)\s*\))",
        re.MULTILINE | re.DOTALL,
    )

    def parse(self, file_path: str, content: str) -> List[CodeNode]:
        """Parse Go source code and extract code entities.

        Args:
            file_path: Path to the source file.
            content: Go source code content.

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
                signature="package {}".format(pkg_name),
            )
            nodes.append(node)

        # Extract imports
        for match in self.IMPORT_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            module = match.group("module") or ""
            block = match.group("block") or ""

            if module:
                module = module.strip().strip('"').strip("'")
                node = CodeNode(
                    node_id=self._make_node_id(file_path, module, start_line),
                    name=module,
                    node_type=NodeType.IMPORT,
                    file_path=file_path,
                    line_start=start_line,
                    line_end=start_line,
                    signature='import "{}"'.format(module),
                    metadata={"module": module},
                )
                nodes.append(node)
            elif block:
                for imp_line in block.strip().split("\n"):
                    imp_line = imp_line.strip().strip('"').strip("'")
                    if imp_line and not imp_line.startswith("//"):
                        node = CodeNode(
                            node_id=self._make_node_id(file_path, imp_line, start_line),
                            name=imp_line,
                            node_type=NodeType.IMPORT,
                            file_path=file_path,
                            line_start=start_line,
                            line_end=start_line,
                            signature='import "{}"'.format(imp_line),
                            metadata={"module": imp_line},
                        )
                        nodes.append(node)

        # Extract types (struct, interface)
        for match in self.TYPE_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            kind = match.group("kind")

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            node_type = NodeType.STRUCT if kind == "struct" else NodeType.INTERFACE
            signature = "type {} {}".format(name, kind)

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=node_type,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
                metadata={"kind": kind},
            )
            nodes.append(node)

        # Extract type aliases
        for match in self.TYPE_ALIAS_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.INTERFACE,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature="type {} = ...".format(name),
            )
            nodes.append(node)

        # Extract functions
        for match in self.FUNC_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            params = match.group("params") or ""
            receiver = match.group("receiver") or ""

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            is_method = bool(receiver.strip())
            signature = "func "
            if receiver.strip():
                signature += "({}) ".format(receiver.strip())
            signature += "{}({})".format(name, params)

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.METHOD if is_method else NodeType.FUNCTION,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
                metadata={"params": params.strip(), "receiver": receiver.strip()},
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
            line = lines[i]
            j = 0
            while j < len(line):
                ch = line[j]
                if in_line_comment:
                    break
                if in_string:
                    if ch == '\\':
                        j += 1
                    elif ch == string_char:
                        in_string = False
                    j += 1
                    continue
                if ch in ('"', "'", '`'):
                    in_string = True
                    string_char = ch
                    j += 1
                    continue
                if ch == '/' and j + 1 < len(line) and line[j + 1] == '/':
                    in_line_comment = True
                    break
                if ch == '{':
                    brace_count += 1
                    found_open = True
                elif ch == '}':
                    brace_count -= 1
                    if found_open and brace_count == 0:
                        return i + 1  # 1-based
                j += 1

        return len(lines)
