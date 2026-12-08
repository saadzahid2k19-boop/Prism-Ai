# Prism AI

A dark floating panel that sits beside your work and can see your screen when you allow it. Ask what a term means, what a chart shows, or what you are looking at, by typing, by voice, or by highlighting text anywhere. By default it runs entirely on your own computer: a vision model through [Ollama](https://ollama.com) reads the screen, and a small speech model turns your voice into text. For harder questions, such as code, an optional **Cloud** mode uses Google's Gemini with a free API key.

![Prism AI explaining a web page](screenshots/panel.png)

| Highlight to explain (Ctrl+E) | Cloud mode solving a coding exercise |
|---|---|
| ![Highlighted word explained](screenshots/highlight.png) | ![Gemini answering a Python question](screenshots/code.png) |

The panel shrinks to a bubble at the edge of the screen, with a red ring while sharing is on:

![Prism AI shrunk to a bubble](screenshots/bubble.png)

## Features

- **Ask about your screen:** turn on *Share screen*, then ask. It takes one picture of your screen only at the moment you ask.
- **Highlight to explain:** select any word or sentence in any app and press **Ctrl+E**.
- **Voice questions:** press the microphone (or **Ctrl+M**), speak, and press it again. Optional.
- **Save to notes:** the *Save* button adds the question and answer to a Markdown notes file, for example inside an Obsidian vault.
- **Privacy guard:** it refuses to look at your screen while a password manager, a banking site or a private browser window is in front.
- **Fast, Accurate or Cloud:** a local 3B or 7B vision model (only one loaded at a time), or Google Gemini for harder questions like code.
- **Quick buttons:** *Explain this page*, *Summarise*, *Define a term*, *What am I looking at?*
- **Answers with Copy, Simpler and Save buttons.** Follow-up questions remember the conversation.
- **Shrinks to a bubble** at the edge of your screen, with a pulsing red ring while sharing.
- **Hidden from screen capture:** its own windows never appear in its screenshots, in screen sharing or in recordings.

## Set up (Windows, once)

1. Install [Ollama](https://ollama.com) and make sure it is running (its icon is in the system tray).
2. Double-click **setup.bat**. It installs the packages, the optional voice support, and downloads two vision models: Fast (`qwen2.5vl:3b`, about 3 GB) and Accurate (`qwen2.5vl:7b`, about 6 GB). The speech model (about 150 MB) downloads the first time the app starts.

## Use it

Double-click **Start Prism AI.bat**.

| Hotkey | What it does |
|---|---|
| Ctrl + Space | shrink to the bubble or open the panel |
| Ctrl + E | explain the text you have selected |
| Ctrl + M | start or stop a voice question |

While Prism AI is running it takes over these keys, so the app you are in does not also react (Ctrl+E normally jumps to the search bar in browsers). Change them under `hotkeys` in `config.json`.

## Cloud mode (optional, Gemini)

The local models are small and can struggle with code or complex questions. Cloud mode sends the question and screen picture to Google's Gemini instead.

1. Go to [Google AI Studio](https://aistudio.google.com), sign in and create an API key (free).
2. In the Prism AI folder, open `config.json` in Notepad and paste the key between the quotes after `"gemini_api_key":`. (A `.env` file with `GEMINI_API_KEY=...` also works.)
3. Restart Prism AI and click **Cloud**.

Notes:
- The free tier has request limits per minute and per day. If you reach them, Prism AI says so; switch back to Fast or Accurate.
- On Google's free tier, your prompts can be used to improve Google's products, so don't use Cloud mode for anything private. The privacy guard still applies.
- `config.json` and `.env` are listed in `.gitignore`, so your key never goes to GitHub.
- The app tries `gemini-3.5-flash`, then `gemini-3.1-flash-lite`, then `gemini-2.5-flash`, and keeps the first one your key can use (list in `gemini.py`).

## Settings

`config.json` is created the first time the app runs:

| Setting | What it does |
|---|---|
| `notes_file` | where *Save* writes your notes (any Markdown file, for example in your Obsidian vault) |
| `blocked_apps` | programs it will never capture, for example `Bitwarden.exe` |
| `blocked_titles` | words in a window title that block capture, for example `bank` or `incognito` |
| `hotkeys` | the keyboard shortcuts, for example `"explain": "ctrl+e"`. `share` is empty by default (use the Share screen button); set it to a shortcut to turn sharing on and off from the keyboard |
| `gemini_api_key` | your free Gemini key for Cloud mode (keep it private) |
| `voice_model` | the speech model size: `tiny`, `base` (default) or `small` |

## How it works

1. **Capture** (`capture.py`): one picture of the chosen screen with [mss](https://github.com/BoboTiG/python-mss), shrunk to about 1 megapixel and kept in memory only.
2. **Ask** (`ask.py`, `gemini.py`): the picture and your question go to the local vision model through Ollama's API, or to Gemini in Cloud mode. The answer streams back word by word.
3. **Privacy guard** (`privacy.py`): before capturing, it checks the program and title of the window you were using.
4. **Voice** (`voice.py`): [faster-whisper](https://github.com/SYSTRAN/faster-whisper) turns speech into text on the processor, leaving the graphics card for the vision model.
5. **Window** (`app.py`, `widgets.py`): a [PySide6](https://doc.qt.io/qtforpython-6/) panel with hotkeys from the [keyboard](https://github.com/boppreh/keyboard) library.

## Speed and accuracy

`benchmark.py` asks both local models (and Gemini, if a key is set) the same questions about 7 test screenshots (an article, a price table, a bar chart, code, small print, an error dialog and an invoice) and checks the answers. Run **Run benchmark.bat**; results go to `benchmark/RESULTS.md`.

Results on my laptop (RTX 5060 Laptop GPU, 8 GB), 9 December 2026:

| Mode | Model | Correct | Median first words | Median full answer |
|---|---|---|---|---|
| Fast | `qwen2.5vl:3b` | 7 of 7 | 3.5 s | 3.8 s |
| Accurate | `qwen2.5vl:7b` | 7 of 7 | 3.9 s | 4.5 s |
| Cloud | `gemini-3.5-flash` | 7 of 7 | 2.8 s | 3.3 s |

What the numbers do and don't show:
- All three got every question right, so this test set is too easy to show which model understands screens best. It does show speed. A harder set (dense tables, long code, handwriting) is future work.
- Cloud was fastest once it got going, but its **first two questions took 72 and 101 seconds**. On the free tier Gemini is sometimes slow to start or busy, and the median hides that. Local modes were steady at 4 to 8 seconds.
- Full results per question are in [`benchmark/RESULTS.md`](benchmark/RESULTS.md) and `benchmark/results.csv`.

Getting the speed right: the first version took 18 seconds to start answering because the 7B model plus an 8192-token working memory did not fit in 8 GB of graphics memory (`ollama ps` showed 14% of the work on the processor). Halving the working memory to 4096 tokens and shrinking pictures to about 1 megapixel moved it fully onto the graphics card.

## Privacy

- Nothing is captured while sharing is off.
- When sharing is on, one picture is taken only when you ask, kept in memory, and sent to the model on your own computer. Nothing is saved.
- The privacy guard only checks the window you were using. It cannot see what is behind it, so close sensitive windows too.

## Limitations

- Windows only.
- Local models are weaker than cloud models on very small text and long explanations.
- Highlight to explain copies the selection with Ctrl+C, so it does not work in apps that block copying.

## Future work

- Presenter mode: speaking notes that stay hidden from screen sharing
- Choosing one window or region of the screen
- A harder benchmark set that separates the models on quality

## How AI help was used

I came up with the idea, chose the features and the design, and tested every version on my laptop. The code was written with AI assistance (Claude), working from my instructions. Problems found in testing (the slow first version, the wrong screen being captured, the Ctrl+E shortcut not firing, code copied with Markdown fences) were diagnosed and fixed together.

## License

MIT. See `LICENSE`.

## Problems

If the app closes or shows an error, details are written to `error.log` in this folder.
