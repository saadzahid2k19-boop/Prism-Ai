# Benchmark results (09 Dec 2026)

7 screenshots, pictures shrunk to the app's size (1280 px wide, at most 1.1 megapixels).

| Mode | Model | Correct | Median first words | Median full answer |
|---|---|---|---|---|
| Fast | `qwen2.5vl:3b` | 7 of 7 | 3.5 s | 3.8 s |
| Accurate | `qwen2.5vl:7b` | 7 of 7 | 3.9 s | 4.5 s |
| Cloud | `gemini-3.5-flash` | 7 of 7 | 2.8 s | 3.3 s |

| Screenshot | Question | Fast | Accurate | Cloud |
|---|---|---|---|---|
| 01_article.png | What does the word 'inflation' mean in this article? | correct, 4.0 s | correct, 5.4 s | correct, 71.8 s |
| 02_table.png | Which product is the most expensive? | correct, 3.8 s | correct, 4.5 s | correct, 100.5 s |
| 03_chart.png | Which month had the highest sales? | correct, 3.7 s | correct, 4.3 s | correct, 2.9 s |
| 04_code.png | What does this program print? | correct, 7.8 s | correct, 5.8 s | correct, 3.4 s |
| 05_small_text.png | What is the deadline for project proposals? | correct, 3.7 s | correct, 4.2 s | correct, 2.0 s |
| 06_error.png | What problem is this error message about? | correct, 3.8 s | correct, 5.0 s | correct, 2.5 s |
| 07_invoice.png | What is the total amount due? | correct, 3.6 s | correct, 4.2 s | correct, 3.3 s |
