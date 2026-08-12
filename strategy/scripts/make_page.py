"""Assemble the artifact page: writeup HTML + figures inlined as data URIs.

Run:  python scripts/make_page.py   -> writes writeup/writeup_page.html
"""

import base64
import os

HERE = os.path.dirname(os.path.abspath(__file__))
FIGS = os.path.join(HERE, "..", "figures")
OUT = os.path.join(HERE, "..", "writeup", "writeup_page.html")
TEMPLATE = os.path.join(HERE, "page_template.html")

html = open(TEMPLATE, encoding="utf-8").read()
for name in ("figA_pipeline", "figB_convergence", "figC_spread",
             "figD_engine", "figE_architecture", "figF_consistency",
             "figG_validity"):
    raw = open(os.path.join(FIGS, f"{name}.png"), "rb").read()
    b64 = base64.b64encode(raw).decode()
    html = html.replace(f"__{name.upper()}__", f"data:image/png;base64,{b64}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write(html)
print("wrote", os.path.abspath(OUT), f"({os.path.getsize(OUT) // 1024} KB)")
