import ast
import math
import re
from dataclasses import dataclass

from app.schemas import (
    AlgorithmPattern,
    ComplexityAnalysis,
    FunctionComplexity,
    SpaceComplexity,
    TimeComplexity,
)


@dataclass(frozen=True)
class _Term:
    powers: tuple[tuple[str, int], ...] = ()
    logs: int = 0

    def as_dict(self):
        return dict(self.powers)


@dataclass(frozen=True)
class _Growth:
    terms: tuple[_Term, ...] = (_Term(),)
    special: str | None = None
    exp_base: int = 2


_ONE = _Growth()
_UNKNOWN = _Growth(special="unknown")


def _term(powers=None, logs=0):
    powers = powers or {}
    return _Term(
        tuple(sorted((name, degree) for name, degree in powers.items() if degree)),
        logs,
    )


def _normalize_terms(terms):
    unique = list(dict.fromkeys(terms))
    kept = []
    for candidate in unique:
        candidate_powers = candidate.as_dict()
        dominated = False
        for other in unique:
            if candidate == other:
                continue
            other_powers = other.as_dict()
            dimensions = set(candidate_powers) | set(other_powers)
            powers_dominate = all(
                other_powers.get(dim, 0) >= candidate_powers.get(dim, 0)
                for dim in dimensions
            )
            has_larger_power = any(
                other_powers.get(dim, 0) > candidate_powers.get(dim, 0)
                for dim in dimensions
            )
            if powers_dominate and (
                has_larger_power or other.logs > candidate.logs
            ):
                dominated = True
                break
        if not dominated:
            kept.append(candidate)
    return tuple(sorted(kept, key=lambda item: (item.powers, item.logs)))


def _add(left, right):
    if left.special == "unknown" or right.special == "unknown":
        return _UNKNOWN
    if left.special == "factorial" or right.special == "factorial":
        return _Growth(special="factorial")
    if left.special == "exponential" or right.special == "exponential":
        base = max(
            left.exp_base if left.special == "exponential" else 2,
            right.exp_base if right.special == "exponential" else 2,
        )
        return _Growth(special="exponential", exp_base=base)
    return _Growth(_normalize_terms(left.terms + right.terms))


def _multiply(left, right):
    if left.special == "unknown" or right.special == "unknown":
        return _UNKNOWN
    if left.special == "factorial" or right.special == "factorial":
        return _Growth(special="factorial")
    if left.special == "exponential" or right.special == "exponential":
        base = max(
            left.exp_base if left.special == "exponential" else 2,
            right.exp_base if right.special == "exponential" else 2,
        )
        return _Growth(special="exponential", exp_base=base)
    products = []
    for first in left.terms:
        for second in right.terms:
            powers = first.as_dict()
            for name, degree in second.powers:
                powers[name] = powers.get(name, 0) + degree
            products.append(_term(powers, first.logs + second.logs))
    return _Growth(_normalize_terms(tuple(products)))


def _power_growth(growth, exponent):
    if exponent <= 0:
        return _ONE
    if growth.special:
        return growth
    result = _ONE
    for _ in range(min(exponent, 12)):
        result = _multiply(result, growth)
    return result


def _log_growth(growth):
    if growth.special == "unknown":
        return _UNKNOWN
    if growth.special:
        return _Growth((_term(logs=1),))
    dimensions = set()
    for item in growth.terms:
        dimensions.update(item.as_dict())
    return _Growth((_term(logs=1 if dimensions else 0),))


def _label(growth):
    if growth.special == "unknown":
        return "Unknown"
    if growth.special == "factorial":
        return "O(n!)"
    if growth.special == "exponential":
        return f"O({growth.exp_base}^n)"
    labels = []
    for item in growth.terms:
        factors = []
        for name, degree in item.powers:
            factors.append(name if degree == 1 else f"{name}^{degree}")
        base = "*".join(factors) if factors else ("" if item.logs else "1")
        logarithms = " ".join(["log n"] * item.logs)
        labels.append(f"{base} {logarithms}".strip())
    if not labels:
        return "O(1)"
    expression = " + ".join(labels)
    return f"O({expression})"


def _degree(growth, dimension="n"):
    if growth.special == "unknown":
        return None
    if growth.special in {"exponential", "factorial"}:
        return 100
    return max((term.as_dict().get(dimension, 0) for term in growth.terms), default=0)


def _growth_confidence(growth, known=0.88):
    return 0.3 if growth.special == "unknown" else known


def _dimension(name, parameters=(), environment=None):
    if environment and name in environment:
        return environment[name]
    lowered = name.lower()
    if lowered in {"n", "size", "length", "count", "capacity", "total", "limit"}:
        return _Growth((_term({"n": 1}),))
    if lowered in {"m", "rows", "width", "height", "columns"}:
        return _Growth((_term({"m": 1}),))
    if lowered in {"left", "right", "first", "second", "lower", "upper", "arr", "array", "items", "values", "data", "nums", "text", "sequence"}:
        return _Growth((_term({"n": 1}),))
    if name in parameters:
        parameter_names = [item.lower() for item in parameters]
        if len(parameters) == 1:
            return _Growth((_term({"n": 1}),))
        if lowered in {"items", "values", "data", "array", "arr", "nums", "text", "sequence"}:
            return _Growth((_term({"n": 1}),))
        if lowered in {"other", "right", "second", "matrix"}:
            return _Growth((_term({"m": 1}),))
        index = parameter_names.index(lowered)
        varying = [item for item in parameter_names if item not in {"self", "cls", "target", "key"}]
        if len(varying) <= 1:
            return _Growth((_term({"n": 1}),))
        return _Growth((_term({"n" if index == 0 else "m": 1}),))
    return _Growth((_term({lowered: 1}),))


def _bound_expression(node, parameters=(), environment=None):
    if isinstance(node, ast.Constant):
        return _ONE
    if isinstance(node, ast.Name):
        return _dimension(node.id, parameters, environment)
    if isinstance(node, ast.Call):
        name = _call_name(node)
        if name == "len" and node.args:
            return _bound_expression(node.args[0], parameters, environment)
        if name in {"abs", "int", "float"} and node.args:
            return _bound_expression(node.args[0], parameters, environment)
        if name in {"range", "enumerate", "reversed"} and node.args:
            return _bound_expression(node.args[0], parameters, environment)
        return _UNKNOWN
    if isinstance(node, ast.BinOp):
        left = _bound_expression(node.left, parameters, environment)
        right = _bound_expression(node.right, parameters, environment)
        if isinstance(node.op, ast.Mult):
            return _multiply(left, right)
        if isinstance(node.op, ast.Pow) and isinstance(node.right, ast.Constant) and isinstance(node.right.value, int):
            return _power_growth(left, node.right.value)
        if isinstance(node.op, (ast.Add, ast.Sub)):
            return _add(left, right)
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):
            return left
        if isinstance(node.op, ast.LShift) and isinstance(node.right, ast.Constant):
            return _Growth(special="exponential")
        return _UNKNOWN
    if isinstance(node, ast.UnaryOp):
        return _bound_expression(node.operand, parameters, environment)
    if isinstance(node, ast.Subscript):
        return _bound_expression(node.value, parameters, environment)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
        return _ONE
    return _UNKNOWN


def _call_name(node):
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _iterable_growth(node, parameters=(), environment=None):
    if isinstance(node, ast.Call):
        name = _call_name(node)
        if name == "range":
            if not node.args:
                return _UNKNOWN
            bounds = [_bound_expression(arg, parameters, environment) for arg in node.args[:2]]
            result = _ONE
            for bound in bounds:
                result = _add(result, bound)
            return result
        if name in {"enumerate", "reversed", "iter"} and node.args:
            return _iterable_growth(node.args[0], parameters, environment)
        if name == "zip" and node.args:
            result = _ONE
            for arg in node.args:
                result = _add(result, _iterable_growth(arg, parameters, environment))
            return result
        if name in {"list", "tuple", "set", "dict"} and node.args:
            return _iterable_growth(node.args[0], parameters, environment)
        return _UNKNOWN
    if isinstance(node, ast.Name):
        return _dimension(node.id, parameters, environment)
    if isinstance(node, ast.Attribute):
        return _iterable_growth(node.value, parameters, environment)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
        return _ONE
    if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
        return _comprehension_growth(node, parameters, environment)
    if isinstance(node, ast.Subscript):
        return _iterable_growth(node.value, parameters, environment)
    return _UNKNOWN


def _comprehension_growth(node, parameters=(), environment=None):
    growth = _ONE
    local_environment = dict(environment or {})
    for generator in node.generators:
        bound = _iterable_growth(generator.iter, parameters, local_environment)
        growth = _multiply(growth, bound)
        if isinstance(generator.target, ast.Name):
            local_environment[generator.target.id] = bound
    return growth


def _comprehension_total_growth(node, parameters=(), environment=None):
    growth = _comprehension_growth(node, parameters, environment)
    element = getattr(node, "elt", None)
    if isinstance(element, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
        growth = _multiply(
            growth,
            _comprehension_total_growth(element, parameters, environment),
        )
    return growth


def _walk_scope(node):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        yield child
        yield from _walk_scope(child)


def _scope_statements(body):
    return [
        statement for statement in body
        if not isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    ]


def _is_supported_database_call(node):
    if not isinstance(node, ast.Call):
        return False
    if isinstance(node.func, ast.Name):
        return node.func.id.lower() == "connect"
    if not isinstance(node.func, ast.Attribute):
        return False
    try:
        qualified_name = ast.unparse(node.func)
    except AttributeError:
        qualified_name = ""
    if qualified_name == "sqlite3.connect":
        return True
    if node.func.attr not in {"cursor", "execute", "fetchone", "fetchall", "close"}:
        return False
    receiver = node.func.value
    return (
        isinstance(receiver, ast.Name)
        and receiver.id.lower() in {
            "conn", "connection", "cursor", "cur", "db", "database",
        }
    )


class _PythonScope:
    def __init__(self, node, parameters, function_names, known_functions, code):
        self.node = node
        self.parameters = tuple(parameters)
        self.function_names = set(function_names)
        self.known_functions = known_functions
        self.code = code
        self.limitations = []
        self.branch_variation = False
        self.has_break = any(isinstance(item, ast.Break) for item in _walk_scope(node))
        self.loops = [
            item for item in _walk_scope(node)
            if isinstance(item, (ast.For, ast.AsyncFor, ast.While))
        ]
        self.recursive_calls = []
        self.unknown_call = False
        self.external_database_cost_excluded = False

    def add_limitation(self, text):
        if text not in self.limitations:
            self.limitations.append(text)

    def block_cost(self, statements, environment=None):
        cost = _ONE
        for statement in statements:
            cost = _add(cost, self.statement_cost(statement, environment or {}))
        return cost

    def statement_cost(self, node, environment):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return _ONE
        if isinstance(node, (ast.For, ast.AsyncFor)):
            bound = _iterable_growth(node.iter, self.parameters, environment)
            loop_environment = dict(environment)
            if isinstance(node.target, ast.Name):
                loop_environment[node.target.id] = bound
            return _multiply(bound, self.block_cost(node.body, loop_environment))
        if isinstance(node, ast.While):
            bound = self.while_bound(node, environment)
            return _multiply(bound, self.block_cost(node.body, environment))
        if isinstance(node, ast.If):
            body = self.block_cost(node.body, environment)
            alternate = self.block_cost(node.orelse, environment)
            if _label(body) != _label(alternate):
                self.branch_variation = True
            return _add(body, alternate)
        if isinstance(node, (ast.Try,)):
            branches = [self.block_cost(node.body, environment)]
            branches.extend(self.block_cost(handler.body, environment) for handler in node.handlers)
            branches.append(self.block_cost(node.orelse, environment))
            branches.append(self.block_cost(node.finalbody, environment))
            result = _ONE
            for branch in branches:
                result = _add(result, branch)
            if len({_label(branch) for branch in branches}) > 1:
                self.branch_variation = True
            return result
        if isinstance(node, (ast.Match,)):
            branches = [self.block_cost(case.body, environment) for case in node.cases]
            result = _ONE
            for branch in branches:
                result = _add(result, branch)
            if len({_label(branch) for branch in branches}) > 1:
                self.branch_variation = True
            return result
        if isinstance(node, (ast.Return, ast.Expr, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Assert)):
            value = getattr(node, "value", None)
            return self.expression_cost(value, environment) if value is not None else _ONE
        if isinstance(node, (ast.With, ast.AsyncWith)):
            return self.block_cost(node.body, environment)
        if isinstance(node, (ast.Break, ast.Continue, ast.Pass)):
            return _ONE
        result = _ONE
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, ast.expr):
                result = _add(result, self.statement_cost(child, environment))
        return result

    def while_bound(self, node, environment):
        condition_names = {
            item.id for item in ast.walk(node.test) if isinstance(item, ast.Name)
        }
        updates = []
        for statement in _walk_scope(node):
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            target = None
            operation = None
            if isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name):
                target = statement.target.id
                operation = statement.op
            elif isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
                target = statement.targets[0].id
                value = statement.value
                if isinstance(value, ast.BinOp) and isinstance(value.left, ast.Name) and value.left.id == target:
                    operation = value.op
            if target not in condition_names:
                continue
            scale = isinstance(operation, (ast.Mult, ast.Div, ast.FloorDiv, ast.LShift, ast.RShift))
            additive = isinstance(operation, (ast.Add, ast.Sub))
            if not (scale or additive):
                continue
            updates.append((target, scale))
        if updates:
            updated_names = {target for target, _ in updates}
            length_names = {
                argument.id
                for call in ast.walk(node.test)
                if isinstance(call, ast.Call)
                and _call_name(call) == "len"
                for argument in call.args
                if isinstance(argument, ast.Name)
            }
            bound_names = (condition_names - updated_names) | length_names
            bound_names = {
                name for name in bound_names
                if name not in {"mid", "middle", "index", "i", "j", "k"}
            }
            growth = _ONE
            for name in bound_names:
                growth = _add(growth, _dimension(name, self.parameters, environment))
            if growth == _ONE:
                growth = _dimension(updates[0][0], self.parameters, environment)
            return _log_growth(growth) if any(scale for _, scale in updates) else growth
        self.add_limitation("A while-loop update could not be tied to its termination condition.")
        return _UNKNOWN

    def expression_cost(self, node, environment):
        if node is None or isinstance(node, (ast.Constant, ast.Name, ast.Attribute)):
            return _ONE
        if isinstance(node, ast.Call):
            name = _call_name(node)
            lowered = name.lower()
            if isinstance(node.func, ast.Name) and name == getattr(self.node, "name", None):
                self.recursive_calls.append(node)
                return _ONE
            if isinstance(node.func, ast.Name) and name in self.known_functions:
                return self.known_functions[name]
            if _is_supported_database_call(node):
                self.external_database_cost_excluded = True
                self.add_limitation(
                    "SQLite/DB-API calls are treated as constant local call overhead; database connection, query-plan, I/O, and fetch costs are excluded."
                )
                return _ONE
            if lowered in {"len", "range", "enumerate", "reversed", "abs", "bool", "int", "float", "str", "print", "repr"}:
                return _ONE
            if lowered in {"sorted"} or (isinstance(node.func, ast.Attribute) and lowered == "sort"):
                container = node.args[0] if node.args else node.func.value
                return _multiply(_iterable_growth(container, self.parameters, environment), _log_growth(_iterable_growth(container, self.parameters, environment)))
            if lowered in {"sum", "min", "max", "any", "all"}:
                if node.args:
                    return _iterable_growth(node.args[0], self.parameters, environment)
                return _ONE
            if lowered in {"list", "tuple", "set", "dict"}:
                return _iterable_growth(node.args[0], self.parameters, environment) if node.args else _ONE
            if lowered in {"append", "add", "pop", "get", "setdefault", "keys", "values", "items", "clear", "copy"}:
                return _ONE
            if lowered == "extend":
                return _iterable_growth(node.args[0], self.parameters, environment) if node.args else _ONE
            if lowered in {"contains", "index", "count"}:
                return _iterable_growth(node.func.value, self.parameters, environment)
            if isinstance(node.func, ast.Name) and name in {"eval", "exec"}:
                self.add_limitation("Dynamic execution prevents reliable structural complexity analysis.")
                return _UNKNOWN
            self.unknown_call = True
            self.add_limitation(f"Call to '{name or 'an unknown callable'}' is not modeled or inlined.")
            return _UNKNOWN
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            cost = _comprehension_growth(node, self.parameters, environment)
            return _multiply(cost, self.expression_cost(node.elt, environment))
        if isinstance(node, ast.BinOp):
            return _add(self.expression_cost(node.left, environment), self.expression_cost(node.right, environment))
        if isinstance(node, (ast.BoolOp, ast.Compare)):
            children = node.values if isinstance(node, ast.BoolOp) else [node.left, *node.comparators]
            cost = _ONE
            for child in children:
                cost = _add(cost, self.expression_cost(child, environment))
            return cost
        if isinstance(node, ast.Subscript):
            return _add(self.expression_cost(node.value, environment), self.expression_cost(node.slice, environment))
        if isinstance(node, (ast.UnaryOp, ast.Starred, ast.Await, ast.Yield, ast.NamedExpr)):
            return self.expression_cost(node.operand if hasattr(node, "operand") else node.value, environment)
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            cost = _ONE
            for item in node.elts:
                cost = _add(cost, self.expression_cost(item, environment))
            return cost
        if isinstance(node, ast.Dict):
            return _ONE
        if isinstance(node, ast.IfExp):
            left = self.expression_cost(node.body, environment)
            right = self.expression_cost(node.orelse, environment)
            if _label(left) != _label(right):
                self.branch_variation = True
            return _add(left, right)
        return _ONE


def _function_parameters(node):
    args = node.args
    parameters = [item.arg for item in (*args.posonlyargs, *args.args, *args.kwonlyargs)]
    if args.vararg:
        parameters.append(args.vararg.arg)
    if args.kwarg:
        parameters.append(args.kwarg.arg)
    return parameters


def _function_nodes(tree):
    return [
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]


def _is_decrement(node, parameters, half_variables=()):
    if isinstance(node, ast.BinOp) and isinstance(node.left, ast.Name) and node.left.id in parameters:
        if isinstance(node.op, ast.Sub) and isinstance(node.right, ast.Constant):
            return "decrement"
        if isinstance(node.op, (ast.FloorDiv, ast.Div)) and isinstance(node.right, ast.Constant):
            return "halve"
        if isinstance(node.op, ast.RShift) and isinstance(node.right, ast.Constant):
            return "halve"
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
        slice_node = node.slice
        if isinstance(slice_node.lower, ast.Constant) and slice_node.lower.value == 1:
            return "decrement"
        if isinstance(slice_node.upper, ast.BinOp) and isinstance(slice_node.upper.op, ast.Sub):
            return "decrement"
        boundaries = (slice_node.lower, slice_node.upper)
        if any(isinstance(boundary, ast.Name) and boundary.id in half_variables for boundary in boundaries):
            return "halve"
    return "unknown"


def _recursive_calls(function):
    calls = []
    half_variables = {
        target.id
        for node in _walk_scope(function)
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.BinOp)
        and isinstance(node.value.op, (ast.FloorDiv, ast.Div))
        and isinstance(node.value.right, ast.Constant)
        and node.value.right.value == 2
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    for node in _walk_scope(function):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == function.name:
            args = node.args
            shrink = "unknown"
            for argument in args:
                shrink = _is_decrement(
                    argument,
                    _function_parameters(function),
                    half_variables,
                )
                if shrink != "unknown":
                    break
            calls.append((node, shrink))
    return calls


def _recursive_loop_growth(function, calls):
    parent_map = _get_parent_map(function)
    growths = []
    for call, _ in calls:
        parent = parent_map.get(call)
        while parent is not None:
            if isinstance(parent, (ast.For, ast.AsyncFor)):
                growths.append(_iterable_growth(parent.iter, _function_parameters(function), {}))
            elif isinstance(parent, ast.While):
                growths.append(_UNKNOWN)
            parent = parent_map.get(parent)
    return growths


def _has_memoization(function):
    decorators = " ".join(
        ast.unparse(item) if hasattr(ast, "unparse") else ""
        for item in function.decorator_list
    ).lower()
    if "cache" in decorators or "lru_cache" in decorators:
        return True
    names = {node.id for node in _walk_scope(function) if isinstance(node, ast.Name)}
    for node in _walk_scope(function):
        if isinstance(node, ast.Compare) and any(isinstance(item, ast.Name) and item.id in names for item in node.comparators):
            text = ast.dump(node)
            if "In()" in text:
                return True
    return False


def _solve_recursion(calls, work, memoized):
    if not calls:
        return work, _ONE, 0.9
    kinds = [kind for _, kind in calls]
    if any(kind == "unknown" for kind in kinds):
        return _UNKNOWN, _UNKNOWN, 0.38
    if memoized:
        kind = kinds[0]
        if kind == "decrement":
            return _Growth((_term({"n": 1}),)), _Growth((_term({"n": 1}),)), 0.78
        if kind == "halve":
            return _log_growth(_Growth((_term({"n": 1}),))), _log_growth(_Growth((_term({"n": 1}),))), 0.78
    if all(kind == "decrement" for kind in kinds):
        if len(calls) > 1:
            time = _Growth(special="exponential", exp_base=len(calls))
        else:
            degree = _degree(work)
            if degree is None:
                time = _UNKNOWN
            elif degree == 0:
                time = _Growth((_term({"n": 1}),))
            else:
                time = _multiply(work, _Growth((_term({"n": 1}),)))
        return time, _Growth((_term({"n": 1}),)), 0.9 if len(calls) == 2 else 0.78
    if all(kind == "halve" for kind in kinds):
        count = len(calls)
        degree = _degree(work)
        if degree is None:
            time = _UNKNOWN
        elif count == 1:
            time = work if degree else _log_growth(_Growth((_term({"n": 1}),)))
        elif count == 2 and degree == 1:
            time = _Growth((_term({"n": 1}, logs=1),))
        elif count == 2 and degree == 0:
            time = _Growth((_term({"n": 1}),))
        elif degree >= 1:
            time = work if degree > math.log2(count) else _Growth((_term({"n": 1}, logs=1),))
        else:
            time = _Growth(special="exponential", exp_base=count)
        stack = _log_growth(_Growth((_term({"n": 1}),)))
        return time, stack, 0.88
    return _UNKNOWN, _UNKNOWN, 0.4


def _get_parent_map(node):
    return {child: parent for parent in ast.walk(node) for child in ast.iter_child_nodes(parent)}


def _ancestor_nodes(node, parent_map):
    parent = parent_map.get(node)
    while parent is not None:
        yield parent
        parent = parent_map.get(parent)


def _contains_name(node, names):
    return any(isinstance(item, ast.Name) and item.id in names for item in ast.walk(node))


def _index_parts(node):
    if isinstance(node, ast.Name):
        return node.id, 0
    if isinstance(node, ast.BinOp) and isinstance(node.left, ast.Name) and isinstance(node.right, ast.Constant):
        if isinstance(node.op, ast.Add):
            return node.left.id, node.right.value
        if isinstance(node.op, ast.Sub):
            return node.left.id, -node.right.value
    return None, None


def _is_adjacent_comparison(node):
    if not isinstance(node, ast.Compare) or len(node.comparators) != 1:
        return False
    left, right = node.left, node.comparators[0]
    if not isinstance(left, ast.Subscript) or not isinstance(right, ast.Subscript):
        return False
    if ast.dump(left.value) != ast.dump(right.value):
        return False
    first, first_offset = _index_parts(left.slice)
    second, second_offset = _index_parts(right.slice)
    return first is not None and first == second and abs(first_offset - second_offset) == 1


def _is_python_binary_search(function):
    for loop in _walk_scope(function):
        if not isinstance(loop, ast.While):
            continue
        loop_nodes = list(ast.walk(loop))
        midpoint_names = set()
        for item in loop_nodes:
            if not isinstance(item, ast.Assign) or not isinstance(item.value, ast.BinOp):
                continue
            if not isinstance(item.value.op, (ast.FloorDiv, ast.Div)):
                continue
            if not isinstance(item.value.right, ast.Constant) or item.value.right.value != 2:
                continue
            if isinstance(item.value.left, ast.BinOp) and isinstance(item.value.left.op, (ast.Add, ast.Sub)):
                midpoint_names.update(
                    target.id for target in item.targets if isinstance(target, ast.Name)
                )
        if not midpoint_names:
            continue
        indexed_midpoint = any(
            isinstance(item, ast.Subscript)
            and isinstance(item.slice, ast.Name)
            and item.slice.id in midpoint_names
            for item in loop_nodes
        )
        updates = []
        for item in loop_nodes:
            if not isinstance(item, ast.Assign) or not isinstance(item.value, ast.BinOp):
                continue
            if not isinstance(item.value.left, ast.Name) or item.value.left.id not in midpoint_names:
                continue
            if not isinstance(item.value.right, ast.Constant) or item.value.right.value != 1:
                continue
            if not isinstance(item.value.op, (ast.Add, ast.Sub)):
                continue
            updates.extend(
                (target.id, type(item.value.op))
                for target in item.targets if isinstance(target, ast.Name)
            )
        has_opposite_bound_updates = any(
            first_name != second_name and first_op is not second_op
            for first_name, first_op in updates
            for second_name, second_op in updates
        )
        updated_bounds = {name for name, _ in updates}
        condition_bounds = {
            item.id for item in ast.walk(loop.test) if isinstance(item, ast.Name)
        }
        if (
            indexed_midpoint
            and has_opposite_bound_updates
            and len(updated_bounds & condition_bounds) >= 2
        ):
            return loop
    return None


def _pattern(name, description, line=None):
    return AlgorithmPattern(name=name, description=description, line=line)


def _detect_python_patterns(function, scope, recursion):
    patterns = []
    loops = scope.loops
    parent_map = _get_parent_map(function)
    for loop in loops:
        parent = parent_map.get(loop)
        while parent is not None and not isinstance(parent, (ast.For, ast.AsyncFor, ast.While)):
            parent = parent_map.get(parent)
        if parent is not None:
            patterns.append(_pattern(
                "Nested loops",
                "Loop bounds multiply when one loop executes inside another; constant or distinct bounds are kept separate in the estimate.",
                loop.lineno,
            ))
            break
    for statement_list in [function.body] + [
        node.body for node in ast.walk(function)
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While, ast.If))
    ]:
        sibling_loops = [
            item for item in statement_list
            if isinstance(item, (ast.For, ast.AsyncFor, ast.While))
        ]
        if len(sibling_loops) > 1:
            patterns.append(_pattern(
                "Consecutive loops",
                "Sequential loops add their costs; equal linear passes remain linear rather than multiplying.",
                sibling_loops[1].lineno,
            ))
            break

    if recursion:
        shrink_types = {kind for _, kind in recursion}
        description = (
            f"The function makes {len(recursion)} self-recursive call(s); "
            + ("arguments shrink by a constant amount." if shrink_types == {"decrement"} else
               "arguments are divided or sliced to smaller ranges." if shrink_types == {"halve"} else
               "the recursive input reduction could not be determined.")
        )
        patterns.append(_pattern("Recursion", description, function.lineno))
        if shrink_types == {"halve"}:
            patterns.append(_pattern(
                "Divide and conquer",
                "Recursive calls operate on smaller input ranges; the estimated cost also accounts for work between calls.",
                function.lineno,
            ))
        if _recursive_loop_growth(function, recursion):
            patterns.append(_pattern(
                "Backtracking",
                "Recursive calls occur within an iteration, so the branching factor can grow with the remaining input.",
                function.lineno,
            ))

    all_nodes = list(_walk_scope(function))
    comparisons = [item for item in all_nodes if isinstance(item, ast.Compare)]
    adjacent_values = any(_is_adjacent_comparison(item) for item in comparisons)
    indexed_writes = any(
        isinstance(item, ast.Assign)
        and any(
            isinstance(child, ast.Subscript)
            for target in item.targets
            for child in ast.walk(target)
        )
        for item in all_nodes
    )
    if len(loops) > 1 and adjacent_values and indexed_writes:
        patterns.append(_pattern(
            "Bubble sort",
            "Nested passes compare adjacent elements and write back to the same indexed collection.",
            function.lineno,
        ))

    insertion_shift = (
        any(isinstance(item, ast.Name) and item.id.lower() == "key" for item in all_nodes)
        and any(
            isinstance(item, ast.Assign)
            and any(
                isinstance(target, ast.Subscript)
                and _index_parts(target.slice)[1] == 1
                for target in item.targets
            )
            and isinstance(item.value, ast.Subscript)
            and _index_parts(item.value.slice)[1] == 0
            for item in all_nodes
        )
    )
    if insertion_shift:
        patterns.append(_pattern(
            "Insertion sort",
            "A saved key is inserted into a sorted prefix while indexed elements shift one position.",
            function.lineno,
        ))

    selection_sort = any(
        isinstance(item, ast.Assign)
        and any(
            isinstance(target, ast.Name)
            and target.id.lower() in {"min_idx", "min_index", "smallest"}
            for target in item.targets
        )
        and isinstance(item.value, ast.Name)
        for item in all_nodes
    ) and len(loops) > 1 and bool(comparisons)
    if selection_sort:
        patterns.append(_pattern(
            "Selection sort",
            "Nested iteration tracks a candidate minimum index while comparing collection elements.",
            function.lineno,
        ))

    sliced_recursion = (
        len(recursion) >= 2
        and all(kind == "halve" for _, kind in recursion)
        and any(
            isinstance(item, ast.Subscript) and isinstance(item.slice, ast.Slice)
            for item in all_nodes
        )
    )
    combines_collections = any(
        isinstance(item, ast.Call) and _call_name(item) in {"append", "extend", "merge"}
        for item in all_nodes
    ) or any(
        isinstance(item, ast.BinOp)
        and isinstance(item.op, ast.Add)
        and isinstance(item.left, ast.Name)
        and isinstance(item.right, ast.Name)
        for item in all_nodes
    )
    if sliced_recursion and combines_collections:
        patterns.append(_pattern(
            "Merge sort",
            "Two recursive calls process sliced halves and the function combines their results.",
            function.lineno,
        ))

    has_pivot = any(
        isinstance(item, ast.Name) and item.id.lower() in {"pivot", "partition"}
        for item in all_nodes
    )
    if len(recursion) >= 2 and has_pivot and comparisons and not sliced_recursion:
        patterns.append(_pattern(
            "Quick sort",
            "Multiple recursive calls and pivot-based comparisons indicate a partitioning sort.",
            function.lineno,
        ))

    memoized = _has_memoization(function)
    has_dp_table = any(
        isinstance(item, ast.Name) and item.id.lower() in {"dp", "memo", "cache", "table"}
        for item in all_nodes
    ) and any(isinstance(item, (ast.Subscript, ast.Dict)) for item in all_nodes)
    if memoized or has_dp_table:
        patterns.append(_pattern(
            "Dynamic programming",
            "The implementation uses cached results or a table-like structure to avoid recomputing states.",
            function.lineno,
        ))

    updated_names = set()
    for item in all_nodes:
        if isinstance(item, ast.AugAssign) and isinstance(item.target, ast.Name):
            updated_names.add(item.target.id)
        elif isinstance(item, ast.Assign) and len(item.targets) == 1 and isinstance(item.targets[0], ast.Name):
            target = item.targets[0].id
            if isinstance(item.value, ast.BinOp) and isinstance(item.value.left, ast.Name) and item.value.left.id == target:
                updated_names.add(target)
    moving_indices = updated_names & {"left", "right", "low", "high", "start", "end", "i", "j"}
    if len(moving_indices) >= 2 and any(isinstance(item, ast.Subscript) for item in all_nodes):
        patterns.append(_pattern(
            "Two pointers",
            "Two index variables move through a sequence instead of enumerating all index pairs.",
            function.lineno,
        ))
        boundaries_move = len(updated_names & {"left", "right", "low", "high", "start", "end"}) >= 2
        tracks_window = any(
            isinstance(item, ast.AugAssign)
            and isinstance(item.target, ast.Name)
            and item.target.id.lower() in {"sum", "window_sum", "current_sum", "window"}
            for item in all_nodes
        )
        if boundaries_move and tracks_window:
            patterns.append(_pattern(
                "Sliding window",
                "Moving boundaries and incremental updates maintain information about a contiguous range.",
                function.lineno,
            ))

    if any(isinstance(node, ast.Call) and _call_name(node) in {"sorted"} for node in all_nodes) or any(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "sort"
        for node in all_nodes
    ):
        patterns.append(_pattern("Sorting", "A built-in sort operation is applied to an iterable.", function.lineno))

    binary_search_loop = _is_python_binary_search(function)
    if binary_search_loop:
        patterns.append(_pattern(
            "Binary search",
            "The implementation indexes through a midpoint and updates both interval bounds around it.",
            binary_search_loop.lineno,
        ))

    has_linear_search = False
    for loop in loops:
        if not isinstance(loop, (ast.For, ast.AsyncFor)):
            continue
        for node in ast.walk(loop):
            if isinstance(node, ast.If):
                has_return_or_break = any(isinstance(item, (ast.Return, ast.Break)) for item in ast.walk(node))
                has_subscript = any(isinstance(item, ast.Subscript) for item in ast.walk(node.test))
                if has_return_or_break and has_subscript and isinstance(node.test, ast.Compare):
                    has_linear_search = True
                    break
        if has_linear_search:
            break
    if has_linear_search:
        patterns.append(_pattern(
            "Linear search",
            "A loop compares each indexed element with a target and can exit when it matches.",
            next((node.lineno for node in loops if isinstance(node, (ast.For, ast.AsyncFor))), function.lineno),
        ))

    hash_containers = set()
    for node in all_nodes:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if isinstance(node.value, ast.Call) and _call_name(node.value) in {"set", "dict"}:
                hash_containers.add(node.targets[0].id)
            elif isinstance(node.value, ast.Dict) or (
                isinstance(node.value, ast.Set) and node.value.elts
            ):
                hash_containers.add(node.targets[0].id)
    if any(
        isinstance(node, ast.Compare)
        and any(isinstance(op, ast.In) for op in node.ops)
        and isinstance(node.comparators[0], ast.Name)
        and node.comparators[0].id in hash_containers
        for node in all_nodes
        if isinstance(node, ast.Compare) and node.comparators
    ) or any(
        isinstance(node, ast.Call)
        and _call_name(node) in {"get", "setdefault"}
        for node in all_nodes
    ):
        patterns.append(_pattern(
            "Hash-based lookup",
            "Membership or lookup uses a mapping/set-style operation; expected-time behavior depends on hashing and key distribution.",
            function.lineno,
        ))

    parent_map = _get_parent_map(function)
    has_nested_loops = any(
        any(
            isinstance(parent, (ast.For, ast.AsyncFor, ast.While))
            for parent in _ancestor_nodes(node, parent_map)
        )
        for node in loops
    )
    if has_nested_loops and comparisons:
        patterns.append(_pattern(
            "Brute force",
            "Multiple iteration passes combine with comparisons, which may enumerate candidate pairs or combinations.",
            function.lineno,
        ))

    if any(isinstance(node, (ast.ListComp, ast.DictComp, ast.SetComp)) for node in all_nodes):
        patterns.append(_pattern(
            "Comprehension",
            "A collection comprehension allocates its result and iterates through its generator clauses.",
            function.lineno,
        ))

    unique = []
    seen = set()
    for item in patterns:
        key = (item.name, item.line)
        if key not in seen:
            unique.append(item)
            seen.add(key)
    return unique


def _collection_growth(node, parameters, environment):
    if isinstance(node, (ast.ListComp, ast.DictComp, ast.SetComp)):
        return _comprehension_total_growth(node, parameters, environment)
    if isinstance(node, ast.Call) and _call_name(node) in {"list", "dict", "set", "tuple"}:
        return _iterable_growth(node.args[0], parameters, environment) if node.args else _ONE
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        if isinstance(node.right, ast.Constant) and isinstance(node.right.value, int):
            return _power_growth(_bound_expression(node.left, parameters, environment), 1)
        if isinstance(node.left, ast.Constant) and isinstance(node.left.value, int):
            return _power_growth(_bound_expression(node.right, parameters, environment), 1)
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
        return _iterable_growth(node.value, parameters, environment)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
        return _ONE
    return None


def _space_estimate(node, parameters, recursion_stack):
    environment = {}
    parent_map = _get_parent_map(node)
    loop_scope = _PythonScope(node, parameters, (), {}, "")
    allocations = []
    created = {}
    output = _ONE
    scope_nodes = list(_walk_scope(node))

    for item in scope_nodes:
        if isinstance(item, ast.Assign) and len(item.targets) == 1 and isinstance(item.targets[0], ast.Name):
            growth = _collection_growth(item.value, parameters, environment)
            if growth is not None:
                created[item.targets[0].id] = growth
                allocations.append(growth)
        elif isinstance(item, (ast.ListComp, ast.DictComp, ast.SetComp)):
            growth = _comprehension_total_growth(item, parameters, environment)
            allocations.append(growth)

    for item in scope_nodes:
        target_name = None
        extra_growth = _ONE
        if isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute):
            if isinstance(item.func.value, ast.Name):
                target_name = item.func.value.id
            if item.func.attr == "extend" and item.args:
                extra_growth = _iterable_growth(item.args[0], parameters, environment)
        elif isinstance(item, ast.Assign) and isinstance(item.targets[0], ast.Subscript):
            target = item.targets[0].value
            if isinstance(target, ast.Name):
                target_name = target.id
        if target_name not in created:
            continue
        loop_growth = _ONE
        parent = parent_map.get(item)
        while parent is not None:
            if isinstance(parent, (ast.For, ast.AsyncFor)):
                bound = _iterable_growth(parent.iter, parameters, environment)
                loop_growth = _multiply(loop_growth, bound)
            elif isinstance(parent, ast.While):
                loop_growth = _multiply(loop_growth, loop_scope.while_bound(parent, environment))
            parent = parent_map.get(parent)
        added = _multiply(loop_growth, extra_growth)
        grown = _add(created[target_name], added)
        created[target_name] = grown

    for item in scope_nodes:
        if isinstance(item, ast.Return) and isinstance(item.value, ast.Name):
            output = _add(output, created.get(item.value.id, _ONE))
        elif isinstance(item, ast.Return):
            growth = _collection_growth(item.value, parameters, environment)
            if growth is not None:
                output = _add(output, growth)
    if output == _ONE:
        output_space = "O(1)"
    else:
        output_space = _label(output)
    auxiliary = _ONE
    for growth in allocations:
        auxiliary = _add(auxiliary, growth)
    auxiliary = _add(auxiliary, recursion_stack)
    for growth in created.values():
        auxiliary = _add(auxiliary, growth)
    return SpaceComplexity(
        auxiliary_space=_label(auxiliary),
        output_space=output_space,
        input_space="Original input storage is excluded.",
        explanation=(
            "Estimates newly allocated collections and recursion stack; returned collections are included in auxiliary space and also identified as output space."
            if auxiliary != _ONE else
            "Only constant-size local state was identified; original input storage is excluded."
        ),
        confidence=_growth_confidence(auxiliary, 0.86),
    )


def _time_model(growth, confidence, explanation, cases=None):
    cases = cases or {}
    worst = _label(growth)
    return TimeComplexity(
        best_case=cases.get("best_case", worst),
        average_case=cases.get("average_case", worst),
        worst_case=cases.get("worst_case", worst),
        explanation=explanation,
        confidence=max(0.0, min(1.0, confidence)),
    )


def _unresolved_analysis(limitation):
    return ComplexityAnalysis(
        time_complexity=_time_model(
            _UNKNOWN,
            0.0,
            "The source could not be structurally analyzed with confidence.",
        ),
        space_complexity=SpaceComplexity(
            auxiliary_space="Unknown",
            output_space="Unknown",
            input_space="Original input storage is excluded.",
            explanation="The source could not be structurally analyzed.",
            confidence=0.0,
        ),
        algorithm_patterns=[],
        limitations=[limitation],
        optimization_observations=[],
        functions=[],
        confidence=0.0,
    )


def _make_function_result(function, scope, calls, local_cost, known_functions):
    memoized = _has_memoization(function) if calls else False
    growth, stack_growth, recursion_confidence = _solve_recursion(calls, local_cost, memoized)
    recursive_loop_bounds = _recursive_loop_growth(function, calls)
    factorial_recursion = (
        bool(calls)
        and all(kind == "decrement" for _, kind in calls)
        and len(recursive_loop_bounds) == len(calls)
        and any((_degree(bound) or 0) >= 1 for bound in recursive_loop_bounds)
    )
    if factorial_recursion:
        growth = _Growth(special="factorial")
        stack_growth = _Growth((_term({"n": 1}),))
        recursion_confidence = 0.78
    patterns = _detect_python_patterns(function, scope, calls)

    binary_search = any(item.name == "Binary search" for item in patterns)
    linear_search = any(item.name == "Linear search" for item in patterns)
    pattern_names = {item.name for item in patterns}
    sorting_kind = next(
        (name for name in ("Bubble sort", "Selection sort", "Insertion sort", "Merge sort", "Quick sort") if name in pattern_names),
        None,
    )
    sorting_calls = any(
        isinstance(node, ast.Call) and (
            _call_name(node) == "sorted" or
            isinstance(node.func, ast.Attribute) and node.func.attr == "sort"
        )
        for node in _walk_scope(function)
    )
    if sorting_calls:
        growth = _add(growth, _Growth((_term({"n": 1}, logs=1),)))

    cases = {}
    explanation = ""
    if sorting_kind == "Merge sort":
        growth = _Growth((_term({"n": 1}, logs=1),))
        cases = {"best_case": "O(n log n)", "average_case": "O(n log n)", "worst_case": "O(n log n)"}
        explanation = "Two recursive half-size calls are combined with a linear merge pass at each level."
    elif sorting_kind == "Quick sort":
        growth = _Growth((_term({"n": 2}),))
        cases = {"best_case": "O(n log n)", "average_case": "O(n log n)", "worst_case": "O(n^2)"}
        explanation = "Pivot partitioning is typically balanced on average but can produce a quadratic worst case."
    elif sorting_kind == "Insertion sort":
        growth = _Growth((_term({"n": 2}),))
        cases = {"best_case": "O(n)", "average_case": "O(n^2)", "worst_case": "O(n^2)"}
        explanation = "The sorted-prefix insertion pass is linear for already ordered input and quadratic when many elements shift."
    elif sorting_kind == "Selection sort":
        growth = _Growth((_term({"n": 2}),))
        cases = {"best_case": "O(n^2)", "average_case": "O(n^2)", "worst_case": "O(n^2)"}
        explanation = "Each outer pass scans the remaining unsorted suffix to select its next element."
    elif sorting_kind == "Bubble sort":
        growth = _Growth((_term({"n": 2}),))
        optimized = scope.has_break and any(
            isinstance(node, ast.Name) and node.id.lower() in {"swapped", "changed", "exchange"}
            for node in _walk_scope(function)
        )
        cases = {
            "best_case": "O(n)" if optimized else "O(n^2)",
            "average_case": "O(n^2)",
            "worst_case": "O(n^2)",
        }
        explanation = (
            "Adjacent comparisons use nested passes; an early-exit flag makes the best case linear."
            if optimized else
            "Adjacent comparisons use nested passes without a recognized early-exit optimization."
        )

    confidence = _growth_confidence(growth, 0.86)
    if calls:
        confidence = min(confidence, recursion_confidence)
    if scope.unknown_call and not sorting_kind:
        confidence = min(confidence, 0.35)
    if scope.external_database_cost_excluded:
        confidence = min(confidence, 0.68)
    if scope.branch_variation:
        confidence = min(confidence, 0.68)
    if growth.special == "unknown" and not sorting_kind:
        scope.add_limitation("At least one loop bound or operation has unknown input-dependent cost.")
        confidence = min(confidence, 0.35)

    if sorting_kind:
        confidence = max(confidence, 0.78 if sorting_kind == "Quick sort" else 0.84)
    elif binary_search:
        nlogn = _log_growth(_Growth((_term({"n": 1}),)))
        growth = nlogn
        cases = {"best_case": "O(1)", "average_case": "O(log n)", "worst_case": "O(log n)"}
        explanation = "Midpoint updates discard a constant fraction of the remaining search interval on each iteration."
        confidence = max(confidence, 0.84)
    elif linear_search:
        growth = _Growth((_term({"n": 1}),))
        cases = {"best_case": "O(1)", "average_case": "O(n)", "worst_case": "O(n)"}
        explanation = "The loop may stop at the first matching item; average time assumes the target is uniformly distributed among input positions."
        confidence = max(confidence, 0.84)
    elif factorial_recursion:
        cases = {"best_case": "O(n!)", "average_case": "O(n!)", "worst_case": "O(n!)"}
        explanation = "A loop with an input-sized branching factor makes a constant-decreasing recursive call at each choice."
    elif calls and _label(growth) == "O(2^n)":
        cases = {"best_case": "O(2^n)", "average_case": "O(2^n)", "worst_case": "O(2^n)"}
        explanation = "Two recursive calls reduce the input by a constant amount, giving an exponential upper bound without memoization."
    elif sorting_calls:
        growth = _Growth((_term({"n": 1}, logs=1),))
        cases = {"best_case": "O(n)", "average_case": "O(n log n)", "worst_case": "O(n log n)"}
        explanation = "A standard library sort is applied; Python's adaptive sort is linear on already ordered input and O(n log n) in general."
        confidence = max(confidence, 0.82)
    else:
        if not cases:
            explanation = (
                f"Estimated worst-case structural cost is {_label(growth)} from loop bounds and recursive work."
                if growth.special != "unknown" else
                "The implementation contains operations whose input-dependent cost cannot be inferred confidently."
            )
        if scope.branch_variation and not calls:
            cases = {"best_case": "Unknown", "average_case": "Unknown"}
            explanation += " Data-dependent branches have different costs, so best and average cases are not inferred."
    if scope.external_database_cost_excluded:
        explanation += " Database connection, query execution, and I/O costs are excluded from this algorithmic estimate."
    space = _space_estimate(function, _function_parameters(function), stack_growth)
    if sorting_kind == "Quick sort":
        space = SpaceComplexity(
            auxiliary_space="O(n)",
            output_space=space.output_space,
            input_space="Original input storage is excluded.",
            explanation="Recursive partitions require stack space up to O(n) in the worst case; slicing/partition strategy may allocate additional storage.",
            confidence=0.76,
        )
    return FunctionComplexity(
        name=function.name,
        line=function.lineno,
        time_complexity=_time_model(growth, confidence, explanation, cases),
        space_complexity=space,
        algorithm_patterns=patterns,
    ), growth, scope.limitations


def _python_analysis(code):
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return _unresolved_analysis(
            f"Python syntax error at line {exc.lineno or '?'}: {exc.msg}"
        )

    functions = _function_nodes(tree)
    function_names = {item.name for item in functions}
    known_functions = {}
    results = []
    limitations = [
        "These are static upper-bound estimates, not measured runtime; inferred input sizes and data distributions may differ.",
        "Auxiliary space includes new result/temporary collections; original inputs are excluded, and output space is shown separately.",
    ]
    for _ in range(min(max(1, len(functions)), 3)):
        for function in functions:
            scope = _PythonScope(
                function,
                _function_parameters(function),
                function_names,
                known_functions,
                code,
            )
            local_cost = scope.block_cost(_scope_statements(function.body))
            calls = _recursive_calls(function)
            result, growth, _ = _make_function_result(
                function, scope, calls, local_cost, known_functions
            )
            known_functions[function.name] = growth

    for function in functions:
        scope = _PythonScope(
            function,
            _function_parameters(function),
            function_names,
            known_functions,
            code,
        )
        local_cost = scope.block_cost(_scope_statements(function.body))
        calls = _recursive_calls(function)
        result, growth, function_limitations = _make_function_result(
            function, scope, calls, local_cost, known_functions
        )
        results.append((result, growth))
        limitations.extend(function_limitations)

    if not functions:
        scope = _PythonScope(tree, (), function_names, known_functions, code)
        growth = scope.block_cost(tree.body)
        space = _space_estimate(tree, (), _ONE)
        result = FunctionComplexity(
            name="<module>",
            line=1,
            time_complexity=_time_model(
                growth,
                _growth_confidence(growth, 0.78),
                f"Estimated module-level structural cost is {_label(growth)}.",
            ),
            space_complexity=space,
            algorithm_patterns=[],
        )
        results.append((result, growth))
        limitations.extend(scope.limitations)

    aggregate_growth = _ONE
    for _, growth in results:
        aggregate_growth = _add(aggregate_growth, growth)
    functions_out = [result for result, _ in results]
    patterns = []
    seen_patterns = set()
    for result in functions_out:
        for item in result.algorithm_patterns:
            key = (item.name, item.line)
            if key not in seen_patterns:
                patterns.append(item)
                seen_patterns.add(key)
    confidence = min((item.time_complexity.confidence for item in functions_out), default=0.3)
    aggregate_space = _ONE
    output_space = _ONE
    for item in functions_out:
        aggregate_space = _add(
            aggregate_space,
            _Growth(special="unknown") if item.space_complexity.auxiliary_space == "Unknown"
            else _growth_from_label(item.space_complexity.auxiliary_space),
        )
        output_space = _add(
            output_space,
            _Growth(special="unknown") if item.space_complexity.output_space == "Unknown"
            else _growth_from_label(item.space_complexity.output_space),
        )
    if len(functions_out) > 1:
        unknown_functions = [
            item.name for item in functions_out
            if item.time_complexity.worst_case == "Unknown"
        ]
        if unknown_functions:
            names = ", ".join(unknown_functions[:5])
            explanation = (
                f"A whole-file estimate is unknown because input-dependent work in "
                f"{names} could not be modeled. Per-function estimates are listed "
                "separately; function calls are not composed into an entry-point total."
            )
        else:
            explanation = (
                f"Per-function estimates combine to {_label(aggregate_growth)}; "
                "this is not an entry-point call-graph total."
            )
        limitations.append("Function-to-function call paths are not composed into a whole-program execution bound.")
    else:
        explanation = functions_out[0].time_complexity.explanation
    time = _time_model(
        aggregate_growth,
        confidence,
        explanation,
        {
            "best_case": functions_out[0].time_complexity.best_case if len(functions_out) == 1 else "Unknown",
            "average_case": functions_out[0].time_complexity.average_case if len(functions_out) == 1 else "Unknown",
            "worst_case": _label(aggregate_growth),
        },
    )
    space = SpaceComplexity(
        auxiliary_space=_label(aggregate_space),
        output_space=_label(output_space),
        input_space="Original input storage is excluded.",
        explanation=(
            "Per-function peak auxiliary estimates are combined; returned collections are included and also identified as output space."
        ),
        confidence=min((item.space_complexity.confidence for item in functions_out), default=0.3),
    )
    if aggregate_growth.special == "unknown":
        limitations.append("One or more analyzed functions contain an opaque or unbounded operation.")
    limitations = list(dict.fromkeys(limitations))
    observations = []
    if aggregate_growth.special == "exponential":
        observations.append("Consider memoization or dynamic programming only if recursive calls repeat overlapping subproblems.")
    elif aggregate_growth.special == "factorial":
        observations.append("Prune impossible branches early or reduce the search space; factorial search can grow rapidly.")
    elif _degree(aggregate_growth) is not None and _degree(aggregate_growth) >= 2:
        observations.append("For quadratic-or-higher loops, check whether repeated scans can be replaced by indexing, hashing, or a single pass.")
    elif aggregate_growth.special == "unknown":
        observations.append("Inspect opaque helper/library calls and dynamic bounds; provide their contracts for a more specific estimate.")
    return ComplexityAnalysis(
        time_complexity=time,
        space_complexity=space,
        algorithm_patterns=patterns,
        limitations=limitations,
        optimization_observations=observations,
        functions=functions_out,
        confidence=confidence,
    )


def _growth_from_label(label):
    if label == "Unknown":
        return _UNKNOWN
    if label == "O(1)":
        return _ONE
    if label == "O(log n)":
        return _Growth((_term(logs=1),))
    if label == "O(n log n)":
        return _Growth((_term({"n": 1}, logs=1),))
    if label == "O(n)":
        return _Growth((_term({"n": 1}),))
    if label == "O(n^2)":
        return _Growth((_term({"n": 2}),))
    if label == "O(n^3)":
        return _Growth((_term({"n": 3}),))
    if re.fullmatch(r"O\(\d+\^n\)", label):
        return _Growth(special="exponential", exp_base=int(label[2:-3]))
    if label == "O(n!)":
        return _Growth(special="factorial")
    return _Growth((_term({"n": 1}),))


def _aggregate_labels(labels):
    growth = _ONE
    for label in labels:
        growth = _add(growth, _growth_from_label(label))
    return growth


_TOKEN_RE = re.compile(
    r"//[^\r\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|"
    r"[A-Za-z_$][A-Za-z0-9_$]*|\d+|<=|>=|==|!=|\+\+|--|\+=|-=|\*=|/=|<<=|>>=|=>|[^\s]",
    re.DOTALL,
)


def _mask_comments_and_strings(code):
    def replace(match):
        value = match.group(0)
        if value.startswith("//") or value.startswith("/*") or value.startswith('"') or value.startswith("'") or value.startswith("`"):
            return "".join("\n" if char == "\n" else " " for char in value)
        return value
    return _TOKEN_RE.sub(replace, code)


def _brace_pairs(code):
    pairs = {}
    stack = []
    for index, char in enumerate(code):
        if char == "{":
            stack.append(index)
        elif char == "}" and stack:
            start = stack.pop()
            pairs[start] = index
    return pairs


def _non_python_dimension(identifier):
    name = identifier.lower()
    if name in {"m", "rows", "width", "height", "columns"}:
        return _Growth((_term({"m": 1}),))
    return _Growth((_term({"n": 1}),))


def _braced_loop_growth(kind, header, body, language):
    if kind == "for":
        if re.search(r"\b(?:of|in)\b", header):
            match = re.search(r"\b(?:of|in)\s+([A-Za-z_$][\w$]*)", header)
            return _non_python_dimension(match.group(1)) if match else _UNKNOWN
        if ";" not in header and re.search(r":\s*[A-Za-z_$][\w$]*", header):
            match = re.search(r":\s*([A-Za-z_$][\w$]*)", header)
            return _non_python_dimension(match.group(1)) if match else _UNKNOWN
        segments = header.split(";")
        if len(segments) < 3:
            return _UNKNOWN
        condition = segments[1]
        update = segments[2]
        bound = re.search(r"(?:<|<=)\s*([A-Za-z_$][\w$]*)", condition)
        if not bound:
            constant = re.search(r"(?:<|<=)\s*\d+", condition)
            return _ONE if constant else _UNKNOWN
        size = _non_python_dimension(bound.group(1))
        if re.search(r"\*=|/=|<<=|>>=|=\s*[A-Za-z_$]\w*\s*[*\/]\s*\d+", update):
            return _log_growth(size)
        if re.search(r"\+\+|--|\+=\s*1|-\=\s*1|=\s*[A-Za-z_$]\w*\s*[+-]\s*1", update):
            return size
        return _UNKNOWN
    condition = header
    if re.search(r"\b(?:true|1)\b", condition, re.I):
        return _UNKNOWN
    identifiers = re.findall(r"[A-Za-z_$][\w$]*", condition)
    bound = next((name for name in identifiers if name.lower() in {"n", "m", "size", "length", "limit", "items"}), None)
    if not bound:
        return _UNKNOWN
    if re.search(r"\*=|/=|<<=|>>=|\b(?:i|j|k|left|right|low|high)\s*=\s*\w+\s*[*\/]\s*\d+", body):
        return _log_growth(_non_python_dimension(bound))
    if re.search(r"\+\+|--|\+=\s*1|-\=\s*1", body):
        return _non_python_dimension(bound)
    return _UNKNOWN


def _scan_braced_loops(code, language):
    clean = _mask_comments_and_strings(code)
    pairs = _brace_pairs(clean)
    token_re = re.compile(r"\b(for|while)\s*\(([^()]*)\)")
    loops = []
    for match in token_re.finditer(clean):
        kind, header = match.group(1), match.group(2)
        after = match.end()
        while after < len(clean) and clean[after].isspace():
            after += 1
        if after < len(clean) and clean[after] == "{" and after in pairs:
            end = pairs[after] + 1
            body = clean[after + 1:pairs[after]]
        else:
            semicolon = clean.find(";", after)
            end = len(clean) if semicolon < 0 else semicolon + 1
            body = clean[after:end]
        line = clean.count("\n", 0, match.start()) + 1
        loops.append({
            "start": match.start(),
            "end": end,
            "line": line,
            "kind": kind,
            "header": header,
            "body": body,
            "growth": _braced_loop_growth(kind, header, body, language),
        })
    return loops, clean


def _braced_loop_cost(loop, loops):
    children = [
        item for item in loops
        if item is not loop and loop["start"] < item["start"] and item["end"] <= loop["end"]
        and not any(
            middle is not loop and middle is not item
            and loop["start"] < middle["start"] < item["start"]
            and item["end"] <= middle["end"] < loop["end"]
            for middle in loops
        )
    ]
    body = _ONE
    for child in sorted(children, key=lambda item: item["start"]):
        body = _add(body, _braced_loop_cost(child, loops))
    return _multiply(loop["growth"], body)


def _braced_space(clean, loops):
    new_array = re.search(r"\bnew\s+[A-Za-z_$][\w$<>]*\s*\[\s*([A-Za-z_$][\w$]*)\s*\]", clean)
    if new_array:
        growth = _non_python_dimension(new_array.group(1))
        return growth, growth
    collection_name = re.search(r"\b(?:const|let|var|List<[^>]+>\s+)\s*([A-Za-z_$][\w$]*)\s*=\s*(?:\[\s*\]|\bnew\s+Array\s*\()", clean)
    if collection_name:
        name = collection_name.group(1)
        allocation = _ONE
        for loop in loops:
            if re.search(rf"\b{re.escape(name)}\s*\.\s*(?:push|add)\s*\(", loop["body"]):
                allocation = _add(allocation, _braced_loop_cost(loop, loops))
        return allocation, allocation
    return _ONE, _ONE


def _non_python_function_scopes(clean):
    patterns = [
        re.compile(r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{"),
        re.compile(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>\s*\{"),
        re.compile(r"\b(?:(?:public|private|protected|static|final|synchronized|abstract)\s+)*(?:[\w<>\[\].?]+\s+)+([A-Za-z_$][\w$]*)\s*\([^;{}]*\)\s*\{"),
    ]
    pairs = _brace_pairs(clean)
    scopes = []
    for pattern in patterns:
        for match in pattern.finditer(clean):
            brace = clean.find("{", match.start(), match.end())
            if brace in pairs:
                scopes.append((
                    match.group(1),
                    match.start(),
                    pairs[brace] + 1,
                    match.start(),
                    brace + 1,
                ))
    unique = []
    seen = set()
    for item in sorted(scopes, key=lambda current: current[1]):
        if (item[0], item[1]) not in seen:
            unique.append(item)
            seen.add((item[0], item[1]))
    return unique


def _non_python_analysis(code, language):
    loops, clean = _scan_braced_loops(code, language)
    function_scopes = _non_python_function_scopes(clean)
    if not function_scopes:
        function_scopes = [("<source>", 0, len(clean), 0, 0)]
    functions_out = []
    patterns = []
    limitations = [
        "Static structural estimates are not measured runtime and may depend on input-size assumptions.",
        "JavaScript, TypeScript, and Java use conservative syntax-pattern analysis; unrecognized language constructs are not parsed as full compiler ASTs.",
        "Function call graphs and opaque library implementations are not fully composed.",
    ]
    for name, start, end, line_start, body_start in function_scopes:
        local_loops = [item for item in loops if start <= item["start"] < end]
        roots = [
            item for item in local_loops
            if not any(parent["start"] < item["start"] and item["end"] <= parent["end"] for parent in local_loops)
        ]
        growth = _ONE
        for loop in sorted(roots, key=lambda item: item["start"]):
            growth = _add(growth, _braced_loop_cost(loop, local_loops))
        if any(item.special == "unknown" for item in [loop["growth"] for loop in local_loops]):
            limitations.append(f"One or more loop bounds in '{name}' do not match a supported canonical form.")

        body = clean[body_start:max(body_start, end - 1)]
        recursive_matches = len(re.findall(rf"\b{re.escape(name)}\s*\(", body)) if name != "<source>" else 0
        called_names = set(re.findall(r"\b([A-Za-z_$][\w$]*)\s*\(", body))
        modeled_calls = {
            "if", "for", "while", "switch", "catch", "synchronized",
            "print", "println", "log", "len", "push", "pop", "add",
            "get", "has", "contains", "sort", "sorted", "max", "min",
            "abs", "floor", "ceil", "round", "map", "set", "array",
        }
        opaque_calls = {
            call for call in called_names
            if call.lower() not in modeled_calls and call != name
        }
        if opaque_calls:
            limitations.append(
                f"Calls in '{name}' to {', '.join(sorted(opaque_calls))} are opaque and are not inlined."
            )
            growth = _UNKNOWN
        sorting_matches = list(re.finditer(r"\.\s*sort(?:ed)?\s*\(", body))
        for sorting_match in sorting_matches:
            sort_cost = _Growth((_term({"n": 1}, logs=1),))
            absolute_position = body_start + sorting_match.start()
            for loop in local_loops:
                if loop["start"] < absolute_position < loop["end"]:
                    sort_cost = _multiply(sort_cost, loop["growth"])
            growth = _add(growth, sort_cost)

        recursion_stack = _ONE
        if recursive_matches:
            decrement = len(re.findall(rf"\b{re.escape(name)}\s*\([^)]*[\w$]+\s*-\s*\d+", body))
            halve = len(re.findall(rf"\b{re.escape(name)}\s*\([^)]*[\w$]+\s*(?:/|>>)\s*\d+", body))
            if halve:
                growth = _log_growth(_Growth((_term({"n": 1}),))) if recursive_matches == 1 else _Growth((_term({"n": 1}),))
                recursion_stack = _log_growth(_Growth((_term({"n": 1}),)))
            elif decrement and recursive_matches > 1:
                growth = _Growth(special="exponential", exp_base=min(recursive_matches, 10))
                recursion_stack = _Growth((_term({"n": 1}),))
            elif decrement:
                growth = _add(growth, _Growth((_term({"n": 1}),)))
                recursion_stack = _Growth((_term({"n": 1}),))
            else:
                growth = _UNKNOWN
                recursion_stack = _UNKNOWN

        binary_search = bool(
            re.search(r"\bmid\s*=\s*\(?\s*(?:low|left)\s*\+\s*(?:high|right)\s*\)?\s*(?:/|>>)\s*2", body)
            and re.search(r"(?:low|left)\s*=\s*mid\s*\+\s*1", body)
            and re.search(r"(?:high|right)\s*=\s*mid\s*-\s*1", body)
        )
        local_patterns = []
        if binary_search:
            growth = _log_growth(_Growth((_term({"n": 1}),)))
            local_patterns.append(_pattern(
                "Binary search",
                "Midpoint arithmetic and bound updates repeatedly halve the search interval.",
                clean.count("\n", 0, start) + 1,
            ))
        if len(local_loops) > 1 and any(
            parent["start"] < inner["start"] and inner["end"] <= parent["end"]
            for parent in local_loops for inner in local_loops if parent is not inner
        ):
            local_patterns.append(_pattern(
                "Nested loops",
                "A loop is lexically contained in another loop; estimates multiply their inferred bounds.",
                clean.count("\n", 0, start) + 1,
            ))
        if recursive_matches:
            local_patterns.append(_pattern(
                "Recursion",
                f"Detected {recursive_matches} self-call(s) in the function body.",
                clean.count("\n", 0, start) + 1,
            ))
            if recursive_matches > 1 and not binary_search:
                local_patterns.append(_pattern(
                    "Divide and conquer",
                    "Multiple recursive calls are present; cost depends on their input reduction and combination work.",
                    clean.count("\n", 0, start) + 1,
                ))
        if re.search(r"\b(?:Map|Set)\b|\.(?:has|get|contains)\s*\(", body):
            local_patterns.append(_pattern(
                "Hash-based lookup",
                "A map/set-style lookup operation is present; expected behavior depends on hashing.",
                clean.count("\n", 0, start) + 1,
            ))
        if re.search(r"\.\s*sort(?:ed)?\s*\(", body):
            local_patterns.append(_pattern(
                "Sorting",
                "A library sort operation is applied to an iterable; its implementation and input distribution are not inspected.",
                clean.count("\n", 0, start) + 1,
            ))
        if re.search(r"\[[A-Za-z_$][\w$]*\]\s*[<>!=]=?\s*\w+\[[A-Za-z_$][\w$]*\s*[+-]\s*1\]", body):
            local_patterns.append(_pattern(
                "Sorting",
                "Adjacent indexed values are compared, consistent with a comparison-sort pass.",
                clean.count("\n", 0, start) + 1,
            ))

        if binary_search:
            cases = {"best_case": "O(1)", "average_case": "O(log n)", "worst_case": "O(log n)"}
            explanation = "Midpoint and bound-update statements halve the remaining search interval each iteration."
        elif opaque_calls:
            cases = {"best_case": "Unknown", "average_case": "Unknown"}
            explanation = "Opaque function calls may dominate the visible loop structure, so time complexity is not confidently determined."
        elif sorting_matches:
            cases = {"best_case": "Unknown", "average_case": "Unknown"}
            explanation = "A standard library sort is visible, but runtime and input-distribution assumptions are not inferred."
        else:
            cases = {}
            explanation = f"Estimated from canonical loop bounds and nesting: {_label(growth)}."
            if growth.special == "unknown":
                explanation = "The syntax contains recursion or loop bounds not confidently modeled."
                cases = {"best_case": "Unknown", "average_case": "Unknown"}
        local_alloc, local_output = _braced_space(body, local_loops)
        space_growth = _add(local_alloc, recursion_stack)
        line = clean.count("\n", 0, line_start) + 1
        result = FunctionComplexity(
            name=name,
            line=line,
            time_complexity=_time_model(growth, _growth_confidence(growth, 0.68), explanation, cases),
            space_complexity=SpaceComplexity(
                auxiliary_space=_label(space_growth),
                output_space=_label(local_output),
                input_space="Original input storage is excluded.",
                explanation="Estimates visibly allocated arrays/collections and recursive call stack; unsupported allocations may be omitted.",
                confidence=_growth_confidence(space_growth, 0.62),
            ),
            algorithm_patterns=local_patterns,
        )
        functions_out.append(result)
        patterns.extend(local_patterns)
    overall = _ONE
    for item in functions_out:
        overall = _add(overall, _growth_from_label(item.time_complexity.worst_case))
    aggregate_space = _ONE
    for item in functions_out:
        aggregate_space = _add(aggregate_space, _growth_from_label(item.space_complexity.auxiliary_space))
    confidence = min((item.time_complexity.confidence for item in functions_out), default=0.3)
    limitations = list(dict.fromkeys(limitations))
    aggregate_cases = {}
    if len(functions_out) > 1:
        aggregate_cases = {
            "best_case": "Unknown",
            "average_case": "Unknown",
            "worst_case": _label(overall),
        }
    return ComplexityAnalysis(
        time_complexity=_time_model(
            overall,
            confidence,
            (
                "Safe upper bound across individual functions; function call paths are not composed."
                if len(functions_out) > 1 else
                "Conservative estimate from the analyzed function structure; opaque calls are not inlined."
            ),
            aggregate_cases,
        ),
        space_complexity=SpaceComplexity(
            auxiliary_space=_label(aggregate_space),
            output_space=_label(_aggregate_labels(
                item.space_complexity.output_space for item in functions_out
            )) if functions_out else "O(1)",
            input_space="Original input storage is excluded.",
            explanation="Static estimates include detected new arrays and recursion stack; input storage is excluded.",
            confidence=min((item.space_complexity.confidence for item in functions_out), default=0.3),
        ),
        algorithm_patterns=patterns,
        limitations=limitations,
        optimization_observations=(
            ["Review nested loops for repeated work and consider indexing or hashing if constraints allow."]
            if _degree(overall) is not None and _degree(overall) >= 2 else []
        ),
        functions=functions_out,
        confidence=confidence,
    )


def analyze_complexity(code, language):
    try:
        if language == "python":
            return _python_analysis(code)
        return _non_python_analysis(code, language)
    except RecursionError:
        return _unresolved_analysis(
            "The source nesting exceeds the analyzer's structural recursion limit."
        )
