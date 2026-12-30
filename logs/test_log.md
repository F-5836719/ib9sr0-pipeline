# Test log

| Date | What I checked | How | What it showed | What I changed |
|---|---|---|---|---|
| 30 Dec | Date tests can detect unread dates | Removed the '%d %b %Y' format from silver.py and ran pytest | 4 failed, 8 passed; 298 return dates and 34 join dates were lost | Restored the format; 12 passed |