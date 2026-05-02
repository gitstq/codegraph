"""Parser registry - manages language-specific parsers."""

from codegraph.parser.base import BaseParser
from codegraph.parser.python import PythonParser
from codegraph.parser.javascript import JavaScriptParser
from codegraph.parser.go import GoParser
from codegraph.parser.rust import RustParser
from codegraph.parser.java import JavaParser
from codegraph.parser.c_cpp import CCppParser

# Registry mapping file extensions to parser instances
PARSER_REGISTRY = {
    ".py": PythonParser(),
    ".pyw": PythonParser(),
    ".js": JavaScriptParser(),
    ".jsx": JavaScriptParser(),
    ".mjs": JavaScriptParser(),
    ".cjs": JavaScriptParser(),
    ".ts": JavaScriptParser(),
    ".tsx": JavaScriptParser(),
    ".go": GoParser(),
    ".rs": RustParser(),
    ".java": JavaParser(),
    ".c": CCppParser(),
    ".h": CCppParser(),
    ".cpp": CCppParser(),
    ".cc": CCppParser(),
    ".cxx": CCppParser(),
    ".hpp": CCppParser(),
    ".hxx": CCppParser(),
    ".hh": CCppParser(),
}


def get_parser(file_path):
    """Get the appropriate parser for a file based on its extension.

    Args:
        file_path: Path to the source file.

    Returns:
        BaseParser instance if a parser is available, None otherwise.
    """
    import os
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()
    return PARSER_REGISTRY.get(ext)


def supported_extensions():
    """Get a list of all supported file extensions.

    Returns:
        Sorted list of file extension strings (with dots).
    """
    return sorted(PARSER_REGISTRY.keys())
