import argparse
import json
import sys
from pathlib import Path

from . import data, evidence, report, retrieval, runner
from . import filter as evidence_filter


def main():
    parser = argparse.ArgumentParser(description='MedQA retrieval study; live API calls require --live')
    parser.add_argument('--data-dir', default='data')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('download', help='Download pinned MedQA and MedRAG source files')
    p = sub.add_parser('prepare', help='Create reproducible, disjoint splits')
    p.add_argument('--seed', type=int, default=2952)
    p.add_argument('--eval-size', type=int, default=200)
    p.add_argument('--dev-size', type=int, default=500, help='Includes pilot reserve')
    p.add_argument('--pilot-size', type=int, default=10)
    sub.add_parser('index', help='Build SQLite FTS5 BM25 index')
    for name in ('retrieve', 'export-review', 'import-review'):
        p = sub.add_parser(name)
        p.add_argument('--split', choices=('evaluation', 'development', 'pilot'), default='pilot')
    p = sub.add_parser('run', help='Generate request plan; call providers only with --live')
    p.add_argument('--split', choices=('evaluation', 'development', 'pilot'), default='pilot')
    p.add_argument('--conditions', nargs='+', choices=runner.CONDITIONS, default=['baseline', 'standard_rag'])
    p.add_argument('--providers', nargs='+', choices=tuple(runner.MODELS), default=list(runner.DEFAULT_PROVIDERS))
    p.add_argument('--limit', type=int)
    p.add_argument('--output', '--out', dest='out', required=True, help='Run directory; choose a new directory when settings change')
    p.add_argument('--live', action='store_true')
    p.add_argument('--max-calls', type=int, help='Maximum new tasks this invocation; each has bounded HTTP retries')
    p.add_argument('--retry-errors', action='store_true', help='Explicitly retry prior API errors; never resample valid answers')
    p.add_argument('--pause', type=float, default=30, help='Seconds between live tasks (0-60; default 30 for free-tier pacing)')
    p.add_argument('--max-output-tokens', type=int, default=runner.DEFAULTS['max_output_tokens'])
    p.add_argument('--openai-reasoning', choices=('none','low','medium','high','xhigh'), default='high')
    p.add_argument('--gemini-thinking', choices=('minimal','low','medium','high'), default=runner.DEFAULTS['gemini_thinking'])
    p.add_argument('--groq-reasoning', choices=('low','medium','high'), default=runner.DEFAULTS['groq_reasoning'])
    p.add_argument('--openai-model', default=runner.MODELS['openai'])
    p.add_argument('--gemini-model', default=runner.MODELS['gemini'])
    p.add_argument('--groq-model', default=runner.MODELS['groq'])
    p.add_argument('--filter-model', help='Trained H3 filter JSON; required for filtered_rag')
    p = sub.add_parser('train-filter', help='Train H3 evidence filters at label budgets and score held-out pairs')
    p.add_argument('--labels', default='data/reviews/h3_pairs.csv')
    p.add_argument('--budgets', nargs='+', type=int, default=[25, 50, 100])
    p.add_argument('--out', default=None, help='Output directory (default: <data-dir>/filter)')
    p = sub.add_parser('report')
    p.add_argument('--run-dir', required=True)
    p = sub.add_parser('check-keys', help='Report credential presence only, never key values')
    p.add_argument('--providers', nargs='+', choices=tuple(runner.MODELS), default=list(runner.DEFAULT_PROVIDERS))
    args = parser.parse_args()
    root = Path(args.data_dir)
    try:
        if args.command == 'download':
            result = data.fetch(root)
        elif args.command == 'prepare':
            result = data.prepare(root, args.seed, args.eval_size, args.dev_size, args.pilot_size)
        elif args.command == 'index':
            result = retrieval.build(root)
        elif args.command == 'retrieve':
            result = retrieval.retrieve(root, args.split)
        elif args.command == 'export-review':
            result = evidence.export_review(root, args.split)
        elif args.command == 'import-review':
            result = evidence.import_review(root, args.split)
        elif args.command == 'run':
            if args.max_output_tokens <= 0:
                raise ValueError('max-output-tokens must be positive')
            settings = {'openai_reasoning': args.openai_reasoning, 'gemini_thinking': args.gemini_thinking,
                        'groq_reasoning': args.groq_reasoning,
                        'max_output_tokens': args.max_output_tokens}
            models = {'openai': args.openai_model, 'gemini': args.gemini_model, 'groq': args.groq_model}
            plan = runner.make_plan(root, args.split, args.conditions, args.providers, args.limit, settings, models,
                                    args.filter_model)
            result = runner.run(plan, args.out, args.live, args.max_calls, args.retry_errors, pause=args.pause)
        elif args.command == 'train-filter':
            result = evidence_filter.train(root, args.labels, args.budgets, args.out)
        elif args.command == 'report':
            result = report.report(args.run_dir)
        else:
            runner.load_env()
            result = {}
            for provider in args.providers:
                try:
                    runner.providers.credential(provider)
                    result[provider] = 'configured (not authenticated)'
                except ValueError:
                    result[provider] = 'missing'
        print(json.dumps(result, indent=2))
    except (ValueError, RuntimeError, FileNotFoundError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
