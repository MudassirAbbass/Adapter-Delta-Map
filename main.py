import argparse
import csv
import json
from pathlib import Path
import numpy as np
from engine import Mini, HuggingFace
from report import save


def distances(a, b):
    denom = np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1)
    cos = (a * b).sum(axis=-1) / np.maximum(denom, 1e-12)
    cos = np.where((a == b).all(axis=-1), 1., cos)
    return np.linalg.norm(a - b, axis=-1), 1 - cos.clip(-1, 1)


def experiment(model, prompts, out):
    from html import escape
    summaries, blocks = [], []
    with (out / 'activation.csv').open('w', newline='', encoding='utf8') as f:
        writer = csv.writer(f)
        writer.writerow(['prompt', 'layer', 'token_index', 'l2', 'cosine_distance'])
        for prompt in prompts:
            a = model.predict(prompt, False)[0]
            b = model.predict(prompt, True)[0]
            l2, cosine = distances(a, b)
            means = l2.mean(axis=1)
            summaries.append(dict(prompt=prompt, strongest_layer=int(means.argmax()) + 1,
                                  mean_l2=means.tolist(), mean_cosine_distance=cosine.mean(axis=1).tolist()))
            peak = max(float(l2.max()), 1e-9)
            blocks.append(f'<h2>{escape(prompt)}</h2><p>Scale 0 to {peak:.4f} L2</p><table><tr><th>Layer</th>' +
                          ''.join(f'<th>{k}</th>' for k in range(l2.shape[1])) + '</tr>')
            for j, row in enumerate(l2):
                blocks.append(f'<tr><th>{j+1}</th>')
                for k, value in enumerate(row):
                    writer.writerow([prompt, j+1, k, value, cosine[j,k]])
                    blocks.append(f'<td style="background:rgba(5,167,158,{value/peak:.3f})" title="cosine distance {cosine[j,k]:.5f}">{value:.3f}</td>')
                blocks.append('</tr>')
            blocks.append('</table>')
    (out / 'map.html').write_text('<!doctype html><meta charset=utf-8><title>Adapter Delta Map</title>'
        '<style>body{font:16px system-ui;color:#15334a;margin:4%}td,th{padding:12px;font-variant-numeric:tabular-nums}</style>'
        '<h1>Adapter Delta Map</h1>Columns show token positions. Hover for cosine distance. Colors scale per prompt.' +
        ''.join(blocks), encoding='utf8')
    return dict(profiles=summaries)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--prompts', type=Path, default=Path('prompts.json'))
    parser.add_argument('--base')
    parser.add_argument('--adapter')
    parser.add_argument('--out', type=Path, default=Path('outputs'))
    parser.add_argument('--rank',type=int,default=3)
    parser.add_argument('--steps',type=int,default=120)
    parser.add_argument('--checkpoint',type=Path)
    args = parser.parse_args()
    if args.base and args.checkpoint or not (1<=args.rank<=24 and 1<=args.steps<=500):
        parser.error('Use either a local checkpoint or a base with adapter. Rank 1–24 and steps 1–500.')
    if bool(args.base) != bool(args.adapter):
        parser.error('Provide both --base and --adapter')
    data = json.loads(args.prompts.read_text(encoding='utf8'))
    model = HuggingFace(args.base, args.adapter) if args.base else (Mini.load(args.checkpoint) if args.checkpoint else Mini(data,rank=args.rank,steps=args.steps))
    args.out.mkdir(parents=True, exist_ok=True)
    info = experiment(model, data['test'], args.out)
    if not args.base:
        model.save(args.out/'adapter.npz')
        with (args.out/'learning.csv').open('w',newline='',encoding='utf8') as f:
            writer=csv.writer(f)
            writer.writerow(['step','loss_before_update'])
            writer.writerows(enumerate(model.loss,1))
        info.update(initial_loss=model.loss[0], final_loss=model.loss[-1])
    save(args.out, dict(backend=args.base or 'tiny causal attention demo', adapter=args.adapter or f'rank {model.layers[0][1].shape[1]} residual', **info))
