import hashlib
from pathlib import Path
from types import SimpleNamespace

import torch
from torch.nn import functional as F

from upstream.models.generator import Level_GeneratorConcatSkip2CleanAdd

HERE = Path(__file__).resolve().parent
SIZES = (12, 20, 30)
TOKENS = '.#'

def setup(seed, threads=4):
    torch.set_num_threads(threads)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)

def resize(value, size):
    return F.interpolate(value, (size, size), mode='bilinear', align_corners=False)

def options(channels):
    return SimpleNamespace(nfc=channels, nc_current=2, ker_size=3, num_layer=3)

def forward(generator, previous, noise, amplitude):
    pad = (3, 3, 3, 3)
    return generator(F.pad(previous + amplitude * noise, pad), F.pad(previous, pad))

@torch.no_grad()
def pyramid(generators, amplitudes):
    value = torch.zeros(1, 2, SIZES[0], SIZES[0])
    for i, generator in enumerate(generators):
        value = resize(value, SIZES[i])
        noise = torch.randn_like(value)
        value = forward(generator, value, noise, amplitudes[i])
    return value

def sample(level, seed):
    setup(seed)
    path = HERE / 'checkpoints' / f'level{level}.pt'
    if not path.is_file():
        raise FileNotFoundError(f'{path}: required game checkpoint is missing')
    state = torch.load(path, map_location='cpu', weights_only=True)
    if state['format'] != 1 or state['sizes'] != list(SIZES) or state['level'] != level:
        raise ValueError('Incompatible checkpoint')
    generators = []
    for weights in state['weights']:
        generator = Level_GeneratorConcatSkip2CleanAdd(options(state['channels']))
        generator.load_state_dict(weights)
        generators.append(generator.eval().requires_grad_(False))

    torch.manual_seed(seed)
    ids = pyramid(generators, state['amplitudes']).argmax(1)[0].tolist()
    return [[TOKENS[cell] for cell in row] for row in ids], hashlib.sha256(path.read_bytes()).hexdigest()
