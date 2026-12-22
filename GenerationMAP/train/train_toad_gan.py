import hashlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
import torch
from torch import nn
from torch.nn import functional as F

torch.set_default_device("cpu")

sys.path.insert(0, str(HERE.parent))
from model import SIZES, TOKENS, forward, options, resize, setup
from upstream.models.generator import Level_GeneratorConcatSkip2CleanAdd

SOURCE_HASHES = (
    "51bd85073441f99ffb43e1993335d00299d278a47618200b5380b4f90e81538e",
    "a3cf148d63fe00e666eccfb02ca28bbe5b3b8937ae46fb7fcd4117f0cd226a07",
    "63a3c19a7575fa80d7dc5eecd2e2bfc210063c71cc0355c54655a43e4240487f",
)
CHANNELS = 24
ITERATIONS = 600


def read_target(level):
    source = HERE / "levels" / f"level{level}.json"
    rows = json.loads(source.read_text(encoding="utf-8-sig"))["geometry"]
    digest = hashlib.sha256(("\n".join(rows) + "\n").encode()).hexdigest()
    if digest != SOURCE_HASHES[level - 1]:
        raise ValueError(f"Unexpected source geometry: {source}")
    mapping = {".": 0, "d": 0, "#": 1, "S": 1}
    ids = torch.tensor([[mapping[cell] for cell in row] for row in rows])
    return F.one_hot(ids, 2).permute(2, 0, 1).unsqueeze(0).float(), digest


def make_critic():
    return nn.Sequential(
        nn.Conv2d(2, CHANNELS, 3), nn.LeakyReLU(0.2),
        nn.Conv2d(CHANNELS, CHANNELS, 3), nn.LeakyReLU(0.2),
        nn.Conv2d(CHANNELS, 1, 3),
    )


@torch.no_grad()
def previous_output(generators, amplitudes, fixed_noises=None):
    value = torch.zeros(1, 2, SIZES[0], SIZES[0])
    for index, generator in enumerate(generators):
        value = resize(value, SIZES[index])
        noise = (torch.randn_like(value) if fixed_noises is None
                 else fixed_noises[index])
        value = forward(generator, value, noise, amplitudes[index])
    return resize(value, SIZES[len(generators)])


def train_level(level):
    seed = 1200 + level
    setup(seed)
    target, digest = read_target(level)
    generators, amplitudes, noises, history = [], [], [], []
    for index, size in enumerate(SIZES):
        real = F.interpolate(target, size=(size, size), mode="area")
        baseline = previous_output(generators, amplitudes, noises)
        amplitude = (1.0 if index == 0 else
                     0.1 * F.mse_loss(baseline, real).sqrt().item())
        fixed = torch.randn_like(real) if index == 0 else torch.zeros_like(real)
        generator = Level_GeneratorConcatSkip2CleanAdd(options(CHANNELS))
        critic = make_critic()
        opt_g = torch.optim.Adam(generator.parameters(), lr=0.0005, betas=(0.5, 0.999))
        opt_d = torch.optim.Adam(critic.parameters(), lr=0.0005, betas=(0.5, 0.999))
        for _ in range(ITERATIONS):
            previous = previous_output(generators, amplitudes)
            fake = forward(generator, previous, torch.randn_like(real), amplitude)
            critic.requires_grad_(True)
            opt_d.zero_grad(set_to_none=True)
            loss_d = F.relu(1 - critic(real)).mean() + F.relu(1 + critic(fake.detach())).mean()
            loss_d.backward()
            opt_d.step()

            critic.requires_grad_(False)
            opt_g.zero_grad(set_to_none=True)
            reconstructed = forward(generator, baseline, fixed, amplitude)
            loss_g = -critic(fake).mean() + 10 * F.mse_loss(reconstructed, real)
            loss_g.backward()
            opt_g.step()

        generator.eval().requires_grad_(False)
        with torch.no_grad():
            reconstructed = forward(generator, baseline, fixed, amplitude)
            mse = F.mse_loss(reconstructed, real).item()
        generators.append(generator)
        amplitudes.append(amplitude)
        noises.append(fixed)
        history.append({"size": size, "reconstruction_mse": mse})

    return {
        "format": 1, "level": level, "sizes": list(SIZES), "tokens": TOKENS,
        "channels": CHANNELS, "iterations": ITERATIONS, "seed": seed,
        "source_sha256": digest,
        "upstream_revision": (HERE.parent / "upstream" / "REVISION").read_text().strip(),
        "weights": [generator.state_dict() for generator in generators],
        "amplitudes": amplitudes, "reconstruction_noises": noises, "history": history,
        "training_recipe": "reconstruction; see trainer docstring",
    }


def main():
    output = Path(tempfile.mkdtemp(prefix="trained-", dir=HERE))
    print(f"New checkpoint directory: {output}", flush=True)
    for level in (1, 2, 3):
        state = train_level(level)
        temporary = output / f"level{level}.pt.part"
        with temporary.open("xb") as stream:
            torch.save(state, stream)
        temporary.rename(output / f"level{level}.pt")


if __name__ == "__main__":
    main()
