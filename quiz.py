"""Test yourself: a terminal quiz over every chapter.

    python quiz.py              10 random questions from all chapters
    python quiz.py --count 5    5 random questions (1 up to the size of the quiz)
    python quiz.py 03           every question for chapter 03
    python quiz.py all          every question, shuffled

Type the letter of your answer. After each question you see whether you were right, why,
and which chapter to reread. Standard library only.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent / "quiz"))
from questions import QUESTIONS, Q  # noqa: E402

LETTERS = "abcd"
DEFAULT_COUNT = 10


def chapter_folder(chapter: str) -> str:
    matches = sorted(p.name for p in Path(__file__).resolve().parent.glob(f"{chapter}-*"))
    return matches[0] if matches else chapter


def ask(question: Q, ask_input: Callable[[str], str], say: Callable[[str], None]) -> bool:
    chapter, prompt, options, answer, explanation = question
    say(f"\n[{chapter}] {prompt}")
    for letter, option in zip(LETTERS, options):
        say(f"   {letter}) {option}")
    valid = list(LETTERS[:len(options)])  # a list, not a string: "" is "in" every string
    choice = ""
    while choice not in valid:
        choice = ask_input("   your answer: ").strip().lower()[:1]
    correct = LETTERS.index(choice) == answer
    say(f"   {'correct' if correct else 'not quite: the answer is ' + LETTERS[answer]}. "
        f"{explanation}")
    if not correct:
        say(f"   reread: {chapter_folder(chapter)}/README.md")
    return correct


def parse_count(text: str) -> int:
    """Turn the value after --count into a number, or raise ValueError with a clear reason."""
    # isascii() keeps out digits from other scripts, which int() would also accept.
    if not (text.isascii() and text.isdigit()):
        raise ValueError(f"--count needs a positive whole number, not {text!r}")
    return int(text)


def run(selection: str, rng: random.Random, ask_input: Callable[[str], str] = input,
        say: Callable[[str], None] = print, count: int = DEFAULT_COUNT) -> tuple[int, int]:
    if selection == "random":
        if not 1 <= count <= len(QUESTIONS):
            raise ValueError(f"--count must be from 1 to {len(QUESTIONS)}, not {count}")
        chosen = rng.sample(QUESTIONS, count)
    else:
        chosen = [q for q in QUESTIONS if selection == "all" or q[0] == selection]
        if not chosen:
            raise ValueError(f"no questions for chapter {selection!r}")
        rng.shuffle(chosen)
    score = sum(ask(question, ask_input, say) for question in chosen)
    say(f"\nScore: {score} / {len(chosen)}")
    return score, len(chosen)


def main() -> None:
    args = sys.argv[1:]
    count = DEFAULT_COUNT
    if "--count" in args:
        # Only "--count N" on its own is valid: it picks how many random questions to ask.
        if len(args) != 2 or args[0] != "--count":
            print("--count takes one number and cannot be combined with other arguments, "
                  "for example: python quiz.py --count 5 (run with --help for usage)")
            sys.exit(2)
        try:
            count = parse_count(args[1])
        except ValueError as error:
            print(f"{error} (run with --help for usage)")
            sys.exit(2)
        args = []
    if len(args) > 1:
        print("too many arguments (run with --help for usage)")
        sys.exit(2)
    if args and args[0] in ("-h", "--help"):
        print(__doc__.strip())
        sys.exit(0)
    # Check before zfill(2), which turns "" into "00" and blames a chapter nobody named.
    if args and not args[0].strip():
        print("empty argument: give a chapter number such as 03, or 'all' "
              "(run with --help for usage)")
        sys.exit(2)
    selection = args[0].zfill(2) if args and args[0] != "all" else (
        "all" if args else "random")
    try:
        run(selection, random.Random(), count=count)
    except (KeyboardInterrupt, EOFError):
        print("\nbye")
    except ValueError as error:
        print(f"{error} (run with --help for usage)")
        sys.exit(2)


if __name__ == "__main__":
    main()
