# Qwen4 35B vs Claude Sonnet 5.5, GPT-6.2 Sol and DeepSeek V4.1 Flash: prompts and test suites

These are the four tasks from the Alex Byte video comparing Qwen4 35B with Claude Sonnet 5.5, GPT-6.2 Sol and DeepSeek V4.1 Flash. Each folder has the exact prompt, the starting files the model was given, and the hidden tests or answers used for grading.

## Rules

- Same prompt for every model
- Default settings
- One attempt
- Graded by hidden tests the model never saw

## Tasks

| Folder | Task | Graded by |
|---|---|---|
| `task1_bug_fixing` | Fix 9 planted bugs in a small scheduling library | 40 hidden tests |
| `task2_data_cleaning` | Clean about 2,200 messy order records and answer 5 questions | 5 answers in `hidden/truth.json` |
| `task3_game` | Build a neon arena shooter in a single `index.html` | Not scored |
| `task4_spreadsheet_engine` | Implement v2 of a small spreadsheet engine from `SPEC.md` | 111 hidden tests |

In each folder:

- `prompt.txt` is the prompt, word for word.
- `template/` is the working directory the model started in.
- `hidden/` is what the model did not see.

## Results

| Task | Claude Sonnet 5.5 | GPT-6.2 Sol (low) | DeepSeek V4.1 Flash | Qwen4 35B |
|---|---|---|---|---|
| Bug fixing (40) | 40, 29 s | 40, 135 s | 40, 124 s | 40, 305 s |
| Data cleaning (5) | 5, 73 s | 2, 103 s | 5, 153 s | 5, 81 s |
| Spreadsheet engine (111) | 111, 145 s | 111, 214 s | 110, 570 s | 110, 804 s |
| Total (156) | 156 | 153 | 155 | 155 |

GPT-6.2 Sol rerun at high reasoning on data cleaning: 5 of 5 in 339 s.

## Setup

- Claude Sonnet 5.5 ran in Claude Code.
- GPT-6.2 Sol and DeepSeek V4.1 Flash ran in Codex.
- Qwen4 35B ran in DeepSeek Harness, served with vLLM from the official FP8 weights on one RTX PRO 6000.

## Grading a run yourself

Task 1: copy `hidden/test_hidden.py` next to the model's `schedkit/` folder and run

    python3 -m unittest -v test_hidden

Task 2: compare the model's `answers.json` with `hidden/truth.json`. Revenue may differ by up to 1.00 and the repeat customer rate by up to 0.0006.

Task 4: copy `hidden/test_hidden.py` next to the model's `tinysheet/` folder and run

    python3 -m unittest -v test_hidden
