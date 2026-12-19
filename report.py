"""Final 'consolidate' step shared by all four examples: findings -> one implementation-recommendations report."""

def consolidate(request: str, findings: dict, gaps: list, passes: int) -> str:
    rows = "\n".join(f"| {i} | {req} | {tip} |" for i, (req, tip) in enumerate(findings.items(), 1))
    status = (f"APPROVED after {passes} pass{'es' if passes != 1 else ''}" if not gaps
              else f"NOT FULLY COVERED after {passes} passes - unresolved: {', '.join(gaps)}")
    return (f"# Implementation Recommendations\n\n**Request:** {request}\n\n**Review status:** {status}\n\n"
            f"| # | Requirement | Recommendation |\n|---|---|---|\n{rows}\n\n"
            f"**Next steps:** implement in table order; re-run the Reviewer after each change.")
