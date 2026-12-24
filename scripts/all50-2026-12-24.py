"""all50-2026-12-24.py - every rule port the repo already carries for the 50 graded rows,
merged into one EVENTS dict so one harness run measures them all.

Batch 1 (the four «ممتاز» rows) comes from batch-2026-12-24-a.py, ported fresh from the Pine
source on 2026-12-24; it wins over any earlier port of the same id.
"""
import importlib.util, os
HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = ['rules_w1_src.py', 'w1-rules.py', 'w1-rules3.py', 'w1-rules6.py', 'w1-rules12.py',
         'w1-rules13.py', 'w1-rules21.py', 'w2-rules.py', 'w4-rules.py', 'batch-indicators.py',
         'measure-w3.py', 'batch-2026-12-24-a.py']
EVENTS = {}
for f in ORDER:
    p = os.path.join(HERE, f)
    if not os.path.exists(p):
        continue
    spec = importlib.util.spec_from_file_location('mod_' + f.replace('-', '_').replace('.py', ''), p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for k, fn in (getattr(m, 'EVENTS', {}) or {}).items():
        EVENTS[k] = fn
