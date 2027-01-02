"""
Phase 7: a small eval set for the AI itself (python -m evals.run).

Unit tests check the deterministic code; these check the LLM's behaviour on fixed
scenarios taken from failures seen while building the project (inventing a problem,
leaking a solution, markdown in voice mode, praising wrong code...). Each reply is
scored by deterministic checks (checks.py), never by another LLM.
"""
