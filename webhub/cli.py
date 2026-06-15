from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from webhub import __version__
from webhub.models import WebhubConfig

logger = logging.getLogger(__name__)


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def run_daemon(args: argparse.Namespace) -> int:
    from alphaseek.config import Config
    from webhub.daemon import WebhubDaemon

    alphaseek_config = Config.load()
    rag_config = alphaseek_config.rag
    seed_queries = list(rag_config.queries)
    if args.seed_queries:
        seed_queries.extend(args.seed_queries)

    webhub_config = WebhubConfig(
        redis_url=args.redis_url or rag_config.redis_url,
        qdrant_url=args.qdrant_url or rag_config.qdrant_url,
        collection_name=args.collection or rag_config.collection_name,
        crawl_interval_seconds=args.interval or rag_config.crawl_interval_seconds,
        max_results_per_query=args.max_results or rag_config.max_results_per_query,
        score_threshold=rag_config.score_threshold,
        max_return_chars_per_result=rag_config.max_return_chars_per_result,
        seed_queries=seed_queries,
        max_queries=rag_config.max_queries,
    )

    daemon = WebhubDaemon(config=webhub_config, alphaseek_config=alphaseek_config)

    async def run() -> int:
        try:
            await daemon.start()

            if args.once:
                await daemon.run_once()
            else:
                logger.info("Running in daemon mode (Ctrl+C to stop)...")
                await daemon.run_forever()

            return 0
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
            return 0
        except Exception as e:
            logger.error(f"Daemon error: {e}", exc_info=args.verbose)
            return 1
        finally:
            await daemon.stop()

    return asyncio.run(run())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="webhub",
        description="Webhub RAG daemon for web search, crawling, and knowledge indexing",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  webhub                          Run as daemon with Redis/Qdrant
  webhub --once                   Run single crawl cycle then exit
  webhub --redis-url redis://localhost:6379
  webhub --qdrant-url http://localhost:6333
  webhub --seed "AI news" --seed "ML trends"
        """,
    )

    parser.add_argument(
        "--max-results",
        type=int,
        default=None,
        help="Maximum search results per query (default: rag.max_results_per_query)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose logging (DEBUG level)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    parser.add_argument(
        "--once",
        action="store_true",
        help="Run single crawl cycle then exit",
    )
    parser.add_argument(
        "--redis-url",
        type=str,
        default=None,
        help="Redis connection URL (default: rag.redis_url)",
    )
    parser.add_argument(
        "--qdrant-url",
        type=str,
        default=None,
        help="Qdrant connection URL (default: rag.qdrant_url)",
    )
    parser.add_argument(
        "--collection",
        type=str,
        default=None,
        help="Qdrant collection name (default: rag.collection_name)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=None,
        help="Crawl interval in seconds (default: rag.crawl_interval_seconds)",
    )
    parser.add_argument(
        "--seed",
        dest="seed_queries",
        action="append",
        help="Seed query to add to Redis (can be repeated)",
    )

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    setup_logging(verbose=args.verbose)

    return run_daemon(args)


if __name__ == "__main__":
    sys.exit(main())
