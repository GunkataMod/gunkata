"""The training step of `python3 -m gunkata study train-salience` (needs PyTorch; run through that command).

The network and the recipe are the ones the shipped weights were made with: four 3x3 convolution blocks (16, 32,
48, 64 channels, batch-norm, ReLU, max-pool) over the 0.8 s mel window, averaged to five time bins, then two dense
layers with the context vector; four outputs (something due, an enemy, a punch target, an obstacle) trained with
binary cross-entropy weighted by the square root of each label's rarity; AdamW, a one-cycle schedule, eight epochs,
batches of 256, the window jittered by a frame. export() folds the batch-norm into the convolutions and writes the
plain arrays gunkata/hear/salience.py reads.
"""
import argparse
import datetime
import json
import sys
import time
from pathlib import Path

import numpy as np

from . import common as C
from . import salience as S
from gunkata.hear.salience import HALF


def _torch():
    try:
        import torch
        return torch
    except ImportError:
        raise C.StudyError('this Python (%s) has no PyTorch: give one that has it with --torch-python' % sys.executable)


def make_net(nctx):
    torch = _torch()
    nn = torch.nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()

            def blk(i, o):
                return nn.Sequential(nn.Conv2d(i, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU())
            self.conv = nn.Sequential(blk(1, 16), nn.MaxPool2d(2), blk(16, 32), nn.MaxPool2d(2), blk(32, 48),
                                      nn.MaxPool2d(2), blk(48, 64), nn.AdaptiveAvgPool2d((5, 1)))
            self.head = nn.Sequential(nn.Linear(64 * 5 + nctx, 128), nn.ReLU(), nn.Dropout(0.3), nn.Linear(128, 4))

        def forward(self, x, c):
            h = self.conv(x[:, None]).flatten(1)
            return self.head(torch.cat([h, c], 1))
    return Net()


def export(state, path):
    """Fold batch-norm into each convolution and save the arrays salience.py reads (float32, nothing else)."""
    arrays = {}
    for i, k in enumerate((0, 2, 4, 6)):
        w = state[f'conv.{k}.0.weight'].double().numpy()
        b = state[f'conv.{k}.0.bias'].double().numpy()
        g = state[f'conv.{k}.1.weight'].double().numpy()
        beta = state[f'conv.{k}.1.bias'].double().numpy()
        mean = state[f'conv.{k}.1.running_mean'].double().numpy()
        var = state[f'conv.{k}.1.running_var'].double().numpy()
        s = g / np.sqrt(var + 1e-5)
        arrays[f'conv{i}_w'] = (w * s[:, None, None, None]).astype(np.float32)
        arrays[f'conv{i}_b'] = ((b - mean) * s + beta).astype(np.float32)
    arrays['fc1_w'] = state['head.0.weight'].numpy().astype(np.float32)
    arrays['fc1_b'] = state['head.0.bias'].numpy().astype(np.float32)
    arrays['fc2_w'] = state['head.3.weight'].numpy().astype(np.float32)
    arrays['fc2_b'] = state['head.3.bias'].numpy().astype(np.float32)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, **arrays)
    return arrays


class Bank:
    """Every song's z-scored mel, padded and stacked, so a batch of windows is one gather."""

    def __init__(self, songs):
        torch = _torch()
        mels, cen, ctx, lab = [], [], [], []
        off = 0
        for f, labels in songs:
            mels.append(f['melz'])
            cen.append(f['centre'] + off)
            off += len(f['melz'])
            ctx.append(f['ctx'])
            lab.append(labels)
        self.mel = torch.tensor(np.vstack(mels), dtype=torch.float32)
        self.cen = torch.tensor(np.concatenate(cen))
        self.ctx = torch.tensor(np.vstack(ctx))
        self.lab = torch.tensor(np.vstack(lab), dtype=torch.float32)
        self.ar = torch.arange(-HALF, HALF + 1)

    def batch(self, idx, jitter=0):
        torch = _torch()
        c = self.cen[idx]
        if jitter:
            c = (c + torch.randint(-jitter, jitter + 1, c.shape)).clamp(HALF, len(self.mel) - HALF - 1)
        return self.mel[c[:, None] + self.ar], self.ctx[idx], self.lab[idx]


def fit(songs, epochs=8, seed=0, log=print):
    torch = _torch()
    nn = torch.nn
    torch.manual_seed(seed)
    np.random.seed(seed)
    dev = 'mps' if getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available() else \
        'cuda' if torch.cuda.is_available() else 'cpu'
    b = Bank(songs)
    net = make_net(b.ctx.shape[1]).to(dev)
    opt = torch.optim.AdamW(net.parameters(), 1e-3, weight_decay=1e-4)
    n, bs = len(b.cen), 256
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=epochs * ((n + bs - 1) // bs))
    pos = b.lab.mean(0).clamp(1e-3)
    lossf = nn.BCEWithLogitsLoss(pos_weight=((1 - pos) / pos).sqrt().to(dev))
    net.train()
    for ep in range(epochs):
        perm = torch.randperm(n)
        total = 0.0
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            x, c, y = b.batch(idx, jitter=1)
            loss = lossf(net(x.to(dev), c.to(dev)), y.to(dev))
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            total += loss.item() * len(idx)
        log('  epoch %d  loss %.4f  (%d sixteenths, device %s)' % (ep + 1, total / n, n, dev))
    return net.cpu().eval()


def main(argv=None):
    from gunkata.hear import salience
    ap = argparse.ArgumentParser(prog='python3 -m gunkata.study.salience_train')
    ap.add_argument('--out')
    ap.add_argument('--game-file', required=True)
    ap.add_argument('--scenes')
    ap.add_argument('--epochs', type=int, default=8)
    ap.add_argument('--grid-free', action='store_true')
    ap.add_argument('-o')
    a = ap.parse_args(argv)
    try:
        C.configure(a.out, a.game_file)
        scenes = a.scenes.split(',') if a.scenes else None
        data, sources = [], {}
        t0 = time.time()
        for scene, mel, step_t, phase, lab, bpm, source in S.songs(scenes):
            f = salience.features(mel, step_t, phase, bpm, grid_free=a.grid_free)
            data.append((f, lab))
            sources[source] = sources.get(source, 0) + 1
            print('%-24s %5d sixteenths  %4d due  (%s)' % (scene, len(step_t), int(lab[:, 0].sum()), source), flush=True)
        if not data:
            raise C.StudyError('no songs to train on')
        if 'chart cues' in sources:
            print('note: %d of %d songs labelled from the charts\' cue times (no event pack); the shipped model '
                  'learned due times from the packs' % (sources['chart cues'], len(data)))
        print('features in %.0f s; training %d epochs' % (time.time() - t0, a.epochs), flush=True)
        t1 = time.time()
        net = fit(data, epochs=a.epochs)
        name = 'salience_gridfree.npz' if a.grid_free else 'salience.npz'
        out = Path(a.o) if a.o else C.OUT / 'salience' / name
        export(net.state_dict(), out)
        rate = float(np.mean([lab[:, 0].mean() for _, lab in data]))
        card = {'name': 'gunkata-salience (retrained locally)', 'date': datetime.date.today().isoformat(),
                'variant': 'grid-free' if a.grid_free else 'grid', 'songs': len(data), 'epochs': a.epochs,
                'labels': sources, 'built_in_rate': round(rate, 4),
                'note': 'Trained on this computer from the player\'s own study; not held out, so no accuracy is '
                        'claimed. The shipped card gives the held-out numbers of the shipped weights.'}
        out.with_suffix('.json').write_text(json.dumps(card, indent=1) + '\n')
        print('wrote %s (%d bytes) and its card, in %.0f s' % (out, out.stat().st_size, time.time() - t1))
        return 0
    except C.StudyError as e:
        print('study: %s' % e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
