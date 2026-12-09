import argparse
import json
from pathlib import Path
import tempfile
import time
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from campaign import ROOT, InvalidMap, make_level, validate_campaign

def generate_campaign(seed, attempts=30):
    from model import sample
    maps = []
    for level in (1, 2, 3):
        errors = []
        for attempt in range(attempts):
            current_seed = seed + level * 10000 + attempt
            raw, model_hash = sample(level, current_seed)
            try:
                data = make_level(raw, level, current_seed, model_hash)
            except InvalidMap as error:
                errors.append(str(error))
                continue
            maps.append(data)
            break
        else:
            raise InvalidMap(f'Level {level}: no valid result in {attempts} attempts: {errors[-5:]}')
    validate_campaign(maps)
    return maps

def export(maps):

    validate_campaign(maps)
    with tempfile.TemporaryDirectory(prefix='generated-', dir=ROOT) as temporary:
        stage = Path(temporary)
        for i, data in enumerate(maps, 1):
            (stage / f'level{i}.json').write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

        destinations = [ROOT / 'maps' / f'level{i}.json' for i in (1, 2, 3)]
        backups = {path: path.read_bytes() if path.exists() else None for path in destinations}
        try:
            for path in destinations:
                (stage / path.name).replace(path)
        except OSError:
            for path, content in backups.items():
                if content is not None:
                    path.write_bytes(content)
                elif path.exists():
                    path.unlink()
            raise

def main():
    parser = argparse.ArgumentParser(description='Generate and validate a new campaign, invoked by the game or manually.')
    parser.add_argument('--seed', type=int, default=None)
    parser.add_argument('--attempts', type=int, default=30)
    args = parser.parse_args()
    if args.attempts < 1:
        parser.error('--attempts must be positive')
    seed = args.seed if args.seed is not None else time.time_ns()
    maps = generate_campaign(seed, args.attempts)
    export(maps)

if __name__ == '__main__':
    main()
