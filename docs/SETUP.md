# Setup

## Start
Double-click `start.command`, or in Terminal:

```bash
./start.command
```

Your browser opens Almanac. Keep the Terminal window open while you use it. Press Control-C there to stop.

## New Mac
Install [Homebrew](https://brew.sh), then:

```bash
brew install uv node
```

`start.command` installs the rest, including Python 3.12.

## Back up and restore
Almanac backs up when it starts if the last backup is over a day old, and keeps seven. They are in `data/backups`. Those copies are on the same disk, so also copy one elsewhere sometimes.

To restore, stop Almanac, then:

```bash
./start.command restore data/backups/FILENAME.db
```

Your current database is saved first.

## Problems
- **"Another program is using port 8765":** run `ALMANAC_PORT=8766 ./start.command`
- **macOS blocks the file:** right-click it, choose Open.
- **Anything else:** look at the last lines of `data/logs/almanac.log`.
