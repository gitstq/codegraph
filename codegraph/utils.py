"""Utility functions for CodeGraph."""

import hashlib
import os
import re


def compute_file_hash(file_path):
    """Compute SHA-256 hash of a file's content.

    Args:
        file_path: Path to the file.

    Returns:
        Hex digest string of the SHA-256 hash, or empty string on error.
    """
    try:
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()
    except (IOError, OSError):
        return ""


def get_file_extension(file_path):
    """Get the lowercase file extension without the dot.

    Args:
        file_path: Path to the file.

    Returns:
        Lowercase extension string, e.g. 'py', 'js'.
    """
    _, ext = os.path.splitext(file_path)
    return ext.lstrip(".").lower()


def is_binary_file(file_path):
    """Check if a file is likely a binary file by reading the first 8192 bytes.

    Args:
        file_path: Path to the file.

    Returns:
        True if the file appears to be binary, False otherwise.
    """
    try:
        with open(file_path, "rb") as f:
            chunk = f.read(8192)
        if not chunk:
            return False
        # Check for null bytes which indicate binary content
        if b"\x00" in chunk:
            return True
        return False
    except (IOError, OSError):
        return True


def read_file_content(file_path):
    """Read file content as UTF-8 text.

    Args:
        file_path: Path to the file.

    Returns:
        File content as string, or empty string on error.
    """
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except (IOError, OSError):
        return ""


def normalize_path(path):
    """Normalize a file path to use forward slashes and remove trailing slashes.

    Args:
        path: The path to normalize.

    Returns:
        Normalized path string.
    """
    return os.path.normpath(path).replace(os.sep, "/")


def should_ignore_path(path, ignore_patterns=None):
    """Check if a path matches any of the given ignore patterns.

    Supports simple glob-like patterns: *, **, and directory prefixes.

    Args:
        path: The file path to check.
        ignore_patterns: List of ignore pattern strings.

    Returns:
        True if the path should be ignored, False otherwise.
    """
    if ignore_patterns is None:
        ignore_patterns = []

    normalized = normalize_path(path)
    basename = os.path.basename(normalized)

    for pattern in ignore_patterns:
        pattern = pattern.strip()
        if not pattern:
            continue

        # Handle directory-only patterns (ending with /)
        if pattern.endswith("/"):
            dir_name = pattern.rstrip("/")
            if dir_name in normalized.split("/"):
                return True
            continue

        # Convert glob pattern to regex
        regex_pattern = fnmatch_to_regex(pattern)
        if re.search(regex_pattern, basename) or re.search(regex_pattern, normalized):
            return True

    return False


def fnmatch_to_regex(pattern):
    """Convert a simple glob pattern to a regex pattern.

    Args:
        pattern: Glob pattern string.

    Returns:
        Regex pattern string.
    """
    result = ""
    i = 0
    while i < len(pattern):
        c = pattern[i]
        if c == "*":
            if i + 1 < len(pattern) and pattern[i + 1] == "*":
                # ** matches everything including path separators
                result += ".*"
                i += 2
                continue
            else:
                # * matches everything except path separators
                result += "[^/]*"
        elif c == "?":
            result += "[^/]"
        elif c == ".":
            result += "\\."
        elif c in r"\+^${}()|[]":
            result += "\\" + c
        else:
            result += c
        i += 1
    return result


def truncate_string(text, max_length=200):
    """Truncate a string to a maximum length, adding ellipsis if needed.

    Args:
        text: The string to truncate.
        max_length: Maximum length of the output string.

    Returns:
        Truncated string.
    """
    if len(text) <= max_length:
        return text
    return text[: max_length - 3] + "..."


def get_default_ignore_patterns():
    """Get default ignore patterns for common non-source directories and files.

    Returns:
        List of default ignore pattern strings.
    """
    return [
        ".git/",
        "__pycache__/",
        "node_modules/",
        ".svn/",
        ".hg/",
        "venv/",
        ".venv/",
        "env/",
        ".env/",
        "dist/",
        "build/",
        ".tox/",
        ".eggs/",
        "*.egg-info/",
        ".codegraph/",
        "*.pyc",
        "*.pyo",
        "*.so",
        "*.dylib",
        "*.dll",
        "*.exe",
        "*.o",
        "*.a",
        "*.lib",
        "*.min.js",
        "*.min.css",
        "*.map",
        "*.lock",
        "*.log",
        "*.tar.gz",
        "*.zip",
        "*.whl",
        "package-lock.json",
        "yarn.lock",
        "Cargo.lock",
        "go.sum",
        "target/",
        "vendor/",
    ]
