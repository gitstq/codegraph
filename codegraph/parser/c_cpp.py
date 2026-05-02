"""C/C++ language parser.

Extracts functions, structs, classes, namespaces, and includes from C/C++ source files.
"""

import re
from typing import List

from codegraph.graph import CodeNode, NodeType
from codegraph.parser.base import BaseParser


class CCppParser(BaseParser):
    """Parser for C and C++ source files."""

    # Include statements
    INCLUDE_PATTERN = re.compile(
        r'#include\s+(?:"(?P<local>[^"]+)"|<(?P<system>[^>]+)>)',
        re.MULTILINE,
    )

    # Namespace declaration
    NAMESPACE_PATTERN = re.compile(
        r"namespace\s+(?P<name>\w+)\s*\{",
        re.MULTILINE,
    )

    # Class/struct declaration
    CLASS_PATTERN = re.compile(
        r"(?:(?:class|struct|union)\s+(?P<name>\w+)"
        r"(?:\s*:\s*(?P<bases>[^{]+))?\s*\{)",
        re.MULTILINE,
    )

    # Function definition
    FUNC_PATTERN = re.compile(
        r"^(?:(?:static|extern|inline|virtual|explicit|constexpr|template\s*<[^>]*>)\s+)*"
        r"(?:(?:(?:void|int|long|short|unsigned|signed|char|float|double|bool|auto|"
        r"(?:class|struct|enum)\s+\w+|(?:\w+(?:::\w+)*(?:\s*<[^>]*>)?(?:\s*\*+)?))"
        r"(?:\s*&(?:\s*const)?)?)\s+)+"
        r"(?P<name>\w+)\s*\((?P<params>[^)]*)\)"
        r"(?:\s*(?:const|override|final|noexcept)(?:\s*\([^)]*\))?\s*)*"
        r"(?:\s*->\s*[^{]+)?\s*\{",
        re.MULTILINE,
    )

    # Typedef
    TYPEDEF_PATTERN = re.compile(
        r"typedef\s+(?P<name>\w+)\s*;",
        re.MULTILINE,
    )

    # Enum
    ENUM_PATTERN = re.compile(
        r"(?:enum\s+(?:class\s+)?(?P<name>\w+)\s*(?::\s*\w+)?\s*\{)",
        re.MULTILINE,
    )

    # Macro definition
    DEFINE_PATTERN = re.compile(
        r"#define\s+(?P<name>\w+)(?:\((?P<params>[^)]*)\))?\s+(?P<value>.+)",
        re.MULTILINE,
    )

    def parse(self, file_path: str, content: str) -> List[CodeNode]:
        """Parse C/C++ source code and extract code entities.

        Args:
            file_path: Path to the source file.
            content: C/C++ source code content.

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

        # Extract includes
        for match in self.INCLUDE_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            local = match.group("local") or ""
            system = match.group("system") or ""
            header = local or system

            node = CodeNode(
                node_id=self._make_node_id(file_path, header, start_line),
                name=header,
                node_type=NodeType.IMPORT,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature='#include <{}>'.format(header) if system else '#include "{}"'.format(header),
                metadata={"module": header, "is_system": bool(system)},
            )
            nodes.append(node)

        # Extract macros
        for match in self.DEFINE_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            params = match.group("params") or ""
            value = match.group("value").strip()

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.CONSTANT,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature="#define {}{}".format(
                    name, "({})".format(params) if params else ""
                ),
                metadata={"value": value},
            )
            nodes.append(node)

        # Extract namespaces
        for match in self.NAMESPACE_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")

            end_line = self._find_brace_end(lines, start_line - 1)

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.NAMESPACE,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature="namespace {} {{".format(name),
            )
            nodes.append(node)

        # Extract enums
        for match in self.ENUM_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.ENUM,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature="enum {};".format(name),
                docstring=docstring,
            )
            nodes.append(node)

        # Extract classes and structs
        for match in self.CLASS_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            bases = match.group("bases") or ""

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            signature = "class {}".format(name)
            if bases.strip():
                signature += " : {}".format(bases.strip())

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
        cpp_keywords = {
            "if", "else", "for", "while", "do", "switch", "case", "try",
            "catch", "return", "throw", "new", "delete", "sizeof", "typeof",
            "typedef", "using", "class", "struct", "union", "enum", "namespace",
        }

        for match in self.FUNC_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            params = match.group("params") or ""

            # Skip C++ keywords
            if name in cpp_keywords:
                continue

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.FUNCTION,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature="{}({})".format(name, params),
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
