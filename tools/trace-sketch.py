"""Trace a sketch sheet (dark lines on light paper) into an SVG of filled paths.
Pure numpy: threshold -> boundary segments -> closed loops -> Douglas-Peucker -> SVG."""
import sys, numpy as np
from PIL import Image, ImageFilter

def mask_from(path, thr=140, margin=0.045, left_cut=0):
    im = Image.open(path).convert('L')
    im = im.filter(ImageFilter.GaussianBlur(0.8))
    a = np.asarray(im).astype(np.float32)
    # flatten paper: divide by local background (large blur) to kill shading/smudges
    bg = np.asarray(im.filter(ImageFilter.GaussianBlur(25))).astype(np.float32)
    norm = np.clip(a / np.maximum(bg, 1) * 230, 0, 255)
    m = norm < thr
    h, w = m.shape; mg = int(min(h, w) * margin)
    m[:mg, :] = False; m[-mg:, :] = False; m[:, :mg] = False; m[:, -mg:] = False
    if left_cut: m[:, :left_cut] = False
    return m

def loops_from_mask(m):
    H, W = m.shape
    P = np.zeros((H + 2, W + 2), bool); P[1:-1, 1:-1] = m
    segs = {}
    def add(a, b): segs.setdefault(a, []).append(b)
    # horizontal edges: between row r-1 and r, columns c..c+1
    d = P[1:, :] != P[:-1, :]
    rs, cs = np.nonzero(d)
    for r, c in zip(rs, cs):
        # inside below (P[r+1,c]) -> direction convention: keep consistent orientation
        if P[r + 1, c]: add((c, r + 1), (c + 1, r + 1))
        else: add((c + 1, r + 1), (c, r + 1))
    d = P[:, 1:] != P[:, :-1]
    rs, cs = np.nonzero(d)
    for r, c in zip(rs, cs):
        if P[r, c + 1]: add((c + 1, r + 1), (c + 1, r))
        else: add((c + 1, r), (c + 1, r + 1))
    loops = []
    while segs:
        start = next(iter(segs)); cur = start; loop = [cur]
        while True:
            nxt_list = segs.get(cur)
            if not nxt_list: break
            nxt = nxt_list.pop()
            if not nxt_list: del segs[cur]
            if nxt == start: break
            loop.append(nxt); cur = nxt
        loops.append(loop)
    return loops

def dp(pts, eps):
    pts = np.asarray(pts, float)
    if len(pts) < 3: return pts
    keep = np.zeros(len(pts), bool); keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1: continue
        a, b = pts[i], pts[j]; ab = b - a; L = np.hypot(*ab)
        seg = pts[i + 1:j]
        if L == 0: dist = np.hypot(*(seg - a).T)
        else: dist = np.abs((seg - a)[:, 0] * ab[1] - (seg - a)[:, 1] * ab[0]) / L
        k = int(np.argmax(dist))
        if dist[k] > eps:
            keep[i + 1 + k] = True; stack.append((i, i + 1 + k)); stack.append((i + 1 + k, j))
    return pts[keep]

def to_svg(loops, W, H, eps=0.9, min_len=8, color='#f6f4ef'):
    d = []
    for lp in loops:
        if len(lp) < min_len: continue
        pts = dp(lp + [lp[0]], eps)
        if len(pts) < 4: continue
        d.append('M' + ' '.join(f'{x-1:.1f},{y-1:.1f}' for x, y in pts) + 'Z')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<path fill="{color}" fill-rule="evenodd" d="{" ".join(d)}"/></svg>'), len(d)

if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    thr = int(sys.argv[3]) if len(sys.argv) > 3 else 140
    left = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    m = mask_from(src, thr, left_cut=left)
    loops = loops_from_mask(m)
    svg, n = to_svg(loops, m.shape[1], m.shape[0])
    open(dst, 'w').write(svg)
    print(dst, 'paths', n, 'bytes', len(svg))
