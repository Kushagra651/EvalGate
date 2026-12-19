"""Deterministic Python AST scanner for ML, RAG, Agent, and security anti-patterns."""

from __future__ import annotations

import ast
from app.models import Finding, RepoFile


def _snippet(lines: list[str], line_start: int, line_end: int) -> str:
    start_idx = max(0, line_start - 1)
    end_idx = min(len(lines), line_end)
    return "\n".join(lines[start_idx:end_idx]).strip()[:400]


def scan_python_ast(repo_file: RepoFile, counter_start: int = 1) -> list[Finding]:
    """Parse a Python file with ast and emit deterministic, line-grounded findings."""
    findings: list[Finding] = []
    if not repo_file.path.endswith(".py"):
        return findings

    try:
        tree = ast.parse(repo_file.content, filename=repo_file.path)
    except SyntaxError as exc:
        findings.append(
            Finding(
                id=f"AST-{counter_start:03d}",
                category="syntax_error",
                severity="HIGH",
                title="Python syntax error prevents AST verification",
                file_path=repo_file.path,
                line_start=exc.lineno or 1,
                line_end=exc.lineno or 1,
                evidence=(exc.text or "").strip(),
                explanation=f"ast.parse failed: {exc.msg}",
                source="static_ast",
            )
        )
        return findings

    lines = repo_file.content.splitlines()
    idx = counter_start

    def next_id() -> str:
        nonlocal idx
        val = f"AST-{idx:03d}"
        idx += 1
        return val

    # Track calls for ML leakage & reproducibility checks
    split_lines: list[int] = []
    fit_transform_calls: list[tuple[int, str]] = []
    has_random_state_in_split = False
    has_dummy_or_baseline = "DummyClassifier" in repo_file.content or "DummyRegressor" in repo_file.content
    has_model_fit = False

    for node in ast.walk(tree):
        # 1. Detect train_test_split & fit_transform ordering
        if isinstance(node, ast.Call):
            func_name = ""
            if isinstance(node.func, ast.Name):
                func_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                func_name = node.func.attr

            if func_name == "train_test_split":
                split_lines.append(node.lineno)
                if any(kw.arg == "random_state" for kw in node.keywords):
                    has_random_state_in_split = True

            if func_name == "fit_transform":
                fit_transform_calls.append((node.lineno, ast.unparse(node) if hasattr(ast, "unparse") else "fit_transform(...)"))

            if func_name == "fit":
                call_src = ast.unparse(node) if hasattr(ast, "unparse") else ""
                if any(
                    est in repo_file.content
                    for est in (
                        "Classifier", "Regressor", "LogisticRegression", "RandomForest",
                        "XGB", "LGBM", "CatBoost", "SVC", "SVR", "GradientBoosting",
                    )
                ) and "scaler.fit" not in call_src.lower():
                    has_model_fit = True

            # 2. Unsafe eval / exec / pickle.loads
            if func_name in {"eval", "exec"}:
                findings.append(
                    Finding(
                        id=next_id(),
                        category="security_exec",
                        severity="CRITICAL",
                        title=f"Unsafe dynamic code execution via `{func_name}()`",
                        file_path=repo_file.path,
                        line_start=node.lineno,
                        line_end=getattr(node, "end_lineno", node.lineno),
                        evidence=_snippet(lines, node.lineno, getattr(node, "end_lineno", node.lineno)),
                        explanation=(
                            f"Calling `{func_name}()` on model/user-supplied strings allows arbitrary code execution. "
                            "Use `ast.literal_eval()` or a restricted sandbox."
                        ),
                        suggested_patch="# Replace eval()/exec() with ast.literal_eval() or an explicit allowlisted parser",
                        source="static_ast",
                    )
                )

            if isinstance(node.func, ast.Attribute) and node.func.attr in {"load", "loads"}:
                if isinstance(node.func.value, ast.Name) and node.func.value.id == "pickle":
                    findings.append(
                        Finding(
                            id=next_id(),
                            category="security_deserialization",
                            severity="MEDIUM",
                            title="Unsafe `pickle` deserialization",
                            file_path=repo_file.path,
                            line_start=node.lineno,
                            line_end=getattr(node, "end_lineno", node.lineno),
                            evidence=_snippet(lines, node.lineno, getattr(node, "end_lineno", node.lineno)),
                            explanation=(
                                "`pickle.load()`/`loads()` can execute arbitrary code on untrusted artifacts. "
                                "Prefer `safetensors`, `onnx`, or `skops` for untrusted model weights."
                            ),
                            source="static_ast",
                        )
                    )

        # 3. Unbounded while True loops (common in hand-rolled agents)
        if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
            body_src = _snippet(lines, node.lineno, getattr(node, "end_lineno", node.lineno))
            is_interactive_cli = "input(" in body_src
            is_parser_loop = any(tok in repo_file.path.lower() for tok in ("xml_adapter", "parser"))
            has_loop_guard = any(
                guard in body_src for guard in ("max_step", "max_iter", "recursion_limit", "retries", "timeout")
            )
            if not has_loop_guard and not is_interactive_cli and not is_parser_loop:
                findings.append(
                    Finding(
                        id=next_id(),
                        category="agent_guardrail",
                        severity="HIGH",
                        title="Unbounded `while True` loop without visible step/iteration cap",
                        file_path=repo_file.path,
                        line_start=node.lineno,
                        line_end=getattr(node, "end_lineno", node.lineno),
                        evidence=body_src,
                        explanation=(
                            "Agent or service loops without an explicit `max_steps` / `max_iterations` counter "
                            "risk infinite tool-calling loops and runaway LLM API costs."
                        ),
                        suggested_patch="for step in range(MAX_STEPS):\n    ...",
                        source="static_ast",
                    )
                )

        # 4. Silent except: pass (skip intentional optional-import / expected-OS fallbacks)
        if isinstance(node, ast.ExceptHandler):
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                benign_exc_names = {
                    "ModuleNotFoundError",
                    "ImportError",
                    "FileNotFoundError",
                    "IsADirectoryError",
                    "PermissionError",
                    "NameError",
                }
                exc_name = ""
                if isinstance(node.type, ast.Name):
                    exc_name = node.type.id
                elif isinstance(node.type, ast.Tuple):
                    tuple_names = {e.id for e in node.type.elts if isinstance(e, ast.Name)}
                    if tuple_names and tuple_names.issubset(benign_exc_names):
                        exc_name = next(iter(tuple_names))
                handler_src = _snippet(lines, node.lineno, getattr(node, "end_lineno", node.lineno))
                has_inline_reason = "#" in handler_src
                if exc_name in benign_exc_names or has_inline_reason:
                    continue
                findings.append(
                    Finding(
                        id=next_id(),
                        category="error_handling",
                        severity="MEDIUM",
                        title="Silent `except: pass` swallows runtime failures",
                        file_path=repo_file.path,
                        line_start=node.lineno,
                        line_end=getattr(node, "end_lineno", node.lineno),
                        evidence=_snippet(lines, node.lineno, getattr(node, "end_lineno", node.lineno)),
                        explanation=(
                            "Swallowing exceptions hides failed tool calls, API rate limits, or malformed LLM outputs. "
                            "Log the exception or raise a typed error."
                        ),
                        source="static_ast",
                    )
                )

    # Check data leakage: fit_transform before train_test_split
    if split_lines:
        first_split = min(split_lines)
        for ft_line, _ in fit_transform_calls:
            if ft_line < first_split:
                findings.append(
                    Finding(
                        id=next_id(),
                        category="data_leakage",
                        severity="CRITICAL",
                        title="Potential train/test data leakage: `fit_transform()` called before `train_test_split()`",
                        file_path=repo_file.path,
                        line_start=ft_line,
                        line_end=first_split,
                        evidence=_snippet(lines, ft_line, min(ft_line + 2, first_split)),
                        explanation=(
                            f"`fit_transform()` at line {ft_line} executes before `train_test_split()` at line {first_split}. "
                            "Fitting scalers/vectorizers on the full dataset leaks test distribution statistics into training."
                        ),
                        suggested_patch=(
                            "# Split first, then fit only on X_train:\n"
                            "X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)\n"
                            "X_train = scaler.fit_transform(X_train)\n"
                            "X_test = scaler.transform(X_test)"
                        ),
                        source="static_ast",
                    )
                )

        if not has_random_state_in_split:
            findings.append(
                Finding(
                    id=next_id(),
                    category="reproducibility",
                    severity="LOW",
                    title="`train_test_split()` missing `random_state` seed",
                    file_path=repo_file.path,
                    line_start=first_split,
                    line_end=first_split,
                    evidence=_snippet(lines, first_split, first_split),
                    explanation="Without `random_state`, evaluation metrics vary across runs and cannot be reproduced.",
                    suggested_patch="train_test_split(..., random_state=42)",
                    source="static_ast",
                )
            )

    if has_model_fit and not has_dummy_or_baseline and "test" not in repo_file.path.lower():
        fit_line = next(
            (n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "fit"),
            1,
        )
        findings.append(
            Finding(
                id=next_id(),
                category="missing_baseline",
                severity="MEDIUM",
                title="Model training without a Dummy/majority baseline comparison in module",
                file_path=repo_file.path,
                line_start=fit_line,
                line_end=fit_line,
                evidence=_snippet(lines, fit_line, fit_line),
                explanation=(
                    "Training a model without comparing against `DummyClassifier`/`DummyRegressor` or a naive baseline "
                    "makes it easy to miss class-imbalance traps."
                ),
                source="static_ast",
            )
        )

    return findings
