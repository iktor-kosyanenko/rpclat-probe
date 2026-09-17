# rpclat-probe

A tiny probe for JSON-RPC endpoints. It sends `eth_blockNumber` a few times, records how long each round trip takes, and stores the results in SQLite so you can compare nodes over time. Everything uses the standard library, which made this a good first project for learning what RPC calls look like on the wire.

## Quick start

```
git clone https://github.com/iktor-kosyanenko/rpclat-probe
cd rpclat-probe
python -m rpclat endpoints.txt --samples 5
```

The run prints one line per endpoint:

```
endpoint          rounds  ok   avg_ms  best_block  last_error
------------------------------------------------------------
local                  5   5    12.40    21834122  -
backup                 5   3    88.17    21834119  request failed: timed out
```

## How it works

1. `parse_endpoints` reads `endpoints.txt`, skipping blank lines and `#` comments.
2. `probe_all` calls `eth_blockNumber` on every endpoint `--samples` times and times each call with `time.perf_counter`.
3. `save_samples` writes every round, failures included, into the SQLite file.
4. `summarize` groups the rows by label so you can see success rate, average latency and the highest block seen.

## endpoints.txt format

One endpoint per line. The label is optional; if you leave it out the URL becomes the label.

```
# label  url
local    http://127.0.0.1:8545
backup   https://rpc.internal
```

## Options

| Flag | Default | What it does |
| --- | --- | --- |
| `--samples` | `5` | Rounds per endpoint |
| `--timeout` | `5.0` | Socket timeout in seconds |
| `--db` | `rpclat.sqlite3` | Where samples are stored |
| `--json` | off | Print the summary as JSON |

Exit codes: `0` when at least one round succeeded, `1` when every round failed, `2` for bad arguments or an unreadable endpoint file.

## Looking at stored results

```
sqlite3 rpclat.sqlite3 "select label, latency_ms, block_number from samples order by id desc limit 10;"
```

Each row keeps the timestamp the sample was written, so you can also group by hour later on.

## Tests

```
python -m unittest discover -s tests -v
```

## Limitations

- Only `eth_blockNumber` is probed; other methods are not timed.
- Latency is measured from this machine, so your own network is part of the number.
- No retries: a timeout is stored as a failed sample and shows up in the `ok` column.
- Freshness is just the highest block number seen, not wall-clock age.

Released under the MIT license, see LICENSE.
