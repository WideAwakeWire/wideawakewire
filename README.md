# Wide Awake Wire – setup in plain steps (free)

How it works: GitHub runs `fetch_news.py` every 15 minutes, saves `docs/news.json`, and your free GitHub Pages site shows it. You do nothing after setup.

1. Make a free account at github.com.
2. Click "+" > New repository. Name it `wideawakewire`, choose **Public**, create it.
3. Upload the files: "Add file" > "Upload files". Drag in `feeds.json`, `fetch_news.py`, `README.md`, and the `docs` folder.
4. The hidden `.github` folder often won't upload. Instead: "Add file" > "Create new file", type `.github/workflows/update.yml` as the name, paste the contents of that file, click Commit.
5. Settings > Actions > General > "Workflow permissions": choose **Read and write permissions**, Save.
6. Settings > Pages: Source = "Deploy from a branch", Branch = `main`, Folder = `/docs`, Save.
7. Actions tab > "Update news" > "Run workflow". Wait 1 minute. Open the Pages link (shown in Settings > Pages).

Add a Telegram channel: open `feeds.json`, put the channel name (no @) inside a `"telegram": []` list, e.g. `"telegram": ["somechannel"]`. Only public channels work.
Add a section later: set its `"enabled"` to `true` and add feeds. No code changes needed.
A source that repeatedly fails is automatically isolated by the Agent 1 circuit breaker after three consecutive failures, then probed again after a one-hour cooldown. Its entry remains in `feeds.json`; do not delete it just because of a temporary outage.

## Sources: main vs. extra
- `"kind": "alt"` = your main sources. Every story from them is shown.
- `"kind": "mainstream"` = extra. Shown only when at least 3 different mainstream outlets report the same story (a big story), or when an alt source reports it too. Change the number in `settings` to make this stricter or looser.
- Add a source to any section: on GitHub open `feeds.json`, click the pencil icon, copy a line, change the name and web address, click Commit.
- Substack writers work too: the feed address is `https://NAME.substack.com/feed`.
- Telegram: only public channels that show a web preview (you can open `t.me/s/CHANNELNAME` in a browser) can be read.

## Control Center and operations

See [CONTROL_CENTER.md](CONTROL_CENTER.md) for the WAW desk responsibilities, Eastern Time schedule, approval boundaries, Telegram synchronization rules, and implementation status. The [Agent Operating Manual](AGENT_OPERATING_MANUAL.md) defines executable repair authority and verification rules. The machine-readable execution settings are in [control_center.json](control_center.json). The RV desk is first in each scheduled collection cycle; the public website tab order is unchanged.

The workflow validates Python, JSON and the website's inline JavaScript before collecting news. Failed Telegram deliveries are reported as failed workflow runs rather than silently hidden. Scheduled runs use the `America/New_York` time zone. GitHub scheduling can still be delayed; an external free scheduler is only a fallback and is not enabled unless the run history shows it is needed.
