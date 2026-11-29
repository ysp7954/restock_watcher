# restock-watcher

GitHub Actions checks two product pages every 10 minutes to see whether size M can be bought.

- When M can be bought, it opens an issue titled `[재입고] ...` and assigns the repository owner, so GitHub sends an email notification.
- When M is sold out again, it closes that issue, so the next restock opens a new one and sends another alert.
- If the page loads but the M option can't be read, it opens a `[확인 실패]` issue once.

To stop the checks, disable the workflow under Actions > "Check size M stock" > `...` > Disable workflow.
