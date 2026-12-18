import ast, json, re, subprocess, tempfile, uuid
from pathlib import Path
from app.schemas import Finding

def finding(source, category, severity, title, message, line=None, suggestion=None, confidence=.85):
    return Finding(id=str(uuid.uuid4())[:8], source=source, category=category,
        severity=severity, title=title, message=message, line=line,
        suggestion=suggestion, confidence=confidence)

def python_checks(code):
    out = []
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [finding("python-parser","syntax","critical","Python syntax error",
            e.msg,e.lineno,"Fix the syntax error before continuing.",1.0)]
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else (
                node.func.attr if isinstance(node.func, ast.Attribute) else "")
            if name in {"eval","exec"}:
                out.append(finding("heuristic","security","high",f"Use of {name}()",
                    f"{name}() executes dynamically constructed code and may enable code injection.",
                    node.lineno,"Avoid dynamic execution; use explicit validated operations.",.96))
        if isinstance(node, ast.FunctionDef):
            if len(node.body) > 50:
                out.append(finding("heuristic","maintainability","medium","Large function",
                    f"Function {node.name} has {len(node.body)} top-level statements.",
                    node.lineno,"Extract cohesive helper functions.",.8))
            if len(node.args.args) > 7:
                out.append(finding("heuristic","maintainability","low","Many function parameters",
                    f"Function {node.name} has {len(node.args.args)} parameters.",
                    node.lineno,"Group related parameters into a data structure.",.75))
    for n, line in enumerate(code.splitlines(), 1):
        if re.search(r'''(?i)(api[_-]?key|secret|password|token)\s*=\s*['"][^'"]{6,}['"]''', line):
            out.append(finding("heuristic","security","high","Possible hardcoded secret",
                "A credential-like value appears to be assigned in source code.",n,
                "Use environment variables or a secrets manager.",.9))
        if "except:" in line or re.search(r"except\s+Exception\s*:", line):
            out.append(finding("heuristic","correctness","low","Broad exception handler",
                "Catching every exception may hide unexpected failures.",n,
                "Catch specific exception types.",.82))
        if re.search(r"\bSELECT\b.*\+", line, re.I):
            out.append(finding("heuristic","security","high","Possible SQL string concatenation",
                "Building SQL with string concatenation can introduce SQL injection.",n,
                "Use parameterized queries.",.82))
    return out

def run_tool(command, code, source, category):
    out = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "submitted.py"
            p.write_text(code, encoding="utf-8")
            args = [*command, str(p)]
            proc = subprocess.run(args, capture_output=True, text=True, timeout=15)
            if source == "ruff":
                data = json.loads(proc.stdout or "[]")
                for item in data:
                    loc = item.get("location") or {}
                    out.append(finding(source,category,"low",
                        f"{item.get('code','Lint')}: {item.get('message','Lint issue')}",
                        item.get("message","Lint issue"),loc.get("row"),
                        "Review the lint rule and improve the code.",.97))
            else:
                data = json.loads(proc.stdout or "{}")
                for item in data.get("results",[]):
                    sev = (item.get("issue_severity") or "LOW").lower()
                    if sev not in {"critical","high","medium","low","info"}: sev = "medium"
                    out.append(finding(source,category,sev,item.get("test_name","Security finding"),
                        item.get("issue_text","Potential security issue"),item.get("line_number"),
                        item.get("more_info") or "Review and remediate this security finding.",.95))
    except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError, OSError):
        pass
    return out

def analyze(code, language):
    if language == "python":
        findings = python_checks(code)
        findings += run_tool(["ruff","check","--output-format","json"],code,"ruff","code_quality")
        findings += run_tool(["bandit","-f","json","-q"],code,"bandit","security")
    else:
        findings = []
        for n,line in enumerate(code.splitlines(),1):
            if re.search(r'''(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['"][^'"]{6,}['"]''',line):
                findings.append(finding("heuristic","security","high","Possible hardcoded credential",
                    "A credential-like value appears in source code.",n,
                    "Move secrets to environment variables.",.82))
            if len(line) > 140:
                findings.append(finding("heuristic","maintainability","info","Long source line",
                    "This line exceeds 140 characters.",n,"Consider splitting the expression.",.7))
    seen, unique = set(), []
    for f in findings:
        key = (f.source,f.category,f.title,f.line)
        if key not in seen:
            seen.add(key); unique.append(f)
    return unique
