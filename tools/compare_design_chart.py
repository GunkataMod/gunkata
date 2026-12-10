"""Compare a paper chart with a level chart function."""
import argparse
import importlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gunkata.design.to_chart import compare, design_chart


def main():
    """Print every difference between the two charts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder')
    parser.add_argument('--level-chart', required=True, help='MODULE:FUNC; DATA comes from the level module')
    args = parser.parse_args()
    module, func = args.level_chart.split(':', 1)
    mod = importlib.import_module(module)
    level = importlib.import_module(module[:-6] if module.endswith('_dress') else module)
    paper, _ = design_chart(args.folder)
    print('\n'.join(compare(paper, getattr(mod, func)(paper.duration, level.DATA))))


if __name__ == '__main__':
    main()
