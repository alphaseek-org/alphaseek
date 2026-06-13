from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from webhub import __version__
from webhub.crawl import crawl_urls, extract_links_from_search_engines
from webhub.models import QueryResult
from webhub.search import search_ddgs

logger = logging.getLogger(__name__)


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def read_queries(query_file: Path) -> list[str]:
    if not query_file.exists():
        logger.error(f"Query file not found: {query_file}")
        return []

    queries = []
    with open(query_file, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                queries.append(line)

    logger.info(f"Loaded {len(queries)} queries from {query_file}")
    return queries


def process_query(
    query: str,
    max_search_results: int = 10,
    max_links_per_search_engine: int = 10,
    headless: bool = True,
) -> QueryResult:
    result = QueryResult(query=query)

    search_results = search_ddgs(query, max_results=max_search_results)
    result.search_results = search_results

    if not search_results:
        logger.warning(f"No search results for query: {query}")
        return result

    search_engine_urls = [r.url for r in search_results if r.is_search_engine]
    regular_urls = [r.url for r in search_results if not r.is_search_engine]

    if search_engine_urls:
        extracted = extract_links_from_search_engines(search_engine_urls, headless=headless)
        result.extracted_links = extracted[:max_links_per_search_engine * len(search_engine_urls)]

    all_urls = regular_urls + result.extracted_links
    seen: set[str] = set()
    unique_urls = [url for url in all_urls if not (url in seen or seen.add(url))]

    if unique_urls:
        crawl_results = crawl_urls(unique_urls, headless=headless)
        result.crawl_results = crawl_results

    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="webhub",
        description="Web search and crawling CLI with JavaScript support",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  webhub                          Search queries from ./query.txt
  webhub -f queries.txt           Use custom query file
  webhub -o results.json          Output results to JSON file
  webhub --max-results 20         Increase search results per query
  webhub --no-headless            Show browser window (for debugging)
        """,
    )

    parser.add_argument(
        "-f", "--file",
        type=Path,
        default=Path("./query.txt"),
        help="Query file path (default: ./query.txt)",
    )
    parser.add_argument(
        "-o", "--output",
        type=Path,
        help="Output JSON file path (default: stdout)",
    )
    parser.add_argument(
        "--max-results",
        type=int,
        default=10,
        help="Maximum search results per query (default: 10)",
    )
    parser.add_argument(
        "--max-links",
        type=int,
        default=10,
        help="Maximum links to extract per search engine result (default: 10)",
    )
    parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Disable headless mode (show browser window)",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging (DEBUG level)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    setup_logging(verbose=args.verbose)

    queries = read_queries(args.file)
    if not queries:
        logger.error("No queries to process")
        return 1

    headless = not args.no_headless
    all_results: list[dict] = []

    for i, query in enumerate(queries, 1):
        logger.info(f"[{i}/{len(queries)}] Processing query: {query}")
        try:
            result = process_query(
                query=query,
                max_search_results=args.max_results,
                max_links_per_search_engine=args.max_links,
                headless=headless,
            )
            all_results.append(result.to_dict())

            success_count = sum(1 for r in result.crawl_results if r.status == "success")
            total_count = len(result.crawl_results)
            logger.info(f"  -> Crawled {success_count}/{total_count} URLs successfully")
        except Exception as e:
            logger.error(f"Error processing query '{query}': {e}", exc_info=args.verbose)
            all_results.append({"query": query, "error": str(e)})

    output_data = {"queries": all_results}

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2)
        logger.info(f"Results written to {args.output}")
    else:
        print(json.dumps(output_data, ensure_ascii=False, indent=2))

    return 0


if __name__ == "__main__":
    sys.exit(main())
