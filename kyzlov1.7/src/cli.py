import argparse
from run import main


def build_parser():
    p = argparse.ArgumentParser(description='Run the RSI bot (dry-run supported)')
    p.add_argument('--one-shot', action='store_true', help='Run a single cycle and exit')
    p.add_argument('--dry-run', action='store_true', help='Use dry-run executors (no signing)')
    p.add_argument('--max-cycles', type=int, default=None, help='Limit number of cycles (for testing)')
    return p


def run_cli():
    parser = build_parser()
    args = parser.parse_args()
    main(dry_run=args.dry_run, one_shot=args.one_shot, max_cycles=args.max_cycles)


if __name__ == '__main__':
    run_cli()
