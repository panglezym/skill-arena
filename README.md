# Skill Arena

**What changes when you add a skill?** Run the same cases with and without skill instructions, then inspect the differences in a terminal-style report.

[Try the interactive report](https://panglezym.github.io/skill-arena/) · [Noncommercial license](LICENSE.md) · [Commercial use requires separate permission](#license)

For offline use, download [the standalone report](https://github.com/panglezym/skill-arena/releases/download/v0.1.0/skill-arena-report.html) and open it in your browser. Switch between review focus and recall to see which cases changed most. Each colored block represents a finding or known issue in this replay. The charts, filters, theme switch, and exports work offline. Links to the source reports open GitHub.

<picture>
  <source media="(max-width: 600px)" srcset="docs/mobile.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/dark.png">
  <img src="docs/arena.png" alt="Terminal-style Skill Arena replay. Off-topic findings fell from 28 to 8 in the Show Receipts trial.">
</picture>

## Try it in a minute

Python 3.9+ with no runtime dependencies. Clone the repository, then try the two examples:

```sh
git clone https://github.com/panglezym/skill-arena.git
cd skill-arena
python3 arena.py report examples/receipts.json --out runs/replay
python3 arena.py run --suite examples/suite.json --skill examples/skill.md \
  --runner examples/fixture.py --model "Rule-based fixture (no AI)" \
  --repeat 3 --out runs/smoke
```

Open either output folder's `index.html`. Each run also writes `results.json`. Choose a new directory for every run. Existing directories are protected.

The report command rebuilds a report from archived judgments. The run command executes a deterministic keyword classifier 24 times. The classifier exercises the execution and scoring pipeline without invoking an AI model. Its scores say nothing about model quality.

## What the archived trial shows

A [published Show Receipts trial](https://github.com/panglezym/show-receipts/tree/a3c6214c6e8dbaab0e1b23c94ff5d621d03f465e/eval/round2) compared Haiku reviews of six READMEs with and without skill instructions.

| Metric | Baseline | Skill | Difference | Original target |
|---|---:|---:|---:|---|
| Core issues found | 49/50 | 50/50 | +2 pp | +10 pp, missed |
| Findings in scope | 73/101 | 80/88 | +18.6 pp | +10 pp and at least 85%, met |

The skill kept reviews more focused in this sample. Both arms found all 30 issues in the three new examples. One run per case, one scorer and a disputed false alarm limit the conclusions. The original experiment used manually applied instructions and does not measure automatic skill activation. Time and token figures in the replay are the original approximate means. No new model calls were made to obtain these numbers.

The [importer](tools/import_receipts.py) reads a pinned Git revision, counts numbered findings in all 12 original reports, subtracts the published exclusions, and checks each core denominator against the frozen keys. The original scorer's hit decisions are retained. The report covers the two main comparison metrics. Refer to the original protocol for external-fact and distractor checks.

```sh
git clone https://github.com/panglezym/show-receipts.git ../show-receipts
python3 tools/import_receipts.py ../show-receipts > rebuilt.json
diff -u examples/receipts.json rebuilt.json
```

## Evaluate your own skill

This first version supports tasks with exact string labels, such as ticket routing, classification and issue identification. Use [the example suite](examples/suite.json) as a template. Each case has a unique ID, a user input and a nonempty set of expected labels. State the vocabulary in the task. A runner returns a JSON object such as `{"labels":["billing"],"tokens":104}`. Unknown labels count against precision. Duplicate labels and broken responses fail the run. Token counts are optional.

For a model, pass the full URL of a Chat Completions endpoint that accepts system and user messages and temperature zero. Set `ARENA_API_KEY` only if your endpoint requires it. The CLI never discovers a provider on its own. The example below requires a separately running server.

```sh
python3 arena.py run --suite examples/suite.json --skill examples/skill.md \
  --endpoint http://127.0.0.1:8000/v1/chat/completions --model YOUR_MODEL \
  --repeat 3 --out runs/model-test
```

The explicit endpoint receives the task and input in each arm, plus the supplied skill text in arm B. This sends the file as instructions. It does not run a skill directory, install dependencies or call tools. No API key is saved in reports. Use only an endpoint you trust and material you have permission to send.

For custom integrations, supply a trusted Python script via `--runner`. Each invocation receives one JSON object on stdin with `task`, `input` and `skill`. The baseline receives an empty skill. The adapter must write one JSON response to stdout. It executes with your account permissions, can access local files and environment variables, and is not a sandbox. Do not run untrusted adapters. The CLI omits the answer key from requests, but a local script can still read it from disk.

## Scoring and limits

- Alternate A/B order across cases and repeats. Both arms use the same model setting. Log all paired predictions. Failures stop the run instead of being silently scored as zero.
- Pool exact matches over cases and repetitions. Recall divides by expected labels. Precision divides by predictions. Zero predictions yield undefined precision. The historical in-scope share is a separate human judgment.
- Report mean elapsed time per invocation including startup. If any trial omits tokens, the arm's token average is unavailable. Results are descriptive. Repeated prompts do not create independent cases.
- Compare the full set or filter the replay by cohort. CSV exports the current rows. JSON exports the entire experiment. Reports include case text, expected labels and predictions. Review them before sharing.
- The endpoint adapter has a mocked contract test. No third-party model has been certified with this build.

## Development

```sh
python3 -m unittest discover -s tests -v
# On macOS or Linux, run all checks including both sample reports.
sh tools/check.sh
```

Optional browser checks need Playwright and Chromium. Run the quickstart with output folders named `runs/archive` and `runs/fixture` respectively, then run `python3 tools/browser_check.py`. This checks filtering, details, CSV and JSON export, and desktop and mobile widths.

## License

Skill Arena is source-available under the [PolyForm Noncommercial License 1.0.0](LICENSE.md). Commercial use requires separate permission from [panglezym](https://github.com/panglezym). To request permission, [open an issue](https://github.com/panglezym/skill-arena/issues/new?title=Commercial%20license%20inquiry) with a brief, non-confidential description of the intended use.

The archived example references [Show Receipts](https://github.com/panglezym/show-receipts), which retains its [MIT license](https://github.com/panglezym/show-receipts/blob/a3c6214c6e8dbaab0e1b23c94ff5d621d03f465e/LICENSE). This project's license does not change the terms of that upstream project.
