"""Rust language parser.

Extracts functions, structs, enums, traits, impls, and use statements from Rust source files.
"""

import re
from typing import List

from codegraph.graph import CodeNode, NodeType
from codegraph.parser.base import BaseParser


class RustParser(BaseParser):
    """Parser for Rust source files."""

    # Function declaration
    FUNC_PATTERN = re.compile(
        r"^(?:pub\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+(?P<name>\w+)\s*"
        r"(?:<[^>]*>\s*)?\((?P<params>[^)]*)\)",
        re.MULTILINE,
    )

    # Struct declaration
    STRUCT_PATTERN = re.compile(
        r"^(?:pub\s+)?struct\s+(?P<name>\w+)"
        r"(?:\s*<[^>]*>)?"
        r"(?:\s*\((?P<tuple>[^)]*)\)|\s*\{|\s*;)",
        re.MULTILINE,
    )

    # Enum declaration
    ENUM_PATTERN = re.compile(
        r"^(?:pub\s+)?enum\s+(?P<name>\w+)"
        r"(?:\s*<[^>]*>)?\s*\{",
        re.MULTILINE,
    )

    # Trait declaration
    TRAIT_PATTERN = re.compile(
        r"^(?:pub\s+)?trait\s+(?P<name>\w+)"
        r"(?:\s*<[^>]*>)?"
        r"(?:\s*:\s*(?P<supertraits>[^{]+))?\s*(\{|;)",
        re.MULTILINE,
    )

    # Impl block
    IMPL_PATTERN = re.compile(
        r"^(?:pub\s+)?(?:unsafe\s+)?impl"
        r"(?:\s*<[^>]*>)?"
        r"\s+(?!(?:for\s))(?P<name>\w+)"
        r"(?:\s*<[^>]*>)?\s*\{",
        re.MULTILINE,
    )

    # Impl for trait
    IMPL_FOR_PATTERN = re.compile(
        r"^(?:pub\s+)?(?:unsafe\s+)?impl"
        r"(?:\s*<[^>]*>)?"
        r"\s+(?P<trait_name>\w+)"
        r"(?:\s*<[^>]*>)?"
        r"\s+for\s+(?P<for_name>\w+)"
        r"(?:\s*<[^>]*>)?\s*\{",
        re.MULTILINE,
    )

    # Use statements
    USE_PATTERN = re.compile(
        r"use\s+(?P<path>[\w:]+(?:::\{[\w,\s]+\})?(?:::\*)?)(?:\s+as\s+(?P<alias>\w+))?\s*;",
        re.MULTILINE,
    )

    # Mod statements
    MOD_PATTERN = re.compile(
        r"^(?:pub\s+)?mod\s+(?P<name>\w+)\s*;",
        re.MULTILINE,
    )

    def parse(self, file_path: str, content: str) -> List[CodeNode]:
        """Parse Rust source code and extract code entities.

        Args:
            file_path: Path to the source file.
            content: Rust source code content.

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

        # Extract use statements
        for match in self.USE_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            path = match.group("path")
            alias = match.group("alias") or ""

            node = CodeNode(
                node_id=self._make_node_id(file_path, path, start_line),
                name=path,
                node_type=NodeType.IMPORT,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature="use {};".format(path),
                metadata={"module": path, "alias": alias},
            )
            nodes.append(node)

        # Extract mod statements
        for match in self.MOD_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.MODULE,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature="mod {};".format(name),
            )
            nodes.append(node)

        # Extract traits
        for match in self.TRAIT_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            supertraits = match.group("supertraits") or ""

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            signature = "trait {}".format(name)
            if supertraits.strip():
                signature += ": {}".format(supertraits.strip())

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.TRAIT,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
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
                signature="enum {}".format(name),
                docstring=docstring,
            )
            nodes.append(node)

        # Extract structs
        for match in self.STRUCT_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.STRUCT,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature="struct {}".format(name),
                docstring=docstring,
            )
            nodes.append(node)

        # Extract impl blocks
        for match in self.IMPL_FOR_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            trait_name = match.group("trait_name")
            for_name = match.group("for_name")

            end_line = self._find_brace_end(lines, start_line - 1)

            node = CodeNode(
                node_id=self._make_node_id(file_path, "impl_{}_for_{}".format(trait_name, for_name), start_line),
                name="impl {} for {}".format(trait_name, for_name),
                node_type=NodeType.FUNCTION,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature="impl {} for {}".format(trait_name, for_name),
            )
            nodes.append(node)

        for match in self.IMPL_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")

            end_line = self._find_brace_end(lines, start_line - 1)

            node = CodeNode(
                node_id=self._make_node_id(file_path, "impl_{}".format(name), start_line),
                name="impl {}".format(name),
                node_type=NodeType.FUNCTION,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature="impl {}".format(name),
            )
            nodes.append(node)

        # Extract functions
        for match in self.FUNC_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            params = match.group("params") or ""

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.FUNCTION,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature="fn {}({})".format(name, params),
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
            line = lines[i]
            j = 0
            while j < len(line):
                ch = line[j]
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
                if ch in ('"', "'"):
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
                        return i + 1
                j += 1

        return len(lines)
