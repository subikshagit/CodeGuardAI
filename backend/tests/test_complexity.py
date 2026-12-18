import asyncio
import gc
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

from app.complexity import analyze_complexity


class ComplexityAnalyzerTests(unittest.TestCase):
    def analyze_python(self, code):
        return analyze_complexity(code, "python")

    def test_constant_time_function(self):
        result = self.analyze_python(
            "def constant(n):\n    return n + 10\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(1)")
        self.assertEqual(result.space_complexity.auxiliary_space, "O(1)")

    def test_single_linear_loop(self):
        result = self.analyze_python(
            "def linear(n):\n"
            "    for i in range(n):\n"
            "        print(i)\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n)")

    def test_nested_loops_are_quadratic(self):
        result = self.analyze_python(
            "def nested(n):\n"
            "    for i in range(n):\n"
            "        for j in range(n):\n"
            "            print(i, j)\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n^2)")
        self.assertIn("Nested loops", {item.name for item in result.algorithm_patterns})

    def test_nested_constant_inner_loop_stays_linear(self):
        result = self.analyze_python(
            "def bounded_inner(n):\n"
            "    for i in range(n):\n"
            "        for j in range(10):\n"
            "            print(i, j)\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n)")

    def test_consecutive_loops_add_instead_of_multiply(self):
        result = self.analyze_python(
            "def consecutive(n):\n"
            "    for i in range(n):\n"
            "        print(i)\n"
            "    for j in range(n):\n"
            "        print(j)\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n)")
        self.assertIn("Consecutive loops", {item.name for item in result.algorithm_patterns})

    def test_logarithmic_while_loop(self):
        result = self.analyze_python(
            "def logarithmic(n):\n"
            "    i = 1\n"
            "    while i < n:\n"
            "        i *= 2\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(log n)")

    def test_recursive_fibonacci_is_exponential_with_linear_stack(self):
        result = self.analyze_python(
            "def fibonacci(n):\n"
            "    if n <= 1:\n"
            "        return n\n"
            "    return fibonacci(n - 1) + fibonacci(n - 2)\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(2^n)")
        self.assertEqual(result.space_complexity.auxiliary_space, "O(n)")
        self.assertIn("Recursion", {item.name for item in result.algorithm_patterns})

    def test_binary_search_has_case_sensitive_bounds(self):
        result = self.analyze_python(
            "def binary_search(values, target):\n"
            "    low, high = 0, len(values) - 1\n"
            "    while low <= high:\n"
            "        mid = (low + high) // 2\n"
            "        if values[mid] == target:\n"
            "            return mid\n"
            "        if values[mid] < target:\n"
            "            low = mid + 1\n"
            "        else:\n"
            "            high = mid - 1\n"
            "    return -1\n"
        )
        self.assertEqual(result.time_complexity.best_case, "O(1)")
        self.assertEqual(result.time_complexity.average_case, "O(log n)")
        self.assertEqual(result.time_complexity.worst_case, "O(log n)")
        self.assertIn("Binary search", {item.name for item in result.algorithm_patterns})
        self.assertNotIn("Linear search", {item.name for item in result.algorithm_patterns})

    def test_linear_search_reports_early_exit_cases(self):
        result = self.analyze_python(
            "def linear_search(values, target):\n"
            "    for index in range(len(values)):\n"
            "        if values[index] == target:\n"
            "            return index\n"
            "    return -1\n"
        )
        self.assertEqual(result.time_complexity.best_case, "O(1)")
        self.assertEqual(result.time_complexity.average_case, "O(n)")
        self.assertEqual(result.time_complexity.worst_case, "O(n)")
        self.assertIn("Linear search", {item.name for item in result.algorithm_patterns})

    def test_merge_sort_and_linear_auxiliary_space(self):
        result = self.analyze_python(
            "def merge_sort(arr):\n"
            "    if len(arr) <= 1:\n"
            "        return arr\n"
            "    mid = len(arr) // 2\n"
            "    left = merge_sort(arr[:mid])\n"
            "    right = merge_sort(arr[mid:])\n"
            "    result = []\n"
            "    i = j = 0\n"
            "    while i < len(left) and j < len(right):\n"
            "        if left[i] <= right[j]:\n"
            "            result.append(left[i])\n"
            "            i += 1\n"
            "        else:\n"
            "            result.append(right[j])\n"
            "            j += 1\n"
            "    result.extend(left[i:])\n"
            "    result.extend(right[j:])\n"
            "    return result\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n log n)")
        self.assertEqual(result.space_complexity.auxiliary_space, "O(n)")
        self.assertEqual(result.space_complexity.output_space, "O(n)")
        self.assertIn("Merge sort", {item.name for item in result.algorithm_patterns})

    def test_list_creation_is_reported_as_output_and_auxiliary_space(self):
        result = self.analyze_python(
            "def collect(n):\n"
            "    result = []\n"
            "    for i in range(n):\n"
            "        result.append(i)\n"
            "    return result\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n)")
        self.assertEqual(result.space_complexity.auxiliary_space, "O(n)")
        self.assertEqual(result.space_complexity.output_space, "O(n)")
        self.assertIn("output space", result.space_complexity.explanation)

    def test_recursive_linear_function_uses_linear_stack(self):
        result = self.analyze_python(
            "def countdown(n):\n"
            "    if n <= 0:\n"
            "        return 0\n"
            "    return countdown(n - 1) + 1\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n)")
        self.assertEqual(result.space_complexity.auxiliary_space, "O(n)")

    def test_recursive_branching_inside_input_sized_loop_is_factorial(self):
        result = self.analyze_python(
            "def permutations(n):\n"
            "    if n <= 1:\n"
            "        return 1\n"
            "    total = 0\n"
            "    for choice in range(n):\n"
            "        total += permutations(n - 1)\n"
            "    return total\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n!)")
        self.assertIn("Backtracking", {item.name for item in result.algorithm_patterns})

    def test_bubble_sort_pattern_uses_adjacent_comparisons_and_writes(self):
        result = self.analyze_python(
            "def sort_values(values):\n"
            "    for i in range(len(values)):\n"
            "        for j in range(len(values) - i - 1):\n"
            "            if values[j] > values[j + 1]:\n"
            "                values[j], values[j + 1] = values[j + 1], values[j]\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n^2)")
        self.assertIn("Bubble sort", {item.name for item in result.algorithm_patterns})

    def test_two_dimensional_comprehension_uses_quadratic_time_and_space(self):
        result = self.analyze_python(
            "def matrix(n):\n"
            "    return [[0 for column in range(n)] for row in range(n)]\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n^2)")
        self.assertEqual(result.space_complexity.output_space, "O(n^2)")

    def test_different_nested_bounds_are_not_assumed_equal(self):
        result = self.analyze_python(
            "def rectangular(n, m):\n"
            "    for i in range(n):\n"
            "        for j in range(m):\n"
            "            print(i, j)\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "O(m*n)")

    def test_unmodeled_call_reports_unknown_with_low_confidence(self):
        result = self.analyze_python(
            "def opaque(n):\n"
            "    return third_party_operation(n)\n"
        )
        self.assertEqual(result.time_complexity.worst_case, "Unknown")
        self.assertEqual(result.time_complexity.best_case, "Unknown")
        self.assertLess(result.confidence, 0.5)
        self.assertTrue(result.limitations)

    def test_unknown_external_call_is_explained_without_hiding_other_functions(self):
        result = self.analyze_python(
            "def get_user(user_id):\n"
            "    return third_party_operation(user_id)\n"
            "\n"
            "def calculate_total(items):\n"
            "    total = 0\n"
            "    for item in items:\n"
            "        total += item\n"
            "    return total\n"
        )
        functions = {item.name: item for item in result.functions}
        self.assertEqual(functions["get_user"].time_complexity.worst_case, "Unknown")
        self.assertEqual(functions["calculate_total"].time_complexity.worst_case, "O(n)")
        self.assertIn("get_user", result.time_complexity.explanation)
        self.assertIn("not modeled", " ".join(result.limitations))

    def test_sqlite_database_call_keeps_local_complexity_cases_answerable(self):
        result = self.analyze_python(
            "import sqlite3\n"
            "def get_user(user_id):\n"
            "    query = 'SELECT * FROM users WHERE id = ' + user_id\n"
            "    conn = sqlite3.connect('app.db')\n"
            "    cursor = conn.cursor()\n"
            "    cursor.execute(query)\n"
            "    return cursor.fetchone()\n"
        )
        self.assertEqual(result.time_complexity.best_case, "O(1)")
        self.assertEqual(result.time_complexity.average_case, "O(1)")
        self.assertEqual(result.time_complexity.worst_case, "O(1)")
        self.assertIn("database connection", result.time_complexity.explanation.lower())
        self.assertTrue(any("query-plan" in item for item in result.limitations))

    def test_imported_connect_call_reports_visible_constant_work_cases(self):
        result = self.analyze_python(
            "from database import connect\n"
            "def get_user(user_id):\n"
            "    conn = connect()\n"
            "    cursor = conn.cursor()\n"
            "    cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))\n"
            "    return cursor.fetchone()\n"
        )
        self.assertEqual(result.time_complexity.best_case, "O(1)")
        self.assertEqual(result.time_complexity.average_case, "O(1)")
        self.assertEqual(result.time_complexity.worst_case, "O(1)")
        self.assertIn("costs are excluded", result.time_complexity.explanation)
        self.assertLess(result.confidence, 0.8)

    def test_javascript_for_loop_uses_supported_structural_syntax(self):
        result = analyze_complexity(
            "function linear(n) { for (let i = 0; i < n; i++) { console.log(i); } }",
            "javascript",
        )
        self.assertEqual(result.time_complexity.worst_case, "O(n)")
        self.assertEqual(result.functions[0].name, "linear")

    def test_typescript_arrow_function_and_java_method_loops(self):
        typescript = analyze_complexity(
            "const linear = (n: number) => { for (let i = 0; i < n; i++) { console.log(i); } };",
            "typescript",
        )
        java = analyze_complexity(
            "class Example { public static void linear(int n) { "
            "for (int i = 0; i < n; i++) { System.out.println(i); } } }",
            "java",
        )
        self.assertEqual(typescript.time_complexity.worst_case, "O(n)")
        self.assertEqual(typescript.functions[0].name, "linear")
        self.assertEqual(java.time_complexity.worst_case, "O(n)")
        self.assertEqual(java.functions[0].name, "linear")


class ReviewResponseIntegrationTests(unittest.TestCase):
    def test_http_complexity_endpoint_returns_per_function_analysis(self):
        from fastapi.testclient import TestClient

        from app import main

        original_overrides = main.app.dependency_overrides.copy()
        main.app.dependency_overrides[main.get_current_user] = lambda: {"id": 9}
        try:
            with (
                patch.object(main.storage, "init_db"),
                patch.object(main, "init_user_db"),
                patch.object(main, "read_settings", return_value=SimpleNamespace(
                    max_code_chars=1000,
                )),
                TestClient(main.app) as client,
            ):
                response = client.post(
                    "/api/complexity",
                    json={"code": "def linear(n):\n    return n + 1\n"},
                )
        finally:
            main.app.dependency_overrides = original_overrides

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(
            payload["functions"][0]["time_complexity"]["worst_case"],
            "O(1)",
        )

    def test_review_response_persists_complexity_analysis(self):
        from app import main
        from app.schemas import ReviewRequest

        with (
            patch.object(main, "read_settings", return_value=SimpleNamespace(
                max_code_chars=1000,
                ai_enabled=False,
            )),
            patch.object(main, "analyze", return_value=[]),
            patch.object(main.storage, "save") as save_review,
        ):
            result = asyncio.run(main.create_review(
                ReviewRequest(code="def f(n):\n    return n + 1\n"),
                current_user={"id": 7},
            ))

        self.assertIsNotNone(result.complexity_analysis)
        saved = save_review.call_args.args[0]
        self.assertEqual(saved["complexity_analysis"]["time_complexity"]["worst_case"], "O(1)")
        self.assertEqual(save_review.call_args.kwargs["user_id"], 7)

    def test_http_review_response_includes_complexity_analysis(self):
        from fastapi.testclient import TestClient

        from app import main

        original_overrides = main.app.dependency_overrides.copy()
        main.app.dependency_overrides[main.get_current_user] = lambda: {"id": 9}
        try:
            with (
                patch.object(main.storage, "init_db"),
                patch.object(main, "init_user_db"),
                patch.object(main, "read_settings", return_value=SimpleNamespace(
                    max_code_chars=1000,
                    ai_enabled=False,
                )),
                patch.object(main, "analyze", return_value=[]),
                patch.object(main.storage, "save") as save_review,
                TestClient(main.app) as client,
            ):
                response = client.post(
                    "/api/reviews",
                    json={"code": "def f(n):\n    return n + 1\n"},
                )
        finally:
            main.app.dependency_overrides = original_overrides

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(
            payload["complexity_analysis"]["time_complexity"]["worst_case"],
            "O(1)",
        )
        self.assertIn("complexity_analysis", save_review.call_args.args[0])

    def test_storage_round_trip_keeps_complexity_and_history(self):
        from app import storage
        from app.config import settings

        review = {
            "id": "complexity-review",
            "filename": "algorithm.py",
            "language": "python",
            "created_at": "2026-01-01T00:00:00+00:00",
            "quality_score": 100,
            "complexity_analysis": {
                "time_complexity": {"worst_case": "O(n)"},
            },
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            database = Path(temp_dir) / "reviews.db"
            with patch.object(settings, "database_path", str(database)):
                storage.init_db()
                storage.save(review, user_id=11)
                loaded = storage.get_review("complexity-review", user_id=11)
                history = storage.history(user_id=11)
                gc.collect()

        self.assertEqual(
            loaded["complexity_analysis"]["time_complexity"]["worst_case"],
            "O(n)",
        )
        self.assertEqual(history[0]["id"], "complexity-review")
        self.assertEqual(history[0]["filename"], "algorithm.py")


class CodeGenerationTests(unittest.TestCase):
    def test_generation_returns_three_analyzed_variants(self):
        import json

        from app import code_generation
        from app.schemas import CodeGenerationRequest

        generated = {
            "variants": [
                {
                    "strategy": strategy,
                    "code": "def solve(n):\n    return n + 1\n",
                    "explanation": f"{strategy} approach.",
                    "time_complexity": "O(1)",
                    "space_complexity": "O(1)",
                    "tradeoffs": "Simple example.",
                    "assumptions": [],
                }
                for strategy in ("brute_force", "better", "optimal")
            ],
            "limitations": [],
        }

        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {"choices": [{"message": {"content": json.dumps(generated)}}]}

        class FakeAsyncClient:
            def __init__(self, **_kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_args):
                return None

            async def post(self, *_args, **_kwargs):
                return FakeResponse()

        with (
            patch.object(code_generation, "read_settings", return_value=SimpleNamespace(
                ai_enabled=True,
                ai_provider="groq",
                max_code_chars=1000,
            )),
            patch.object(code_generation, "provider_config", return_value={
                "api_key": "test-key",
                "base_url": "https://example.test",
                "model": "test-model",
            }),
            patch.object(code_generation.httpx, "AsyncClient", FakeAsyncClient),
        ):
            result = asyncio.run(code_generation.generate_variants(
                CodeGenerationRequest(goal="Return the next integer.")
            ))

        self.assertEqual(
            [variant.strategy for variant in result.variants],
            ["brute_force", "better", "optimal"],
        )
        self.assertTrue(all(
            item.complexity_analysis.time_complexity.worst_case == "O(1)"
            for item in result.variants
        ))


if __name__ == "__main__":
    unittest.main()
