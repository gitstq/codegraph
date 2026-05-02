"""CLI command definitions for CodeGraph.

Provides all CLI commands: init, index, query, context, stats, export, clean.
"""

import argparse
import os
import sys

from codegraph import __version__
from codegraph.context import ContextGenerator, ASSISTANT_CONFIGS
from codegraph.exporter import Exporter
from codegraph.indexer import Indexer
from codegraph.query import QueryEngine
from codegraph.token import TokenEstimator


def build_parser():
    """Build the argument parser with all CLI commands.

    Returns:
        Configured argparse.ArgumentParser instance.
    """
    parser = argparse.ArgumentParser(
        prog="codegraph",
        description="CodeGraph - A lightweight local code knowledge graph CLI tool "
                    "for AI coding assistants.",
        epilog="Examples:\n"
               "  codegraph init                  # Initialize index in current directory\n"
               "  codegraph index                 # Build/update code index\n"
               "  codegraph query parse           # Search for 'parse' in code\n"
               "  codegraph context claude        # Generate context for Claude Code\n"
               "  codegraph stats                 # Show index statistics\n"
               "  codegraph export markdown       # Export graph as Markdown\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "-v", "--version",
        action="version",
        version="CodeGraph v{}".format(__version__),
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # init command
    init_parser = subparsers.add_parser(
        "init",
        help="Initialize a new code index in the current directory",
    )
    init_parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Project root directory (default: current directory)",
    )

    # index command
    index_parser = subparsers.add_parser(
        "index",
        help="Build or update the code index",
    )
    index_parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Project root directory (default: current directory)",
    )
    index_parser.add_argument(
        "--full",
        action="store_true",
        default=False,
        help="Force full re-index (ignore incremental cache)",
    )
    index_parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        default=False,
        help="Show detailed progress information",
    )
    index_parser.add_argument(
        "-w", "--workers",
        type=int,
        default=4,
        help="Number of parallel indexing workers (default: 4)",
    )
    index_parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        help="Additional ignore patterns (can be specified multiple times)",
    )

    # query command
    query_parser = subparsers.add_parser(
        "query",
        help="Search the code graph for matching entities",
    )
    query_parser.add_argument(
        "keyword",
        help="Search keyword or pattern",
    )
    query_parser.add_argument(
        "--path",
        default=".",
        help="Project root directory (default: current directory)",
    )
    query_parser.add_argument(
        "--type",
        action="append",
        default=[],
        dest="types",
        help="Filter by node type (class, function, method, import, etc.)",
    )
    query_parser.add_argument(
        "--file",
        default=None,
        help="Filter results by file path",
    )
    query_parser.add_argument(
        "-n", "--max",
        type=int,
        default=20,
        help="Maximum number of results (default: 20)",
    )
    query_parser.add_argument(
        "--interactive",
        action="store_true",
        default=False,
        help="Start interactive query mode",
    )

    # context command
    context_parser = subparsers.add_parser(
        "context",
        help="Generate AI assistant context files",
    )
    context_parser.add_argument(
        "assistant",
        nargs="?",
        default="claude",
        help="AI assistant name (claude, codex, cursor, windsurf)",
    )
    context_parser.add_argument(
        "--path",
        default=".",
        help="Project root directory (default: current directory)",
    )
    context_parser.add_argument(
        "--files",
        nargs="+",
        default=None,
        help="Specific files to include in context",
    )
    context_parser.add_argument(
        "--keywords",
        nargs="+",
        default=None,
        help="Keywords to search for relevant code",
    )
    context_parser.add_argument(
        "--max-tokens",
        type=int,
        default=None,
        help="Maximum token count for context",
    )
    context_parser.add_argument(
        "--output",
        default=None,
        help="Output directory for context files",
    )
    context_parser.add_argument(
        "--list",
        action="store_true",
        default=False,
        help="List available AI assistants",
    )

    # stats command
    stats_parser = subparsers.add_parser(
        "stats",
        help="Display code graph statistics",
    )
    stats_parser.add_argument(
        "--path",
        default=".",
        help="Project root directory (default: current directory)",
    )
    stats_parser.add_argument(
        "--token-report",
        action="store_true",
        default=False,
        help="Include token estimation report",
    )

    # export command
    export_parser = subparsers.add_parser(
        "export",
        help="Export the code graph in various formats",
    )
    export_parser.add_argument(
        "format",
        nargs="?",
        default="markdown",
        help="Export format: json, markdown, text, dot (default: markdown)",
    )
    export_parser.add_argument(
        "--path",
        default=".",
        help="Project root directory (default: current directory)",
    )
    export_parser.add_argument(
        "-o", "--output",
        default=None,
        help="Output file path (default: stdout)",
    )

    # clean command
    clean_parser = subparsers.add_parser(
        "clean",
        help="Remove the index cache",
    )
    clean_parser.add_argument(
        "--path",
        default=".",
        help="Project root directory (default: current directory)",
    )
    clean_parser.add_argument(
        "-f", "--force",
        action="store_true",
        default=False,
        help="Skip confirmation prompt",
    )

    return parser


def cmd_init(args):
    """Handle the 'init' command.

    Args:
        args: Parsed command-line arguments.
    """
    project_root = os.path.abspath(args.path)

    if not os.path.isdir(project_root):
        print("Error: '{}' is not a valid directory.".format(args.path))
        sys.exit(1)

    cache_dir = os.path.join(project_root, ".codegraph")
    if os.path.exists(cache_dir):
        print("CodeGraph index already exists at: {}".format(cache_dir))
        print("Use 'codegraph index' to update the index.")
        return

    os.makedirs(cache_dir, exist_ok=True)
    print("CodeGraph index initialized at: {}".format(cache_dir))
    print("Run 'codegraph index' to build the code index.")


def cmd_index(args):
    """Handle the 'index' command.

    Args:
        args: Parsed command-line arguments.
    """
    project_root = os.path.abspath(args.path)

    if not os.path.isdir(project_root):
        print("Error: '{}' is not a valid directory.".format(args.path))
        sys.exit(1)

    indexer = Indexer(
        project_root=project_root,
        ignore_patterns=args.ignore,
        max_workers=args.workers,
    )

    print("Indexing project: {}".format(project_root))
    print("Mode: {}".format("Full" if args.full else "Incremental"))

    stats = indexer.index(incremental=not args.full, verbose=args.verbose)

    print("")
    print("Indexing complete!")
    print("  Files indexed:  {}".format(stats.get("files_indexed", 0)))
    print("  New nodes:      {}".format(stats.get("new_nodes", 0)))
    print("  New edges:      {}".format(stats.get("new_edges", 0)))
    print("  Deleted files:  {}".format(stats.get("deleted_files", 0)))
    print("  Total nodes:    {}".format(stats.get("total_nodes", 0)))
    print("  Total edges:    {}".format(stats.get("total_edges", 0)))
    print("  Total files:    {}".format(stats.get("total_files", 0)))


def cmd_query(args):
    """Handle the 'query' command.

    Args:
        args: Parsed command-line arguments.
    """
    project_root = os.path.abspath(args.path)

    indexer = Indexer(project_root=project_root)
    graph = indexer.get_graph()

    if not graph.nodes:
        print("No index found. Run 'codegraph index' first.")
        sys.exit(1)

    if args.interactive:
        _interactive_query(graph, project_root)
        return

    query_engine = QueryEngine(graph)

    # Parse type filters
    from codegraph.graph import NodeType
    type_map = {t.value: t for t in NodeType}
    node_types = None
    if args.types:
        node_types = []
        for t in args.types:
            if t in type_map:
                node_types.append(type_map[t])
            else:
                print("Warning: Unknown node type '{}'. Available: {}".format(
                    t, ", ".join(sorted(type_map.keys()))
                ))

    results = query_engine.search(
        keyword=args.keyword,
        node_types=node_types,
        max_results=args.max,
        file_filter=args.file,
    )

    if not results:
        print("No results found for '{}'.".format(args.keyword))
        return

    print("Found {} results for '{}':".format(len(results), args.keyword))
    print("")

    for result in results:
        node = result.node
        file_rel = node.file_path
        if file_rel.startswith(project_root):
            file_rel = os.path.relpath(file_rel, project_root)

        print("  [{:12s}] {:30s}  {}:{}  ({})".format(
            node.node_type.value,
            node.name[:30],
            file_rel,
            node.line_start,
            result.match_type,
        ))
        if node.signature:
            print("    {}".format(node.signature[:80]))
        if node.docstring:
            preview = node.docstring.split("\n")[0][:60]
            print("    # {}".format(preview))
        print("")


def _interactive_query(graph, project_root):
    """Run an interactive query session.

    Args:
        graph: The CodeGraph to query.
        project_root: Project root directory path.
    """
    query_engine = QueryEngine(graph)

    print("CodeGraph Interactive Query Mode")
    print("Type 'quit' or 'exit' to stop, 'help' for commands.")
    print("")

    while True:
        try:
            user_input = input("codegraph> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("")
            break

        if not user_input:
            continue

        if user_input.lower() in ("quit", "exit", "q"):
            break

        if user_input.lower() == "help":
            print("Commands:")
            print("  <keyword>        - Search for code entities")
            print("  file:<path>      - Search by file path")
            print("  type:<type>      - Filter by type (class, function, etc.)")
            print("  stats            - Show graph statistics")
            print("  files            - List indexed files")
            print("  quit/exit        - Exit interactive mode")
            print("")
            continue

        if user_input.lower() == "stats":
            stats = graph.get_statistics()
            print("  Nodes: {} | Edges: {} | Files: {}".format(
                stats["total_nodes"], stats["total_edges"], stats["total_files"]
            ))
            print("")
            continue

        if user_input.lower() == "files":
            for fp in graph.get_files():
                print("  {}".format(fp))
            print("")
            continue

        if user_input.startswith("file:"):
            path_query = user_input[5:].strip()
            results = query_engine.search_by_file(path_query)
        else:
            results = query_engine.search(user_input)

        if not results:
            print("  No results found.")
            print("")
            continue

        for result in results[:10]:
            node = result.node
            file_rel = node.file_path
            if file_rel.startswith(project_root):
                file_rel = os.path.relpath(file_rel, project_root)
            print("  [{:10s}] {:30s}  {}:{}".format(
                node.node_type.value, node.name[:30], file_rel, node.line_start
            ))
        if len(results) > 10:
            print("  ... and {} more results".format(len(results) - 10))
        print("")


def cmd_context(args):
    """Handle the 'context' command.

    Args:
        args: Parsed command-line arguments.
    """
    if args.list:
        print("Available AI assistants:")
        for name, config in sorted(ASSISTANT_CONFIGS.items()):
            print("  {:12s}  {}  (max tokens: {})".format(
                name, config["description"], config["max_tokens"]
            ))
        return

    project_root = os.path.abspath(args.path)

    indexer = Indexer(project_root=project_root)
    graph = indexer.get_graph()

    if not graph.nodes:
        print("No index found. Run 'codegraph index' first.")
        sys.exit(1)

    generator = ContextGenerator(graph)

    try:
        result = generator.generate_context(
            assistant=args.assistant,
            files=args.files,
            keywords=args.keywords,
            max_tokens=args.max_tokens,
            output_dir=args.output,
        )
    except ValueError as e:
        print("Error: {}".format(e))
        sys.exit(1)

    print("Context generated for {}".format(result["assistant"]))
    print("  Output:     {}".format(result["output_path"]))
    print("  Nodes:      {}".format(result["node_count"]))
    print("  Tokens:     ~{:,}".format(result["token_count"]))
    print("  Code:       ~{:,} tokens".format(result["code_tokens"]))
    print("  Comments:   ~{:,} tokens".format(result["comment_tokens"]))
    print("  Limit:      {:,} tokens".format(result["token_limit"]))


def cmd_stats(args):
    """Handle the 'stats' command.

    Args:
        args: Parsed command-line arguments.
    """
    project_root = os.path.abspath(args.path)

    indexer = Indexer(project_root=project_root)
    graph = indexer.get_graph()

    if not graph.nodes:
        print("No index found. Run 'codegraph index' first.")
        sys.exit(1)

    stats = graph.get_statistics()

    print("CodeGraph Statistics")
    print("=" * 50)
    print("")
    print("  Total Files:    {}".format(stats["total_files"]))
    print("  Total Nodes:    {}".format(stats["total_nodes"]))
    print("  Total Edges:    {}".format(stats["total_edges"]))
    print("")

    if stats["node_types"]:
        print("  Node Types:")
        for ntype, count in sorted(stats["node_types"].items(), key=lambda x: -x[1]):
            bar = "#" * min(count, 40)
            print("    {:16s} {:5d}  {}".format(ntype, count, bar))
        print("")

    if stats["edge_types"]:
        print("  Edge Types:")
        for etype, count in sorted(stats["edge_types"].items(), key=lambda x: -x[1]):
            print("    {:16s} {:5d}".format(etype, count))
        print("")

    if stats["file_extensions"]:
        print("  File Extensions:")
        for ext, count in sorted(stats["file_extensions"].items(), key=lambda x: -x[1]):
            print("    .{:12s} {:5d} files".format(ext, count))
        print("")

    if args.token_report:
        exporter = Exporter(graph)
        content = exporter.export("text")
        estimator = TokenEstimator()
        print(estimator.format_token_report(content, "Full Graph Export"))


def cmd_export(args):
    """Handle the 'export' command.

    Args:
        args: Parsed command-line arguments.
    """
    project_root = os.path.abspath(args.path)

    indexer = Indexer(project_root=project_root)
    graph = indexer.get_graph()

    if not graph.nodes:
        print("No index found. Run 'codegraph index' first.")
        sys.exit(1)

    exporter = Exporter(graph)

    try:
        content = exporter.export(
            fmt=args.format,
            output_path=args.output,
        )
    except ValueError as e:
        print("Error: {}".format(e))
        sys.exit(1)

    if not args.output:
        print(content)


def cmd_clean(args):
    """Handle the 'clean' command.

    Args:
        args: Parsed command-line arguments.
    """
    project_root = os.path.abspath(args.path)
    cache_dir = os.path.join(project_root, ".codegraph")

    if not os.path.exists(cache_dir):
        print("No CodeGraph index found at: {}".format(cache_dir))
        return

    if not args.force:
        response = input("Remove CodeGraph index at {}? [y/N] ".format(cache_dir))
        if response.lower() not in ("y", "yes"):
            print("Cancelled.")
            return

    indexer = Indexer(project_root=project_root)
    indexer.clean()

    print("CodeGraph index removed.")


def main(argv=None):
    """Main entry point for the CLI.

    Args:
        argv: Optional command-line arguments (defaults to sys.argv).
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        sys.exit(0)

    commands = {
        "init": cmd_init,
        "index": cmd_index,
        "query": cmd_query,
        "context": cmd_context,
        "stats": cmd_stats,
        "export": cmd_export,
        "clean": cmd_clean,
    }

    handler = commands.get(args.command)
    if handler:
        handler(args)
    else:
        parser.print_help()
        sys.exit(1)
