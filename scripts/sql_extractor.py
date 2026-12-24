"""
SQL extraction from model response.
"""

import re

# A label is a SQL dialect name (allowed on the same line as the query, as in
# "```sql SELECT ..."), or any other word that ends its line ("```text\n"), except
# SELECT or WITH, which start the query itself.
_FENCE = re.compile(
    r"```(?:(?:sqlite3?|sql|postgresql|postgres|mysql|tsql|plsql)\b|(?!(?:select|with)\b)[\w+-]+(?=[ \t]*\r?\n))?"
    r"\s*(.*?)\s*(?:```|\Z)",
    re.DOTALL | re.IGNORECASE,
)
# Start of a query: SELECT, or a WITH clause ("WITH name AS (" / "WITH RECURSIVE name(cols) AS (")
_SQL_START = re.compile(r"select\b|with\s+(?:recursive\s+)?\w+\s*(?:\([^)]*\)\s*)?as\s*\(", re.IGNORECASE)


def clean_sql(response: str) -> str:
    """
    Extract SQL from model response.

    Args:
        response: Raw model text output

    Returns:
        Cleaned SQL string
    """
    if not response or not isinstance(response, str):
        return ""

    response = response.strip()

    # Raw SQL followed by a stray closing fence ("SELECT ...;```"): keep the SQL
    # before it, not whatever follows the fence.
    if _SQL_START.match(response) and "```" in response:
        return response.split("```", 1)[0].strip()

    # Take the first fenced code block. The fence may carry any language label
    # (```sql, ```sqlite, ```postgresql, ...), and a reply cut off by the output cap
    # may never close it, so the block then runs to the end of the response.
    match = _FENCE.search(response)

    if match:
        sql_text = match.group(1).strip()
        if sql_text:
            return sql_text

    # No fenced block found, return raw response
    return response
