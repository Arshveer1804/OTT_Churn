"""Command line: python3 -m churn_platform {build,serve,export}"""

import argparse
import json
import sys
from pathlib import Path

from . import config as cfg
from . import export, pipeline, server, synthetic


def main():
    parser = argparse.ArgumentParser(prog="python3 -m churn_platform", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="generate synthetic data and run the batch")
    build.add_argument("--accounts", type=int, help="number of synthetic accounts")
    build.add_argument("--db", type=Path, default=cfg.DEFAULT_DB)
    web = commands.add_parser("serve", help="open the local web platform")
    web.add_argument("--db", type=Path, default=cfg.DEFAULT_DB)
    web.add_argument("--port", type=int, default=8765)
    static = commands.add_parser("export", help="write the demo as static files for web hosting")
    static.add_argument("--db", type=Path, default=cfg.DEFAULT_DB)
    static.add_argument("--out", type=Path, default=cfg.ROOT / "public")
    args = parser.parse_args()

    if args.command == "build":
        if args.accounts is not None and args.accounts < 1:
            parser.error("--accounts must be at least 1")
        config = cfg.load()
        print("Generating synthetic warehouse...", flush=True)
        counts = synthetic.generate(args.db, config, accounts=args.accounts)
        print(json.dumps(counts, indent=2))
        scores = args.db.with_name("scores.jsonl")
        try:
            summary = pipeline.run(args.db, config, scores, log=lambda m: print(m, flush=True))
        except (RuntimeError, ValueError) as error:
            sys.exit(str(error))
        print(json.dumps(summary, indent=2))
    elif args.command == "export":
        try:
            count = export.export(server.Platform(args.db), args.out)
        except (FileNotFoundError, RuntimeError) as error:
            sys.exit(str(error))
        print(f"Wrote the static demo ({count} data files) to {args.out}")
    else:
        try:
            server.serve(args.db, args.port)
        except (FileNotFoundError, RuntimeError) as error:
            sys.exit(str(error))


if __name__ == "__main__":
    main()
