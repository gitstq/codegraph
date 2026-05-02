"""JavaScript/TypeScript language parser.

Extracts functions, classes, imports, exports, and variables from JS/TS files.
"""

import re
from typing import List

from codegraph.graph import CodeNode, NodeType
from codegraph.parser.base import BaseParser


class JavaScriptParser(BaseParser):
    """Parser for JavaScript and TypeScript source files."""

    # Function declaration
    FUNC_DECL_PATTERN = re.compile(
        r"(?:export\s+)?(?:default\s+)?"
        r"function\s+(?:\*(?:\s+)?(?P<generator>\w+)|(?P<name>\w+))"
        r"\s*\((?P<params>[^)]*)\)",
        re.MULTILINE,
    )

    # Arrow function and const/let/var function assignments
    ARROW_FUNC_PATTERN = re.compile(
        r"(?:export\s+)?(?:const|let|var)\s+(?P<name>\w+)\s*=\s*"
        r"(?:async\s+)?"
        r"(?:\((?P<params>[^)]*)\)|(?P<single_param>\w+))\s*=>",
        re.MULTILINE,
    )

    # Class declaration
    CLASS_PATTERN = re.compile(
        r"(?:export\s+)?(?:default\s+)?"
        r"class\s+(?P<name>\w+)"
        r"(?:\s+extends\s+(?P<extends>\w+))?"
        r"(?:\s+implements\s+(?P<implements>[\w,\s]+))?\s*\{",
        re.MULTILINE,
    )

    # Import statements
    IMPORT_PATTERN = re.compile(
        r"import\s+(?:(?P<default>\w+)\s*,?\s*)?"
        r"(?:\{(?P<named>[\w,\s*]+)\})?\s*"
        r"from\s+['\"](?P<module>[^'\"]+)['\"]"
        r"|import\s+['\"](?P<module_only>[^'\"]+)['\"]"
        r"|require\s*\(\s*['\"](?P<require>[^'\"]+)['\"]\s*\)",
        re.MULTILINE,
    )

    # Export statements
    EXPORT_PATTERN = re.compile(
        r"export\s+(?:default\s+)?"
        r"(?:(?P<names>[\w,\s*]+)\s+from\s+['\"](?P<from>[^'\"]+)['\"]"
        r"|(?P<single>\w+))",
        re.MULTILINE,
    )

    # Interface declaration (TypeScript)
    INTERFACE_PATTERN = re.compile(
        r"(?:export\s+)?interface\s+(?P<name>\w+)"
        r"(?:\s+extends\s+(?P<extends>[\w,\s]+))?\s*\{",
        re.MULTILINE,
    )

    # Type alias (TypeScript)
    TYPE_PATTERN = re.compile(
        r"(?:export\s+)?type\s+(?P<name>\w+)\s*=",
        re.MULTILINE,
    )

    def parse(self, file_path: str, content: str) -> List[CodeNode]:
        """Parse JavaScript/TypeScript source code and extract code entities.

        Args:
            file_path: Path to the source file.
            content: JS/TS source code content.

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
            module = (
                match.group("module")
                or match.group("module_only")
                or match.group("require")
                or ""
            )
            full_import = match.group(0).strip()

            node = CodeNode(
                node_id=self._make_node_id(file_path, full_import, start_line),
                name=full_import,
                node_type=NodeType.IMPORT,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature=full_import,
                metadata={"module": module},
            )
            nodes.append(node)

        # Extract interfaces (TypeScript)
        for match in self.INTERFACE_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            extends = match.group("extends") or ""

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            signature = f"interface {name}"
            if extends.strip():
                signature += f" extends {extends.strip()}"

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.INTERFACE,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
                metadata={"extends": [e.strip() for e in extends.split(",") if e.strip()]},
            )
            nodes.append(node)

        # Extract type aliases (TypeScript)
        for match in self.TYPE_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.INTERFACE,
                file_path=file_path,
                line_start=start_line,
                line_end=start_line,
                signature=f"type {name}",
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

            signature = f"class {name}"
            if extends.strip():
                signature += f" extends {extends.strip()}"
            if implements.strip():
                signature += f" implements {implements.strip()}"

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

        # Extract function declarations
        for match in self.FUNC_DECL_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name") or match.group("generator") or ""
            params = match.group("params") or ""
            is_generator = bool(match.group("generator"))

            end_line = self._find_brace_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            prefix = "* " if is_generator else ""
            signature = f"function {prefix}{name}({params})"

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.FUNCTION,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
                metadata={"params": params.strip(), "is_generator": is_generator},
            )
            nodes.append(node)

        # Extract arrow functions and const function assignments
        for match in self.ARROW_FUNC_PATTERN.finditer(content):
            start_line = content[:match.start()].count("\n") + 1
            name = match.group("name")
            params = match.group("params") or match.group("single_param") or ""

            end_line = self._find_arrow_end(lines, start_line - 1)
            docstring = self._extract_docstring_lines(content, start_line)

            signature = f"const {name} = ({params}) =>"

            node = CodeNode(
                node_id=self._make_node_id(file_path, name, start_line),
                name=name,
                node_type=NodeType.FUNCTION,
                file_path=file_path,
                line_start=start_line,
                line_end=end_line,
                signature=signature,
                docstring=docstring,
                metadata={"params": params.strip(), "is_arrow": True},
            )
            nodes.append(node)

        return nodes

    def _find_brace_end(self, lines: List[str], start_idx: int) -> int:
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
            for ch in lines[i]:
                if ch == "{":
                    brace_count += 1
                    found_open = True
                elif ch == "}":
                    brace_count -= 1
                    if found_open and brace_count == 0:
                        return i + 1  # 1-based

        return len(lines)

    def _find_arrow_end(self, lines: List[str], start_idx: int) -> int:
        """Find the end line of an arrow function expression.

        Args:
            lines: List of source code lines.
            start_idx: 0-based index of the arrow function line.

        Returns:
            1-based line number of the last line.
        """
        if start_idx >= len(lines):
            return len(lines)

        line = lines[start_idx]
        # If the body is on the same line without braces
        if "{" not in line:
            return start_idx + 1

        return self._find_brace_end(lines, start_idx)
