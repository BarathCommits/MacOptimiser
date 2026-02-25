# Mac Optimiser

Runs **all possible checks** on your Mac and suggests what to remove for **storage**, **memory**, and **performance** optimisation. Suggestions are grouped **category-wise** to match **Mac Storage** (Applications, Documents, iOS Files, System Data, Developer, Mail, Messages, Trash, Other).

## Run with sudo (recommended)

For full system checks (system caches, logs, `/tmp`, Time Machine snapshots), run with sudo:

```bash
sudo python3 mac_optimiser.py
```

Or use the launcher (will ask for your password):

```bash
./run_optimiser.sh
```

Without sudo, only user-level paths are scanned (you’ll still get most suggestions).

## What it checks (category-wise)

| Category       | What is checked |
|----------------|-----------------|
| **Applications** | Size of each app in `/Applications` and `~/Applications`; suggests removing unused apps. |
| **Documents**  | Large files (>100 MB) and old files in **Documents**, **Desktop**, **Downloads** for review. |
| **iOS Files**  | **iOS backups** in `~/Library/Application Support/MobileSync/Backup`; suggests keeping only the latest. |
| **System Data** | **User & system caches** (`~/Library/Caches`, `/Library/Caches`), **logs** (`~/Library/Logs`, `/Library/Logs`, `/var/log`), **temp** (`/tmp`, `/private/var/folders`), **Safari cache**, **Time Machine local snapshots**. |
| **Developer**  | **Xcode**: DerivedData, Archives, iOS/watchOS/macOS DeviceSupport, Xcode caches; **CoreSimulator** (old runtimes – suggests `xcrun simctl delete unavailable`). |
| **Mail**       | Mail data size; suggests emptying Deleted/Junk and compacting in Mail. |
| **Messages**   | Messages/attachments size; suggests managing in Messages preferences. |
| **Trash**      | **Trash** size; suggests emptying Trash. |
| **Other**      | **Homebrew**, **npm**, **Yarn**, **pip**, **Gradle**, **Cargo**, **Go**, **Maven**, **Docker** caches/data. |
| **Memory & performance** | **Top memory-using processes**; suggests quitting unused apps. |

## Output

For each category you get:

- **Path** and **size** of each item.
- A short **suggestion** (e.g. “safe to remove”, “review and remove if not needed”).
- **Category total** and a **total suggested reclaimable** at the end.
- A note when **sudo** is required for a given path.

Only remove what you don’t need and back up important data before deleting.

## Requirements

- macOS
- Python 3.7+ (no extra packages; uses only the standard library)

## Optional cleanup commands

After reviewing the report you can use, for example:

- **Empty Trash:** Finder → Empty Trash.
- **Xcode:** Remove `~/Library/Developer/Xcode/DerivedData/*`, old Archives, old iOS DeviceSupport; run `xcrun simctl delete unavailable`.
- **Homebrew:** `brew cleanup --prune=all`
- **npm:** `npm cache clean --force`
- **Time Machine local snapshots:** `tmutil listlocalsnapshots /` then `sudo tmutil deletelocalsnapshots <date>`

Use with care; the script only **suggests** and does not delete anything by default.

## Weekly schedule (Sunday 12:00 AM)

To run the optimiser every **Sunday at 12:00 AM**:

```bash
./schedule_weekly.sh
```

This installs a launchd job. The report is written to `logs/weekly-report.txt` (and errors to `logs/weekly-errors.txt`). To remove the schedule:

```bash
./unschedule_weekly.sh
```
