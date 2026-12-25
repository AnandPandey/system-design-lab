"""Tests for quiz.py and its question bank.

Run from the repo root:  python -m unittest discover tests
"""

from __future__ import annotations

import contextlib
import io
import random
import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import quiz  # noqa: E402

CHAPTERS = sorted(p.name[:2] for p in ROOT.glob("[0-9][0-9]-*") if p.is_dir())


class QuestionBankTest(unittest.TestCase):
    def test_every_chapter_has_four_questions(self) -> None:
        counts = Counter(q[0] for q in quiz.QUESTIONS)
        self.assertEqual(sorted(counts), CHAPTERS)
        self.assertTrue(all(n == 4 for n in counts.values()), counts)

    def test_every_question_is_well_formed(self) -> None:
        for chapter, prompt, options, answer, explanation in quiz.QUESTIONS:
            with self.subTest(prompt=prompt[:40]):
                self.assertEqual(len(options), 4)
                self.assertEqual(len(set(options)), 4)
                self.assertIn(answer, range(4))
                self.assertTrue(prompt.strip() and explanation.strip())

    def test_no_duplicate_prompts(self) -> None:
        prompts = [q[1] for q in quiz.QUESTIONS]
        self.assertEqual(len(prompts), len(set(prompts)))


class QuizRunTest(unittest.TestCase):
    def play(self, selection: str, right: bool, **options: int) -> tuple[int, int]:
        pending: list[str] = []

        def say(text: str) -> None:
            if text.startswith("\n["):  # a new question: queue the answer for it
                prompt = text.split("] ", 1)[1]
                question = next(q for q in quiz.QUESTIONS if q[1] == prompt)
                answer = question[3] if right else (question[3] + 1) % 4
                pending.append(quiz.LETTERS[answer])

        return quiz.run(selection, random.Random(1), ask_input=lambda _: pending.pop(0), say=say,
                        **options)

    def test_all_right_scores_full_marks(self) -> None:
        self.assertEqual(self.play("03", right=True), (4, 4))

    def test_all_wrong_scores_zero(self) -> None:
        self.assertEqual(self.play("all", right=False), (0, len(quiz.QUESTIONS)))

    def test_random_mode_asks_ten(self) -> None:
        self.assertEqual(self.play("random", right=True), (10, 10))

    def test_unknown_chapter_raises(self) -> None:
        with self.assertRaises(ValueError):
            quiz.run("99", random.Random(1))

    def test_count_sets_the_number_of_random_questions(self) -> None:
        for count in (1, 3, len(quiz.QUESTIONS)):
            with self.subTest(count=count):
                self.assertEqual(self.play("random", right=True, count=count), (count, count))

    def test_count_outside_the_question_bank_raises_before_asking_anything(self) -> None:
        asked: list[str] = []
        for count in (0, -1, len(quiz.QUESTIONS) + 1):
            with self.subTest(count=count):
                with self.assertRaises(ValueError):
                    quiz.run("random", random.Random(1), ask_input=lambda _: "a",
                             say=asked.append, count=count)
        self.assertEqual(asked, [])

    def test_parse_count_accepts_only_plain_whole_numbers(self) -> None:
        self.assertEqual(quiz.parse_count("5"), 5)
        self.assertEqual(quiz.parse_count("05"), 5)
        for text in ("", "abc", "-3", "3.5", " 5", "5 ", "\u0663"):  # last one: Arabic-Indic 3
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    quiz.parse_count(text)


class QuizCliTest(unittest.TestCase):
    def test_help_flag_prints_usage_and_exits_zero(self) -> None:
        for flag in ("-h", "--help"):
            with self.subTest(flag=flag):
                buf = io.StringIO()
                with mock.patch.object(sys, "argv", ["quiz.py", flag]):
                    with contextlib.redirect_stdout(buf):
                        with self.assertRaises(SystemExit) as ctx:
                            quiz.main()
                self.assertEqual(ctx.exception.code, 0)
                self.assertIn("python quiz.py", buf.getvalue())

    def test_unknown_argument_mentions_help_and_exits_nonzero(self) -> None:
        for arg in ("--unknown", "99"):
            with self.subTest(arg=arg):
                buf = io.StringIO()
                with mock.patch.object(sys, "argv", ["quiz.py", arg]):
                    with contextlib.redirect_stdout(buf):
                        with self.assertRaises(SystemExit) as ctx:
                            quiz.main()
                self.assertNotEqual(ctx.exception.code, 0)
                self.assertIn("--help", buf.getvalue())

    def test_empty_argument_is_a_usage_error_not_chapter_00(self) -> None:
        for arg in ("", "  "):
            with self.subTest(arg=arg):
                buf = io.StringIO()
                with mock.patch.object(sys, "argv", ["quiz.py", arg]):
                    with mock.patch.object(quiz, "run") as run:
                        with contextlib.redirect_stdout(buf):
                            with self.assertRaises(SystemExit) as ctx:
                                quiz.main()
                self.assertEqual(ctx.exception.code, 2)
                run.assert_not_called()
                self.assertIn("--help", buf.getvalue())
                self.assertNotIn("00", buf.getvalue())

    def test_chapter_numbers_and_all_still_reach_the_quiz(self) -> None:
        for arg, selection in (("3", "03"), ("03", "03"), ("all", "all")):
            with self.subTest(arg=arg):
                with mock.patch.object(sys, "argv", ["quiz.py", arg]):
                    with mock.patch.object(quiz, "run") as run:
                        quiz.main()
                self.assertEqual(run.call_args.args[0], selection)

    def run_main(self, *args: str) -> tuple[mock.MagicMock, int | None, str]:
        """Run quiz.main() with these arguments; return the mocked run, exit code and output."""
        buf = io.StringIO()
        code = None
        with mock.patch.object(sys, "argv", ["quiz.py", *args]):
            with mock.patch.object(quiz, "run") as run:
                with contextlib.redirect_stdout(buf):
                    try:
                        quiz.main()
                    except SystemExit as exit_:
                        code = exit_.code
        return run, code, buf.getvalue()

    def test_count_flag_asks_that_many_random_questions(self) -> None:
        run, code, _ = self.run_main("--count", "5")
        self.assertIsNone(code)
        self.assertEqual(run.call_args.args[0], "random")
        self.assertEqual(run.call_args.kwargs["count"], 5)

    def test_without_count_the_default_of_ten_is_used(self) -> None:
        run, _, _ = self.run_main()
        self.assertEqual(run.call_args.args[0], "random")
        self.assertEqual(run.call_args.kwargs["count"], 10)

    def test_invalid_count_is_a_usage_error_and_no_question_is_asked(self) -> None:
        too_big = str(len(quiz.QUESTIONS) + 1)
        for value in ("0", "-1", "abc", "2.5", "", too_big):
            with self.subTest(value=value):
                buf = io.StringIO()
                with mock.patch.object(sys, "argv", ["quiz.py", "--count", value]):
                    with mock.patch.object(quiz, "ask") as ask:  # the real run() is used here
                        with contextlib.redirect_stdout(buf):
                            with self.assertRaises(SystemExit) as ctx:
                                quiz.main()
                self.assertEqual(ctx.exception.code, 2)
                ask.assert_not_called()
                self.assertIn("--count", buf.getvalue())
                self.assertIn("--help", buf.getvalue())

    def test_count_without_a_number_is_a_usage_error(self) -> None:
        run, code, output = self.run_main("--count")
        self.assertEqual(code, 2)
        run.assert_not_called()
        self.assertIn("--count", output)

    def test_count_cannot_be_combined_with_a_chapter_or_another_flag(self) -> None:
        for args in (["--count", "5", "03"], ["03", "--count", "5"], ["--count", "5", "all"],
                     ["--count", "5", "--count", "6"], ["--help", "--count", "5"]):
            with self.subTest(args=args):
                run, code, output = self.run_main(*args)
                self.assertEqual(code, 2)
                run.assert_not_called()
                self.assertIn("--help", output)

    def test_extra_argument_is_rejected_before_the_quiz_starts(self) -> None:
        for args in (["03", "unexpected"], ["--help", "extra"]):
            with self.subTest(args=args):
                buf = io.StringIO()
                with mock.patch.object(sys, "argv", ["quiz.py", *args]):
                    with mock.patch.object(quiz, "run") as run:
                        with contextlib.redirect_stdout(buf):
                            with self.assertRaises(SystemExit) as ctx:
                                quiz.main()
                self.assertEqual(ctx.exception.code, 2)
                run.assert_not_called()
                self.assertIn("--help", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
