"""Token estimator for code context.

Provides token count estimation for code text, helping control
context size and estimate API costs.
"""

import re
from typing import Dict, Tuple


# Approximate characters per token for different content types
# These are rough estimates based on common tokenizers (GPT, Claude, etc.)
CHARS_PER_TOKEN_CODE = 3.5
CHARS_PER_TOKEN_TEXT = 4.0
CHARS_PER_TOKEN_COMMENT = 4.5

# Pricing information per 1M tokens (USD)
MODEL_PRICING = {
    "claude-3-opus": {"input": 15.0, "output": 75.0},
    "claude-3-sonnet": {"input": 3.0, "output": 15.0},
    "claude-3-haiku": {"input": 0.25, "output": 1.25},
    "claude-3.5-sonnet": {"input": 3.0, "output": 15.0},
    "claude-4-sonnet": {"input": 3.0, "output": 15.0},
    "gpt-4": {"input": 30.0, "output": 60.0},
    "gpt-4-turbo": {"input": 10.0, "output": 30.0},
    "gpt-4o": {"input": 5.0, "output": 15.0},
    "gpt-4o-mini": {"input": 0.15, "output": 0.6},
    "gpt-3.5-turbo": {"input": 0.5, "output": 1.5},
}


class TokenEstimator:
    """Estimates token counts and API costs for code context.

    Uses character-based heuristics to estimate token counts without
    requiring external tokenizer libraries.
    """

    def estimate_tokens(self, text: str) -> int:
        """Estimate the total number of tokens in a text string.

        Uses a weighted average of code and text token ratios.

        Args:
            text: The text to estimate tokens for.

        Returns:
            Estimated token count.
        """
        if not text:
            return 0

        # Determine the ratio of code to text
        code_ratio = self._estimate_code_ratio(text)
        chars_per_token = (
            CHARS_PER_TOKEN_CODE * code_ratio
            + CHARS_PER_TOKEN_TEXT * (1 - code_ratio)
        )

        return int(len(text) / chars_per_token)

    def estimate_code_tokens(self, text: str) -> int:
        """Estimate the number of tokens that are code (non-comments).

        Args:
            text: The text to analyze.

        Returns:
            Estimated code token count.
        """
        if not text:
            return 0

        code_only = self._strip_comments(text)
        return int(len(code_only) / CHARS_PER_TOKEN_CODE)

    def estimate_comment_tokens(self, text: str) -> int:
        """Estimate the number of tokens that are comments.

        Args:
            text: The text to analyze.

        Returns:
            Estimated comment token count.
        """
        if not text:
            return 0

        comments_only = self._extract_comments(text)
        if not comments_only:
            return 0

        return int(len(comments_only) / CHARS_PER_TOKEN_COMMENT)

    def estimate_cost(
        self,
        text: str,
        model: str = "claude-3.5-sonnet",
        output_multiplier: float = 3.0,
    ) -> Dict:
        """Estimate API cost for processing the given text.

        Args:
            text: The text to estimate cost for.
            model: Model name for pricing lookup.
            output_multiplier: Ratio of output tokens to input tokens.

        Returns:
            Dictionary with cost estimation details.
        """
        input_tokens = self.estimate_tokens(text)
        output_tokens = int(input_tokens * output_multiplier)

        pricing = MODEL_PRICING.get(model, {"input": 3.0, "output": 15.0})

        input_cost = (input_tokens / 1_000_000) * pricing["input"]
        output_cost = (output_tokens / 1_000_000) * pricing["output"]
        total_cost = input_cost + output_cost

        return {
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "input_cost": input_cost,
            "output_cost": output_cost,
            "total_cost": total_cost,
            "currency": "USD",
        }

    def format_token_report(self, text: str, label: str = "Context") -> str:
        """Generate a human-readable token estimation report.

        Args:
            text: The text to analyze.
            label: A label for the report.

        Returns:
            Formatted report string.
        """
        total = self.estimate_tokens(text)
        code = self.estimate_code_tokens(text)
        comments = self.estimate_comment_tokens(text)
        chars = len(text)
        lines = text.count("\n") + 1

        lines_out = []
        lines_out.append("Token Estimation Report: {}".format(label))
        lines_out.append("-" * 40)
        lines_out.append("  Characters:  {:,}".format(chars))
        lines_out.append("  Lines:       {:,}".format(lines))
        lines_out.append("  Total tokens: ~{:,}".format(total))
        lines_out.append("  Code tokens:  ~{:,}".format(code))
        lines_out.append("  Comment tokens: ~{:,}".format(comments))
        lines_out.append("")

        # Cost estimates for common models
        lines_out.append("  Estimated cost per request:")
        for model_name in ["claude-3-haiku", "claude-3.5-sonnet", "gpt-4o", "gpt-4o-mini"]:
            cost = self.estimate_cost(text, model_name)
            lines_out.append(
                "    {:20s} ${:.4f}".format(model_name, cost["total_cost"])
            )

        return "\n".join(lines_out)

    def _estimate_code_ratio(self, text: str) -> float:
        """Estimate the ratio of code to total text.

        Args:
            text: The text to analyze.

        Returns:
            Float between 0 and 1 representing code ratio.
        """
        if not text:
            return 0.0

        code_only = self._strip_comments(text)
        return len(code_only) / len(text) if text else 0.0

    def _strip_comments(self, text: str) -> str:
        """Remove comments from source code text.

        Handles single-line comments (//, #) and multi-line comments
        (/* */, /* */).

        Args:
            text: Source code text.

        Returns:
            Text with comments removed.
        """
        result = []
        lines = text.split("\n")

        in_block_comment = False

        for line in lines:
            if in_block_comment:
                end_idx = line.find("*/")
                if end_idx != -1:
                    in_block_comment = False
                    line = line[end_idx + 2:]
                else:
                    continue

            # Remove block comments within the line
            cleaned = self._remove_inline_block_comments(line)

            # Remove single-line comments
            cleaned = self._remove_line_comment(cleaned)

            result.append(cleaned)

        return "\n".join(result)

    def _remove_inline_block_comments(self, line: str) -> str:
        """Remove /* ... */ comments from a single line.

        Args:
            line: A single line of text.

        Returns:
            Line with block comments removed.
        """
        result = []
        i = 0
        in_string = False
        string_char = ""

        while i < len(line):
            ch = line[i]

            if in_string:
                result.append(ch)
                if ch == '\\':
                    i += 1
                    if i < len(line):
                        result.append(line[i])
                elif ch == string_char:
                    in_string = False
                i += 1
                continue

            if ch in ('"', "'"):
                in_string = True
                string_char = ch
                result.append(ch)
                i += 1
                continue

            if ch == '/' and i + 1 < len(line) and line[i + 1] == '*':
                # Skip until */
                end_idx = line.find("*/", i + 2)
                if end_idx != -1:
                    i = end_idx + 2
                else:
                    break  # Block comment continues to next line
                continue

            result.append(ch)
            i += 1

        return "".join(result)

    def _remove_line_comment(self, line: str) -> str:
        """Remove single-line comments from a line.

        Handles //, #, and -- style comments, respecting strings.

        Args:
            line: A single line of text.

        Returns:
            Line with trailing comment removed.
        """
        result = []
        i = 0
        in_string = False
        string_char = ""

        while i < len(line):
            ch = line[i]

            if in_string:
                result.append(ch)
                if ch == '\\':
                    i += 1
                    if i < len(line):
                        result.append(line[i])
                elif ch == string_char:
                    in_string = False
                i += 1
                continue

            if ch in ('"', "'"):
                in_string = True
                string_char = ch
                result.append(ch)
                i += 1
                continue

            # Check for comment markers
            if ch == '/' and i + 1 < len(line) and line[i + 1] == '/':
                break
            if ch == '#':
                break
            if ch == '-' and i + 1 < len(line) and line[i + 1] == '-':
                break

            result.append(ch)
            i += 1

        return "".join(result).rstrip()

    def _extract_comments(self, text: str) -> str:
        """Extract only comments from source code text.

        Args:
            text: Source code text.

        Returns:
            Concatenated comment text.
        """
        comments = []
        lines = text.split("\n")
        in_block_comment = False
        block_content = []

        for line in lines:
            if in_block_comment:
                end_idx = line.find("*/")
                if end_idx != -1:
                    block_content.append(line[:end_idx])
                    comments.append("\n".join(block_content))
                    block_content = []
                    in_block_comment = False
                    line = line[end_idx + 2:]
                else:
                    block_content.append(line)
                    continue

            # Check for block comment start
            i = 0
            in_string = False
            string_char = ""
            while i < len(line):
                ch = line[i]
                if in_string:
                    if ch == '\\':
                        i += 2
                        continue
                    if ch == string_char:
                        in_string = False
                    i += 1
                    continue
                if ch in ('"', "'"):
                    in_string = True
                    string_char = ch
                    i += 1
                    continue
                if ch == '/' and i + 1 < len(line) and line[i + 1] == '*':
                    block_content.append(line[i + 2:])
                    in_block_comment = True
                    break
                if ch == '/' and i + 1 < len(line) and line[i + 1] == '/':
                    comment = line[i + 2:].strip()
                    if comment:
                        comments.append(comment)
                    break
                if ch == '#':
                    comment = line[i + 1:].strip()
                    if comment:
                        comments.append(comment)
                    break
                i += 1

        if block_content:
            comments.append("\n".join(block_content))

        return "\n".join(comments)
