import argparse

from main import run
from matching.scorer import score_all_offers

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--sources",
        nargs="+",
        choices=["france_travail", "hellowork", "wttj"],
        default=["france_travail", "hellowork", "wttj"],
    )
    parser.add_argument("--titles", nargs="+")
    parser.add_argument("--semantic", action="store_true")
    args = parser.parse_args()
    run(args.sources, args.titles)
    score_all_offers(args.semantic)
